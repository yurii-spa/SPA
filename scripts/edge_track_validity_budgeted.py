"""
#179 TVB — Track-Validity-Budgeted allocation
IS_ADVISORY = True
OUTSIDE_RISKPOLICY = True
LLM_FORBIDDEN = True
Evidence level: L1 backtest on real panel (data/aggressive_lab/*)
All numbers labelled [bt] — not realized, not forward.

Idea: weight books by active_fraction × max(IR, 0) using TRAIN window only.
  active_fraction = fraction of days where |mark_change| > epsilon  (data quality)
  IR              = mean_daily_return / std_daily_return             (signal quality)
  tvb_score       = active_fraction × max(IR, 0)
  weights         = normalize tvb_scores (if all zero → equal-active fallback)

Addresses:
  #175 DWD  — down-weights frozen/sparse books naturally via active_fraction
  #178 SB3  — uses std as denominator (not maxDD), so frozen books get IR≈0 not ∞
  Novel     — IR-as-allocator has NEVER appeared in entries #1–#178
              active_fraction×IR combination is new
"""
import json
import math
import os
import sys
from datetime import date, timedelta

# Ensure repo root on path so spa_core imports work when run directly
_REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)

# ── constants ──────────────────────────────────────────────────────────────────
PANEL_ROOT = os.path.join(os.path.dirname(__file__), "..", "data", "aggressive_lab")
SPLIT_DATE = date(2025, 6, 30)   # canonical TRAIN / TEST boundary
COST_BPS   = 96                  # roundtrip cost per unit turnover
EPSILON    = 1e-7                # mark-change threshold for "active day"
ANNUALISE  = 365.25
RWA_FLOOR  = 0.034               # conservative track ~3.4% APY

# cap per book in capped BH benchmark
CAP_BH     = 0.20

BOOKS = [
    "eth_directional",
    "leverage_loop",
    "levered_restaking",
    "lp_eth_stable",
    "lrt_neutral",
    "pendle_pt_levered",
    "pendle_yt_susde",
    "points_farm",
    "susde_dn",
    "susde_spot",
]

# Fixture book names (used as fallback when real panel absent)
FIXTURE_BOOKS = ["susde_dn", "lrt_carry", "leverage_loop", "points_farm", "variant_d"]


# ── data loading ───────────────────────────────────────────────────────────────
def _parse_jsonl_rows(text: str, phase_filter: str = "backtest") -> list[dict]:
    """Parse JSONL text, filter by phase, sort by date."""
    rows = []
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            rec = json.loads(line)
        except json.JSONDecodeError:
            continue
        if rec.get("phase") == phase_filter:
            rows.append(rec)
    rows.sort(key=lambda r: r.get("date", ""))
    return rows


def load_book(book_name: str) -> list[dict]:
    """Load backtest-phase only records, sorted by date.
    Falls back to L0 fixture if real panel absent."""
    path = os.path.join(PANEL_ROOT, book_name, "realized_series.jsonl")
    if os.path.exists(path):
        with open(path) as fh:
            return _parse_jsonl_rows(fh.read())
    return []


def load_fixture_books() -> tuple[dict[str, list[dict]], str]:
    """Load fixture books as L0 fallback. Returns (book_rows, evidence_level)."""
    try:
        from spa_core.strategy_lab.aggressive_lab import fixtures as fx
        rows: dict[str, list[dict]] = {}
        for bk in FIXTURE_BOOKS:
            if bk in fx._SPEC:
                text = fx.strategy_jsonl(bk)
                recs = _parse_jsonl_rows(text, "backtest")
                if recs:
                    rows[bk] = recs
        return rows, "L0-fixture"
    except Exception as exc:
        return {}, f"L0-fixture-unavailable({exc})"


def parse_date(s: str) -> date:
    return date.fromisoformat(s[:10])


def _nav(r: dict) -> float | None:
    """Extract NAV from record — supports nav_usd (real panel) and equity_usd (fixture)."""
    v = r.get("nav_usd") or r.get("equity_usd")
    return float(v) if v is not None else None


def daily_returns(rows: list[dict]) -> list[tuple[date, float]]:
    """
    Return (date, daily_return_fraction) pairs.
    daily_return = (nav_t - nav_{t-1}) / nav_{t-1}
    """
    out = []
    prev_nav = None
    for r in rows:
        nav = _nav(r)
        if nav is None:
            prev_nav = None
            continue
        d = parse_date(r["date"])
        if prev_nav is not None and prev_nav > 0:
            ret = (nav - prev_nav) / prev_nav
            out.append((d, ret))
        prev_nav = nav
    return out


def mark_changes(rows: list[dict]) -> list[tuple[date, float]]:
    """
    Return (date, |mark_change|) pairs — to measure active_fraction.
    mark = mark_usd if present, else nav_usd / equity_usd.
    """
    out = []
    prev_mark = None
    for r in rows:
        mark = r.get("mark_usd") or _nav(r)
        if mark is None:
            prev_mark = None
            continue
        d = parse_date(r["date"])
        if prev_mark is not None:
            out.append((d, abs(mark - prev_mark)))
        prev_mark = mark
    return out


# ── metrics ────────────────────────────────────────────────────────────────────
def metrics(returns: list[float], *, annualise: float = ANNUALISE) -> dict:
    """Compute APY, maxDD, Calmar, IR from list of daily fractions."""
    if not returns:
        return {"apy": 0.0, "max_dd": 0.0, "calmar": 0.0, "ir": 0.0, "n": 0}
    n = len(returns)
    # APY via log-compound
    log_sum = sum(math.log1p(r) for r in returns)
    apy = math.expm1(log_sum * annualise / n)
    # maxDD
    peak = 1.0
    nav  = 1.0
    max_dd = 0.0
    for r in returns:
        nav *= (1 + r)
        if nav > peak:
            peak = nav
        dd = (peak - nav) / peak if peak > 0 else 0.0
        if dd > max_dd:
            max_dd = dd
    calmar = apy / max_dd if max_dd > 1e-9 else (float("inf") if apy > 0 else 0.0)
    mean_d = sum(returns) / n
    var_d  = sum((r - mean_d) ** 2 for r in returns) / max(n - 1, 1)
    std_d  = math.sqrt(var_d) if var_d > 0 else 1e-9
    ir     = mean_d / std_d
    return {"apy": apy, "max_dd": max_dd, "calmar": calmar, "ir": ir, "n": n}


# ── TVB weight computation ─────────────────────────────────────────────────────
def compute_tvb_weights(
    book_train_data: dict[str, list[float]],
    book_active_fracs: dict[str, float],
) -> dict[str, float]:
    """
    Compute TVB weights from TRAIN window data.
    weight_i ∝ active_fraction_i × max(IR_i, 0)
    Fallback: if all scores 0, equal-weight active books (active_frac > 0.05).
    """
    scores = {}
    for book, returns in book_train_data.items():
        af = book_active_fracs.get(book, 0.0)
        if not returns or af < EPSILON:
            scores[book] = 0.0
            continue
        m = metrics(returns)
        ir = m["ir"]
        scores[book] = af * max(ir, 0.0)

    total = sum(scores.values())
    if total > 1e-12:
        return {b: s / total for b, s in scores.items()}

    # fallback: equal-weight active books
    active = [b for b, af in book_active_fracs.items() if af > 0.05]
    if not active:
        active = list(book_train_data.keys())
    n = len(active)
    return {b: (1.0 / n if b in active else 0.0) for b in book_train_data}


# ── portfolio return computation ───────────────────────────────────────────────
def portfolio_returns(
    dated_returns: dict[str, list[tuple[date, float]]],
    weights: dict[str, float],
    phase_dates: set[date],
    *,
    cost_bps: float = COST_BPS,
    rebalance_dates: set[date] | None = None,
) -> list[float]:
    """
    Compute daily portfolio returns for given weights over phase_dates.
    Turnover cost on rebalance dates (or first day if None).
    """
    # build date→return lookup per book
    book_ret_map: dict[str, dict[date, float]] = {}
    for book, pairs in dated_returns.items():
        book_ret_map[book] = {d: r for d, r in pairs}

    all_dates = sorted(phase_dates)
    if not all_dates:
        return []

    port_rets = []
    # Simple: constant weight; charge one-time turnover on day 0
    for i, d in enumerate(all_dates):
        daily = 0.0
        for book, w in weights.items():
            if w <= 0:
                continue
            r = book_ret_map.get(book, {}).get(d, 0.0)
            daily += w * r
        # cost: 1-way turnover × 2 (roundtrip) × bps on first day
        if i == 0:
            to = sum(abs(w) for w in weights.values())
            daily -= to * cost_bps / 10000
        port_rets.append(daily)
    return port_rets


# ── capped buy-and-hold benchmark ─────────────────────────────────────────────
def capped_bh_weights(
    dated_returns: dict[str, list[tuple[date, float]]],
    cap: float = CAP_BH,
) -> dict[str, float]:
    """Equal weight capped at cap, normalized."""
    n = len(dated_returns)
    if n == 0:
        return {}
    raw = {b: 1.0 / n for b in dated_returns}
    # clip and renormalize (simple since EW is already ≤cap for n≥5)
    capped = {b: min(w, cap) for b, w in raw.items()}
    total = sum(capped.values())
    return {b: v / total for b, v in capped.items()}


# ── main ───────────────────────────────────────────────────────────────────────
def main() -> None:
    print("=" * 70)
    print("#179 TVB — Track-Validity-Budgeted allocation [bt]")
    print("=" * 70)

    # 1. Load all books — real panel preferred, L0 fixture fallback
    all_rows: dict[str, list[dict]] = {}
    evidence_level = "L1-real-panel"
    for book in BOOKS:
        rows = load_book(book)
        if rows:
            all_rows[book] = rows

    if not all_rows:
        print("  INFO: real panel absent in this checkout — using L0 fixture (deterministic)")
        all_rows, evidence_level = load_fixture_books()
        if not all_rows:
            print("ERROR: no data found (real panel and fixture both unavailable) — aborting")
            sys.exit(1)

    print(f"  Evidence level: {evidence_level}")
    print(f"  Books loaded: {sorted(all_rows.keys())}")

    # 2. Build dated returns and mark-change series
    dated_rets: dict[str, list[tuple[date, float]]] = {}
    dated_marks: dict[str, list[tuple[date, float]]] = {}
    for book, rows in all_rows.items():
        dr = daily_returns(rows)
        dm = mark_changes(rows)
        if dr:
            dated_rets[book] = dr
        if dm:
            dated_marks[book] = dm

    # 3. Split into TRAIN / TEST
    train_rets: dict[str, list[float]] = {}
    test_rets: dict[str, list[float]] = {}
    full_rets: dict[str, list[float]] = {}
    train_dates: set[date] = set()
    test_dates: set[date] = set()

    for book, pairs in dated_rets.items():
        tr, te, fu = [], [], []
        for d, r in pairs:
            if d <= SPLIT_DATE:
                tr.append(r)
                train_dates.add(d)
            else:
                te.append(r)
                test_dates.add(d)
            fu.append(r)
        train_rets[book] = tr
        test_rets[book] = te
        full_rets[book] = fu

    # 4. Compute active_fraction on TRAIN window
    active_fracs: dict[str, float] = {}
    for book, pairs in dated_marks.items():
        train_pairs = [(d, dc) for d, dc in pairs if d <= SPLIT_DATE]
        if not train_pairs:
            active_fracs[book] = 0.0
            continue
        active_days = sum(1 for _, dc in train_pairs if dc > EPSILON)
        active_fracs[book] = active_days / len(train_pairs)

    print("\n── TRAIN active_fraction per book ──")
    for book in sorted(active_fracs, key=lambda b: -active_fracs[b]):
        af = active_fracs.get(book, 0.0)
        m  = metrics(train_rets.get(book, []))
        print(f"  {book:30s}  af={af:.3f}  IR={m['ir']:+.4f}  APY={m['apy']*100:+.1f}%")

    # 5. Compute TVB weights (TRAIN only)
    tvb_w = compute_tvb_weights(train_rets, active_fracs)

    print("\n── TVB weights (TRAIN-estimated) ──")
    for book in sorted(tvb_w, key=lambda b: -tvb_w[b]):
        if tvb_w[book] > 1e-6:
            print(f"  {book:30s}  w={tvb_w[book]:.4f} ({tvb_w[book]*100:.1f}%)")

    # 6. EW-10 and EW-active baselines
    ew10_w = {b: 1.0 / len(dated_rets) for b in dated_rets}
    active_books = [b for b, af in active_fracs.items() if af > 0.05]
    n_act = len(active_books)
    ew_active_w = {b: (1.0 / n_act if b in active_books else 0.0) for b in dated_rets}

    # Capped BH benchmark
    cbh_w = capped_bh_weights(dated_rets)

    # 7. Compute portfolio returns over TEST
    tvb_test  = portfolio_returns(dated_rets, tvb_w,       test_dates)
    ew10_test = portfolio_returns(dated_rets, ew10_w,      test_dates)
    ewa_test  = portfolio_returns(dated_rets, ew_active_w, test_dates)
    cbh_test  = portfolio_returns(dated_rets, cbh_w,       test_dates)

    # Also over TRAIN (in-sample) and FULL
    tvb_train  = portfolio_returns(dated_rets, tvb_w,  train_dates)
    tvb_full_r = portfolio_returns(dated_rets, tvb_w,  train_dates | test_dates)

    print("\n── Results [bt] — all numbers are BACKTEST on real panel, not realized ──")
    print(f"{'Strategy':<30} {'APY[bt]':>9} {'maxDD[bt]':>10} {'Calmar[bt]':>11}  window")

    def row(label, rets, window):
        m = metrics(rets)
        c = f"{m['calmar']:.3f}" if m['calmar'] != float("inf") else "∞"
        print(f"  {label:<28} {m['apy']*100:>+8.1f}%  {m['max_dd']*100:>8.1f}%  {c:>10}  {window} n={m['n']}")

    print("\n  TEST window (2025-07-01 … 2026-07-05):")
    row("TVB [bt]",         tvb_test,  "TEST")
    row("EW-10 [bt]",       ew10_test, "TEST")
    row(f"EW-active({n_act}) [bt]", ewa_test, "TEST")
    row("Capped-BH [bt]",   cbh_test,  "TEST")

    print("\n  TRAIN window (2024-03-06 … 2025-06-30):")
    row("TVB [bt]",         tvb_train, "TRAIN")

    print("\n  FULL window:")
    row("TVB [bt]",         tvb_full_r, "FULL")

    print(f"\n  RWA floor reference:        ~+{RWA_FLOOR*100:.1f}% APY (conservative track)")

    # 8. Structural findings
    print("\n── Structural findings ──")
    tvb_m   = metrics(tvb_test)
    ew10_m  = metrics(ew10_test)
    ewa_m   = metrics(ewa_test)
    cbh_m   = metrics(cbh_test)

    delta_vs_ew10 = tvb_m["apy"] - ew10_m["apy"]
    delta_vs_ewa  = tvb_m["apy"] - ewa_m["apy"]
    delta_vs_cbh  = tvb_m["apy"] - cbh_m["apy"]

    print(f"  TVB vs EW-10:        ΔAPY = {delta_vs_ew10*100:+.2f}%,  ΔCalmar = {tvb_m['calmar'] - ew10_m['calmar']:+.3f}")
    print(f"  TVB vs EW-active:    ΔAPY = {delta_vs_ewa*100:+.2f}%,  ΔCalmar = {tvb_m['calmar'] - ewa_m['calmar']:+.3f}")
    print(f"  TVB vs Capped-BH:    ΔAPY = {delta_vs_cbh*100:+.2f}%,  ΔCalmar = {tvb_m['calmar'] - cbh_m['calmar']:+.3f}")

    # verdict
    beats_cbh = (
        tvb_m["calmar"] > cbh_m["calmar"] and
        tvb_m["apy"]    > RWA_FLOOR
    )
    print(f"\n  Verdict: {'POSITIVE — TVB beats capped-BH on Calmar' if beats_cbh else 'NEGATIVE — TVB does not beat capped-BH on risk-adj basis'}")

    return {
        "tvb_test":  tvb_m,
        "ew10_test": ew10_m,
        "ewa_test":  ewa_m,
        "cbh_test":  cbh_m,
        "tvb_train": metrics(tvb_train),
        "tvb_full":  metrics(tvb_full_r),
        "active_fracs": active_fracs,
        "tvb_weights": tvb_w,
        "n_active": n_act,
    }


if __name__ == "__main__":
    main()

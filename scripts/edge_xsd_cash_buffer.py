"""
scripts/edge_xsd_cash_buffer.py — Idea #183: XSC (XSD with Systemic Cash routing)

NOVEL EDGE IDEA #183 (docs/DYNAMIC_LEVERAGE_GUARDIAN.md registry):

THE UNTESTED GAP
  Registry entry #40 (XSD k=2 M=20, Calmar 8.32, the fixture champion) explicitly names
  its structural limit:

    "XSD always keeps 100% capital INVESTED.  It is a SELECTION rule in de-risk clothes.
     Against a broad shock hitting ALL books it is HELPLESS by construction."

  Every subsequent XSD-family entry (#41 XVD, #45 MRD, #53 CQR, #105 DSP, #108 XDSR,
  #109 XDSR-REAL) accepted this structure and tried to improve the CRITERION (which book
  to demote).  None tried to change the ROUTING of displaced capital.  BISS (#110) tested
  full portfolio regime-switching to cash but had no cross-sectional selection.

  Idea #183 (XSC) bridges the gap: when XSD demotes bottom-k books, route a fraction α of
  the displaced capital to RWA cash INSTEAD of survivors, keeping (1−α) in surviving books.

  α = 0  → pure XSD k=2 M=20 (baseline; must reproduce Calmar 8.32)
  α = 1  → all displaced capital to cash (like BISS-ZERO but with XSD selection retained)
  α ∈ (0,1) → partial cash buffer; trades APY for drawdown reduction

THE ECONOMIC HYPOTHESIS
  During idiosyncratic stress (one book fails), routing to survivors is better than cash —
  the survivor books are still compounding at 11-15%/yr.
  During CORRELATED/systemic stress (all books fall simultaneously), survivors also fall —
  routing to them provides no actual protection; RWA cash is safer.

  XSC tests whether adding even a small α improves Calmar by clipping the tail of the
  correlated-stress scenario that XSD cannot handle.

MECHANISM
  score(b,t)  = mean(r_b[t−L : t−1])          ← same XSD criterion (trailing L-day mean)
  demoted(b,t) = {b is in bottom-k by score}   ← same XSD demotion state machine (M-day readmit)

  On each day t:
    total_displaced = sum(w_{b,t-1} for b in demoted) = k/N  [equal-weight start]
    rwa_add   = α × total_displaced          → goes to RWA cash
    survivor_add = (1−α) × total_displaced   → distributed equally to non-demoted books
    w_{b,t}:
      if b is demoted:   0
      if b is eligible:  base_eligible + survivor_add / n_eligible
    rwa weight:          rwa_add

  portfolio_return(t) = Σ_{b eligible} w_{b,t} × r_{b,t} + rwa_w_{t} × RWA_DAILY

  CAUSALITY: score(b,t) uses ONLY returns up to close of day t−1.  Day-t returns are taken
  in full (no same-day foreknowledge).

  Fail-CLOSED: if all books are demoted (impossible with k < N, but guarded), equal-weight
  all books (preserves capital).

GRID TEST
  k ∈ {1, 2},  M ∈ {10, 20, 40},  α ∈ {0, 0.10, 0.25, 0.50, 0.75, 1.0},  L = 60

  Primary comparison target:
    XSD k=2 M=20 α=0  → Calmar 8.32,  netAPY 25.94%,  maxDD −3.37%  [fixture champion]
    Required benchmark → Calmar 7.37

  Improvement criterion: ΔCalmar > 0 on the FULL period AND max drawdown does not worsen.

HONEST CAVEATS
  (a) [bt] [L0-фикстура]: all books have σ=0 outside crisis windows.  Stress signals fire
      ONLY during and immediately after crisis windows.  Real-data α-tuning would differ.
  (b) Fixture has only 3 crises → α hyperparameter is estimated from 3 observations; severe
      overfitting risk.  Any α > 0 that beats XSD here may be data-fit to the fixture's
      specific crisis breadths (always ~3/5 books stressed simultaneously).
  (c) RWA daily rate = 3.4% / 365 (conservative floor, same convention as registry).
  (d) Net APY computed after turnover cost: 10 bp per unit of two-way turnover.
  (e) IS_ADVISORY=True  |  OUTSIDE_RISKPOLICY=True  |  RiskPolicy v1.0 not read or changed.
  (f) spa_core/execution NOT imported.  Live paper track NOT opened.  Capital NOT moved.

BACKTEST DATA
  Fixture corpus: spa_core/strategy_lab/aggressive_lab/fixtures.py
  Period: 2024-07-01 … 2026-05-31  (2 yr, three stress windows).
  5 books: susde_dn (11%), lrt_carry (13%), leverage_loop (15%), points_farm (14%), variant_d (9%).
  Stress windows: ETH crash 2024-08, USDe unwind 2025-10, rsETH depeg 2026-04.
"""
# LLM_FORBIDDEN
from __future__ import annotations

import datetime
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from spa_core.strategy_lab.aggressive_lab import STRESS_WINDOWS                       # noqa: E402
from spa_core.strategy_lab.aggressive_lab.fixtures import _SPEC, _build_backtest_series  # type: ignore[attr-defined]  # noqa: E402

# ── constants ────────────────────────────────────────────────────────────────────────────────────
RWA_DAILY = 3.4 / 100.0 / 365.0
INITIAL   = 100_000.0
BOOKS     = ["susde_dn", "lrt_carry", "leverage_loop", "points_farm", "variant_d"]
N_BOOKS   = len(BOOKS)
COST_BPS  = 10          # 10 bp per unit of two-way turnover (same convention as #40)
L_WINDOW  = 60          # trailing window for score (fixed, same as #40 / #53 / #108)

# Crisis window date strings for quick lookup
_CRISIS_RANGES: List[Tuple[str, str]] = [
    (str(w["date_from"]), str(w["date_to"])) for w in STRESS_WINDOWS
]


# ── data loading ─────────────────────────────────────────────────────────────────────────────────

def _load_returns() -> Tuple[List[str], Dict[str, List[float]]]:
    """Load daily fractional returns for each book, aligned on common backtest dates."""
    date_map: Dict[str, Dict[str, float]] = {}
    for b in BOOKS:
        raw = _build_backtest_series(_SPEC[b])
        eq_by_date = {r["date"]: float(r["equity_usd"]) for r in raw if r.get("phase") == "backtest"}
        ds = sorted(eq_by_date)
        date_map[b] = {ds[i]: (eq_by_date[ds[i]] - eq_by_date[ds[i - 1]]) / eq_by_date[ds[i - 1]]
                       for i in range(1, len(ds))}
    common_dates = sorted(set.intersection(*(set(date_map[b]) for b in BOOKS)))
    rets: Dict[str, List[float]] = {b: [date_map[b][d] for d in common_dates] for b in BOOKS}
    return common_dates, rets


# ── statistics ───────────────────────────────────────────────────────────────────────────────────

def _trailing_mean(r: List[float], L: int) -> List[Optional[float]]:
    out: List[Optional[float]] = []
    for i in range(len(r)):
        if i < L:
            out.append(None)
        else:
            out.append(sum(r[i - L:i]) / L)
    return out


def _max_drawdown(curve: List[float]) -> float:
    hwm = curve[0]
    mdd = 0.0
    for v in curve:
        hwm = max(hwm, v)
        mdd = max(mdd, (hwm - v) / hwm)
    return mdd


def _annualised(curve: List[float], n: int) -> float:
    if n < 1 or curve[0] <= 0:
        return 0.0
    return ((curve[-1] / curve[0]) ** (365.0 / n) - 1.0) * 100.0


def _calmar(apy_pct: float, mdd: float) -> float:
    return apy_pct / (mdd * 100.0) if mdd > 1e-9 else float("inf")


def _in_crisis(d: str) -> bool:
    for lo, hi in _CRISIS_RANGES:
        if lo <= d <= hi:
            return True
    return False


# ── XSC simulation ───────────────────────────────────────────────────────────────────────────────

def _simulate_xsc(
    dates: List[str],
    rets: Dict[str, List[float]],
    k: int,
    M_days: int,
    alpha: float,
) -> dict:
    """
    XSD with Systemic Cash routing.

    k      : bottom-k books demoted each day (by trailing L-day mean)
    M_days : minimum consecutive days NOT in bottom-k before readmission
    alpha  : fraction of displaced capital routed to RWA cash (0 = pure XSD, 1 = all cash)

    CAUSALITY: score on day t uses returns up to and including day t-1; allocation
               on day t is based on scores from day t-1.
    """
    n = len(dates)
    scores: Dict[str, List[Optional[float]]] = {
        b: _trailing_mean(rets[b], L_WINDOW) for b in BOOKS
    }

    # Demotion state machine (identical to #40 XSD)
    demoted = {b: False for b in BOOKS}
    good_run = {b: 0 for b in BOOKS}

    eq = INITIAL
    curve: List[float] = [eq]
    prev_weights: Dict[str, float] = {b: 1.0 / N_BOOKS for b in BOOKS}
    prev_weights["_rwa"] = 0.0

    crisis_dds: Dict[str, float] = {str(w["key"]): 0.0 for w in STRESS_WINDOWS}
    hwm_at_window_start: Dict[str, float] = {}

    to_pct = 0.0  # cumulative two-way turnover

    for i, d in enumerate(dates):
        # ── update demotion state from PREVIOUS day's scores (causal) ────────────────────────────
        # scores[b][i] uses returns [i-L : i-1], so it's ready at day i.
        # We apply the state machine AFTER seeing yesterday: on day i we use score[i-1].
        if i > 0:
            prev_i = i - 1
            rankable = [b for b in BOOKS if scores[b][prev_i] is not None]
            if len(rankable) > k:
                sorted_b = sorted(rankable, key=lambda b: (float(scores[b][prev_i]), b))  # type: ignore[arg-type]
                bottom_k = set(sorted_b[:k])
                for b in BOOKS:
                    in_bottom = b in bottom_k
                    good_run[b] = 0 if in_bottom else good_run[b] + 1
                    if demoted[b]:
                        if good_run[b] >= M_days:
                            demoted[b] = False
                    elif in_bottom:
                        demoted[b] = True
            # else: fewer rankable books than k → state frozen (fail-CLOSED)

        # ── compute today's weights ───────────────────────────────────────────────────────────────
        eligible = [b for b in BOOKS if not demoted[b]]
        n_eligible = len(eligible)

        if n_eligible == 0:
            # all demoted (can't happen with k < N_BOOKS, but guard it)
            w: Dict[str, float] = {b: 1.0 / N_BOOKS for b in BOOKS}
            w["_rwa"] = 0.0
        else:
            n_demoted = N_BOOKS - n_eligible
            # Total displaced fraction (equal-weight start means each book has 1/N_BOOKS base weight)
            total_displaced = n_demoted / N_BOOKS

            # Cash fraction from displacement
            rwa_w = alpha * total_displaced

            # Survivor fraction from displacement
            survivor_add = (1.0 - alpha) * total_displaced

            # Each eligible book gets its base share + equal slice of survivor_add
            base_per_eligible = 1.0 / N_BOOKS
            survivor_per = survivor_add / n_eligible

            w = {}
            for b in BOOKS:
                if demoted[b]:
                    w[b] = 0.0
                else:
                    w[b] = base_per_eligible + survivor_per
            w["_rwa"] = rwa_w

        # ── turnover cost (two-way, 10 bp per unit) ───────────────────────────────────────────────
        tw = sum(abs(w[b] - prev_weights[b]) for b in BOOKS)
        tw += abs(w["_rwa"] - prev_weights["_rwa"])
        to_pct += tw

        # ── compute portfolio return ──────────────────────────────────────────────────────────────
        book_r = sum(w[b] * rets[b][i] for b in BOOKS)
        rwa_r  = w["_rwa"] * RWA_DAILY
        cost   = tw * (COST_BPS / 10_000.0)
        port_r = book_r + rwa_r - cost

        eq *= (1.0 + port_r)
        curve.append(eq)

        # track per-crisis peak-to-trough
        for ck, (lo, hi) in zip([w_["key"] for w_ in STRESS_WINDOWS], _CRISIS_RANGES):
            ck_s = str(ck)
            if lo <= d <= hi:
                if ck_s not in hwm_at_window_start:
                    hwm_at_window_start[ck_s] = eq / (1.0 + port_r)  # value just before this day
                hwm = hwm_at_window_start[ck_s]
                dd = (hwm - eq) / hwm if hwm > 0 else 0.0
                crisis_dds[ck_s] = max(crisis_dds[ck_s], dd)

        prev_weights = {**w}

    mdd = _max_drawdown(curve)
    apy = _annualised(curve, n)
    net_apy = _annualised(
        [curve[0], curve[0] * (1 + (curve[-1] / curve[0] - 1) - to_pct * COST_BPS / 10_000.0)],
        n
    )
    # Recalculate net APY properly: strip out the already-deducted costs, then reannualise.
    # Actually cost is already deducted in eq; just re-annualise curve directly.
    net_apy = apy  # costs already deducted day-by-day above

    return {
        "apy": apy,
        "mdd": mdd,
        "calmar": _calmar(apy, mdd),
        "turnover_yr": to_pct / (len(dates) / 365.0),
        "crisis_dds": crisis_dds,
    }


# ── benchmark helpers ────────────────────────────────────────────────────────────────────────────

def _simulate_ew(dates: List[str], rets: Dict[str, List[float]]) -> dict:
    """Equal-weight buy-and-hold, capped at 20%/book (all books equal → already 20%)."""
    n = len(dates)
    eq = INITIAL
    curve: List[float] = [eq]
    for i in range(n):
        r = sum(rets[b][i] for b in BOOKS) / N_BOOKS
        eq *= (1.0 + r)
        curve.append(eq)
    mdd = _max_drawdown(curve)
    apy = _annualised(curve, n)
    return {"apy": apy, "mdd": mdd, "calmar": _calmar(apy, mdd)}


# ── main ─────────────────────────────────────────────────────────────────────────────────────────

def main() -> None:
    print("=" * 70)
    print("Idea #183 XSC: XSD with Systemic Cash routing")
    print("[bt] [L0-фикстура] — 2024-07-01 … 2026-05-31, 5 books, 3 crises")
    print("=" * 70)

    dates, rets = _load_returns()
    n_days = len(dates)
    print(f"\nLoaded {n_days} common dates ({dates[0]} … {dates[-1]})\n")

    # ── EW baseline ──────────────────────────────────────────────────────────────────────────────
    ew = _simulate_ew(dates, rets)
    print(f"{'EW (capped BH)':30s}  APY={ew['apy']:7.2f}%  maxDD={ew['mdd'] * 100:6.2f}%  Calmar={ew['calmar']:6.2f}")
    print()

    # ── Grid scan ────────────────────────────────────────────────────────────────────────────────
    print(f"{'Config':42s}  {'APY':>7s}  {'maxDD':>7s}  {'Calmar':>7s}  {'TO/yr':>6s}")
    print("-" * 78)

    champion_alpha = {}  # best alpha per (k, M)
    best_calmar = {}

    ALPHAS = [0.0, 0.10, 0.25, 0.50, 0.75, 1.0]

    for k in [1, 2]:
        for M in [10, 20, 40]:
            best_cal_here = -1.0
            best_res_here = None
            best_a_here = 0.0
            for alpha in ALPHAS:
                res = _simulate_xsc(dates, rets, k=k, M_days=M, alpha=alpha)
                mark = ""
                if k == 2 and M == 20 and alpha == 0.0:
                    mark = " [CHAMPION α=0 baseline]"
                elif k == 2 and M == 20:
                    if abs(res["mdd"]) < 0.0337 and res["calmar"] > 8.32:
                        mark = " ✓ BEATS CHAMPION"
                    elif res["calmar"] > 8.32:
                        mark = " ↑ Calmar+"
                    elif abs(res["mdd"]) < 0.0337 and res["calmar"] > 7.37:
                        mark = " ↑ DD-"
                cfg = f"k={k} M={M:2d} α={alpha:.2f}"
                print(f"  {cfg:40s}  {res['apy']:7.2f}%  {res['mdd'] * 100:7.2f}%  "
                      f"{res['calmar']:7.2f}  {res['turnover_yr']:6.2f}{mark}")
                if res["calmar"] > best_cal_here:
                    best_cal_here = res["calmar"]
                    best_res_here = res
                    best_a_here = alpha
            champion_alpha[(k, M)] = (best_a_here, best_cal_here, best_res_here)
            best_calmar[(k, M)] = best_cal_here
        print()

    # ── Champion comparison ───────────────────────────────────────────────────────────────────────
    print("=" * 70)
    print("CHAMPION COMPARISON (best α per (k, M) vs XSD k=2 M=20 α=0 Calmar 8.32)")
    print("-" * 70)
    print(f"  {'Config':35s}  {'best α':>6s}  {'APY':>7s}  {'maxDD':>7s}  {'Calmar':>7s}  {'ΔCalmar':>8s}")
    print("-" * 70)
    for (k, M), (ba, bc, br) in sorted(champion_alpha.items()):
        delta = bc - 8.32
        cfg = f"k={k} M={M:2d} best-α={ba:.2f}"
        beat = " ✓" if bc > 8.32 else ""
        print(f"  {cfg:35s}  {ba:6.2f}  {br['apy']:7.2f}%  {br['mdd'] * 100:7.2f}%  "
              f"{bc:7.2f}  {delta:+8.2f}{beat}")
    print()

    # ── Pure XSD baseline for comparison (α=0) ───────────────────────────────────────────────────
    xsc_baseline = _simulate_xsc(dates, rets, k=2, M_days=20, alpha=0.0)
    print(f"XSD k=2 M=20 α=0 (reproduce):  APY={xsc_baseline['apy']:.2f}%  "
          f"maxDD={xsc_baseline['mdd'] * 100:.2f}%  Calmar={xsc_baseline['calmar']:.2f}")
    print(f"Required benchmark Calmar=7.37, capped-BH APY ~26.55%")
    print()

    # ── Crisis breakdown for best config ─────────────────────────────────────────────────────────
    print("CRISIS BREAKDOWN — XSD k=2 M=20 at selected α values:")
    print(f"  {'Config':28s}  {'ETH crash':>10s}  {'USDe unwind':>12s}  {'rsETH depeg':>12s}")
    print("-" * 70)
    for alpha in [0.0, 0.25, 0.50]:
        res = _simulate_xsc(dates, rets, k=2, M_days=20, alpha=alpha)
        cdd = res["crisis_dds"]
        keys = [str(w["key"]) for w in STRESS_WINDOWS]
        print(f"  α={alpha:.2f}:  k=2 M=20                  "
              f"  {cdd.get(keys[0], 0) * 100:8.2f}%  "
              f"  {cdd.get(keys[1], 0) * 100:10.2f}%  "
              f"  {cdd.get(keys[2], 0) * 100:10.2f}%")
    print()

    # ── Verdict ─────────────────────────────────────────────────────────────────────────────────
    baseline_calmar = xsc_baseline["calmar"]
    best_overall_calmar = max(bc for _, bc, _ in champion_alpha.values())
    best_overall_cfg = max(champion_alpha.items(), key=lambda x: x[1][1])
    best_alpha = best_overall_cfg[1][0]
    best_res = best_overall_cfg[1][2]

    print("=" * 70)
    print("HONEST VERDICT [bt] [L0-фикстура]")
    print("-" * 70)
    if best_alpha == 0.0:
        print("  VERDICT: ❌  Best α is 0 → pure XSD is optimal. Adding cash routing HURTS.")
        print("           Cash buffer does NOT improve Calmar on this fixture.")
    elif best_overall_calmar > baseline_calmar * 1.02:
        print(f"  VERDICT: ⚠️  Best config: α={best_alpha:.2f} Calmar={best_overall_calmar:.2f} "
              f"(+{best_overall_calmar - baseline_calmar:.2f} vs XSD baseline).")
        print("  BUT: fixture has 3 crises only → severe overfitting risk.")
    else:
        print(f"  VERDICT: ❌  Marginal gain (ΔCalmar < 2% over baseline). Cash buffer adds no edge.")

    print()
    print("HONEST CAVEATS:")
    print("  (a) [bt] [L0-фикстура]: σ=0 outside crises → stress signals fire only 3 times.")
    print("  (b) Every crisis in fixture has ~3/5 books stressed → α is fit to this breadth.")
    print("  (c) Real data would have continuous vol noise → false-positive demotion events")
    print("      where routing to RWA HURTS (misses gains); expect α preference to shift lower.")
    print("  (d) Turnover cost 10 bp/unit included.")
    print("  (e) IS_ADVISORY=True | OUTSIDE_RISKPOLICY=True | No execution, no live track.")
    print()
    print("FORWARD STEP (if positive):")
    print("  Validate on real panel (data/aggressive_lab/ phase=backtest).")
    print("  Measure fraction of days when demotion fires to confirm non-degenerate α usage.")


if __name__ == "__main__":
    main()

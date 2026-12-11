"""
edge_stress_resilience_weighting.py — Idea #186: SRW (Stress Resilience Weighting)

ADVISORY / BACKTEST ONLY. IS_ADVISORY=True. Does NOT touch spa_core/execution,
RiskPolicy v1.0, or the live paper track.

Idea:
  On portfolio stress days (EW return < -T%), some books outperform (or lose less).
  Weight proportional to trailing mean conditional return on those stress days.
  Books resilient in collective shocks get MORE capital; fragile ones get LESS.

Different from MES (#156):
  MES: E[r_i | r_portfolio ≤ VaR(ES_PCT)] — minimises tail risk *contribution*
  SRW: weights by POSITIVE conditional return — rewards *resilience* (a different signal)
  MES uses worst-p% of days (ES threshold), SRW uses a fixed loss threshold T.

backtest numbers labelled [bt] throughout — not realized.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
import tempfile
from pathlib import Path
from typing import Dict, List, Optional, Tuple

# ---------------------------------------------------------------------------
# Constants (advisory)
# ---------------------------------------------------------------------------
RWA_DAILY = 3.4 / 100 / 365          # conservative floor
COST_BPS   = 10                        # bp per unit two-sided turnover
IS_ADVISORY          = True
OUTSIDE_RISKPOLICY   = True
L_WINDOW   = 60    # rolling lookback for stress-day mean
T_THRESHOLD = 0.001  # 0.1% EW loss to call a stress day
EPSILON    = 0.001   # baseline so no book goes to zero weight even with negative SR score
MIN_STRESS_DAYS = 5  # need at least this many stress days in window to trust signal


# ---------------------------------------------------------------------------
# Fixture helpers
# ---------------------------------------------------------------------------
def _load_fixtures() -> Tuple[Dict[str, List[dict]], Dict[str, dict]]:
    """Materialize fixtures, return (bars_by_sid, meta_by_sid)."""
    # Import deferred to avoid accidental import-time side effects
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from spa_core.strategy_lab.aggressive_lab.fixtures import (
        materialize, roster, strategy_jsonl, strategy_meta,
        REALIZED_SERIES_NAME, META_NAME,
    )
    with tempfile.TemporaryDirectory() as td:
        root = materialize(Path(td))
        bars: Dict[str, List[dict]] = {}
        meta: Dict[str, dict] = {}
        for sid in roster():
            jsonl_path = root / sid / REALIZED_SERIES_NAME
            with open(jsonl_path) as fh:
                bars[sid] = [json.loads(ln) for ln in fh if ln.strip()]
            meta_path = root / sid / META_NAME
            with open(meta_path) as fh:
                meta[sid] = json.load(fh)
    return bars, meta


# ---------------------------------------------------------------------------
# Core analytics
# ---------------------------------------------------------------------------
def _daily_returns(bars: List[dict]) -> Dict[str, float]:
    """Return date -> daily return ratio (1-indexed so r_t = eq_t/eq_{t-1} - 1)."""
    rets: Dict[str, float] = {}
    for i in range(1, len(bars)):
        eq_prev = bars[i - 1]["equity_usd"]
        eq_curr = bars[i]["equity_usd"]
        rets[bars[i]["date"]] = eq_curr / eq_prev - 1.0
    return rets


def _build_common_dates(bars_by_sid: Dict[str, List[dict]]) -> List[str]:
    """Sorted list of dates present in ALL series (minimum bar count = 2)."""
    sets = []
    for sid, bars in bars_by_sid.items():
        if len(bars) < 2:
            continue
        dates = {b["date"] for b in bars[1:]}
        sets.append(dates)
    if not sets:
        return []
    common = sets[0]
    for s in sets[1:]:
        common = common & s
    return sorted(common)


def calmar_or_unmeasured(
    equity_curve: List[float],
    ann_ret: float,
) -> Tuple[str, Optional[float]]:
    """
    Three distinguishable outcomes (invar #17):
      "measured"     -> Calmar float
      "unmeasured"   -> None (maxDD < 96bp — Calmar invalid)
      "no_data"      -> None (empty curve or constant)
    """
    if len(equity_curve) < 2:
        return "no_data", None
    peak = equity_curve[0]
    max_dd = 0.0
    for v in equity_curve:
        if v > peak:
            peak = v
        dd = (peak - v) / peak
        if dd > max_dd:
            max_dd = dd
    if max_dd < 0.0096:
        return "unmeasured", None
    calmar = ann_ret / max_dd if max_dd > 0 else float("inf")
    return "measured", calmar


def _compute_srw(
    dates: List[str],
    rets_by_sid: Dict[str, Dict[str, float]],
    sids: List[str],
    l_window: int = L_WINDOW,
    t_threshold: float = T_THRESHOLD,
    epsilon: float = EPSILON,
    min_stress_days: int = MIN_STRESS_DAYS,
) -> Dict[str, List[float]]:
    """
    For each date, compute SRW weights.
    Returns {sid: [weight_t, ...]} aligned to dates (len = len(dates)).
    """
    weights: Dict[str, List[float]] = {sid: [] for sid in sids}

    for idx, date in enumerate(dates):
        # Need l_window days of history
        start_idx = max(0, idx - l_window)
        window_dates = dates[start_idx:idx]  # exclude current date

        if len(window_dates) < min_stress_days:
            # Not enough history — equal weight
            w = 1.0 / len(sids)
            for sid in sids:
                weights[sid].append(w)
            continue

        # Compute EW portfolio return for each window date
        ew_rets: Dict[str, float] = {}
        for wd in window_dates:
            r_sum = 0.0
            count = 0
            for sid in sids:
                r = rets_by_sid[sid].get(wd)
                if r is not None:
                    r_sum += r
                    count += 1
            if count > 0:
                ew_rets[wd] = r_sum / count

        # Identify stress days (EW portfolio < -T%)
        stress_days = [wd for wd in window_dates if ew_rets.get(wd, 0) < -t_threshold]

        if len(stress_days) < min_stress_days:
            # Not enough stress history — equal weight
            w = 1.0 / len(sids)
            for sid in sids:
                weights[sid].append(w)
            continue

        # Compute SRScore for each book: mean return on stress days
        sr_scores: Dict[str, float] = {}
        for sid in sids:
            stress_rets = [rets_by_sid[sid].get(sd, 0.0) for sd in stress_days]
            sr_scores[sid] = sum(stress_rets) / len(stress_rets)

        # Weight ∝ max(0, SRScore + epsilon), then normalise
        raw_weights = {sid: max(0.0, sr_scores[sid] + epsilon) for sid in sids}
        total = sum(raw_weights.values())
        if total < 1e-10:
            # All negative — equal weight
            w = 1.0 / len(sids)
            for sid in sids:
                weights[sid].append(w)
        else:
            for sid in sids:
                weights[sid].append(raw_weights[sid] / total)

    return weights


def _run_portfolio(
    dates: List[str],
    rets_by_sid: Dict[str, Dict[str, float]],
    weights: Dict[str, List[float]],
    sids: List[str],
    cost_bps: float = COST_BPS,
) -> Tuple[List[float], float]:
    """
    Simulate portfolio equity curve and total turnover cost.
    Returns (equity_curve, total_cost_fraction).
    """
    equity = 1.0
    equity_curve = [equity]
    prev_weights = {sid: 1.0 / len(sids) for sid in sids}
    total_cost = 0.0

    for idx, date in enumerate(dates):
        w = {sid: weights[sid][idx] for sid in sids}

        # Turnover cost
        turnover = sum(abs(w[sid] - prev_weights[sid]) for sid in sids) / 2.0
        cost = turnover * cost_bps / 10000.0
        total_cost += cost

        # Portfolio return net of cost
        port_ret = sum(w[sid] * rets_by_sid[sid].get(date, RWA_DAILY) for sid in sids)
        port_ret -= cost

        equity *= 1.0 + port_ret
        equity_curve.append(equity)
        prev_weights = w

    return equity_curve, total_cost


def _annualise(equity_curve: List[float], n_days: int) -> float:
    if n_days < 1 or equity_curve[-1] <= 0:
        return float("nan")
    total_ret = equity_curve[-1] / equity_curve[0] - 1.0
    return (1.0 + total_ret) ** (365.0 / n_days) - 1.0


def _run_stress_window(
    all_dates: List[str],
    rets_by_sid: Dict[str, Dict[str, float]],
    weights: Dict[str, List[float]],
    sids: List[str],
    date_from: str,
    date_to: str,
) -> Dict[str, float]:
    """Return stats for a stress sub-window."""
    idx_start = next((i for i, d in enumerate(all_dates) if d >= date_from), None)
    idx_end   = next((i for i, d in enumerate(all_dates) if d > date_to), len(all_dates))
    if idx_start is None or idx_start >= idx_end:
        return {"apy_bt": float("nan"), "max_dd": float("nan")}
    sub_dates   = all_dates[idx_start:idx_end]
    sub_weights = {sid: weights[sid][idx_start:idx_end] for sid in sids}
    eq, _       = _run_portfolio(sub_dates, rets_by_sid, sub_weights, sids)
    n_days      = len(sub_dates)
    apy         = _annualise(eq, n_days)
    # max drawdown
    peak = eq[0]
    max_dd = 0.0
    for v in eq:
        peak = max(peak, v)
        max_dd = max(max_dd, (peak - v) / peak)
    return {"apy_bt": apy, "max_dd": max_dd}


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main() -> None:
    parser = argparse.ArgumentParser(description="SRW backtest (#186)")
    parser.add_argument(
        "--t-threshold", type=float, default=T_THRESHOLD,
        help="Stress day threshold (EW loss, default 0.001 = 0.1%%)"
    )
    parser.add_argument(
        "--l-window", type=int, default=L_WINDOW,
        help="Rolling lookback window (default 60 days)"
    )
    parser.add_argument(
        "--epsilon", type=float, default=EPSILON,
        help="Baseline floor to prevent zero weights (default 0.001)"
    )
    args = parser.parse_args()

    print("[SRW #186] Loading fixtures…")
    bars_by_sid, meta_by_sid = _load_fixtures()

    sids = [sid for sid in bars_by_sid if len(bars_by_sid[sid]) >= 10]
    print(f"[SRW] Books: {sids}")

    rets_by_sid = {sid: _daily_returns(bars_by_sid[sid]) for sid in sids}
    dates = _build_common_dates({sid: bars_by_sid[sid] for sid in sids})
    print(f"[SRW] Common dates: {dates[0]} → {dates[-1]} ({len(dates)} bars)")

    # --- Compute SRW weights ---
    print(f"[SRW] Computing SRW weights (T={args.t_threshold:.4f}, L={args.l_window}, ε={args.epsilon})…")
    weights = _compute_srw(
        dates, rets_by_sid, sids,
        l_window=args.l_window,
        t_threshold=args.t_threshold,
        epsilon=args.epsilon,
    )

    # --- EW baseline ---
    ew_weights = {sid: [1.0 / len(sids)] * len(dates) for sid in sids}
    eq_ew, cost_ew = _run_portfolio(dates, rets_by_sid, ew_weights, sids)
    apy_ew = _annualise(eq_ew, len(dates))
    calmar_kind_ew, calmar_ew = calmar_or_unmeasured(eq_ew, apy_ew)

    # --- SRW portfolio ---
    eq_srw, cost_srw = _run_portfolio(dates, rets_by_sid, weights, sids)
    apy_srw = _annualise(eq_srw, len(dates))
    calmar_kind_srw, calmar_srw = calmar_or_unmeasured(eq_srw, apy_srw)

    print("\n" + "=" * 60)
    print("[bt] FULL PERIOD RESULTS")
    print("=" * 60)
    print(f"{'Metric':<20} {'EW Baseline':>15} {'SRW #186':>15}")
    print("-" * 52)
    print(f"{'Net APY [bt]':<20} {apy_ew*100:>14.2f}% {apy_srw*100:>14.2f}%")
    # max drawdown
    def _max_dd(eq: List[float]) -> float:
        peak = eq[0]; mdd = 0.0
        for v in eq:
            peak = max(peak, v)
            mdd = max(mdd, (peak - v) / peak)
        return mdd
    mdd_ew  = _max_dd(eq_ew)
    mdd_srw = _max_dd(eq_srw)
    print(f"{'Max DD [bt]':<20} {mdd_ew*100:>14.2f}% {mdd_srw*100:>14.2f}%")
    cal_ew_str  = f"{calmar_ew:.2f}" if calmar_ew is not None else f"({calmar_kind_ew})"
    cal_srw_str = f"{calmar_srw:.2f}" if calmar_srw is not None else f"({calmar_kind_srw})"
    print(f"{'Calmar [bt]':<20} {cal_ew_str:>15} {cal_srw_str:>15}")
    print(f"{'Total cost':<20} {cost_ew*100:>14.4f}% {cost_srw*100:>14.4f}%")
    print(f"{'RWA floor [bt]':<20} {RWA_DAILY*365*100:>14.2f}%")

    # Average weight per book
    print("\n[bt] Average SRW weights by book:")
    for sid in sids:
        avg_w = sum(weights[sid]) / len(weights[sid])
        avg_ew = 1.0 / len(sids)
        print(f"  {sid:<20}: SRW {avg_w:.3f}  EW {avg_ew:.3f}  (ratio {avg_w/avg_ew:.2f}x)")

    # Stress windows
    from spa_core.strategy_lab.aggressive_lab.fixtures import STRESS_WINDOWS
    print("\n[bt] STRESS WINDOW RESULTS")
    print("-" * 60)
    for sw in STRESS_WINDOWS:
        label = sw["label"]
        d_from = sw["date_from"]
        d_to   = sw["date_to"]
        sw_ew  = _run_stress_window(dates, rets_by_sid, ew_weights, sids, d_from, d_to)
        sw_srw = _run_stress_window(dates, rets_by_sid, weights, sids, d_from, d_to)
        print(f"\n  {label} ({d_from} → {d_to}):")
        print(f"    EW  APY [bt]: {sw_ew['apy_bt']*100:.2f}%  maxDD: {sw_ew['max_dd']*100:.2f}%")
        print(f"    SRW APY [bt]: {sw_srw['apy_bt']*100:.2f}%  maxDD: {sw_srw['max_dd']*100:.2f}%")
        delta_apy = (sw_srw['apy_bt'] - sw_ew['apy_bt']) * 100
        delta_dd  = (sw_srw['max_dd'] - sw_ew['max_dd']) * 100
        sign_apy = "+" if delta_apy >= 0 else ""
        sign_dd  = "+" if delta_dd >= 0 else ""
        print(f"    Δ APY {sign_apy}{delta_apy:.2f}pp  Δ maxDD {sign_dd}{delta_dd:.2f}pp")

    # Out-of-sample split
    seam = "2025-07-01"
    seam_idx = next((i for i, d in enumerate(dates) if d >= seam), None)
    if seam_idx is not None and seam_idx > 50:
        eq_oos_ew  = eq_ew[seam_idx:]
        eq_oos_srw = eq_srw[seam_idx:]
        n_oos = len(dates) - seam_idx
        apy_oos_ew  = _annualise(eq_oos_ew,  n_oos)
        apy_oos_srw = _annualise(eq_oos_srw, n_oos)
        mdd_oos_ew  = _max_dd(eq_oos_ew)
        mdd_oos_srw = _max_dd(eq_oos_srw)
        print(f"\n[bt] OUT-OF-SAMPLE (≥{seam}, {n_oos} bars)")
        print(f"  EW:  APY {apy_oos_ew*100:.2f}%  maxDD {mdd_oos_ew*100:.2f}%")
        print(f"  SRW: APY {apy_oos_srw*100:.2f}%  maxDD {mdd_oos_srw*100:.2f}%")

    # Verdict
    print("\n[bt] VERDICT")
    if calmar_kind_srw == "measured" and calmar_kind_ew == "measured":
        if calmar_srw > calmar_ew and apy_srw > apy_ew:
            verdict = "POSITIVE — higher Calmar AND higher APY vs EW"
        elif calmar_srw > calmar_ew:
            verdict = "PARTIAL — better Calmar but not higher APY"
        elif apy_srw > apy_ew:
            verdict = "PARTIAL — higher APY but not better Calmar"
        else:
            verdict = "NEGATIVE — SRW does not improve EW baseline"
    elif calmar_kind_srw == "unmeasured":
        verdict = f"UNMEASURED Calmar (maxDD < 96bp) — APY delta {(apy_srw-apy_ew)*100:+.2f}pp"
    else:
        verdict = f"UNMEASURED (EW kind={calmar_kind_ew}, SRW kind={calmar_kind_srw})"
    print(f"  {verdict}")

    # Summary dict for registry
    result = {
        "idea": "#186 SRW",
        "full_period": {
            "apy_ew_bt":   round(apy_ew  * 100, 2),
            "apy_srw_bt":  round(apy_srw * 100, 2),
            "mdd_ew_bt":   round(mdd_ew  * 100, 2),
            "mdd_srw_bt":  round(mdd_srw * 100, 2),
            "calmar_ew_bt":  calmar_ew,
            "calmar_srw_bt": calmar_srw,
        },
        "verdict": verdict,
    }
    print("\n[SRW] JSON result:", json.dumps(result, indent=2))


if __name__ == "__main__":
    main()

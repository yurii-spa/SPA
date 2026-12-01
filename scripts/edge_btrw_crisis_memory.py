#!/usr/bin/env python3
"""
scripts/edge_btrw_crisis_memory.py — Idea #176: Bayesian Tail-Risk Weighting via Crisis Memory (BTRW)

NOVEL EDGE IDEA #176 (docs/DYNAMIC_LEVERAGE_GUARDIAN.md registry):

THE UNTESTED ANGLE (after 175 ideas)
  Ideas #1–#175 used the following signal families:
    A. VOL / DRAWDOWN DEPTH   — #1 guardian, #9 DDO threshold, #15 KODS
    B. DRAWDOWN AGE           — #25 DACRS
    C. EMA/SMA MOMENTUM       — #23 ECDR on APY level
    D. EXOGENOUS LEADS        — #19 RTMR EWVM, #172 hedge
    E. KELLY SIZING           — #15 KODS, #26 Noisy Kelly
    F. COMPOSITION / SELECTION — #3 cross-desk, #5 rate-impact-at-size
    G. DILUTED DENOMINATOR    — #175 (methodology fix, not edge)

  NONE used CRISIS MEMORY as a COMPOSITION SIGNAL:
    - After observing a crisis, update the mix of strategies in the aggressive sleeve
      based on how badly each strategy was hurt.
    - This is Bayesian: prior = equal weight; likelihood = (1 - fractional_loss) per crisis;
      posterior = renormalized product of likelihoods.
    - Unlike temporal signals (rolling windows), crisis memory PERSISTS INDEFINITELY.
    - Unlike static selection (always use the best strategy), BTRW starts neutral and
      learns which strategies are tail-risky from actual observed events.

THE ECONOMIC HYPOTHESIS
  Protocol tails are partly PREDICTABLE from STRUCTURE — not from price signals, but from
  the type of risk each protocol bears (funding_flip, depeg, liquidation, incentive_decay).
  After observing ETH crash → variant_d (pure ETH-beta) is permanently discounted.
  After observing USDe-unwind → leverage_loop (liquidation cascade) is heavily discounted.
  After observing rsETH-depeg → lrt_carry (depeg tail) is discounted.

  The result: composition shifts toward protocols that have DEMONSTRATED survival quality,
  while maintaining diversity across unobserved tail types.

  STRUCTURAL DIFFERENCE from prior signal classes:
    - Temporal signals (DDO, KODS, DACRS): de-risk the TOTAL portfolio in time
    - BTRW: shifts COMPOSITION within the aggressive sleeve, keeps total risk budget fixed
    - Crisis memory: does NOT roll off (unlike rolling 20d or 30d windows)
    - Bayesian update: multiplies (1 - loss_i) — strategies that survive well retain weight
    - Only 3 crises in the fixture → strong overfitting caveat; this is a direction note

MECHANISM
  t=0: score_i = 1.0 for all i in {susde_dn, lrt_carry, leverage_loop, points_farm, variant_d}
  weight_i(t) = score_i / sum(score_j)  → equal weight at start

  After each crisis window ends:
    For each strategy i:
      crisis_loss_i = observed fractional equity loss of i during this window (causal)
      score_i *= (1 - crisis_loss_i)
    Renormalize: weight_i = score_i / sum(score_j)

  Portfolio:
    aggressive_return(t) = sum(weight_i(t) * r_i(t))
    portfolio_return(t) = RISKY_FRAC * aggressive_return(t)
                        + RATES_FRAC * rates_daily
                        + RWA_FRAC * rwa_daily

  RISKY_FRAC = 0.25, RATES_FRAC = 0.50, RWA_FRAC = 0.25 (same as static #3)

BASELINES
  static #3:  25% susde_dn / 50% rates / 25% RWA → APY ~4.26%, Calmar ~2.03 (registry)
  EW sleeve:  25% × (20% each of 5 strategies) / 50% rates / 25% RWA → computed here
  KODS #15:   APY 5.048%, Calmar 4.552 (registry)

HONEST EXPECTED RESULT
  The EW sleeve mixes 5 strategies averaging 12.4% APY (vs 11% for susde_dn alone).
  BTRW may lift APY slightly vs static #3 through higher-APY strategies early, then
  shifts toward the survivors (susde_dn, points_farm) which happen to be moderate-APY.
  The tail reduction benefit is REAL but LIMITED by 3 observations — the third crisis
  (rsETH depeg) hits lrt_carry and variant_d AFTER BTRW has already under-weighted them
  somewhat — this is the genuine (if small) forward-looking benefit.

  CAVEAT: with only 3 crises and 5 strategies, any BTRW result is data-scarce. This is
  a direction note, not a fitted parameter set.

Does NOT touch spa_core/execution, live paper track, or RiskPolicy v1.0.
stdlib-only, deterministic, LLM FORBIDDEN.
"""
# LLM_FORBIDDEN
from __future__ import annotations

import datetime
import sys
import tempfile
from pathlib import Path
from typing import Dict, List, Optional, Tuple

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from spa_core.strategy_lab.aggressive_lab import fixtures as fx  # noqa: E402
from spa_core.strategy_lab.aggressive_lab import STRESS_WINDOWS  # noqa: E402

# ── constants ──────────────────────────────────────────────────────────────────
RATES_APY_PCT = 4.6
RWA_APY_PCT   = 3.31
RATES_DAILY   = RATES_APY_PCT / 100.0 / 365.0
RWA_DAILY     = RWA_APY_PCT   / 100.0 / 365.0

RISKY_FRAC = 0.25   # same as static #3
RATES_FRAC = 0.50
RWA_FRAC   = 0.25

OOS_SPLIT  = "2025-06-01"   # consistent with registry

# Strategies eligible for BTRW (all have full backtest in fixture)
STRATEGIES = ["susde_dn", "lrt_carry", "leverage_loop", "points_farm", "variant_d"]


# ── fixture loading ─────────────────────────────────────────────────────────────
def _load_fixture() -> Dict[str, List[dict]]:
    """Load backtest series for all 5 strategies from fixture."""
    with tempfile.TemporaryDirectory() as td:
        td_path = Path(td)
        fx.materialize(td_path)
        series: Dict[str, List[dict]] = {}
        for strat in STRATEGIES:
            fp = td_path / strat / "realized_series.jsonl"
            rows = [
                __import__("json").loads(line)
                for line in fp.read_text().splitlines()
                if line.strip()
            ]
            # backtest only
            bt = [r for r in rows if r.get("phase") == "backtest"]
            series[strat] = bt
        return series


# ── build date-indexed daily returns ──────────────────────────────────────────
def _build_returns(series: Dict[str, List[dict]]) -> Tuple[List[datetime.date], Dict[str, List[float]]]:
    """Convert equity series to daily fractional returns, aligned on common dates."""
    # find common date range
    all_dates = set(datetime.date.fromisoformat(r["date"])
                    for rows in series.values() for r in rows)
    dates = sorted(all_dates)

    # equity lookup
    eq_map: Dict[str, Dict[datetime.date, float]] = {
        strat: {datetime.date.fromisoformat(r["date"]): r["equity_usd"] for r in rows}
        for strat, rows in series.items()
    }

    # daily returns: (eq[t] / eq[t-1]) - 1
    returns: Dict[str, List[float]] = {strat: [] for strat in STRATEGIES}
    for i, d in enumerate(dates):
        for strat in STRATEGIES:
            eq_today = eq_map[strat].get(d)
            if i == 0 or eq_today is None:
                returns[strat].append(0.0)
                continue
            d_prev = dates[i - 1]
            eq_prev = eq_map[strat].get(d_prev)
            if eq_prev is None or eq_prev <= 0:
                returns[strat].append(0.0)
            else:
                returns[strat].append(eq_today / eq_prev - 1.0)

    return dates, returns


# ── crisis window helpers ──────────────────────────────────────────────────────
def _window_map() -> Dict[str, Tuple[datetime.date, datetime.date]]:
    return {
        str(w["key"]): (
            datetime.date.fromisoformat(str(w["date_from"])),
            datetime.date.fromisoformat(str(w["date_to"])),
        )
        for w in STRESS_WINDOWS
    }


# ── backtest engine ─────────────────────────────────────────────────────────────
def _backtest(
    dates: List[datetime.date],
    returns: Dict[str, List[float]],
    use_btrw: bool,
) -> Tuple[List[float], Dict[str, List[float]]]:
    """
    Returns (portfolio_equity_curve, btrw_weights_history).
    portfolio_equity starts at 100_000.
    """
    windows = _window_map()
    # window end dates → trigger BTRW update day after
    window_ends: Dict[datetime.date, str] = {v[1]: k for k, v in windows.items()}

    # per-strategy equity tracking for crisis loss computation
    strat_eq: Dict[str, float] = {strat: 100_000.0 for strat in STRATEGIES}
    # crisis start equity snapshot (for fractional loss computation)
    crisis_start_eq: Dict[str, Dict[str, float]] = {}

    # BTRW state
    scores: Dict[str, float] = {strat: 1.0 for strat in STRATEGIES}
    # current weights
    weights: Dict[str, float] = {strat: 1.0 / len(STRATEGIES) for strat in STRATEGIES}

    # portfolio equity
    portfolio_eq = [100_000.0]
    weights_history: Dict[str, List[float]] = {strat: [weights[strat]] for strat in STRATEGIES}

    # track which windows are "active" (for crisis_start_eq capture)
    active_windows: set = set()

    for i, d in enumerate(dates[1:], start=1):
        # check if any window just started on this day
        for wk, (wstart, wend) in windows.items():
            if d == wstart and wk not in active_windows:
                # snapshot equity at crisis start
                crisis_start_eq[wk] = dict(strat_eq)
                active_windows.add(wk)

        # compute risky sleeve return
        risky_ret = sum(weights[strat] * returns[strat][i] for strat in STRATEGIES)

        # portfolio return
        port_ret = RISKY_FRAC * risky_ret + RATES_FRAC * RATES_DAILY + RWA_FRAC * RWA_DAILY
        new_eq = portfolio_eq[-1] * (1.0 + port_ret)
        portfolio_eq.append(new_eq)

        # update per-strategy equity
        for strat in STRATEGIES:
            strat_eq[strat] = strat_eq[strat] * (1.0 + returns[strat][i])

        # check if a crisis window just ended
        if use_btrw and d in window_ends:
            wk = window_ends[d]
            if wk in crisis_start_eq:
                # compute observed fractional losses and update scores
                for strat in STRATEGIES:
                    eq_before = crisis_start_eq[wk].get(strat, strat_eq[strat])
                    eq_after  = strat_eq[strat]
                    if eq_before > 0:
                        frac_loss = max(0.0, (eq_before - eq_after) / eq_before)
                    else:
                        frac_loss = 0.0
                    scores[strat] *= (1.0 - frac_loss)
                # renormalize
                total = sum(scores.values())
                if total > 0:
                    for strat in STRATEGIES:
                        weights[strat] = scores[strat] / total
                # mark window inactive
                active_windows.discard(wk)

        for strat in STRATEGIES:
            weights_history[strat].append(weights[strat])

    return portfolio_eq, weights_history


# ── performance metrics ─────────────────────────────────────────────────────────
def _perf(eq: List[float], dates: List[datetime.date]) -> dict:
    if len(eq) < 2:
        return {"apy": 0.0, "dd": 0.0, "calmar": 0.0}
    days = (dates[-1] - dates[0]).days
    apy = ((eq[-1] / eq[0]) ** (365.0 / max(days, 1)) - 1.0) * 100.0
    hwm = eq[0]
    max_dd = 0.0
    for v in eq:
        hwm = max(hwm, v)
        dd = (hwm - v) / hwm if hwm > 0 else 0.0
        max_dd = max(max_dd, dd)
    calmar = apy / (max_dd * 100.0) if max_dd > 0 else float("inf")
    return {"apy": apy, "dd": max_dd * 100.0, "calmar": calmar}


def _split(eq: List[float], dates: List[datetime.date], split: str):
    split_d = datetime.date.fromisoformat(split)
    idx = next((i for i, d in enumerate(dates) if d >= split_d), len(dates))
    return (eq[:idx], dates[:idx]), (eq[idx - 1:], dates[idx - 1:])


def _crisis_dd(eq: List[float], dates: List[datetime.date], wstart: str, wend: str) -> float:
    lo = datetime.date.fromisoformat(wstart)
    hi = datetime.date.fromisoformat(wend)
    pairs = [(e, d) for e, d in zip(eq, dates) if lo <= d <= hi]
    if len(pairs) < 2:
        return 0.0
    eq_window = [p[0] for p in pairs]
    hwm = eq_window[0]
    max_dd = 0.0
    for v in eq_window:
        hwm = max(hwm, v)
        dd = (hwm - v) / hwm if hwm > 0 else 0.0
        max_dd = max(max_dd, dd)
    return max_dd * 100.0


# ── static-#3 baseline (susde_dn only as risky sleeve) ─────────────────────────
def _backtest_static3(
    dates: List[datetime.date],
    returns: Dict[str, List[float]],
) -> List[float]:
    eq = [100_000.0]
    for i in range(1, len(dates)):
        risky_ret = returns["susde_dn"][i]
        port_ret = RISKY_FRAC * risky_ret + RATES_FRAC * RATES_DAILY + RWA_FRAC * RWA_DAILY
        eq.append(eq[-1] * (1.0 + port_ret))
    return eq


def _backtest_ew(
    dates: List[datetime.date],
    returns: Dict[str, List[float]],
) -> List[float]:
    """Equal-weight across all 5 strategies in the aggressive sleeve."""
    eq = [100_000.0]
    for i in range(1, len(dates)):
        risky_ret = sum(returns[strat][i] for strat in STRATEGIES) / len(STRATEGIES)
        port_ret = RISKY_FRAC * risky_ret + RATES_FRAC * RATES_DAILY + RWA_FRAC * RWA_DAILY
        eq.append(eq[-1] * (1.0 + port_ret))
    return eq


# ── main ────────────────────────────────────────────────────────────────────────
def main() -> None:
    print("=" * 70)
    print("Idea #176: BTRW — Bayesian Tail-Risk Weighting via Crisis Memory")
    print("=" * 70)
    print(f"Parameters: RISKY_FRAC={RISKY_FRAC}, RATES={RATES_APY_PCT}%, RWA={RWA_APY_PCT}%")
    print(f"Strategies: {STRATEGIES}")
    print(f"OOS split: {OOS_SPLIT}")
    print()

    series = _load_fixture()
    dates, returns = _build_returns(series)
    print(f"Fixture loaded: {len(dates)} days "
          f"({dates[0].isoformat()} … {dates[-1].isoformat()})")
    print()

    # run all three portfolios
    eq_btrw, wts_hist  = _backtest(dates, returns, use_btrw=True)
    eq_ew,  _          = _backtest(dates, returns, use_btrw=False)
    eq_st3             = _backtest_static3(dates, returns)
    eq_ew2             = _backtest_ew(dates, returns)

    # full period performance
    p_btrw = _perf(eq_btrw, dates)
    p_ew   = _perf(eq_ew,   dates)
    p_st3  = _perf(eq_st3,  dates)
    p_ew2  = _perf(eq_ew2,  dates)

    # train/test
    (btrw_tr, btrw_tr_d), (btrw_te, btrw_te_d) = _split(eq_btrw, dates, OOS_SPLIT)
    (ew_tr,   ew_tr_d),   (ew_te,   ew_te_d)   = _split(eq_ew,   dates, OOS_SPLIT)
    (st3_tr,  st3_tr_d),  (st3_te,  st3_te_d)  = _split(eq_st3,  dates, OOS_SPLIT)
    (ew2_tr,  ew2_tr_d),  (ew2_te,  ew2_te_d)  = _split(eq_ew2,  dates, OOS_SPLIT)

    p_btrw_tr = _perf(btrw_tr, btrw_tr_d)
    p_btrw_te = _perf(btrw_te, btrw_te_d)
    p_ew_tr   = _perf(ew_tr,   ew_tr_d)
    p_ew_te   = _perf(ew_te,   ew_te_d)
    p_st3_tr  = _perf(st3_tr,  st3_tr_d)
    p_st3_te  = _perf(st3_te,  st3_te_d)
    p_ew2_tr  = _perf(ew2_tr,  ew2_tr_d)
    p_ew2_te  = _perf(ew2_te,  ew2_te_d)

    def _f(x: float) -> str:
        return f"{x:+.2f}%" if abs(x) < 1e6 else "∞"

    def _fc(x: float) -> str:
        return f"{x:.2f}" if abs(x) < 1e6 else "∞"

    print("--- Full Period Performance [bt] ---")
    print(f"{'Method':20s}  {'APY%':>8}  {'maxDD%':>8}  {'Calmar':>8}")
    print("-" * 50)
    print(f"{'static #3 (susde only)':20s}  {_f(p_st3['apy']):>8}  "
          f"{_f(p_st3['dd']):>8}  {_fc(p_st3['calmar']):>8}")
    print(f"{'EW 5-strat':20s}  {_f(p_ew2['apy']):>8}  "
          f"{_f(p_ew2['dd']):>8}  {_fc(p_ew2['calmar']):>8}")
    print(f"{'BTRW (crisis memory)':20s}  {_f(p_btrw['apy']):>8}  "
          f"{_f(p_btrw['dd']):>8}  {_fc(p_btrw['calmar']):>8}")
    print()

    print("--- Train / Test Breakdown ---")
    header = f"{'Method':20s}  {'TRAIN APY':>9}  {'TRAIN DD':>9}  {'TRAIN Cal':>9}  "
    header += f"{'TEST APY':>9}  {'TEST DD':>9}  {'TEST Cal':>9}"
    print(header)
    print("-" * 80)
    for label, ptr, pte in [
        ("static #3", p_st3_tr, p_st3_te),
        ("EW 5-strat", p_ew2_tr, p_ew2_te),
        ("BTRW", p_btrw_tr, p_btrw_te),
    ]:
        print(f"{label:20s}  {_f(ptr['apy']):>9}  {_f(ptr['dd']):>9}  {_fc(ptr['calmar']):>9}  "
              f"{_f(pte['apy']):>9}  {_f(pte['dd']):>9}  {_fc(pte['calmar']):>9}")
    print()

    print("--- Crisis Window Drawdown (portfolio-level) ---")
    crises = [
        ("ETH crash 2024-08",    "2024-08-05", "2024-09-04"),
        ("USDe-unwind 2025-10",  "2025-10-01", "2025-11-15"),
        ("rsETH-depeg 2026-04",  "2026-04-01", "2026-05-15"),
    ]
    print(f"{'Crisis':24s}  {'static #3':>10}  {'EW 5-strat':>12}  {'BTRW':>8}")
    print("-" * 60)
    for name, ws, we in crises:
        d_st3  = _crisis_dd(eq_st3,  dates, ws, we)
        d_ew2  = _crisis_dd(eq_ew2,  dates, ws, we)
        d_btrw = _crisis_dd(eq_btrw, dates, ws, we)
        print(f"{name:24s}  {_f(-d_st3):>10}  {_f(-d_ew2):>12}  {_f(-d_btrw):>8}")
    print()

    # print final BTRW weights
    final_weights = {strat: wts_hist[strat][-1] for strat in STRATEGIES}
    print("--- Final BTRW Weights (after all 3 observed crises) ---")
    for strat in sorted(STRATEGIES, key=lambda s: -final_weights[s]):
        print(f"  {strat:20s}: {final_weights[strat]:.1%}")
    print()

    # weight evolution after each crisis
    windows_ordered = [
        ("After ETH crash 2024-08",   "2024-09-04"),
        ("After USDe-unwind 2025-10", "2025-11-15"),
        ("After rsETH-depeg 2026-04", "2026-05-15"),
    ]
    print("--- BTRW Weight Evolution ---")
    print(f"{'Crisis':27s}  " + "  ".join(f"{s:12s}" for s in STRATEGIES))
    print(f"  {'Start (equal)':25s}  " + "  ".join(f"{'20.0%':12s}" for _ in STRATEGIES))
    for label, end_date_str in windows_ordered:
        end_d = datetime.date.fromisoformat(end_date_str)
        idx = next((i for i, d in enumerate(dates) if d >= end_d), len(dates) - 1)
        wt_at = {strat: wts_hist[strat][min(idx, len(wts_hist[strat]) - 1)] for strat in STRATEGIES}
        print(f"  {label:25s}  " + "  ".join(f"{wt_at[s]:>12.1%}" for s in STRATEGIES))
    print()

    print("--- Comparison vs Registry Benchmarks ---")
    print("  Registry static #3 (from KODS context):  APY ~4.26%, maxDD ~2.11%, Calmar ~2.03")
    print("  Registry KODS #15 (benchmark):            APY ~5.05%, maxDD ~1.11%, Calmar ~4.55")
    print(f"  BTRW (this run, [bt] [L1]):               "
          f"APY {p_btrw['apy']:.2f}%, maxDD {p_btrw['dd']:.2f}%, Calmar {p_btrw['calmar']:.2f}")
    print(f"  EW 5-strat (baseline, [bt] [L1]):         "
          f"APY {p_ew2['apy']:.2f}%, maxDD {p_ew2['dd']:.2f}%, Calmar {p_ew2['calmar']:.2f}")
    print()

    print("--- Honest Caveats ---")
    print("  (a) [bt] [L1]: fixture-based backtest, not live/forward")
    print("  (b) BTRW uses only 3 crisis observations — severe data scarcity; ")
    print("      Bayesian posterior is unreliable with 3 data points")
    print("  (c) Crisis windows are pre-defined in STRESS_WINDOWS (look-ahead for window")
    print("      boundaries, not for crisis losses — losses are observed causally)")
    print("  (d) Fixture losses are front-loaded (day-1 hit unavoidable for causal methods)")
    print("  (e) EW sleeve changes the APY baseline vs static #3 (5 strategies vs 1)")
    print("  (f) IS_ADVISORY · OUTSIDE_RISKPOLICY · RiskPolicy v1.0 untouched")
    print()
    print("Done.")


if __name__ == "__main__":
    main()

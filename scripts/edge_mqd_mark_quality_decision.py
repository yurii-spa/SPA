"""
scripts/edge_mqd_mark_quality_decision.py

Idea #189: MQD — Mark Quality Decision
Cost-analysis backtest: measure the economic materiality of the entry_eth persistence
defect in eth_directional/lp_eth_stable books, then compare the cost of:
  Option A — fix the mark hook (~4 lines in harness.py + roster.py)
  Option B — explicitly annotate the forward block as unsuitable for tail testing

The defect (registry #188, #154 §2.2):
  After a service restart, _entry_eth=None triggers a branch in _mark_to_market_pct
  that OVERWRITES the correctly restored _prev_eth anchor with today's price, then
  returns 0.0.  Result: the ENTIRE price move on the restart day is silently dropped
  from the mark.  Cumulative divergence compounds over multiple restarts.

Backtest method (stdlib-only, deterministic, NO external data, LLM_FORBIDDEN):
  1. Build a synthetic ETH price series from the fixture stress-window specs.
  2. Simulate two mark-accounting modes:
       truth   — continuous run, _entry_eth always present (no restart)
       defect  — service restart every RESTART_INTERVAL days (restores _prev_eth
                 but sets _entry_eth=None, triggering the overwrite)
  3. Measure mark error per restart event and cumulative P&L divergence.
  4. Count "muted stress days" — genuine negative marks silenced by the defect.
  5. Assess the patch cost and issue the recommendation.

IS_ADVISORY=True  OUTSIDE_RISKPOLICY=True  LLM_FORBIDDEN
stdlib-only, deterministic.
"""
# LLM_FORBIDDEN
from __future__ import annotations

import math
import datetime
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

# ── constants ────────────────────────────────────────────────────────────────
IS_ADVISORY = True
OUTSIDE_RISKPOLICY = True

BACKTEST_START = datetime.date(2024, 7, 1)
BACKTEST_END   = datetime.date(2026, 5, 31)
ETH_ENTRY      = 3_000.0           # synthetic entry price (illustrative, not live)
DAILY_DRIFT    = 0.00_015          # +0.015% / day benign drift (~ +5.5% / yr carry)
RESTART_INTERVAL = 30              # simulate a service restart every 30 days (typical launchd/deploy cycle)

# Stress windows matching fixtures.py spec — same event shapes
STRESS_WINDOWS = {
    "eth_crash_2024_08": {
        "start": datetime.date(2024, 8, 1), "end": datetime.date(2024, 8, 31),
        "eth_total_move": -0.20,     # ETH -20 % over the window (front-loaded)
    },
    "usde_unwind_2025_10": {
        "start": datetime.date(2025, 10, 1), "end": datetime.date(2025, 10, 31),
        "eth_total_move": -0.05,     # ETH -5 % (secondary effect of Ethena unwinding)
    },
    "rseth_depeg_2026_04": {
        "start": datetime.date(2026, 4, 1), "end": datetime.date(2026, 4, 30),
        "eth_total_move": -0.10,     # ETH -10 % (rsETH depeg triggers deleveraging)
    },
}

# ── deterministic ETH price series ───────────────────────────────────────────

def _build_eth_series() -> list[tuple[datetime.date, float]]:
    """
    Deterministic daily ETH price series from BACKTEST_START to BACKTEST_END.
    Uses real-shaped stress windows (from fixture spec); no randomness, no live data.
    """
    days: list[tuple[datetime.date, float]] = []
    eth = ETH_ENTRY
    d = BACKTEST_START

    # Pre-compute stress window daily moves (front-load: 60% in first 7 days, rest spread evenly)
    stress_daily: dict[datetime.date, float] = {}
    for w in STRESS_WINDOWS.values():
        total = w["eth_total_move"]
        wstart, wend = w["start"], w["end"]
        wdays = (wend - wstart).days + 1
        # front-load: first min(7, wdays) days absorb 60%, rest absorb 40%
        front = min(7, wdays)
        back = wdays - front
        front_daily = (total * 0.60) / front
        back_daily  = (total * 0.40) / back if back > 0 else 0.0
        cur = wstart
        for i in range(wdays):
            stress_daily[cur] = front_daily if i < front else back_daily
            cur += datetime.timedelta(days=1)

    while d <= BACKTEST_END:
        daily = DAILY_DRIFT + stress_daily.get(d, 0.0)
        eth = eth * (1.0 + daily)
        days.append((d, eth))
        d += datetime.timedelta(days=1)

    return days


# ── mark simulation ───────────────────────────────────────────────────────────

def _simulate_mark(
    series: list[tuple[datetime.date, float]],
    with_defect: bool,
    restart_interval: int,
) -> list[dict]:
    """
    Simulate the EthDirectional mark calculation over the price series.

    with_defect=True  → restart every restart_interval days:
                        _prev_eth is restored (correctly), _entry_eth is None,
                        triggering the overwrite branch → mark = 0.0 on restart day.
    with_defect=False → continuous run, no restart.

    Returns list of daily records with date, eth_price, mark_pct, mark_muted (bool).
    """
    entry_eth: float | None = None
    prev_eth:  float | None = None
    records = []

    for i, (date, eth) in enumerate(series):
        # simulate restart: restore _prev_eth from state, but lose _entry_eth
        is_restart_day = with_defect and (i > 0) and (i % restart_interval == 0)

        if is_restart_day:
            # _prev_eth IS restored (from _book_state), _entry_eth is NOT
            prev_eth_restored = prev_eth  # correctly restored from saved state
            entry_eth = None
            # don't change prev_eth yet — it will be overwritten in the branch below

        if entry_eth is None:
            # THE DEFECT: overwrite prev_eth, return 0.0
            entry_eth = eth
            prev_eth = eth    # <-- THIS IS THE BUG: discards correctly-restored prev_eth
            records.append({
                "date": date, "eth": eth,
                "mark_pct": 0.0, "mark_muted": is_restart_day,
            })
            continue

        prev = prev_eth if prev_eth is not None else entry_eth
        mark = (eth - prev) / prev if prev else 0.0
        prev_eth = eth

        records.append({
            "date": date, "eth": eth,
            "mark_pct": mark, "mark_muted": False,
        })

    return records


def _simulate_mark_fixed(
    series: list[tuple[datetime.date, float]],
    restart_interval: int,
) -> list[dict]:
    """
    Option A patch: save _entry_eth in state, restore it on restart.
    After the fix: restart day correctly reads prev_eth from restored state,
    entry_eth is also restored → no overwrite, mark = (eth - prev_eth) / prev_eth.
    """
    entry_eth: float | None = None
    prev_eth:  float | None = None
    records = []

    for i, (date, eth) in enumerate(series):
        is_restart_day = (i > 0) and (i % restart_interval == 0)

        if is_restart_day:
            # AFTER FIX: both entry_eth and prev_eth survive restart
            # entry_eth remains as-is (restored from state), prev_eth same
            pass  # state already set correctly from previous day

        if entry_eth is None:
            entry_eth = eth
            prev_eth = eth
            records.append({"date": date, "eth": eth, "mark_pct": 0.0, "mark_muted": False})
            continue

        prev = prev_eth if prev_eth is not None else entry_eth
        mark = (eth - prev) / prev if prev else 0.0
        prev_eth = eth

        records.append({"date": date, "eth": eth, "mark_pct": mark, "mark_muted": False})

    return records


# ── analysis ─────────────────────────────────────────────────────────────────

def _cumulative_equity(records: list[dict], capital: float = 100_000.0) -> float:
    eq = capital
    for r in records:
        eq *= (1.0 + r["mark_pct"])
    return eq


def _total_return_pct(records: list[dict]) -> float:
    eq = 1.0
    for r in records:
        eq *= (1.0 + r["mark_pct"])
    return (eq - 1.0) * 100.0


def _annualised_return(total_pct: float, days: int) -> float:
    total_frac = total_pct / 100.0
    return ((1.0 + total_frac) ** (365.0 / days) - 1.0) * 100.0


def _max_drawdown(records: list[dict]) -> float:
    eq = 1.0
    peak = 1.0
    max_dd = 0.0
    for r in records:
        eq *= (1.0 + r["mark_pct"])
        peak = max(peak, eq)
        dd = (eq - peak) / peak
        max_dd = min(max_dd, dd)
    return abs(max_dd) * 100.0


def _muted_stress_days(
    defect_records: list[dict],
    truth_records: list[dict],
    threshold_pct: float = -0.5,
) -> list[tuple[datetime.date, float, float]]:
    """
    Days where truth mark is below threshold (genuine negative move)
    but defect mark is 0.0 (muted by restart).
    """
    muted = []
    for d_rec, t_rec in zip(defect_records, truth_records):
        truth_mark_pct = t_rec["mark_pct"] * 100.0
        if d_rec["mark_muted"] and truth_mark_pct < threshold_pct:
            muted.append((d_rec["date"], truth_mark_pct, d_rec["mark_pct"] * 100.0))
    return muted


# ── patch cost assessment ─────────────────────────────────────────────────────

OPTION_A_DIFF = """\
OPTION A — Fix the mark hook (4 lines changed, ~2 files):
  harness.py _book_state(): add "_entry_eth" to the saved-attr tuple  [+1 line]
  harness.py _restore_mtm(): add "_entry_eth" to the restore-attr tuple  [+1 line]
  roster.py EthDirectional._mark_to_market_pct(): guard the _prev_eth overwrite:
    BEFORE:  if self._entry_eth is None:
                 self._entry_eth = eth
                 self._prev_eth = eth    ← BUG: overwrites restored prev
                 return 0.0
    AFTER:   if self._entry_eth is None:
                 self._entry_eth = eth
                 if self._prev_eth is None:   ← only reset if not restored
                     self._prev_eth = eth
                 return 0.0

  Also needed for lp_eth_stable (same pattern, identical fix).  [+same guard, same files]
  Total: ~4 lines changed across 2 files.  Money-path NOT touched (books are advisory).
  Unblocks: forward-block tail testing for eth_directional and lp_eth_stable books.
"""

OPTION_B_DIFF = """\
OPTION B — Annotate forward block as unsuitable for tail testing (1 line, 1 file):
  Add to docs/DYNAMIC_LEVERAGE_GUARDIAN.md (the advisory artifact) a single explicit line:
    > ⚠️ FORWARD BLOCK UNSUITABLE for tail/stress testing until defect #154 §2.2 is fixed.
    > Reason: _entry_eth not persisted → restart day mark = 0.0, muting stress marks.
    > Do NOT measure SRW/stress-weighting/tail hypotheses on forward block.
  Total: ~2 lines in a markdown doc.
  Does NOT fix the defect.  Future cycles will re-encounter it and re-close the axis.
"""


# ── main ─────────────────────────────────────────────────────────────────────

def main() -> None:
    print("=" * 70)
    print("Idea #189 MQD — Mark Quality Decision")
    print("Entry-anchor persistence defect: economic materiality + patch cost")
    print("IS_ADVISORY=True  OUTSIDE_RISKPOLICY=True  [bt]  stdlib-only")
    print("=" * 70)

    series = _build_eth_series()
    n_days = len(series)
    print(f"\nSynthetic ETH series: {n_days} days "
          f"({BACKTEST_START} → {BACKTEST_END})")
    print(f"ETH entry: ${ETH_ENTRY:,.0f}  |  Stress windows: {len(STRESS_WINDOWS)}")
    print(f"Restart interval: every {RESTART_INTERVAL} days "
          f"→ ~{n_days // RESTART_INTERVAL} restart events")

    # simulate three modes
    truth_recs   = _simulate_mark(series, with_defect=False, restart_interval=RESTART_INTERVAL)
    defect_recs  = _simulate_mark(series, with_defect=True,  restart_interval=RESTART_INTERVAL)
    fixed_recs   = _simulate_mark_fixed(series, restart_interval=RESTART_INTERVAL)

    n_restarts   = n_days // RESTART_INTERVAL

    # --- basic metrics
    truth_total   = _total_return_pct(truth_recs)
    defect_total  = _total_return_pct(defect_recs)
    fixed_total   = _total_return_pct(fixed_recs)

    truth_apy   = _annualised_return(truth_total, n_days)
    defect_apy  = _annualised_return(defect_total, n_days)
    fixed_apy   = _annualised_return(fixed_total, n_days)

    truth_dd   = _max_drawdown(truth_recs)
    defect_dd  = _max_drawdown(defect_recs)
    fixed_dd   = _max_drawdown(fixed_recs)

    truth_calmar  = truth_apy  / truth_dd  if truth_dd  else float("inf")
    defect_calmar = defect_apy / defect_dd if defect_dd else float("inf")
    fixed_calmar  = fixed_apy  / fixed_dd  if fixed_dd  else float("inf")

    # --- muted stress days
    muted = _muted_stress_days(defect_recs, truth_recs, threshold_pct=-0.5)

    # --- cumulative mark error per restart
    cumulative_abs_error = sum(
        abs(d["mark_pct"] - t["mark_pct"])
        for d, t in zip(defect_recs, truth_recs)
    ) * 100.0  # in percentage points
    avg_abs_error_per_restart_bp = (cumulative_abs_error / n_restarts) * 100.0 if n_restarts else 0.0

    print("\n── [bt] MARK ACCOUNTING COMPARISON ───────────────────────────────")
    print(f"{'Mode':<18} {'APY [bt]':>10} {'MaxDD [bt]':>12} {'Calmar [bt]':>12}")
    print("-" * 54)
    print(f"{'truth (no restart)':<18} {truth_apy:>9.2f}%  {truth_dd:>10.2f}%  {truth_calmar:>11.2f}")
    print(f"{'defect (restart/30d)':<18} {defect_apy:>9.2f}%  {defect_dd:>10.2f}%  {defect_calmar:>11.2f}")
    print(f"{'fixed (option A)':<18} {fixed_apy:>9.2f}%  {fixed_dd:>10.2f}%  {fixed_calmar:>11.2f}")

    print(f"\nReturn gap (truth − defect): {truth_apy - defect_apy:+.3f} pp APY [bt]")
    print(f"Return gap (truth − fixed):  {truth_apy - fixed_apy:+.3f} pp APY [bt]  "
          f"(should be ~0 if fix is complete)")

    print(f"\nMuted stress days (truth mark < −0.5%, defect mark = 0.0%): {len(muted)}")
    if muted:
        print("  Top muted stress events [bt]:")
        for dt, truth_mk, def_mk in sorted(muted, key=lambda x: x[1])[:5]:
            print(f"    {dt}  truth={truth_mk:+.3f}%  defect={def_mk:+.3f}%")

    print(f"\nAverage absolute mark error per restart event: "
          f"{avg_abs_error_per_restart_bp:.1f} bp [bt]")
    print(f"Total cumulative mark error over {n_restarts} restarts: "
          f"{cumulative_abs_error:.2f} pp [bt]")

    # --- economic materiality
    capital = 100_000.0
    truth_final  = capital * (1.0 + truth_total  / 100.0)
    defect_final = capital * (1.0 + defect_total / 100.0)
    fixed_final  = capital * (1.0 + fixed_total  / 100.0)
    print(f"\nFinal equity at $100k start [bt]:")
    print(f"  truth:  ${truth_final:,.2f}")
    print(f"  defect: ${defect_final:,.2f}  (Δ ${defect_final - truth_final:+,.2f})")
    print(f"  fixed:  ${fixed_final:,.2f}  (Δ ${fixed_final - truth_final:+,.2f})")

    # --- stress window analysis
    print("\n── [bt] STRESS WINDOW MARK COVERAGE ──────────────────────────────")
    for wname, wspec in STRESS_WINDOWS.items():
        wstart, wend = wspec["start"], wspec["end"]
        wdays = [(d["date"], d["mark_pct"]) for d in truth_recs
                 if wstart <= d["date"] <= wend]
        muted_in_window = [(d["date"], d["mark_pct"]) for d in defect_recs
                           if wstart <= d["date"] <= wend and d["mark_muted"]]
        wreturn_truth  = sum(r for _, r in wdays) * 100.0
        print(f"  {wname}: {len(wdays)} days, truth return={wreturn_truth:+.2f}% [bt], "
              f"muted_days={len(muted_in_window)}")

    # --- patch cost verdict
    print("\n── PATCH COST ASSESSMENT ──────────────────────────────────────────")
    print(OPTION_A_DIFF)
    print(OPTION_B_DIFF)

    # --- verdict
    total_muted_loss_pp = sum(abs(t) for _, t, _ in muted)
    materially_significant = total_muted_loss_pp > 0.5  # > 50 bps muted loss

    print("── VERDICT ────────────────────────────────────────────────────────")
    if materially_significant:
        print(f"⚠️  ECONOMICALLY MATERIAL: {len(muted)} stress-day marks muted, "
              f"{total_muted_loss_pp:.2f} pp total loss hidden [bt].")
        print(f"   Return gap truth−defect: {truth_apy - defect_apy:+.3f} pp APY [bt]")
        print()
        print("RECOMMENDATION: Option A (fix the hook).")
        print("  Cost:   ~4 lines, 2 files, advisory code only.")
        print("  Benefit: forward-block tail testing becomes valid for eth_directional +")
        print("           lp_eth_stable books.  Removes the 'closed axis' status of")
        print("           SRW/stress-weighting on forward block.")
        print()
        print("Option B (annotate only) is cheaper (1 doc line) but:")
        print("  - Does NOT fix the defect.  Future sessions re-encounter and re-close.")
        print("  - Keeps forward block permanently unsuitable for the stress axis.")
        print("  - 'Cheap' only once; compounding cost as more sessions lose the axis.")
    else:
        print(f"ℹ️  LOW MATERIALITY: {len(muted)} stress-day marks muted, "
              f"{total_muted_loss_pp:.2f} pp total loss hidden [bt].")
        print(f"   At restart interval={RESTART_INTERVAL}d, the economic cost is small.")
        print()
        print("RECOMMENDATION: Option B (annotate only) is acceptable if restart")
        print("  interval > 30d.  Option A is still preferred for correctness.")

    print()
    print("All numbers labelled [bt] = backtest on synthetic deterministic fixture.")
    print("Not realized, not live, not presented as evidence of system performance.")
    print("=" * 70)


if __name__ == "__main__":
    main()

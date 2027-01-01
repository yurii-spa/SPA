#!/usr/bin/env python3
"""
IDEA GAPX — YB-CPPI (#11) out-of-sample HARDENING: gap-risk / unseen-magnitude stress.

Advisory-only backtest (IS_ADVISORY=True, OUTSIDE_RISKPOLICY=True). Does NOT import
spa_core.execution, RiskPolicy v1.0, the live paper track. stdlib-only, deterministic, LLM FORBIDDEN.
All numbers are 'bt' (backtest on the CODE-GENERATED fixture), L0, never realized.

WHY: #11 claimed YB-CPPI improves static #3 on both axes. The fixture front-loads each hit
geometrically (~50% on day 1), which is KIND to CPPI: the cushion is consumed gradually.
CPPI's textbook failure is GAP RISK: if a one-day loss on the risky leg exceeds 1/m of the
risky weight's protection, the floor is breached and protection is gone. We test stricter
assumptions never tried in #11:
  (a) hit magnitude scaled x1, x2, x3, x5 (unseen, deeper crises on the sUSDe leg),
  (b) shape: 'fixture' (geometric front-load) vs 'gap1' (whole window loss on day 1)
      vs 'gap1_recur' (gap1 + the same hit repeated on the window's last day = second leg).
Comparators: static #3 (25/50/25), causal DDO #9, YB-CPPI m in {2,5,8}.
Metric: APY, maxDD, Calmar, worst 1-day loss, floor-breach (V < initial floor at any time).
"""
# LLM_FORBIDDEN
from __future__ import annotations

import sys
from pathlib import Path
from typing import Dict, List

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

IS_ADVISORY = True
OUTSIDE_RISKPOLICY = True

import ybcppi_backtest as y  # noqa: E402
from spa_core.strategy_lab.aggressive_lab import STRESS_WINDOWS  # noqa: E402

DRIFT = 11.0 / 100.0 / 365.0  # fixture sUSDe benign daily drift


def transform(r: Dict[str, float], dates: List[str], scale: float, shape: str) -> Dict[str, float]:
    """Rebuild the risky-leg returns: loss_d = DRIFT - r_d inside windows (fixture loss profile)."""
    out = {d: r[d] for d in dates}
    for w in STRESS_WINDOWS:
        lo, hi = str(w["date_from"]), str(w["date_to"])
        wd = [d for d in dates if lo <= d <= hi]
        if not wd:
            continue
        total = sum(max(0.0, DRIFT - r[d]) for d in wd)  # summed fractional loss in window
        total *= scale
        for d in wd:
            out[d] = DRIFT
        if total <= 0:
            continue
        if shape == "fixture":
            for d in wd:
                out[d] = DRIFT - max(0.0, DRIFT - r[d]) * scale
        elif shape == "gap1":
            out[wd[0]] = DRIFT - total
        elif shape == "gap1_recur":
            out[wd[0]] = DRIFT - total * 0.6
            out[wd[-1]] = DRIFT - total * 0.4
        # a leg cannot lose more than 100%
        for d in wd:
            out[d] = max(out[d], -0.95)
    return out


def worst_day(series: List[float]) -> float:
    return max((1 - series[i] / series[i - 1]) for i in range(1, len(series)))


def main() -> None:
    r0 = y._load_susde_returns()
    dates = sorted(r0)
    n = len(dates)
    r_rates = y._smooth_returns(dates, y.RATES_APY_PCT)
    r_rwa = y._smooth_returns(dates, y.RWA_APY_PCT)
    print("GAPX — YB-CPPI gap-risk hardening | bt (fixture, L0) | floor benchmark RWA 3.31%/yr")
    print(f"days={n} {dates[0]}..{dates[-1]}")
    hdr = f"{'scen':<16}{'strategy':<18}{'APY%':>6}{'maxDD%':>8}{'Calmar':>8}{'w1d%':>7}{'floor_breach':>13}"
    results = {}
    for shape in ("fixture", "gap1", "gap1_recur"):
        for scale in (1, 2, 3, 5):
            r = transform(r0, dates, scale, shape)
            strat = {
                "static#3": y._blend_static(dates, r, r_rates, r_rwa, y.WEIGHTS_STATIC),
                "DDO#9": y._causal_ddo(dates, r, r_rates, r_rwa),
            }
            for m in (2, 5, 8):
                eq, _ = y._ybcppi_ratchet(dates, r, r_rates, m)
                strat[f"CPPI m={m}"] = eq
            if (shape, scale) == ("fixture", 1):
                print("\n" + hdr)
            print(f"\n-- shape={shape} scale=x{scale}")
            for name, s in strat.items():
                apy = y._cagr(s, n) * 100
                mdd = y._max_dd(s) * 100
                cal = apy / mdd if mdd > 1e-6 else float("inf")
                # floor breach: value fell below 1 - 25%/m of initial (the initial floor), proxy for protection lost
                m = float(name.split("=")[1]) if name.startswith("CPPI") else None
                fl = 100_000 * (1 - y.TARGET_INITIAL_RISKY / m) if m else None
                breach = ("YES" if min(s) < fl else "no") if fl else "n/a"
                results[(shape, scale, name)] = (apy, mdd, cal)
                print(f"{shape+' x'+str(scale):<16}{name:<18}{apy:6.2f}{mdd:8.2f}{cal:8.2f}{worst_day(s)*100:7.2f}{breach:>13}")
    # verdict table: does CPPI m=8 beat static on Calmar per scenario?
    print("\nVERDICT (Calmar CPPI m=5 / m=8 vs static#3 / DDO#9):")
    wins = tot = 0
    for shape in ("fixture", "gap1", "gap1_recur"):
        for scale in (1, 2, 3, 5):
            s = results[(shape, scale, "static#3")][2]
            d = results[(shape, scale, "DDO#9")][2]
            c5 = results[(shape, scale, "CPPI m=5")][2]
            c8 = results[(shape, scale, "CPPI m=8")][2]
            tot += 1
            wins += c8 > s
            print(f"  {shape:<11} x{scale}: static {s:5.2f} DDO {d:5.2f} CPPI5 {c5:5.2f} CPPI8 {c8:5.2f}"
                  f"  {'CPPI8>static' if c8 > s else 'CPPI8<=static'}")
    print(f"CPPI m=8 beats static#3 on Calmar in {wins}/{tot} scenarios (bt, L0).")


if __name__ == "__main__":
    main()

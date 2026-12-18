#!/usr/bin/env python3
"""
scripts/edge_corr_filter_oos.py — CCF: Causal Correlation Filter, out-of-sample (vector 4a of order #191 §7).

IDEA: each day, from a trailing window of daily returns (data up to t-1 only), compute every
book's mean pairwise correlation to the other books. Books whose crowding score exceeds RHO are
cut to half weight and the freed weight goes to the ~3.4 %/yr RWA floor ("don't hold the
book that moves WITH the rest"). RHO is chosen on the TRAIN half only, then scored on the TEST half.

Data: CODE-GENERATED fixture (aggressive_lab.fixtures), label 'bt' / evidence L0. Not realized.
Advisory only. No import of spa_core/execution, RiskPolicy, live track. stdlib-only, deterministic.
Writes its JSON result atomically via spa_core.utils.atomic.atomic_save.
"""
# LLM_FORBIDDEN
from __future__ import annotations

import datetime
import math
import sys
from pathlib import Path
from typing import Dict, List, Tuple

_repo = Path(__file__).resolve().parent.parent
if str(_repo) not in sys.path:
    sys.path.insert(0, str(_repo))

from spa_core.strategy_lab.aggressive_lab import STRESS_WINDOWS
from spa_core.strategy_lab.aggressive_lab.fixtures import _SPEC, _build_backtest_series  # type: ignore[attr-defined]

IS_ADVISORY = True
RWA_DAILY = 3.4 / 100.0 / 365.0
BOOKS = ["susde_dn", "lrt_carry", "leverage_loop", "points_farm", "variant_d"]
SPLIT = "2025-07-01"
LOOKBACKS = (10, 20, 30)
RHOS = (0.0, 0.2, 0.4, 0.6, 0.8)
CUT = 0.5


def load() -> Tuple[List[str], Dict[str, List[float]]]:
    dm: Dict[str, Dict[str, float]] = {}
    for b in BOOKS:
        raw = _build_backtest_series(_SPEC[b])
        eq = {r["date"]: float(r["equity_usd"]) for r in raw if r.get("phase") == "backtest"}
        ds = sorted(eq)
        dm[b] = {ds[i]: eq[ds[i]] / eq[ds[i - 1]] - 1.0 for i in range(1, len(ds))}
    common = sorted(set.intersection(*(set(dm[b]) for b in BOOKS)))
    return common, {b: [dm[b][d] for d in common] for b in BOOKS}


def corr(x: List[float], y: List[float]):
    n = len(x)
    mx, my = sum(x) / n, sum(y) / n
    sx = math.sqrt(sum((a - mx) ** 2 for a in x))
    sy = math.sqrt(sum((a - my) ** 2 for a in y))
    if sx < 1e-12 or sy < 1e-12:
        return None          # undefined (flat series) — NOT zero (inv. #17)
    return sum((a - mx) * (c - my) for a, c in zip(x, y)) / (sx * sy)


def simulate(dates, rets, lo, hi, lkb, rho):
    """rho=None → equal weight. Returns (curve, n_cut_days, n_undefined_days)."""
    eq, curve, cut_days, undef = 1.0, [1.0], 0, 0
    for i in range(lo, hi):
        w = {b: 1.0 / len(BOOKS) for b in BOOKS}
        if rho is not None and i >= lkb:
            any_cut = False
            for b in BOOKS:
                cs = []
                for o in BOOKS:
                    if o == b:
                        continue
                    c = corr(rets[b][i - lkb:i], rets[o][i - lkb:i])
                    if c is not None:
                        cs.append(c)
                if not cs:
                    undef += 1
                    continue
                if sum(cs) / len(cs) > rho:
                    w[b] *= CUT
                    any_cut = True
            cut_days += any_cut
        rwa_w = 1.0 - sum(w.values())
        eq *= 1.0 + sum(w[b] * rets[b][i] for b in BOOKS) + rwa_w * RWA_DAILY
        curve.append(eq)
    return curve, cut_days, undef


def simulate_static(rets, lo, hi, scale):
    """CONTROL: constant risky scale (rest RWA), no signal at all."""
    eq, curve = 1.0, [1.0]
    for i in range(lo, hi):
        r = sum(rets[b][i] for b in BOOKS) / len(BOOKS)
        eq *= 1.0 + scale * r + (1.0 - scale) * RWA_DAILY
        curve.append(eq)
    return curve


def stats(curve):
    n = len(curve) - 1
    apy = (curve[-1] ** (365.0 / n) - 1.0) * 100.0
    hwm, mdd = curve[0], 0.0
    for v in curve:
        hwm = max(hwm, v)
        mdd = max(mdd, (hwm - v) / hwm)
    cal = apy / (mdd * 100.0) if mdd > 1e-9 else float("inf")
    return {"apy_pct": round(apy, 3), "mdd_pct": round(mdd * 100, 3), "calmar": round(cal, 3) if cal != float("inf") else None}


def main() -> int:
    dates, rets = load()
    cut = next(i for i, d in enumerate(dates) if d >= SPLIT)
    n = len(dates)
    out = {"label": "bt/L0 fixture", "split": SPLIT, "train_days": cut, "test_days": n - cut, "rwa_floor_apy_pct": 3.4}
    base_tr = stats(simulate(dates, rets, 0, cut, 10, None)[0])
    base_te = stats(simulate(dates, rets, cut, n, 10, None)[0])
    print(f"EW baseline  train {base_tr}  test {base_te}")
    best, rows = None, []
    for lkb in LOOKBACKS:
        for rho in RHOS:
            ctr, cd, ud = simulate(dates, rets, 0, cut, lkb, rho)
            cte, cd2, ud2 = simulate(dates, rets, cut, n, lkb, rho)
            tr, te = stats(ctr), stats(cte)
            rows.append({"lkb": lkb, "rho": rho, "train": tr, "test": te, "cut_days_test": cd2, "undef_test": ud2})
            key = tr["calmar"] if tr["calmar"] is not None else 1e9
            print(f"lkb={lkb:2d} rho={rho:.1f} train Calmar {tr['calmar']} APY {tr['apy_pct']} MDD {tr['mdd_pct']} | "
                  f"test Calmar {te['calmar']} APY {te['apy_pct']} MDD {te['mdd_pct']} cutdays {cd2} undef {ud2}")
            if best is None or key > best[0]:
                best = (key, lkb, rho, te)
    # CONTROL: static scale matched to the selected config's mean test-half exposure
    exp = 1.0 - (1.0 - CUT) * 0  # placeholder replaced below
    k_cut = 0
    ccf_c, cdays, _ = simulate(dates, rets, cut, n, lkb, rho)
    # mean exposure = 1 - (1-CUT)*mean(cut books)/5 ; measure directly via weights
    tot = 0.0
    for i in range(cut, n):
        wsum = 0.0
        for b in BOOKS:
            cs = [corr(rets[b][i - lkb:i], rets[o][i - lkb:i]) for o in BOOKS if o != b]
            cs = [c for c in cs if c is not None]
            wsum += (CUT if cs and sum(cs) / len(cs) > rho else 1.0) / len(BOOKS)
        tot += wsum
    mean_exp = tot / (n - cut)
    ctl = stats(simulate_static(rets, cut, n, mean_exp))
    print(f"CONTROL static scale {mean_exp:.3f} (same mean exposure, NO signal): test {ctl}")
    out["control_static"] = {"scale": round(mean_exp, 4), "test": ctl}
    # per-crisis tail of train-selected config on the test half (EW vs CCF)
    _, lkb, rho, te = best
    print(f"TRAIN-SELECTED lkb={lkb} rho={rho}: test {te} vs EW test {base_te}")
    ccf_curve, _, _ = simulate(dates, rets, cut, n, lkb, rho)
    ew_curve, _, _ = simulate(dates, rets, cut, n, 10, None)
    tails = {}
    for w in STRESS_WINDOWS:
        lo_d, hi_d = str(w["date_from"]), str(w["date_to"])
        idx = [j for j, d in enumerate(dates[cut:]) if lo_d <= d <= hi_d]
        if idx:
            def dd(c):
                pk, m = c[idx[0]], 0.0
                for j in idx:
                    pk = max(pk, c[j + 1]); m = max(m, (pk - c[j + 1]) / pk)
                return round(m * 100, 3)
            tails[w["key"]] = {"ew_dd_pct": dd(ew_curve), "ccf_dd_pct": dd(ccf_curve)}
    print("test-half crisis DD:", tails)
    out.update(ew_train=base_tr, ew_test=base_te, grid=rows, selected={"lkb": lkb, "rho": rho, "test": te}, tails=tails)
    try:
        from spa_core.utils.atomic import atomic_save
        p = _repo / "data" / "edge_corr_filter_oos.json"
        p.parent.mkdir(exist_ok=True)
        atomic_save(out, str(p))
    except Exception as e:  # data/ is gitignored; result only advisory
        print("save skipped:", e)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

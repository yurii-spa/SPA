#!/usr/bin/env python3
"""scripts/edge_risk_shape_prior_sizing.py — Idea #199 RSP: Risk-Shape Prior sizing.

IDEA. Size books by an EX-ANTE ordinal severity of their tail MECHANISM (risk_shape), declared
BEFORE any number is computed, instead of by realized losses (#195/#196 LOCO/SHR memory) or
realized volatility (inverse-vol). Weight_i ∝ headline_apy_i / rank(shape_i)^2, cap per shape 40 %.
Rank prior (declared up front): incentive_decay 1 < il 2 < funding_flip 3 < depeg 4 < liquidation 5.
No realized series enters the weights -> no memory of WHO fell -> nothing for LOCO to break.

ACCEPTANCE (declared before numbers): RSP beats equal-weight (EW) on BOTH maxDD and Calmar over the
full backtest AND in every stress window's DD, AND the PLACEBO (reversed ranks) is worse than RSP.

DATA: code-generated fixture (spa_core.strategy_lab.aggressive_lab.fixtures), label 'bt'. Advisory,
stdlib-only, deterministic. Does not import spa_core.execution / RiskPolicy / live track.
"""
# LLM_FORBIDDEN
from __future__ import annotations

import datetime
import sys
import tempfile
from pathlib import Path
from typing import Dict, List, Optional, Tuple

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from spa_core.strategy_lab.aggressive_lab import fixtures as fx, loader as ld  # noqa: E402
from spa_core.strategy_lab.aggressive_lab import STRESS_WINDOWS  # noqa: E402

IS_ADVISORY = True
OUTSIDE_RISKPOLICY = True
RWA_FLOOR_APY_PCT = 3.4
SHAPE_RANK = {"incentive_decay": 1, "il": 2, "funding_flip": 3, "depeg": 4, "liquidation": 5}
SHAPE_CAP = 0.40
EXCLUDE = ("thin_new",)  # 0 backtest days -> INSUFFICIENT_DATA, never sized


def _books() -> Tuple[List[str], Dict[str, Dict[str, float]], Dict[str, dict]]:
    tmp = Path(tempfile.mkdtemp(prefix="rsp_"))
    fx.materialize(tmp)
    strats = ld.load_all(data_dir=tmp)
    rets: Dict[str, Dict[str, float]] = {}
    meta: Dict[str, dict] = {}
    for sid in fx.roster():
        s = strats.get(sid)
        if sid in EXCLUDE or s is None or s.backtest.n_points < 60:
            continue
        eq = {p["date"]: float(p.get("equity_usd", p.get("equity"))) for p in s.backtest.series}
        ds = sorted(eq)
        rets[sid] = {ds[i]: eq[ds[i]] / eq[ds[i - 1]] - 1.0 for i in range(1, len(ds))}
        meta[sid] = fx.strategy_meta(sid)
    dates = sorted(set.intersection(*[set(r) for r in rets.values()]))
    return dates, rets, meta


def weights(meta: Dict[str, dict], rank: Dict[str, int]) -> Dict[str, float]:
    """headline/rank^2, then iterative per-shape cap (excess redistributed pro-rata)."""
    raw = {k: m["headline_apy_pct"] / rank[m["risk_shape"]] ** 2 for k, m in meta.items()}
    w = {k: v / sum(raw.values()) for k, v in raw.items()}
    for _ in range(50):
        by: Dict[str, float] = {}
        for k, m in meta.items():
            by[m["risk_shape"]] = by.get(m["risk_shape"], 0.0) + w[k]
        over = {s: t for s, t in by.items() if t > SHAPE_CAP + 1e-12}
        if not over:
            break
        free = [k for k, m in meta.items() if m["risk_shape"] not in over]
        if not free:
            break
        excess = 0.0
        for s, t in over.items():
            f = SHAPE_CAP / t
            for k, m in meta.items():
                if m["risk_shape"] == s:
                    excess += w[k] * (1 - f)
                    w[k] *= f
        tot = sum(w[k] for k in free)
        for k in free:
            w[k] += excess * (w[k] / tot)
    return w


def equity(dates: List[str], rets: Dict[str, Dict[str, float]], w: Dict[str, float]) -> List[float]:
    eq, out = 100_000.0, [100_000.0]
    for d in dates:  # daily-rebalanced to target weights (fixture books are smooth; cost not modelled)
        eq *= 1.0 + sum(w[k] * rets[k][d] for k in w)
        out.append(eq)
    return out


def metrics(eq: List[float]) -> Tuple[float, float, Optional[float]]:
    n = len(eq) - 1
    apy = ((eq[-1] / eq[0]) ** (365.0 / n) - 1.0) * 100.0
    peak, mdd = eq[0], 0.0
    for e in eq:
        peak = max(peak, e)
        mdd = min(mdd, (e - peak) / peak)
    dd = abs(mdd) * 100.0
    return apy, dd, (apy / dd if dd > 0 else None)


def window_dd(dates: List[str], eq: List[float], key: str) -> Optional[float]:
    for w in STRESS_WINDOWS:
        if w["key"] != key:
            continue
        lo, hi = (datetime.date.fromisoformat(str(w[x])) for x in ("date_from", "date_to"))
        idx = [i for i, d in enumerate(dates) if lo <= datetime.date.fromisoformat(d) <= hi]
        if not idx:
            return None
        peak = max(eq[: idx[0] + 1])
        return abs(min(eq[i + 1] for i in idx) / peak - 1.0) * 100.0
    return None


def run_analysis() -> Dict[str, object]:
    dates, rets, meta = _books()
    ew = {k: 1.0 / len(meta) for k in meta}
    placebo_rank = {s: 6 - r for s, r in SHAPE_RANK.items()}
    # robustness: swap adjacent ranks (depeg<->liquidation) — prior is ordinal, so test its fragility
    swap = dict(SHAPE_RANK, depeg=5, liquidation=4)
    cfgs = {"EW": ew, "RSP": weights(meta, SHAPE_RANK), "RSP_swap(dep<->liq)": weights(meta, swap),
            "PLACEBO(reversed)": weights(meta, placebo_rank)}
    res = {}
    for name, w in cfgs.items():
        eq = equity(dates, rets, w)
        apy, dd, cal = metrics(eq)
        res[name] = {"w": w, "apy": apy, "dd": dd, "calmar": cal,
                     "win": {x["key"]: window_dd(dates, eq, x["key"]) for x in STRESS_WINDOWS}}
    r, e, p = res["RSP"], res["EW"], res["PLACEBO(reversed)"]
    wins = all(r["win"][k] < e["win"][k] for k in r["win"])
    verdict = (r["dd"] < e["dd"] and (r["calmar"] or 0) > (e["calmar"] or 0) and wins
               and (r["calmar"] or 0) > (p["calmar"] or 0))
    return {"n_days": len(dates), "books": sorted(meta), "res": res, "accept": verdict,
            "rsp_beats_floor": r["apy"] > RWA_FLOOR_APY_PCT}


def main() -> int:
    a = run_analysis()
    print(f"RSP [bt] n_days={a['n_days']} books={a['books']}")
    for n, v in a["res"].items():
        print(f"{n:22s} APY {v['apy']:6.2f}%  maxDD {v['dd']:6.2f}%  Calmar "
              f"{v['calmar'] if v['calmar'] is None else round(v['calmar'], 2)}  win-DD "
              + " ".join(f"{k.split('_')[0]}{k.split('_')[1]}:{x:.2f}" for k, x in v["win"].items()))
        print("   w:", {k: round(x, 3) for k, x in v["w"].items()})
    print("ACCEPT:", a["accept"], "| APY>RWA floor 3.4%:", a["rsp_beats_floor"])
    return 0


if __name__ == "__main__":
    sys.exit(main())

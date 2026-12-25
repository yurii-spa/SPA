"""
scripts/edge_shrunk_tail_weights.py — реестр #196 (SHR: Shrunk-Tail Weights).

ИДЕЯ (новая: слово shrinkage в реестре встречалось 0 раз). #195 LOCO показал: вес ∝ 1/худшая
прожитая потеря «запоминает, КТО падал, а не ЧТО падает» — оценка хвоста книги по 2 окнам
шумна, и правило переобучается на неё. Классическое лекарство шумной поэлементной оценки —
СЖАТИЕ к общему среднему:
    est_i(λ) = (1-λ)·worst_i + λ·mean_j(worst_j),   w_i ∝ 1/max(est_i, 0.5 %)
λ=0 — это IWL из #195, λ=1 — равный вес. Гипотеза: промежуточное λ переносится на
непрожитый кризис лучше обоих краёв.

ДАННЫЕ: фикстура aggressive_lab/fixtures.py (детерминированная; потери окон заданы РУКАМИ,
шума нет — измеряется механика правила, не рынок). Те же 3 фолда leave-one-crisis-out, те же
два универсума (U_all и U_no_points_farm, контроль доминантности ИЗНАЧАЛЬНО), что в #195.
ВСЯ ось λ ∈ {0, .25, .5, .75, 1} печатается целиком; ПЕРВИЧНОЕ λ=0.5 объявлено ДО чисел
(середина оси, не подобрано). Выбирать лучшее λ по held-out запрещено.
ПРИЁМКА (до чисел): при λ=0.5 held-out maxDD окна не хуже EW в 3/3 фолдов В ОБОИХ
универсумах И APY полного периода ≥ EW − 1 пп.
IS_ADVISORY=True | OUTSIDE_RISKPOLICY=True; RiskPolicy v1.0, spa_core/execution, живой трек
не тронуты. stdlib-only, детерминировано, LLM запрещён. Числа — [bt] [L1], не реализованные.
"""
# LLM_FORBIDDEN
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Dict, List

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts import edge_loco_crisis_transfer as L  # единственная дверь загрузки/метрик (#195)

IS_ADVISORY = True
OUTSIDE_RISKPOLICY = True
LAMBDAS = (0.0, 0.25, 0.5, 0.75, 1.0)
PRIMARY = 0.5


def worst_by_book(books, rets, dates, wins) -> Dict[str, float]:
    out = {}
    for b in books:
        solo = {x: (1.0 if x == b else 0.0) for x in books}
        out[b] = max(L.window_loss(solo, rets, books, L.idx_range(dates, w)) for w in wins)
    return out


def shrunk_weights(books, worst: Dict[str, float], lam: float) -> Dict[str, float]:
    mean = sum(worst.values()) / len(worst)
    raw = {b: 1.0 / max((1 - lam) * worst[b] + lam * mean, L.FLOOR) for b in books}
    s = sum(raw.values())
    return {b: raw[b] / s for b in books}


def run(exclude=()) -> dict:
    books, dates, rets, wins = L.load()
    books = [b for b in books if b not in exclude]
    n = len(dates)
    full = range(n)
    ew = {b: 1.0 / len(books) for b in books}
    folds = []
    for k, held in enumerate(wins):
        train = [w for j, w in enumerate(wins) if j != k]
        hr = L.idx_range(dates, held)
        wt = worst_by_book(books, rets, dates, train)
        row = {"heldout": held["key"], "EW": _m(ew, rets, books, hr, full, n)}
        for lam in LAMBDAS:
            w = shrunk_weights(books, wt, lam)
            row[f"lam={lam}"] = dict(_m(w, rets, books, hr, full, n),
                                     weights={b: round(w[b], 3) for b in books})
        folds.append(row)
    summary = {}
    for lam in LAMBDAS:
        key = f"lam={lam}"
        ok = sum(1 for f in folds if f[key]["heldout_dd"] <= f["EW"]["heldout_dd"])
        apy_ok = all(f[key]["apy"] >= f["EW"]["apy"] - 1.0 for f in folds)
        summary[key] = {"folds_dd_not_worse_than_EW": f"{ok}/3", "apy_within_1pp": apy_ok,
                        "worst_heldout_dd": max(f[key]["heldout_dd"] for f in folds)}
    return {"books": books, "days": n, "folds": folds, "summary": summary}


def _m(w, rets, books, hr, full, n) -> dict:
    p = L.port_path(w, rets, books, full)
    return {"heldout_dd": round(L.window_loss(w, rets, books, hr) * 100, 3),
            "apy": round(L.apy(p, n), 3), "full_maxdd": round(L.maxdd(p) * 100, 3)}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", default=None)
    a = ap.parse_args(argv)
    r = {"label": "bt/L1 fixture", "rwa_floor_apy_pct": L.RWA_APY, "primary_lambda": PRIMARY,
         "U_all": run(), "U_no_points_farm": run(("points_farm",))}
    pk = f"lam={PRIMARY}"
    r["CANDIDATE"] = all(
        r[u]["summary"][pk]["folds_dd_not_worse_than_EW"] == "3/3" and r[u]["summary"][pk]["apy_within_1pp"]
        for u in ("U_all", "U_no_points_farm"))
    print(json.dumps(r, indent=1, ensure_ascii=False))
    if a.json:
        from spa_core.utils.atomic import atomic_save
        atomic_save(a.json, json.dumps(r, indent=1, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())

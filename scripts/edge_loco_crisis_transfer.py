"""
scripts/edge_loco_crisis_transfer.py — реестр #195 (LOCO: Leave-One-Crisis-Out).

ИДЕЯ. Правило «вес обратно пропорционален худшей потере книги в УЖЕ ПРОЖИТЫХ кризисах»
(и его минимакс-версия) выглядит разумной «памятью о кризисах». Вопрос не «хорошо ли оно
на всей истории» (там оно подсмотрело все три кризиса), а «ПЕРЕНОСИТСЯ ли оно на кризис,
которого не видело»: учим на двух окнах стресса, судим на третьем (3 фолда).

ДАННЫЕ: код-генерируемая фикстура aggressive_lab/fixtures.py (детерминированная, 5 книг с
бэктестом, окна 2024-08 / 2025-10 / 2026-04). Реальной панели в чекауте нет (data/ в gitignore).
⚠️ Потери в окнах заданы в фикстуре РУКАМИ, шум отсутствует: результат отвечает о МЕХАНИКЕ
правила, а не о рынке. Все числа [bt] [L1], не реализованные.

ПРАВИЛА (веса статичны внутри фолда, дневная ребалансировка к ним, издержки 0 — статичный вес):
  EW       — равный вес по 5 книгам.
  IWL      — w_i ∝ 1/max(train_worst_loss_i, 0.5 %).
  MINIMAX  — сетка симплекса (шаг 0.1) минимизирует худшую портфельную потерю по train-окнам;
             при равенстве — больший APY train.
  ORACLE   — IWL по ВСЕМ трём окнам (подсмотрел held-out; верхняя граница, не стратегия).
Контроль: пол RWA 3.4 %.
КОНТРОЛЬ ДОМИНАНТНОСТИ (добавлен ПОСЛЕ первого прогона, назван вслух): в первом прогоне обе
идеи «прошли», но весь вес ушёл в points_farm — книгу, которая в фикстуре доминирует по
построению (дрейф 14 %, потери ≤2 % во всех окнах). Это не перенос, а один доминирующий
актив. Поэтому второй универсум U_no_points_farm: честный тест переноса без доминанты.
ПРИЁМКА (объявлена до чисел): правило — кандидат, только если на held-out худшая просадка
окна не хуже EW в 3 из 3 фолдов И APY полного периода ≥ EW − 1.0 пп.

IS_ADVISORY=True | OUTSIDE_RISKPOLICY=True. RiskPolicy v1.0, spa_core/execution, живой трек
не тронуты. stdlib-only, детерминировано, LLM запрещён.
"""
# LLM_FORBIDDEN
from __future__ import annotations

import argparse
import json
import sys
import tempfile
from itertools import product
from pathlib import Path
from typing import Dict, List, Optional, Tuple

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

IS_ADVISORY = True
OUTSIDE_RISKPOLICY = True
RWA_APY = 3.4
FLOOR = 0.005
STEP = 10  # 0.1 grid


def load() -> Tuple[List[str], List[str], Dict[str, List[float]], List[dict]]:
    from spa_core.strategy_lab.aggressive_lab.fixtures import (
        materialize, roster, REALIZED_SERIES_NAME)
    from spa_core.strategy_lab.aggressive_lab import STRESS_WINDOWS
    with tempfile.TemporaryDirectory() as td:
        root = materialize(Path(td))
        eq: Dict[str, Dict[str, float]] = {}
        for sid in roster():
            rows = [json.loads(l) for l in (root / sid / REALIZED_SERIES_NAME).read_text().splitlines() if l.strip()]
            bt = [r for r in rows if r["phase"] == "backtest"]
            if len(bt) < 200:
                continue  # thin_new: нет бэктеста — не судим
            eq[sid] = {r["date"]: r["equity_usd"] for r in bt}
    books = sorted(eq)
    dates = sorted(set.intersection(*[set(eq[b]) for b in books]))
    rets = {b: [eq[b][dates[i]] / eq[b][dates[i - 1]] - 1.0 for i in range(1, len(dates))] for b in books}
    return books, dates[1:], rets, list(STRESS_WINDOWS)


def idx_range(dates: List[str], w: dict) -> range:
    ix = [i for i, d in enumerate(dates) if str(w["date_from"]) <= d <= str(w["date_to"])]
    if not ix:
        raise RuntimeError("окно стресса вне оси — НЕ ИЗМЕРЕНО")
    return range(ix[0], ix[-1] + 1)


def port_path(w: Dict[str, float], rets, books, rng: range) -> List[float]:
    out, v = [], 1.0
    for i in rng:
        v *= 1.0 + sum(w[b] * rets[b][i] for b in books)
        out.append(v)
    return out


def maxdd(path: List[float]) -> float:
    pk, dd = 1.0, 0.0
    for v in path:
        pk = max(pk, v)
        dd = max(dd, (pk - v) / pk)
    return dd


def window_loss(w, rets, books, rng) -> float:
    return maxdd(port_path(w, rets, books, rng))


def iwl(books, rets, dates, wins: List[dict]) -> Dict[str, float]:
    raw = {}
    for b in books:
        worst = 0.0
        for win in wins:
            worst = max(worst, window_loss({x: (1.0 if x == b else 0.0) for x in books}, rets, books, idx_range(dates, win)))
        raw[b] = 1.0 / max(worst, FLOOR)
    s = sum(raw.values())
    return {b: raw[b] / s for b in books}


def simplex(n: int):
    def rec(k, left):
        if k == 1:
            yield (left,)
            return
        for a in range(left + 1):
            for rest in rec(k - 1, left - a):
                yield (a,) + rest
    yield from rec(n, STEP)


def minimax(books, rets, dates, wins):
    best = None
    rngs = [idx_range(dates, w) for w in wins]
    full = range(len(dates))
    for comb in simplex(len(books)):
        w = {b: c / STEP for b, c in zip(books, comb)}
        worst = max(window_loss(w, rets, books, r) for r in rngs)
        key = (round(worst, 9), -port_path(w, rets, books, full)[-1])
        if best is None or key < best[0]:
            best = (key, w)
    return best[1]


def apy(path: List[float], n_days: int) -> float:
    return (path[-1] ** (365.0 / n_days) - 1.0) * 100.0


def run(exclude: Tuple[str, ...] = ()) -> dict:
    books, dates, rets, wins = load()
    books = [b for b in books if b not in exclude]
    n = len(dates)
    full = range(n)
    ew = {b: 1.0 / len(books) for b in books}
    folds = []
    for k, held in enumerate(wins):
        train = [w for j, w in enumerate(wins) if j != k]
        hr = idx_range(dates, held)
        rules = {"EW": ew, "IWL": iwl(books, rets, dates, train),
                 "MINIMAX": minimax(books, rets, dates, train),
                 "ORACLE": iwl(books, rets, dates, wins)}
        res = {}
        for name, w in rules.items():
            p = port_path(w, rets, books, full)
            res[name] = {"weights": {b: round(w[b], 3) for b in books},
                         "heldout_window_maxdd_pct": round(window_loss(w, rets, books, hr) * 100, 3),
                         "full_apy_pct": round(apy(p, n), 3),
                         "full_maxdd_pct": round(maxdd(p) * 100, 3)}
            res[name]["calmar"] = (round(res[name]["full_apy_pct"] / res[name]["full_maxdd_pct"], 2)
                                   if res[name]["full_maxdd_pct"] >= 0.96 else None)
        folds.append({"heldout": held["key"], "rules": res})
    verdict = {}
    for name in ("IWL", "MINIMAX"):
        better = sum(1 for f in folds if f["rules"][name]["heldout_window_maxdd_pct"] <= f["rules"]["EW"]["heldout_window_maxdd_pct"])
        apy_ok = all(f["rules"][name]["full_apy_pct"] >= f["rules"]["EW"]["full_apy_pct"] - 1.0 for f in folds)
        verdict[name] = {"folds_dd_not_worse_than_EW": f"{better}/3", "apy_within_1pp": apy_ok,
                         "CANDIDATE": bool(better == 3 and apy_ok)}
    return {"universe_excludes": list(exclude), "books": books, "days": n, "rwa_floor_apy_pct": RWA_APY, "label": "bt/L1 fixture",
            "folds": folds, "verdict": verdict}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", default=None)
    a = ap.parse_args(argv)
    r = {"U_all": run(), "U_no_points_farm": run(("points_farm",))}
    print(json.dumps(r, indent=1, ensure_ascii=False))
    if a.json:
        from spa_core.utils.atomic import atomic_save
        atomic_save(a.json, json.dumps(r, indent=1, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())

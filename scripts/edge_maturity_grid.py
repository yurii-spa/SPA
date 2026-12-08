#!/usr/bin/env python3
"""#181 MTG — Maturity-Threshold Grid: исполнение заказа #180 п. 1.

IS_ADVISORY = True · OUTSIDE_RISKPOLICY = True · LLM_FORBIDDEN = True
Доказательство: [bt] [L1] — реальная панель `data/aggressive_lab` (phase="backtest"),
ни одного live/forward дня. Капитал не двигается, RiskPolicy v1.0 не читается.

Заказ #180 п. 1 дословно: «Чувствительность вывода §3–§4 к порогу зрелости: K ∈ {10,
15, 20, 30} и DD-пол ∈ {50, 96, 150} bp, объявленные ДО прогона; приёмка — прибор
печатает сетку выбора и называет, при каких порогах опора или знак §4 меняются.»

ЧТО ЭТО СПРАШИВАЕТ. Запись #180 сделала два утверждения ПРИ ОДНОЙ паре порогов
(K = 20 дней вниз · DD-пол 96 bp): (а) опора `susde_dn` не выбирается причинно ни одним
знаменателем, способным отказать книге без наблюдённого хвоста; (б) исправленная
версия TVB-G проигрывает опоре по TEST APY на ОБОИХ швах. Оба — вывод об ОДНОЙ клетке
сетки 4 × 3. Если знак (б) переворачивается хотя бы в одной клетке, «TVB-G проигрывает»
есть свойство ПОРОГА, а не аллокатора; если опора (а) выбирается хоть в одной клетке,
вывод #180 о причинности опоры тоже привязан к порогу.

ЧЕГО ЭТО НЕ СПРАШИВАЕТ. Сетка объявлена заказом ДО прогона и здесь не расширяется:
клетка, в которой знак положителен, была бы НАХОДКОЙ О ПОРОГЕ, а не эджем — подобрать
порог под знак и объявить это эджем есть ровно подгонка, против которой написан весь
отрицательный ряд реестра. Поэтому прибор печатает ВСЮ сетку целиком, включая клетки,
где зрелых книг нет вовсе.

Двери (своих копий нет ни одной):
  панель            — `edge_pbtrw_prescreen.load_real_panel` (→ `plb_load`, fail-CLOSED)
  статистика книги  — `edge_tvb_real_panel.book_stats`
  шов               — `edge_tvb_real_panel.window_bounds`
  ЗРЕЛОСТЬ          — `edge_tvb_real_panel.mature(s, k_down, dd_floor)`  ← ОДИН предикат
  выбор рукава      — `edge_tvb_real_panel.select_arm(..., k_down, dd_floor)`
  веса TVB-G        — `edge_tvb_real_panel.gated_ir_weights(..., k_down, dd_floor)`
  оценка в геометрии— `edge_tvb_real_panel.evaluate` (static #3, 25/50/25)

Пошлина входа (96 bp, #129) здесь НЕ двигается: это пол ИЗМЕРИМОСТИ просадки, а не
порог зрелости. Клетка `dd_floor=50 bp` ослабляет допуск книги к отбору и НЕ делает
просадку ниже 96 bp риск-мерой — флаг `test_dd_measurable` по-прежнему считается от
`edge_tvb_real_panel.DD_FLOOR`.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Dict, List, Optional, Sequence

IS_ADVISORY = True
OUTSIDE_RISKPOLICY = True
LLM_FORBIDDEN = True

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts import edge_pbtrw_prescreen as pbtrw  # noqa: E402
from scripts import edge_tvb_real_panel as tvb  # noqa: E402

# ── сетка ОБЪЯВЛЕНА ДО первого числа, дословно по заказу #180 п. 1 ────────────
K_GRID: tuple = (10, 15, 20, 30)
DD_FLOOR_BP_GRID: tuple = (50, 96, 150)
BASELINE_ARM = pbtrw.BASELINE_ARM          # опора реестра, `susde_dn`
SPLITS = pbtrw.REAL_SPLITS
GATED_DENOM = "gated_calmar"               # единственный знаменатель, способный ОТКАЗАТЬ
ORACLE_ARM = "pendle_yt_susde"             # лучший TEST-рукав обоих швов по замеру #180


def cell(dates, returns, books, split: str, tr: Dict[str, dict],
         k_down: int, dd_floor: float, static_apy: float) -> dict:
    """Одна клетка сетки. Пустой набор зрелых книг — ТРЕТИЙ ИСХОД, а не ноль."""
    mature_books = sorted(b for b in books if tvb.mature(tr[b], k_down, dd_floor))
    arm, why = tvb.select_arm(tr, GATED_DENOM, k_down, dd_floor)
    weights = tvb.gated_ir_weights(tr, k_down, dd_floor)
    out: dict = {
        "k_down": k_down,
        "dd_floor_bp": round(dd_floor * 10000.0),
        "mature_books": mature_books,
        "n_mature": len(mature_books),
        "arm": arm,
        "arm_why": why,
        "arm_is_anchor": arm == BASELINE_ARM,
        "weights": weights,
        "cash_share": round(1.0 - sum(weights.values()), 6),
    }
    if not mature_books:
        # ни одна книга не допущена ⇒ аллокатора нет; это НЕ «0 % доходности»
        out.update({"tvbg": None, "arm_eval": None,
                    "tvbg_minus_static_pp": None, "arm_minus_static_pp": None,
                    "unmeasured": "зрелых книг 0 ⇒ ни весов, ни выбора — сравнивать нечего"})
        return out
    out["unmeasured"] = None
    out["tvbg"] = tvb.evaluate(dates, returns, weights, split) if weights else None
    out["arm_eval"] = tvb.evaluate(dates, returns, {arm: 1.0}, split) if arm else None
    out["tvbg_minus_static_pp"] = (
        None if out["tvbg"] is None else out["tvbg"]["test"]["apy"] - static_apy)
    out["arm_minus_static_pp"] = (
        None if out["arm_eval"] is None else out["arm_eval"]["test"]["apy"] - static_apy)
    return out


def out_of_grid_probe(dates, returns, books, split: str, tr: Dict[str, dict],
                      static_apy: float) -> dict:
    """ОДНА клетка ВНЕ объявленной сетки: DD-пол опущен ровно до допуска oracle-рукава.

    ⚠️ Это НАХОДКА О ПОРОГЕ, а НЕ эдж. Порог выбран ПОСЛЕ того, как знак §4 внутри
    сетки стал известен, поэтому положительный знак здесь не является результатом
    out-of-sample — он является определением подгонки. Печатается ради одного:
    назвать, где лежит граница, которую объявленная сетка не достаёт, и показать,
    СОВПАДАЕТ ли знак на обоих швах (несовпадение = шов, а не порог).
    """
    s = tr.get(ORACLE_ARM)
    if s is None:
        return {"unmeasured": f"книги {ORACLE_ARM} нет на панели"}
    floor = max(s["max_dd"] - 1e-9, 0.0)          # ровно допустить oracle-рукав
    k = min(K_GRID)
    c = cell(dates, returns, books, split, tr, k, floor, static_apy)
    c["fitted_after_seeing_sign"] = True
    c["label"] = (f"ВНЕ СЕТКИ: K={k}, DD-пол={floor * 10000.0:.2f} bp — порог подобран "
                  f"под допуск {ORACLE_ARM}; знак здесь эджем не является")
    return c


def axis_degeneracy(tr: Dict[str, dict]) -> dict:
    """РАЗДЕЛЯЕТ ли объявленная сетка хоть одну пару книг — или она не касается ни одной.

    Плоская сетка читается как «вывод устойчив», и это подмена: та же плоскость выходит,
    когда НИ ОДНА книга не лежит между крайними значениями оси. Тогда ответ дан О СЕТКЕ,
    а не об устойчивости вывода, и сказать это обязан прибор, а не читатель.
    """
    dd_bp = {b: s["max_dd"] * 10000.0 for b, s in tr.items()}
    down = {b: s["down_days"] for b, s in tr.items()}
    lo_bp, hi_bp = min(DD_FLOOR_BP_GRID), max(DD_FLOOR_BP_GRID)
    lo_k, hi_k = min(K_GRID), max(K_GRID)
    in_dd_band = sorted(b for b, v in dd_bp.items() if lo_bp <= v <= hi_bp)
    in_k_band = sorted(b for b, v in down.items() if lo_k <= v <= hi_k)
    return {
        "dd_bp_by_book": {b: round(v, 2) for b, v in sorted(dd_bp.items(), key=lambda x: x[1])},
        "down_days_by_book": dict(sorted(down.items(), key=lambda x: x[1])),
        "dd_band": [lo_bp, hi_bp],
        "k_band": [lo_k, hi_k],
        "books_inside_dd_band": in_dd_band,
        "books_inside_k_band": in_k_band,
        # ось РАЗДЕЛЯЕТ, только если книга лежит СТРОГО внутри диапазона её значений
        "dd_axis_separates": bool(in_dd_band),
        "k_axis_separates": bool(in_k_band),
    }


def critical_floor_for(tr: Dict[str, dict], book: str) -> dict:
    """При каком DD-поле книга `book` вообще допускается — и лежит ли он в сетке."""
    s = tr.get(book)
    if s is None:
        return {"book": book, "unmeasured": "книги нет на панели"}
    need_bp = s["max_dd"] * 10000.0
    return {"book": book, "down_days": s["down_days"],
            "max_dd_bp": round(need_bp, 2),
            "dd_floor_needed_bp_at_most": round(need_bp, 2),
            "inside_declared_grid": need_bp >= min(DD_FLOOR_BP_GRID),
            "k_needed_at_most": s["down_days"]}


def run(panel_dir: Path) -> dict:
    dates, returns, books = pbtrw.load_real_panel(panel_dir)
    res: dict = {
        "panel_dir": str(panel_dir),
        "axis": [str(dates[0]), str(dates[-1]), len(dates)],
        "books": books,
        "grid": {"K": list(K_GRID), "dd_floor_bp": list(DD_FLOOR_BP_GRID)},
        "fixed": {"CAP": tvb.CAP, "EPS": tvb.EPS, "entry_toll_bp": round(tvb.DD_FLOOR * 10000.0),
                  "baseline_arm": BASELINE_ARM, "denominator": GATED_DENOM},
        "seams": {},
    }
    for split in SPLITS:
        (tlo, thi), _ = tvb.window_bounds(dates, split)
        tr = {b: tvb.book_stats(returns[b], tlo, thi) for b in books}
        static = tvb.evaluate(dates, returns, {BASELINE_ARM: 1.0}, split)
        cells = [cell(dates, returns, books, split, tr, k, bp / 10000.0,
                      static["test"]["apy"])
                 for k in K_GRID for bp in DD_FLOOR_BP_GRID]
        res["seams"][split] = {
            "static3": static, "train_stats": tr, "cells": cells,
            "axis_degeneracy": axis_degeneracy(tr),
            # oracle-рукав обоих швов #180: назвать порог, который его допустил бы
            "critical_floor_oracle": critical_floor_for(tr, ORACLE_ARM),
            "oracle_out_of_grid": out_of_grid_probe(dates, returns, books, split, tr,
                                                    static["test"]["apy"]),
        }
    res["findings"] = summarise(res)
    return res


def summarise(res: dict) -> dict:
    """Ответ заказа: при каких порогах МЕНЯЕТСЯ опора или знак §4 — и на ОБОИХ ли швах."""
    seams = list(res["seams"])
    by_key = {}
    for split in seams:
        for c in res["seams"][split]["cells"]:
            by_key.setdefault((c["k_down"], c["dd_floor_bp"]), {})[split] = c
    anchor_cells, positive_cells, arm_positive_cells, empty_cells, arms = [], [], [], [], {}
    for key, per in sorted(by_key.items()):
        arms[str(key)] = {s: per[s]["arm"] for s in seams}
        if all(per[s]["arm_is_anchor"] for s in seams):
            anchor_cells.append(key)
        if all(per[s]["unmeasured"] for s in seams):
            empty_cells.append(key)
        d = [per[s]["tvbg_minus_static_pp"] for s in seams]
        if all(v is not None and v > 0 for v in d):
            positive_cells.append((key, d))
        a = [per[s]["arm_minus_static_pp"] for s in seams]
        if all(v is not None and v > 0 for v in a):
            arm_positive_cells.append((key, a))
    # меняется ли ВЫБОР по сетке вообще
    distinct_arms = sorted({tuple(v[s] for s in seams) for v in
                            ({s: c["arm"] for s in seams} for c in [])} or
                           {tuple(arms[k][s] for s in seams) for k in arms})
    return {
        "cells_total": len(by_key),
        "cells_where_anchor_selected_on_both_seams": [list(k) for k in anchor_cells],
        "cells_where_tvbg_beats_anchor_on_both_seams": [[list(k), d] for k, d in positive_cells],
        "cells_where_single_mature_arm_beats_anchor_on_both_seams":
            [[list(k), d] for k, d in arm_positive_cells],
        "cells_with_no_mature_book": [list(k) for k in empty_cells],
        "distinct_arm_pairs": [list(t) for t in distinct_arms],
        "arm_by_cell": arms,
    }


# ── печать ────────────────────────────────────────────────────────────────────
def _pp(v) -> str:
    return "НЕ ИЗМЕРЕНО" if v is None else f"{v:+.2f} п.п."


def print_report(r: dict) -> None:
    print("#181 MTG — Maturity-Threshold Grid [bt] [L1] · IS_ADVISORY · OUTSIDE_RISKPOLICY")
    print(f"панель: {r['panel_dir']} · ось {r['axis'][0]}…{r['axis'][1]} ({r['axis'][2]} дн.)")
    print(f"сетка (объявлена ДО замера, заказ #180 п.1): K={r['grid']['K']} × "
          f"DD-пол={r['grid']['dd_floor_bp']} bp · неизменно: {r['fixed']}")
    for split, s in r["seams"].items():
        st = s["static3"]["test"]
        print(f"\n=== шов {split} · опора {BASELINE_ARM}: TEST APY {st['apy']:+.2f} % · "
              f"maxDD {st['dd']:.2f} % ===")
        print(f"{'K':>3} {'пол bp':>7} {'зрелых':>7}  {'выбор gated_calmar':22s} "
              f"{'TVB-G TEST APY':>15} {'Δ к опоре':>12} {'одиноч. Δ':>11}  веса TVB-G")
        for c in s["cells"]:
            w = ", ".join(f"{b} {v * 100:.0f}%" for b, v in
                          sorted(c["weights"].items(), key=lambda x: (-x[1], x[0])))
            if c["unmeasured"]:
                print(f"{c['k_down']:>3} {c['dd_floor_bp']:>7} {c['n_mature']:>7}  "
                      f"{'— НЕ ИЗМЕРЕНО':22s} {'—':>15} {'—':>12} {'—':>11}  {c['unmeasured']}")
                continue
            apy = c["tvbg"]["test"]["apy"] if c["tvbg"] else None
            print(f"{c['k_down']:>3} {c['dd_floor_bp']:>7} {c['n_mature']:>7}  "
                  f"{(c['arm'] or '—') + (' = ОПОРА' if c['arm_is_anchor'] else ''):22s} "
                  f"{('%+.2f %%' % apy) if apy is not None else 'НЕ ИЗМЕРЕНО':>15} "
                  f"{_pp(c['tvbg_minus_static_pp']):>12} "
                  f"{_pp(c['arm_minus_static_pp']):>11}  {w}")
    for split, s in r["seams"].items():
        d = s["axis_degeneracy"]
        print(f"\n=== §2 вырожденность осей, шов {split} ===")
        print("  TRAIN maxDD по книгам (bp):", d["dd_bp_by_book"])
        print("  дней вниз по книгам:      ", d["down_days_by_book"])
        print(f"  ось DD-пола {d['dd_band']} bp: внутри диапазона книг "
              f"{d['books_inside_dd_band'] or 'НЕТ НИ ОДНОЙ'} ⇒ "
              f"{'ось РАЗДЕЛЯЕТ' if d['dd_axis_separates'] else 'ось НЕ РАЗДЕЛЯЕТ НИЧЕГО'}")
        print(f"  ось K {d['k_band']} дней: внутри диапазона книг "
              f"{d['books_inside_k_band'] or 'НЕТ НИ ОДНОЙ'} ⇒ "
              f"{'ось РАЗДЕЛЯЕТ' if d['k_axis_separates'] else 'ось НЕ РАЗДЕЛЯЕТ НИЧЕГО'}")
        cf = s["critical_floor_oracle"]
        print(f"  oracle-рукав {cf.get('book')}: дней вниз {cf.get('down_days')} · "
              f"maxDD {cf.get('max_dd_bp')} bp ⇒ допуск требует DD-пол ≤ "
              f"{cf.get('dd_floor_needed_bp_at_most')} bp · внутри объявленной сетки: "
              f"{'ДА' if cf.get('inside_declared_grid') else 'НЕТ'}")
        og = s["oracle_out_of_grid"]
        if og.get("unmeasured"):
            print("  зонд вне сетки: НЕ ИЗМЕРЕНО —", og["unmeasured"])
        else:
            print("  зонд вне сетки:", og["label"])
            print(f"    зрелых {og['n_mature']} {og['mature_books']} · выбор {og['arm']} · "
                  f"веса " + ", ".join(f"{b} {v * 100:.0f}%" for b, v in
                                       sorted(og["weights"].items(), key=lambda x: (-x[1], x[0]))))
            print(f"    TVB-G Δ к опоре {_pp(og['tvbg_minus_static_pp'])} · "
                  f"одиночный Δ {_pp(og['arm_minus_static_pp'])}")
    f = r["findings"]
    print(f"\n=== ОТВЕТ ЗАКАЗА #180 п.1 (клеток {f['cells_total']}) ===")
    print(f"опора {BASELINE_ARM} выбрана на ОБОИХ швах в клетках: "
          f"{f['cells_where_anchor_selected_on_both_seams'] or 'НИ В ОДНОЙ'}")
    print(f"TVB-G бьёт опору по TEST APY на ОБОИХ швах в клетках: "
          f"{f['cells_where_tvbg_beats_anchor_on_both_seams'] or 'НИ В ОДНОЙ'}")
    print(f"одиночный зрелый отбор бьёт опору на ОБОИХ швах в клетках: "
          f"{f['cells_where_single_mature_arm_beats_anchor_on_both_seams'] or 'НИ В ОДНОЙ'}")
    print(f"клетки без ни одной зрелой книги (третий исход): "
          f"{f['cells_with_no_mature_book'] or 'нет'}")
    print(f"разных пар выбора по швам: {len(f['distinct_arm_pairs'])} → {f['distinct_arm_pairs']}")


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--panel-dir", default=None,
                    help="каталог реальной панели; не назван ⇒ data/aggressive_lab дерева прибора (ПЕЧАТАЕТСЯ)")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    panel = Path(a.panel_dir) if a.panel_dir else ROOT / "data" / "aggressive_lab"
    if a.panel_dir is None:
        print(f"панель не названа ⇒ умолчание {panel}", file=sys.stderr)
    try:
        r = run(panel)
    except Exception as exc:                      # noqa: BLE001 — причина печатается
        print(f"НЕ ИЗМЕРЕНО: панель {panel}: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 2
    if a.json:
        print(json.dumps(r, ensure_ascii=False, default=str, indent=1))
    else:
        print_report(r)
    return 0


if __name__ == "__main__":
    sys.exit(main())

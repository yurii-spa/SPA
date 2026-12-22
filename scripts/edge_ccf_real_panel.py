"""
scripts/edge_ccf_real_panel.py — реестр #193 (CCF-REAL).

ИСПОЛНЕНИЕ ЗАКАЗА #192: «перемерить CCF на реальной 10-книжной панели с издержками».
#192 (Causal Correlation Filter) прогнан ТОЛЬКО на кодовой фикстуре (5 книг, 699 дней) и
закрыт ОТРИЦАТЕЛЬНО по цели «выше RWA-floor» при слабо-положительном хвосте; его оговорка
(а) прямо называла предел: «на реальной панели (#188: стресс-дни асинхронны, 1 из 131)
может не заработать». Здесь это ПЕРЕМЕРЯЕТСЯ, а не предполагается.

МЕХАНИЗМ — ДОСЛОВНО #192, ни один параметр здесь не подобран заново
    c_b(i)  = средняя парная корреляция книги b с остальными по окну [i−L, i)  (СТРОГО до i)
    c_b(i) > ρ  ⇒  вес книги 0,5 / n   (половина равного), освобождённое — в RWA-floor
    иначе      ⇒  вес 1 / n
    ПЛОСКИЙ РЯД даёт корреляцию `None`, а НЕ 0 (инв. #17): пара с постоянным рядом
    НЕ ОПРЕДЕЛЕНА, и усреднять её нулём значило бы объявить «не коррелирует» замером.
    Сетка (та же, 15 точек): L ∈ {10, 20, 30} × ρ ∈ {0,0; 0,2; 0,4; 0,6; 0,8}.

ПОРОГИ И ГЕОМЕТРИЯ — ОБЪЯВЛЕНЫ ДО ПЕРВОГО ЧИСЛА
• Панель: `data/aggressive_lab/*/realized_series.jsonl`, ЕДИНСТВЕННОЙ дверью
  `edge_real_panel_ensemble.plb_load`, из read-only КОПИИ (`--panel-dir` обязателен).
• Швы 2025-06-30 и 2026-01-01 (как #180/#184/#187). Вердикт — по TEST ОБОИХ швов.
• ИЗДЕРЖКИ (прямое требование заказа #192, оговорка (г)): оборот 10 бп на единицу
  двустороннего оборота и кэш под RWA_DAILY — через ЕДИНСТВЕННУЮ дверь
  `edge_xsc_real_panel.run_weights`. Своей проводки портфеля здесь НЕТ.
• Выбор (L, ρ) — на TRAIN, правилом, объявленным ДО чисел: максимум TRAIN APY среди точек,
  чья TRAIN maxDD не хуже EW; таких точек нет ⇒ максимум TRAIN APY БЕЗ ограничения и это
  ПЕЧАТАЕТСЯ отдельной строкой (третий исход, а не молчаливая подмена правила).
  Детерминированный доигрыш равенства: меньший L, затем меньший ρ.
• Три вселенные (уроки #184 и #174/#175): U_all · U_mature (TRAIN maxDD ≥ пошлины входа
  96 бп) · U_moved (книги, у которых в TRAIN есть хоть один день движения). Последняя
  существует потому, что у ЗАМОРОЖЕННОЙ книги корреляция НЕ ОПРЕДЕЛЕНА вовсе: на U_all
  фильтр структурно слеп к половине панели, и «он её не резал» — не его заслуга.
• КОНТРОЛЬ, решающий вердикт (урок #184/#187): СТАТИЧЕСКИЙ двойник — постоянные веса,
  равные РЕАЛИЗОВАННЫМ средним весам CCF на TEST (включая кэш). Двойник знает средние веса
  окна заранее — фора в его пользу, названа. Не обгоняет двойника ⇒ выигрыш дал ПОСТОЯННЫЙ
  перекос/меньшая экспозиция, а не выбор момента.
• ВТОРОЙ контроль — чистый RWA-floor 3,4 %/год: абсолютная планка реестра. Фильтр, который
  «теряет меньше EW», цели «доход выше, риск ниже» НЕ достигает.
• Приёмка заказа (обязана выполниться на КАЖДОЙ измеренной клетке): ΔAPY_TEST к EW ≥ +0,50 пп
  И maxDD не хуже EW И ΔAPY_TEST к двойнику ≥ +0,50 пп И maxDD не хуже двойника
  И APY_TEST > RWA-floor.
• ПРЕДПОСЫЛКА меряется ПЕРВОЙ (и может закрыть вопрос раньше вердикта): сколько пар книг
  вообще имеют ОПРЕДЕЛЁННУЮ корреляцию, доля дней TEST с активным сигналом и переносится ли
  ранг средней корреляции TRAIN → TEST.

ЧЕСТНЫЕ ОГОВОРКИ
  (а) Все числа — [bt] [L1] на advisory-панели; НЕ реализованные результаты.
  (б) Только phase="backtest" (дверь plb_load) — граница ОХВАТА, не замер пустоты forward.
  (в) Марка книг панели — предмет #174/#191: часть книг несёт ПОДАВЛЕННУЮ марку, и
      «корреляция не определена» у них есть свойство АРТЕФАКТА, а не рынка.
  (г) IS_ADVISORY=True | OUTSIDE_RISKPOLICY=True | RiskPolicy v1.0 не читалась и не менялась.
  (д) spa_core/execution не импортирован; живой трек не открывался; капитал не двигался.
"""
# LLM_FORBIDDEN
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

from edge_real_panel_ensemble import plb_load  # noqa: E402
from edge_xsc_real_panel import (  # noqa: E402
    ENTRY_TOLL, MOVED_EPS, RWA_DAILY, book_census, require_straddle, run_weights,
)

IS_ADVISORY = True
OUTSIDE_RISKPOLICY = True

L_GRID: Tuple[int, ...] = (10, 20, 30)
RHO_GRID: Tuple[float, ...] = (0.0, 0.2, 0.4, 0.6, 0.8)
SEAMS: Tuple[str, ...] = ("2025-06-30", "2026-01-01")
CUT_FACTOR = 0.5             # «вес ×0,5» — дословно #192
EDGE_PP = 0.50               # п.п. APY, которые обязаны быть сверх КАЖДОГО контроля
RWA_APY = 3.4 / 100.0        # чистый пол реестра, годовых
MIN_FIRE_SECOND = 0.05       # ВТОРОЕ правило выбора (см. ниже) — «точка обязана срабатывать»

# исходы сигнала на день — ЧЕТЫРЕ, и они различимы (инв. #17)
SIG_SHORT = "window_shorter_than_L"
SIG_NO_CORR = "no_definable_pair"
SIG_NO_CUT = "nothing_above_rho"
SIG_ACTIVE = "active"


# ── корреляция с ТРЕТЬИМ исходом ────────────────────────────────────────────────────────
def pearson_or_none(a: Sequence[float], b: Sequence[float]) -> Optional[float]:
    """Пирсон двух рядов либо None, когда корреляция НЕ ОПРЕДЕЛЕНА.

    `edge_real_panel_ensemble._pearson` на постоянном ряде возвращает 0.0 — для этой записи
    это была бы ровно подмена «не измерено» нулём: «не коррелирует» и «ряд не двигался»
    стали бы неразличимы, а на панели #174/#175 замороженных книг половина. Поэтому здесь
    СВОЯ дверь с третьим исходом, а не вызов соседней.
    """
    n = min(len(a), len(b))
    if n < 3:
        return None
    a, b = list(a[:n]), list(b[:n])
    ma, mb = sum(a) / n, sum(b) / n
    va = sum((x - ma) ** 2 for x in a)
    vb = sum((x - mb) ** 2 for x in b)
    if va <= 0.0 or vb <= 0.0:
        return None                      # постоянный ряд — пары НЕТ, а не «корреляция 0»
    cov = sum((a[i] - ma) * (b[i] - mb) for i in range(n))
    r = cov / math.sqrt(va * vb)
    # Зажим в [-1, 1]: у двух почти одинаковых рядов эта формула отдаёт 1.0000000000000002,
    # и порог ρ = 1,0 оказывался ПЕРЕЙДЕН ошибкой округления. Значение больше единицы
    # корреляцией не является ни при каком замере — это арифметика, а не наблюдение.
    return max(-1.0, min(1.0, r))


def mean_pair_corr(rets: Dict[str, List[float]], books: Sequence[str], b: str,
                   lo: int, hi: int) -> Optional[float]:
    """Средняя ОПРЕДЕЛЁННАЯ парная корреляция книги b с остальными по окну [lo, hi)."""
    vals = [pearson_or_none(rets[b][lo:hi], rets[o][lo:hi]) for o in books if o != b]
    defined = [v for v in vals if v is not None]
    if not defined:
        return None
    return sum(defined) / len(defined)


def definable_pairs(rets: Dict[str, List[float]], books: Sequence[str],
                    lo: int, hi: int) -> Tuple[int, int]:
    """(пар с ОПРЕДЕЛЁННОЙ корреляцией, всего пар) в окне — предпосылка заказа."""
    total = ok = 0
    bs = list(books)
    for i in range(len(bs)):
        for j in range(i + 1, len(bs)):
            total += 1
            if pearson_or_none(rets[bs[i]][lo:hi], rets[bs[j]][lo:hi]) is not None:
                ok += 1
    return ok, total


# ── путь весов CCF ──────────────────────────────────────────────────────────────────────
def ccf_weights(rets: Dict[str, List[float]], books: Sequence[str], L: int, rho: float,
                ) -> Tuple[List[Dict[str, float]], List[str]]:
    """Путь весов CCF и исход сигнала по дням. Окно СТРОГО до дня i (причинность)."""
    n = len(books)
    if n < 2:
        raise ValueError("CCF не определён на вселенной из одной книги")
    days = len(rets[books[0]])
    equal = {b: 1.0 / n for b in books}
    equal["_cash"] = 0.0
    path: List[Dict[str, float]] = []
    state: List[str] = []
    for i in range(days):
        if i < L:
            path.append(dict(equal)); state.append(SIG_SHORT); continue
        corr = {b: mean_pair_corr(rets, books, b, i - L, i) for b in books}
        if all(v is None for v in corr.values()):
            path.append(dict(equal)); state.append(SIG_NO_CORR); continue
        cut = [b for b in books if corr[b] is not None and corr[b] > rho]
        if not cut:
            path.append(dict(equal)); state.append(SIG_NO_CUT); continue
        w = {b: (CUT_FACTOR / n if b in cut else 1.0 / n) for b in books}
        w["_cash"] = 1.0 - sum(w[b] for b in books)
        path.append(w); state.append(SIG_ACTIVE)
    return path, state


def equal_path(books: Sequence[str], days: int) -> List[Dict[str, float]]:
    n = len(books)
    w = {b: 1.0 / n for b in books}
    w["_cash"] = 0.0
    return [dict(w) for _ in range(days)]


def static_twin(path: Sequence[Dict[str, float]], books: Sequence[str],
                lo: int, hi: int, days: int) -> List[Dict[str, float]]:
    """Постоянные веса = РЕАЛИЗОВАННЫЕ средние веса CCF на [lo, hi), включая кэш."""
    if hi <= lo:
        raise ValueError("пустое окно — средние веса НЕ ИЗМЕРЕНЫ")
    keys = list(books) + ["_cash"]
    mw = {k: sum(path[i].get(k, 0.0) for i in range(lo, hi)) / (hi - lo) for k in keys}
    return [dict(mw) for _ in range(days)]


# ── выбор на TRAIN ──────────────────────────────────────────────────────────────────────
def select_on_train(rets: Dict[str, List[float]], books: Sequence[str], idx: int, days: int,
                    *, min_fire: float = 0.0) -> Dict[str, object]:
    """(L, ρ) по правилу, объявленному ДО чисел. Третий исход — «ограничение пусто» — ПЕЧАТАЕТСЯ.

    `min_fire` — минимальная доля дней TRAIN, в которые сигнал обязан СРАБАТЫВАТЬ, чтобы
    точка считалась конфигурацией МЕХАНИЗМА. Умолчание 0,0 — это ОБЪЯВЛЕННОЕ ДО ЧИСЕЛ
    правило записи #193, и оно не трогается ни одним знаком.

    ⚠️ Зачем вход вообще появился (находка батареи, а не замысел). При `min_fire = 0`
    ветка «ни одна точка не удержала хвост EW» НЕДОСТИЖИМА ПО ПОСТРОЕНИЮ: точка с высоким
    ρ, которая не срабатывает НИ РАЗУ, тождественна равному весу, её maxDD РАВНА maxDD EW,
    и ограничение «не хуже EW» она удерживает ВСЕГДА. То есть объявленное правило выбирает
    «CCF, которого нет», а третий исход остаётся украшением. Это ровно тот класс, который
    батарея и обязана находить: ветка есть, достижимости у неё нет.
    """
    ew_tr = run_weights(rets, books, equal_path(books, days), 0, idx)
    grid: List[Dict[str, object]] = []
    for L in L_GRID:
        for rho in RHO_GRID:
            path, state = ccf_weights(rets, books, L, rho)
            r = run_weights(rets, books, path, 0, idx)
            grid.append({"L": L, "rho": rho, "apy": r["apy"], "maxdd": r["maxdd"],
                         "active_share": state[:idx].count(SIG_ACTIVE) / max(1, idx)})
    firing = [g for g in grid if g["active_share"] >= min_fire]
    if not firing:
        return {"L": None, "rho": None, "constrained": False, "firing_points": 0,
                "min_fire": min_fire,
                "why": f"НИ ОДНА точка сетки не срабатывала на {min_fire * 100:.0f}% дней TRAIN "
                       f"— механизм на этой вселенной ВЫКЛЮЧЕН, выбирать нечего",
                "ew_train": ew_tr, "grid": grid}
    eligible = [g for g in firing if g["maxdd"] <= ew_tr["maxdd"] + 1e-12]
    constrained = bool(eligible)
    pool = eligible if eligible else firing
    best = max(pool, key=lambda g: (g["apy"], -g["L"], -g["rho"]))
    return {"L": best["L"], "rho": best["rho"], "constrained": constrained,
            "firing_points": len(firing), "min_fire": min_fire,
            "why": ("максимум TRAIN APY при maxDD не хуже EW" if constrained else
                    "НИ ОДНА срабатывающая точка не удержала maxDD EW — выбор БЕЗ ограничения"),
            "ew_train": ew_tr, "grid": grid}


# ── ДИАГНОСТИКА задним числом (НЕ результат) ────────────────────────────────────────────
def test_grid_hindsight(rets: Dict[str, List[float]], books: Sequence[str], idx: int,
                        days: int) -> List[Dict[str, object]]:
    """Вся сетка, посчитанная НА TEST. Это ЗАДНИМ ЧИСЛОМ и результатом НЕ является.

    Нужна она ради ОДНОГО вопроса, который вердикт сам по себе не различает: «выбор на TRAIN
    промахнулся» и «в механизме нет ничего» дают ОДИН и тот же отрицательный вердикт, а
    лечатся по-разному. Если лучшая точка TEST тоже не бьёт EW — пуст механизм; если бьёт —
    промахнулся выбор, и это другая находка. Любое число отсюда помечается [hindsight].
    """
    out: List[Dict[str, object]] = []
    for L in L_GRID:
        for rho in RHO_GRID:
            path, state = ccf_weights(rets, books, L, rho)
            r = run_weights(rets, books, path, idx, days)
            st = state[idx:days]
            out.append({"L": L, "rho": rho, "apy": r["apy"], "maxdd": r["maxdd"],
                        "turnover_yr": r["turnover_yr"],
                        "active_share": st.count(SIG_ACTIVE) / max(1, len(st))})
    return out


# ── вердикт одной клетки ────────────────────────────────────────────────────────────────
def judge_cell(ccf: Dict[str, object], ew: Dict[str, object], twin: Dict[str, object],
               ) -> Dict[str, object]:
    d_ew = (ccf["apy"] - ew["apy"]) * 100.0
    d_twin = (ccf["apy"] - twin["apy"]) * 100.0
    d_rwa = (ccf["apy"] - RWA_APY) * 100.0
    order_ok = d_ew >= EDGE_PP and ccf["maxdd"] <= ew["maxdd"] + 1e-12
    timing_ok = d_twin >= EDGE_PP and ccf["maxdd"] <= twin["maxdd"] + 1e-12
    return {"d_apy_vs_ew_pp": d_ew, "d_apy_vs_twin_pp": d_twin, "d_apy_vs_rwa_pp": d_rwa,
            "order_ok": order_ok, "timing_ok": timing_ok, "beats_rwa": d_rwa > 0.0,
            "cell_ok": order_ok and timing_ok and d_rwa > 0.0}


def overall_verdict(cells: Sequence[Dict[str, object]]) -> str:
    if not cells:
        return "UNMEASURED"
    if all(c["cell_ok"] for c in cells):
        return "POSITIVE"
    if all(c["order_ok"] for c in cells):
        return "TILT_ONLY"      # приёмка к EW пройдена, но не контролем двойника / не выше RWA
    return "NEGATIVE"


# ── прогон ──────────────────────────────────────────────────────────────────────────────
def run(panel_dir: Path, *, verbose: bool = True, seams: Sequence[str] = SEAMS,
        min_side: int = 120) -> Dict[str, object]:
    axis, rets, books_all = plb_load(panel_dir)
    days = len(axis)
    say = print if verbose else (lambda *a, **k: None)
    report: Dict[str, object] = {
        "panel_dir": str(panel_dir), "axis_from": axis[0], "axis_to": axis[-1],
        "axis_days": days, "books_all": list(books_all),
        "entry_toll_pct": ENTRY_TOLL * 100, "rwa_apy_pct": RWA_APY * 100,
        "seams_declared": list(seams), "cells": [],
    }
    say(f"ось {axis[0]} … {axis[-1]} · {days} дн. · книг {len(books_all)}")

    for seam in seams:
        idx = require_straddle(axis, seam, min_side=min_side)
        census = book_census(axis, rets, books_all, idx)
        universes = {
            "U_all": list(books_all),
            "U_mature": [b for b in books_all if census[b]["mature"]],
            "U_moved": [b for b in books_all if census[b]["moved"] > 0],
        }
        # ДИАГНОСТИЧЕСКАЯ вселенная, в вердикт НЕ входит и входить не вправе: книги, у которых
        # корреляция ОПРЕДЕЛЕНА в самом окне TEST. Отбор по будущему — заглядывание вперёд, и
        # оно НАЗВАНО. Вопрос у неё один и он не про доходность: у книги с НЕОПРЕДЕЛЁННОЙ
        # корреляцией условие «c > ρ» ложно ВСЕГДА, то есть замороженная книга не режется
        # НИКОГДА и получает перевес ПО ПОСТРОЕНИЮ. Если преимущество ρ=0 живёт здесь — это
        # артефакт подавленной марки (#174/#191), а не корреляционный эдж.
        diag = [b for b in books_all
                if mean_pair_corr(rets, books_all, b, idx, days) is not None]
        ok_tr, tot_tr = definable_pairs(rets, books_all, 0, idx)
        ok_te, tot_te = definable_pairs(rets, books_all, idx, days)
        say(f"\n═══ шов {seam} · TRAIN {idx} дн. · TEST {days - idx} дн.")
        say(f"  ПРЕДПОСЫЛКА: пар с определённой корреляцией TRAIN {ok_tr}/{tot_tr} · "
            f"TEST {ok_te}/{tot_te}")
        for b in sorted(books_all):
            c = census[b]
            say(f"    {b:22s} двигалась {c['moved']:4d}/{c['n']} дн. · "
                f"maxDD TRAIN {c['maxdd'] * 100:6.2f}% · зрелая {c['mature']}")
        report.setdefault("premise", {})[seam] = {
            "definable_pairs_train": [ok_tr, tot_tr],
            "definable_pairs_test": [ok_te, tot_te],
            "census": {b: census[b] for b in books_all},
        }

        if len(diag) >= 2:
            universes["D_corr_live_test"] = diag
        for uname, uni in universes.items():
            if len(uni) < 2:
                say(f"\n[{seam}] {uname}: книг {len(uni)} — НЕ ИЗМЕРЕНО (нечего взвешивать)")
                report["cells"].append({"seam": seam, "universe": uname, "unmeasured": True,
                                        "why": f"книг {len(uni)} < 2"})
                continue
            sel = select_on_train(rets, uni, idx, days)
            L, rho = sel["L"], sel["rho"]
            path, state = ccf_weights(rets, uni, L, rho)
            r_ccf = run_weights(rets, uni, path, idx, days)
            r_ew = run_weights(rets, uni, equal_path(uni, days), idx, days)
            r_twin = run_weights(rets, uni, static_twin(path, uni, idx, days, days), idx, days)
            cell = judge_cell(r_ccf, r_ew, r_twin)
            test_states = state[idx:days]
            corr_tr = {b: mean_pair_corr(rets, uni, b, 0, idx) for b in uni}
            corr_te = {b: mean_pair_corr(rets, uni, b, idx, days) for b in uni}
            both = [b for b in uni if corr_tr[b] is not None and corr_te[b] is not None]
            rank_kept = (sum(1 for b in both if (corr_tr[b] > rho) == (corr_te[b] > rho)),
                         len(both)) if both else None
            # ВТОРОЕ правило выбора, введённое ПОСЛЕ того, как первое выродилось (находка
            # батареи, см. докстринг `select_on_train`): точка, чей сигнал на TRAIN не
            # срабатывает хотя бы в 5 % дней, конфигурацией МЕХАНИЗМА не является — это
            # равный вес под чужим именем. Вердикт записи выносится по ПЕРВОМУ, объявленному
            # до чисел, правилу; второе печатается рядом и названо вторым.
            sel2 = select_on_train(rets, uni, idx, days, min_fire=MIN_FIRE_SECOND)
            if sel2["L"] is None:
                cell_f = {"unmeasured": True, "why": sel2["why"]}
            else:
                p2, st2 = ccf_weights(rets, uni, sel2["L"], sel2["rho"])
                r2 = run_weights(rets, uni, p2, idx, days)
                t2 = run_weights(rets, uni, static_twin(p2, uni, idx, days, days), idx, days)
                cell_f = judge_cell(r2, r_ew, t2)
                cell_f.update({"L": sel2["L"], "rho": sel2["rho"], "ccf": r2, "twin": t2,
                               "constrained": sel2["constrained"], "why": sel2["why"],
                               "active_share": st2[idx:days].count(SIG_ACTIVE) / (days - idx)})
            cell.update({
                "firing_rule": cell_f,
                "seam": seam, "universe": uname, "books": list(uni), "L": L, "rho": rho,
                "selection": {k: sel[k] for k in ("constrained", "why")},
                "train_grid": sel["grid"], "ew_train": sel["ew_train"],
                "ccf": r_ccf, "ew": r_ew, "twin": r_twin,
                "state_share": {s: test_states.count(s) / len(test_states)
                                for s in (SIG_SHORT, SIG_NO_CORR, SIG_NO_CUT, SIG_ACTIVE)},
                "corr_train": corr_tr, "corr_test": corr_te, "side_kept": rank_kept,
            })
            hind = test_grid_hindsight(rets, uni, idx, days)
            fired = [g for g in hind if g["active_share"] > 0.0]
            best_h = max(hind, key=lambda g: g["apy"])
            # РЕШАЮЩИЙ контроль для лучшей точки ЗАДНИМ ЧИСЛОМ: её собственный статический
            # двойник. Точка, которая не обгоняет свой двойник, несёт РАЗБАВЛЕНИЕ (постоянная
            # половина веса + кэш), а не выбор момента, — и «лучшая задним числом» тогда
            # означает «меньшая экспозиция», а не информацию (урок #184).
            bh_path, _ = ccf_weights(rets, uni, best_h["L"], best_h["rho"])
            bh_twin = run_weights(rets, uni, static_twin(bh_path, uni, idx, days, days), idx, days)
            best_h = dict(best_h)
            best_h["twin_apy"] = bh_twin["apy"]
            best_h["twin_maxdd"] = bh_twin["maxdd"]
            best_h["d_vs_own_twin_pp"] = (best_h["apy"] - bh_twin["apy"]) * 100.0
            cell["hindsight_grid"] = hind
            cell["hindsight_best"] = best_h
            cell["hindsight_fired_points"] = len(fired)
            report["cells"].append(cell)
            say(f"\n[{seam}] {uname} ({len(uni)}): {', '.join(uni)}")
            say(f"  выбор на TRAIN: L={L} ρ={rho} — {sel['why']}")
            for b in uni:
                say(f"    {b:22s} c̄ TRAIN {corr_tr[b]} · TEST {corr_te[b]}")
            say(f"  сторона порога сохранена TRAIN→TEST: {rank_kept}")
            say(f"  исходы сигнала TEST: {cell['state_share']}")
            for nm, r in (("EW", r_ew), ("CCF", r_ccf), ("twin", r_twin)):
                cal = r["calmar"]
                say(f"  {nm:5s} APY {r['apy'] * 100:7.2f}% · maxDD {r['maxdd'] * 100:6.2f}% · "
                    f"Calmar {f'{cal:.2f}' if cal is not None else 'НЕ ИЗМЕРЕН'} · "
                    f"кэш̄ {r['cash_mean'] * 100:5.1f}% · оборот/г {r['turnover_yr']:.2f}")
            say(f"  ΔAPY к EW {cell['d_apy_vs_ew_pp']:+.2f} пп · к двойнику "
                f"{cell['d_apy_vs_twin_pp']:+.2f} пп · к RWA {cell['d_apy_vs_rwa_pp']:+.2f} пп")
            say(f"  заказ {cell['order_ok']} · момент {cell['timing_ok']} · "
                f"выше RWA {cell['beats_rwa']} ⇒ клетка {cell['cell_ok']}")
            say(f"  [hindsight] точек сетки, где сигнал вообще СРАБАТЫВАЛ на TEST: "
                f"{len(fired)}/{len(hind)}")
            for g in sorted(hind, key=lambda x: -x["apy"])[:3]:
                say(f"    [hindsight] L={g['L']:2d} ρ={g['rho']:.1f} APY {g['apy'] * 100:7.2f}% · "
                    f"maxDD {g['maxdd'] * 100:6.2f}% · сработал в {g['active_share'] * 100:5.1f}% дней")
            say(f"    [hindsight] лучшая точка TEST бьёт EW на "
                f"{(best_h['apy'] - r_ew['apy']) * 100:+.2f} пп "
                f"(задним числом — НЕ результат)")
            if cell_f.get("unmeasured"):
                say(f"  [2-е правило, срабатывание ≥{MIN_FIRE_SECOND * 100:.0f}%] "
                    f"НЕ ИЗМЕРЕНО: {cell_f['why']}")
            else:
                say(f"  [2-е правило, срабатывание ≥{MIN_FIRE_SECOND * 100:.0f}%] "
                    f"L={cell_f['L']} ρ={cell_f['rho']} ({cell_f['why']}) · "
                    f"APY {cell_f['ccf']['apy'] * 100:.2f}% · maxDD {cell_f['ccf']['maxdd'] * 100:.2f}% · "
                    f"ΔEW {cell_f['d_apy_vs_ew_pp']:+.2f} пп · Δдвойник {cell_f['d_apy_vs_twin_pp']:+.2f} пп · "
                    f"ΔRWA {cell_f['d_apy_vs_rwa_pp']:+.2f} пп · клетка {cell_f['cell_ok']}")
            say(f"    [hindsight] она же против СВОЕГО двойника: "
                f"{best_h['d_vs_own_twin_pp']:+.2f} пп "
                f"(двойник APY {best_h['twin_apy'] * 100:.2f}% · maxDD {best_h['twin_maxdd'] * 100:.2f}%)")

    for c in report["cells"]:
        c["diagnostic"] = c.get("universe") == "D_corr_live_test"
    measured = [c for c in report["cells"]
                if not c.get("unmeasured") and not c["diagnostic"]]
    report["verdict"] = overall_verdict(measured)
    report["verdict_moved"] = overall_verdict([c for c in measured if c["universe"] == "U_moved"])
    fr = [c["firing_rule"] for c in measured if not c["firing_rule"].get("unmeasured")]
    report["verdict_firing_rule"] = overall_verdict(fr) if fr else "UNMEASURED"
    report["firing_rule_unmeasured_cells"] = sum(
        1 for c in measured if c["firing_rule"].get("unmeasured"))
    say(f"\nВЕРДИКТ (объявленное правило, все клетки): {report['verdict']} · "
        f"только U_moved: {report['verdict_moved']}")
    say(f"ВЕРДИКТ (2-е правило «точка обязана срабатывать»): {report['verdict_firing_rule']} "
        f"· клеток НЕ ИЗМЕРЕНО {report['firing_rule_unmeasured_cells']}")
    return report


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="#193 CCF-REAL — корреляционный фильтр на реальной панели")
    ap.add_argument("--panel-dir", required=True, type=Path,
                    help="read-only КОПИЯ data/aggressive_lab (боевая панель не читается)")
    ap.add_argument("--json", type=Path, default=None)
    ap.add_argument("--quiet", action="store_true")
    a = ap.parse_args(list(argv) if argv is not None else None)
    if not a.panel_dir.exists():
        print(f"НЕ ИЗМЕРЕНО: панели {a.panel_dir} нет", file=sys.stderr)
        return 2
    try:
        rep = run(a.panel_dir, verbose=not a.quiet)
    except (RuntimeError, ValueError) as exc:
        print(f"НЕ ИЗМЕРЕНО: {exc}", file=sys.stderr)
        return 2
    if a.json:
        a.json.write_text(json.dumps(rep, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    return 0 if rep["verdict"] in ("POSITIVE", "TILT_ONLY", "NEGATIVE") else 2


if __name__ == "__main__":
    raise SystemExit(main())

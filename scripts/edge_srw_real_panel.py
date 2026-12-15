"""
scripts/edge_srw_real_panel.py — реестр #187 (SRW-REAL).

ИСПОЛНЕНИЕ ЗАКАЗА #186 §6 п.1: «на реальной панели проверить, есть ли асинхронные шоки,
при которых SRScore различается между книгами. Приёмка: средняя SRW-доля наиболее
устойчивой книги ≥ 1,20× EW и ΔAPY ≥ +0,50 пп на обоих швах».

МЕХАНИЗМ (дословно #186, ни один параметр не подобран здесь)
    stress(j)   = EW-доходность вселенной в день j ≤ −T,            T = 0,001
    SRScore_b(i)= среднее r_b по стресс-дням окна [i−L, i),         L = 60 (строго ДО дня i)
    w_b(i)      ∝ max(0, SRScore_b(i) + ε),                         ε = 0,001
    стресс-дней в окне < 5  ⇒ равные веса (исход «мало наблюдений»)
    все max(0, ·) = 0       ⇒ равные веса (исход «устойчивых НЕТ» — ОТДЕЛЬНЫЙ, инв. #17)

ПОРОГИ И ГЕОМЕТРИЯ — ОБЪЯВЛЕНЫ ДО ПЕРВОГО ЧИСЛА
• Панель: `data/aggressive_lab/*/realized_series.jsonl`, ЕДИНСТВЕННОЙ дверью
  `edge_real_panel_ensemble.plb_load`, из read-only КОПИИ (--panel-dir обязателен).
• Швы 2025-06-30 и 2026-01-01 (как #180/#184). Вердикт — по TEST обоих швов.
• Оборот 10 бп на единицу двустороннего оборота; Calmar — только выше пошлины входа 96 бп.
• Две вселенные (урок #184): U_all и U_mature (книги с просадкой TRAIN ≥ пошлины входа).
  На U_all замороженная книга (0 дней вниз) имеет SRScore = 0 > отрицательных соседей и
  получает вес ПО ПОСТРОЕНИЮ — это разбавление «своим кэшем», а не устойчивость к стрессу.
• Приёмка заказа (обе половины, оба шва): доля лучшей книги ≥ 1,20× EW  И  ΔAPY_TEST
  против EW ≥ +0,50 п.п.  Добавлено ДО замера: maxDD не хуже EW.
• КОНТРОЛЬ, решающий вердикт (урок #184, «α-двойник»): СТАТИЧЕСКИЙ двойник — постоянные
  веса, равные РЕАЛИЗОВАННЫМ средним весам SRW на том же окне. Двойник знает средние веса
  окна заранее (фора в его пользу, названа). Если SRW не обгоняет двойника на +0,50 п.п.
  при не худшей maxDD, то выигрыш дал ПОСТОЯННЫЙ ПЕРЕКОС, а не выбор момента.
• Предпосылка заказа меряется ПЕРВОЙ (асинхронность): доля стресс-дней, где хоть одна
  ДВИЖУЩАЯСЯ книга закрылась в плюс; и переносится ли знак SRScore TRAIN → TEST.

ЧЕСТНЫЕ ОГОВОРКИ
  (а) Все числа — [bt] [L1] на advisory-панели; НЕ реализованные результаты.
  (б) Только phase="backtest" (дверь plb_load) — граница ОХВАТА, не замер пустоты forward.
  (в) IS_ADVISORY=True | OUTSIDE_RISKPOLICY=True | RiskPolicy v1.0 не читалась и не менялась.
  (г) spa_core/execution не импортирован; живой трек не открывался; капитал не двигался.
"""
# LLM_FORBIDDEN
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

from edge_real_panel_ensemble import perf, plb_load  # noqa: E402
from edge_xsc_real_panel import (  # noqa: E402
    ENTRY_TOLL, MOVED_EPS, book_census, require_straddle, run_weights,
)

IS_ADVISORY = True
OUTSIDE_RISKPOLICY = True

T_STRESS = 0.001
L_WINDOW = 60
EPSILON = 0.001
MIN_STRESS = 5
SEAMS = ("2025-06-30", "2026-01-01")
TOP_RATIO_MIN = 1.20
EDGE_PP = 0.50

# исходы сигнала на день (три, различимы)
SIG_ACTIVE = "active"
SIG_FEW = "few_stress_days"
SIG_NONE_RESILIENT = "no_resilient_book"


def ew_returns(rets: Dict[str, List[float]], books: Sequence[str]) -> List[float]:
    if not books:
        raise ValueError("пустая вселенная — EW не определён")
    n = len(books)
    return [sum(rets[b][i] for b in books) / n for i in range(len(rets[books[0]]))]


def srw_weights(rets: Dict[str, List[float]], books: Sequence[str], *,
                t_stress: float = T_STRESS, lookback: int = L_WINDOW,
                eps: float = EPSILON, min_stress: int = MIN_STRESS,
                ) -> Tuple[List[Dict[str, float]], List[str]]:
    """Путь весов SRW и исход сигнала по дням. Окно СТРОГО до дня i (причинность)."""
    ew = ew_returns(rets, books)
    n = len(books)
    equal = {b: 1.0 / n for b in books}
    path: List[Dict[str, float]] = []
    state: List[str] = []
    for i in range(len(ew)):
        stress = [j for j in range(max(0, i - lookback), i) if ew[j] <= -t_stress]
        if len(stress) < min_stress:
            path.append(dict(equal)); state.append(SIG_FEW); continue
        raw = {b: max(0.0, sum(rets[b][j] for j in stress) / len(stress) + eps) for b in books}
        total = sum(raw.values())
        if total <= 0.0:
            path.append(dict(equal)); state.append(SIG_NONE_RESILIENT); continue
        path.append({b: raw[b] / total for b in books}); state.append(SIG_ACTIVE)
    return path, state


def mean_weights(path: Sequence[Dict[str, float]], books: Sequence[str],
                 lo: int, hi: int) -> Dict[str, float]:
    if hi <= lo:
        raise ValueError("пустое окно — средние веса НЕ ИЗМЕРЕНЫ")
    return {b: sum(path[i][b] for i in range(lo, hi)) / (hi - lo) for b in books}


def static_twin(path: Sequence[Dict[str, float]], books: Sequence[str],
                lo: int, hi: int) -> List[Dict[str, float]]:
    """Постоянные веса = реализованные средние веса SRW на [lo, hi). Вне окна — те же."""
    mw = mean_weights(path, books, lo, hi)
    return [dict(mw) for _ in range(len(path))]


def asynchrony_census(rets: Dict[str, List[float]], books: Sequence[str],
                      lo: int, hi: int, *, t_stress: float = T_STRESS) -> Dict[str, object]:
    """Предпосылка заказа: бывает ли в стресс-день книга в плюсе, и у кого какой SRScore."""
    ew = ew_returns(rets, books)
    days = [j for j in range(lo, hi) if ew[j] <= -t_stress]
    if not days:
        return {"stress_days": 0, "async_share": None, "score": {b: None for b in books}}
    with_up = sum(1 for j in days if any(rets[b][j] > MOVED_EPS for b in books))
    return {
        "stress_days": len(days),
        "async_share": with_up / len(days),
        "score": {b: sum(rets[b][j] for j in days) / len(days) for b in books},
    }


def least_resilient_on_train(rets: Dict[str, List[float]], books: Sequence[str],
                             idx: int) -> Tuple[str, float]:
    """(книга с наименьшим средним весом SRW на [L, idx), её вес в долях равного). Только TRAIN."""
    if idx - L_WINDOW < 2:
        raise RuntimeError("TRAIN короче окна L — наименее устойчивая книга НЕ ИЗМЕРЕНА")
    path, _ = srw_weights(rets, books)
    mw = mean_weights(path, books, L_WINDOW, idx)
    b = min(sorted(books), key=lambda x: mw[x])
    return b, mw[b] * len(books)


def judge_cell(srw: Dict[str, object], ew: Dict[str, object], twin: Dict[str, object],
               top_ratio: float) -> Dict[str, object]:
    """Вердикт одной клетки (вселенная × шов) на TEST. Все половины названы раздельно."""
    d_ew = (srw["apy"] - ew["apy"]) * 100.0
    d_twin = (srw["apy"] - twin["apy"]) * 100.0
    return {
        "d_apy_vs_ew_pp": d_ew,
        "d_apy_vs_twin_pp": d_twin,
        "top_ratio": top_ratio,
        "ratio_ok": top_ratio >= TOP_RATIO_MIN,
        "order_ok": top_ratio >= TOP_RATIO_MIN and d_ew >= EDGE_PP and srw["maxdd"] <= ew["maxdd"] + 1e-12,
        "timing_ok": d_twin >= EDGE_PP and srw["maxdd"] <= twin["maxdd"] + 1e-12,
    }


def overall_verdict(cells: Sequence[Dict[str, object]]) -> str:
    """POSITIVE только если КАЖДАЯ клетка прошла И приёмку заказа, И контроль двойника."""
    if not cells:
        return "UNMEASURED"
    if all(c["order_ok"] and c["timing_ok"] for c in cells):
        return "POSITIVE"
    if all(c["order_ok"] for c in cells):
        return "TILT_ONLY"   # приёмка заказа пройдена постоянным перекосом, выбора момента нет
    return "NEGATIVE"


def run(panel_dir: Path, *, verbose: bool = True) -> Dict[str, object]:
    axis, rets, books = plb_load(panel_dir)
    n = len(axis)
    report: Dict[str, object] = {"axis": [axis[0], axis[-1], n], "books": list(books), "cells": []}
    say = print if verbose else (lambda *a, **k: None)
    say(f"ось {axis[0]} … {axis[-1]} · {n} дн. · книг {len(books)}")
    for seam in SEAMS:
        idx = require_straddle(axis, seam)
        census = book_census(axis, rets, books, idx)
        universes = {
            "U_all": list(books),
            "U_mature": [b for b in books if census[b]["mature"]],
        }
        # Третья вселенная — ПРИЧИННАЯ и БЕЗ ПОРОГА: исключена ОДНА книга, которой SRW на TRAIN
        # дал наименьший средний вес. Отвечает на вопрос «остаётся ли сигнал, когда главного
        # проигравшего стресс-дней уже нет». (Первая редакция брала порог «w̄ < 1 % от равного»
        # и не исключила НИКОГО: у eth_directional w̄ = 0,05…0,07× равного при нулевом весе в
        # 92–94 % дней TRAIN. Порог, выбранный после первого числа, заменён правилом без числа.)
        least, least_ratio = least_resilient_on_train(rets, list(books), idx)
        universes["U_ex_least"] = [b for b in books if b != least]
        say(f"\n[{seam}] наименее устойчивая по TRAIN: {least} (w̄ = {least_ratio:.3f}× равного)")
        for uname, uni in universes.items():
            if len(uni) < 2:
                say(f"\n[{seam}] {uname}: книг {len(uni)} — НЕ ИЗМЕРЕНО (нечего взвешивать)")
                report["cells"].append({"seam": seam, "universe": uname, "unmeasured": True,
                                        "why": f"книг {len(uni)} < 2"})
                continue
            path, state = srw_weights(rets, uni)
            ew_path = [{b: 1.0 / len(uni) for b in uni} for _ in range(n)]
            twin_path = static_twin(path, uni, idx, n)
            r_srw = run_weights(rets, uni, path, idx, n)
            r_ew = run_weights(rets, uni, ew_path, idx, n)
            r_twin = run_weights(rets, uni, twin_path, idx, n)
            mw = mean_weights(path, uni, idx, n)
            top = max(mw, key=mw.get)
            top_ratio = mw[top] * len(uni)
            cell = judge_cell(r_srw, r_ew, r_twin, top_ratio)
            tr = asynchrony_census(rets, uni, 0, idx)
            te = asynchrony_census(rets, uni, idx, n)
            sign_kept = None
            if tr["stress_days"] and te["stress_days"]:
                moving = [b for b in uni if abs(tr["score"][b]) > MOVED_EPS or abs(te["score"][b]) > MOVED_EPS]
                sign_kept = (sum(1 for b in moving if (tr["score"][b] > 0) == (te["score"][b] > 0)), len(moving))
            test_states = state[idx:n]
            cell.update({
                "seam": seam, "universe": uname, "books": uni, "top_book": top,
                "srw": r_srw, "ew": r_ew, "twin": r_twin, "mean_w": mw,
                "state_share": {s: test_states.count(s) / len(test_states)
                                for s in (SIG_ACTIVE, SIG_FEW, SIG_NONE_RESILIENT)},
                "async_train": tr, "async_test": te, "sign_kept": sign_kept,
            })
            report["cells"].append(cell)
            say(f"\n[{seam}] {uname} ({len(uni)}): {', '.join(uni)}")
            say(f"  стресс-дней TRAIN {tr['stress_days']} · TEST {te['stress_days']} · "
                f"доля с книгой в плюсе TRAIN {tr['async_share']} · TEST {te['async_share']}")
            for b in uni:
                say(f"    {b:22s} SRScore TRAIN {tr['score'][b]} · TEST {te['score'][b]} · w̄ {mw[b]:.3f}")
            say(f"  знак SRScore сохранён TRAIN→TEST: {sign_kept}")
            say(f"  исходы сигнала TEST: {cell['state_share']}")
            for nm, r in (("EW", r_ew), ("SRW", r_srw), ("twin", r_twin)):
                say(f"  {nm:5s} APY {r['apy'] * 100:7.2f}% · maxDD {r['maxdd'] * 100:6.2f}% · "
                    f"Calmar {r['calmar'] if r['calmar'] is not None else 'НЕ ИЗМЕРЕН'} · оборот/г {r['turnover_yr']:.2f}")
            say(f"  лучшая книга {top} = {top_ratio:.2f}× EW · ΔAPY к EW {cell['d_apy_vs_ew_pp']:+.2f} пп · "
                f"к двойнику {cell['d_apy_vs_twin_pp']:+.2f} пп · заказ {cell['order_ok']} · момент {cell['timing_ok']}")
    measured = [c for c in report["cells"] if not c.get("unmeasured")]
    report["verdict"] = overall_verdict(measured)
    report["verdict_mature"] = overall_verdict([c for c in measured if c["universe"] == "U_mature"])
    say(f"\nВЕРДИКТ (все клетки): {report['verdict']} · только U_mature: {report['verdict_mature']}")
    return report


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="#187 SRW-REAL — SRW (#186) на реальной панели")
    ap.add_argument("--panel-dir", required=True, type=Path,
                    help="read-only КОПИЯ data/aggressive_lab (прод-data/ не открывать)")
    ap.add_argument("--json", type=Path, default=None)
    a = ap.parse_args(argv)
    if not a.panel_dir.is_dir():
        print(f"НЕ ИЗМЕРЕНО: каталог панели не найден: {a.panel_dir}", file=sys.stderr)
        return 2
    try:
        rep = run(a.panel_dir)
    except RuntimeError as e:
        print(f"НЕ ИЗМЕРЕНО: {e}", file=sys.stderr)
        return 2
    if a.json:
        a.json.write_text(json.dumps(rep, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

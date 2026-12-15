#!/usr/bin/env python3
"""
scripts/edge_fsc_forward_stress.py — реестр #188 (FSC, Forward Stress Census).

ИСПОЛНЕНИЕ ЗАКАЗА #187 §6 п.2 ДОСЛОВНО:
  «мерить не веса, а ПАНЕЛЬ — нужен хотя бы второй независимо движущийся риск-фактор.
   Кандидат: forward-блок (phase="forward") тех же книг — сколько в нём стресс-дней БЕЗ
   eth_directional. Приёмка: ≥ 30 таких дней на окне; меньше ⇒ ось «стресс-устойчивость»
   закрыта для этой панели до появления данных, и это будет честный ноль.»

ЧТО ЭТО ЗА ВОПРОС И ПОЧЕМУ ОН НЕ ПРО СТРАТЕГИЮ
  #187 показал: на backtest-блоке 95–100 % «стресс-дней» TEST — это дни, когда упала ОДНА
  направленная книга `eth_directional`. Правило «меньше веса тому, кто падает в стресс»
  там вырождается в её исключение (#145 EDX другим прибором). Вопрос заказа — не «работает
  ли SRW», а ЕСТЬ ЛИ У ПАНЕЛИ ВТОРОЙ независимо движущийся риск-фактор. Это ПЕРЕПИСЬ, и её
  честный исход — число, а не «эдж найден».

ПОРОГИ И ГЕОМЕТРИЯ — ОБЪЯВЛЕНЫ ДО ПЕРВОГО ЧИСЛА
• Окно: phase="forward" блок тех же книг `data/aggressive_lab/*/realized_series.jsonl`,
  из read-only КОПИИ (--panel-dir обязателен).
• Стресс-день вселенной U в день j  ⟺  EW-доходность U в день j ≤ −T, T = 0,001
  (дословно #186/#187; T здесь НЕ подбирается — иначе число перестанет быть сравнимым).
• Вселенные: U_all (все книги блока) и U_ex_eth (без `eth_directional`).
• ОТВЕТ ЗАКАЗА = число стресс-дней U_ex_eth на окне. Приёмка ≥ 30 (порог заказа #187).
• MIN_WINDOW = 120 дней: «≥ 30 дней» — АБСОЛЮТНЫЙ счёт, и на окне в 40 дней он отвечал бы
  на другой вопрос. Окно короче ⇒ НЕ ИЗМЕРЕНО, а не «мало».

ДВЕРИ — ЕДИНСТВЕННЫЕ, СВОИХ КОПИЙ НЕТ (иначе число несравнимо с #187 ПО ПОСТРОЕНИЮ)
  forward-панель  `edge_forward_phase_transfer.load_forward_panel`      (#125 FPT)
  общая ось       `edge_real_panel_ensemble.common_axis`
  стресс-день     `edge_srw_real_panel.asynchrony_census` / `ew_returns` / `T_STRESS`  (#186/#187)
  зрелость книги  `edge_xsc_real_panel.book_census` / `MOVED_EPS`
  метрики         `edge_real_panel_ensemble.perf`

ТРЕТЬИ ИСХОДЫ (инв. #17) — НИ ОДИН не выдаётся за ноль; код возврата 2
  • forward-блок не читается или книг < 2;
  • окно короче MIN_WINDOW;
  • `eth_directional` отсутствует в блоке (тогда «без неё» — не вычитание, а вся панель);
  • разрыв марки > JUMP_REFUSE ВНУТРИ блока. Дверь #125 этой проверки не несёт (она есть
    только у backtest-двери), поэтому вопрос задаётся ЗДЕСЬ ОТДЕЛЬНО, а не предполагается.

ДИАГНОСТИКА — ПЕЧАТАЕТСЯ, ВЕРДИКТА НЕ РЕШАЕТ
  1. население окна: сколько книг вообще ДВИГАЕТСЯ и у скольких есть хоть один день вниз;
  2. круговая проверка (урок #187): leave-one-out по КАЖДОЙ книге. Если и в forward ось
     стресса есть ось ОДНОЙ книги, то после исключения худшей остаётся < порога;
  3. кандидат-хедж: средняя доходность каждой книги по стресс-дням U_ex_eth (знак и размер);
  4. тот же счёт на backtest-блоке — чтобы forward-число читалось против известной базы.

ЧЕСТНЫЕ ОГОВОРКИ
  (а) Все числа — [bt]/[fwd] [L1] на advisory-панели; НЕ реализованные результаты.
  (б) forward-блок произведён живым paper-циклом, backtest-блок — генератором; они НЕ
      склеиваются (шов — разрыв учёта, #125), и числа двух блоков сравниваются как
      ДВА РАЗНЫХ окна, а не как одна серия.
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
for _p in (str(ROOT), str(ROOT / "scripts")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from edge_real_panel_ensemble import JUMP_REFUSE, _equity_points, _read_rows, common_axis, perf  # noqa: E402
from edge_forward_phase_transfer import forward_block, load_forward_panel  # noqa: E402
from edge_srw_real_panel import T_STRESS, asynchrony_census, ew_returns  # noqa: E402
from edge_xsc_real_panel import MOVED_EPS, book_census  # noqa: E402
from edge_frozen_mark_provenance import mark_source_census  # noqa: E402  (#154 — ЕДИНСТВЕННАЯ дверь)

IS_ADVISORY = True
OUTSIDE_RISKPOLICY = True

#: порог заказа #187 §6 п.2 — здесь НЕ подбирается
ORDER_MIN_STRESS_DAYS = 30
#: окно короче этого делает абсолютный счёт «≥30» ответом на другой вопрос
MIN_WINDOW = 120
#: книга, вокруг которой построен заказ (#145/#187)
ETH_BOOK = "eth_directional"

UNMEASURED = "UNMEASURED"
AXIS_OPEN = "AXIS_OPEN"      # стресс-дней без eth ≥ порога — ось жива, можно мерить дальше
AXIS_CLOSED = "AXIS_CLOSED"  # честный ноль заказа: данных нет, ось закрыта


class Unmeasured(RuntimeError):
    """Третий исход. Поднимается вместо возврата числа, которого никто не наблюдал."""


def jump_census(panel_dir: Path) -> Dict[str, List[Tuple[str, float]]]:
    """Разрывы марки ВНУТРИ forward-блока каждой книги (дверь #125 их не проверяет).

    Возврат — {книга: [(дата, ход)]}; пустой список означает ИЗМЕРЕНО и равно нулю,
    отсутствие книги в словаре невозможно: цикл идёт по тем же файлам, что и дверь.
    """
    out: Dict[str, List[Tuple[str, float]]] = {}
    for sub in sorted(panel_dir.glob("*/realized_series.jsonl")):
        dates, eq = _equity_points(forward_block(_read_rows(sub)))
        bad: List[Tuple[str, float]] = []
        for i in range(1, len(dates)):
            r = eq[i] / eq[i - 1] - 1.0
            if abs(r) > JUMP_REFUSE:
                bad.append((dates[i], r))
        out[sub.parent.name] = bad
    return out


def forward_axis(panel_dir: Path) -> Tuple[List[str], Dict[str, List[float]], List[str]]:
    """(ось, {книга: ряд}, книги) по forward-блоку. ЕДИНСТВЕННОЙ дверью #125.

    Отказывает ГРОМКО на каждом из объявленных третьих исходов — ни один не возвращает
    число. Проверка разрывов стои́т ЗДЕСЬ, потому что дверь #125 её не несёт.
    """
    try:
        panel = load_forward_panel(panel_dir)
    except Exception as exc:  # fail-CLOSED: причина называется, число не выдумывается
        raise Unmeasured(f"forward-блок не прочитан дверью #125: {exc}") from exc
    if len(panel) < 2:
        raise Unmeasured(f"книг в forward-блоке {len(panel)} — вселенная из одной книги не судится")
    jumps = {b: j for b, j in jump_census(panel_dir).items() if j and b in panel}
    if jumps:
        raise Unmeasured(
            f"разрыв марки > {JUMP_REFUSE} ВНУТРИ forward-блока: "
            + "; ".join(f"{b} {d} {r * 100:.1f}%" for b, j in sorted(jumps.items()) for d, r in j[:1])
        )
    axis = common_axis(panel)
    if len(axis) < MIN_WINDOW:
        raise Unmeasured(
            f"общая ось forward-блока {len(axis)} дн. < {MIN_WINDOW} — абсолютный порог "
            f"«≥ {ORDER_MIN_STRESS_DAYS} дней» на таком окне отвечал бы на другой вопрос"
        )
    books = sorted(panel)
    if ETH_BOOK not in books:
        raise Unmeasured(
            f"{ETH_BOOK} в forward-блоке отсутствует — «без неё» было бы не вычитанием, "
            f"а всей панелью, и счёт ответил бы на другой вопрос"
        )
    return axis, {b: [panel[b][d] for d in axis] for b in books}, books


def stress_count(rets: Dict[str, List[float]], books: Sequence[str],
                 lo: int, hi: int) -> Dict[str, object]:
    """Перепись стресс-дней вселенной `books` на [lo, hi) — ДВЕРЬ #186/#187, не своя копия."""
    if hi - lo < 2:
        raise Unmeasured(f"окно {hi - lo} дн. — перепись на нём не ответ")
    if not books:
        raise Unmeasured("пустая вселенная — стресс-дней НЕ ИЗМЕРЕНО")
    return dict(asynchrony_census(rets, list(books), lo, hi, t_stress=T_STRESS))


def leave_one_out(rets: Dict[str, List[float]], books: Sequence[str],
                  lo: int, hi: int) -> List[Tuple[str, int]]:
    """[(исключённая книга, стресс-дней у остатка)], отсортировано по возрастанию счёта.

    Урок #187: ось стресса может быть осью ОДНОЙ книги. Если самая влиятельная книга
    уносит счёт ниже порога, «устойчивость к стрессу» снова кругова.
    """
    out: List[Tuple[str, int]] = []
    for b in sorted(books):
        rest = [x for x in books if x != b]
        if len(rest) < 2:
            continue
        out.append((b, int(stress_count(rets, rest, lo, hi)["stress_days"])))
    return sorted(out, key=lambda t: (t[1], t[0]))


def population(rets: Dict[str, List[float]], books: Sequence[str], hi: int) -> Dict[str, dict]:
    """Население окна: кто вообще двигается и у кого есть день вниз (дверь #184/#187)."""
    return book_census([""] * hi, rets, list(books), hi)


def run(panel_dir: Path, *, verbose: bool = True) -> Dict[str, object]:
    say = print if verbose else (lambda *a, **k: None)
    report: Dict[str, object] = {"order": "#187 §6 п.2", "threshold": ORDER_MIN_STRESS_DAYS}
    try:
        axis, rets, books = forward_axis(panel_dir)
    except Unmeasured as exc:
        report.update(verdict=UNMEASURED, why=str(exc))
        say(f"НЕ ИЗМЕРЕНО: {exc}")
        return report

    n = len(axis)
    ex_eth = [b for b in books if b != ETH_BOOK]
    report["axis"] = [axis[0], axis[-1], n]
    report["books"] = list(books)
    say(f"forward-ось {axis[0]} … {axis[-1]} · {n} дн. · книг {len(books)} "
        f"(разрывов внутри блока 0 — ИЗМЕРЕНО)")

    # ── население окна (диагностика, вердикта не решает)
    pop = population(rets, books, n)
    movers = [b for b in books if pop[b]["moved"] > 0]
    downers = [b for b in books if pop[b]["down_days"] > 0]
    report["population"] = {
        "books": len(books), "moved": len(movers), "with_down_day": len(downers),
        "per_book": {b: {k: pop[b][k] for k in ("moved", "down_days", "std", "apy", "maxdd")}
                     for b in books},
    }
    say(f"население окна: двигаются {len(movers)}/{len(books)} · с днём вниз {len(downers)}/{len(books)}")
    say("  " + " · ".join(f"{b}:{pop[b]['down_days']}↓" for b in books))

    # ── ОТВЕТ ЗАКАЗА
    all_c = stress_count(rets, books, 0, n)
    ex_c = stress_count(rets, ex_eth, 0, n)
    n_all, n_ex = int(all_c["stress_days"]), int(ex_c["stress_days"])
    report["stress_days_all"] = n_all
    report["stress_days_ex_eth"] = n_ex
    report["async_share_ex_eth"] = ex_c["async_share"]
    say(f"стресс-дней U_all ({len(books)} кн.)    : {n_all} из {n} ({n_all / n * 100:.1f} %)")
    say(f"стресс-дней U_ex_eth ({len(ex_eth)} кн.) : {n_ex} из {n} ({n_ex / n * 100:.1f} %)"
        f"  ← ОТВЕТ ЗАКАЗА, порог {ORDER_MIN_STRESS_DAYS}")

    # ── круговая проверка (урок #187)
    loo = leave_one_out(rets, books, 0, n)
    report["leave_one_out"] = [{"excluded": b, "stress_days": c} for b, c in loo]
    worst_b, worst_c = loo[0] if loo else (None, None)
    report["loo_worst"] = {"book": worst_b, "stress_days": worst_c}
    say("leave-one-out (кого исключили → стресс-дней у остатка):")
    say("  " + " · ".join(f"−{b}:{c}" for b, c in loo))

    # ── кандидат-хедж на стресс-днях U_ex_eth (диагностика)
    score = {b: (ex_c["score"] or {}).get(b) for b in books}
    report["score_on_ex_eth_stress"] = score
    if n_ex:
        ranked = sorted(books, key=lambda b: -(score[b] if score[b] is not None else -9.0))
        say("средняя доходность книги в стресс-день U_ex_eth (знак — диагностика, не вердикт):")
        for b in ranked:
            v = score[b]
            say(f"  {b:22s} {'НЕ ИЗМЕРЕНО' if v is None else f'{v * 100:+.4f} %'}")

    # ── «откроет ли ось ОЖИДАНИЕ» — ОТДЕЛЬНЫЙ вопрос, и дверь к нему чужая (#154)
    #   Заказ #187 написал «закрыта … ДО ПОЯВЛЕНИЯ ДАННЫХ». Появятся ли они — НЕ следствие
    #   счёта стресс-дней, и угадывать здесь нельзя ни в одну сторону. Спрашиваем
    #   ЕДИНСТВЕННОЙ дверью #154: есть ли в forward-блоке хоть одно НАБЛЮДЕНИЕ дневной марки.
    waiting_helps: Optional[bool]
    try:
        marks = mark_source_census(panel_dir, list(books))
        report["mark_census"] = {"n_read": marks["n_read"], "n_observed": marks["n_observed"],
                                 "observed_books": marks["observed_books"]}
        waiting_helps = marks["n_observed"] > 0
        say(f"наблюдений дневной марки в forward-блоке (дверь #154): "
            f"{marks['n_observed']} из {marks['n_read']} прочитанных")
    except Exception as exc:  # НЕ ноль и НЕ «да» — третий исход у ОТДЕЛЬНОГО вопроса
        report["mark_census"] = {"unmeasured": f"дверь #154 не ответила: {exc}"}
        waiting_helps = None
        say(f"наблюдения дневной марки НЕ ИЗМЕРЕНЫ: {exc}")
    report["waiting_helps"] = waiting_helps

    # ── вердикт заказа
    circular = worst_c is not None and worst_c < ORDER_MIN_STRESS_DAYS
    report["circular"] = circular
    if n_ex >= ORDER_MIN_STRESS_DAYS:
        report["verdict"] = AXIS_OPEN
        report["why"] = (f"стресс-дней без {ETH_BOOK} {n_ex} ≥ {ORDER_MIN_STRESS_DAYS}"
                         + (f"; НО исключение одной книги ({worst_b}) уносит счёт до {worst_c} — "
                            f"ось снова кругова" if circular else ""))
    else:
        n_read = (report.get("mark_census") or {}).get("n_read")
        tail = {True: "; данные ПОЯВЯТСЯ — наблюдение дневной марки в блоке есть",
                False: f"; ОЖИДАНИЕ её не откроет — наблюдений дневной марки в блоке 0 из "
                       f"{n_read} (дверь #154)",
                None: "; откроет ли её ожидание — НЕ ИЗМЕРЕНО"}[waiting_helps]
        report["verdict"] = AXIS_CLOSED
        report["why"] = (f"стресс-дней без {ETH_BOOK} {n_ex} < {ORDER_MIN_STRESS_DAYS} — ось "
                         f"«стресс-устойчивость» ЗАКРЫТА для этой панели" + tail)
    say(f"ВЕРДИКТ ЗАКАЗА: {report['verdict']} — {report['why']}")
    return report


def backtest_baseline(panel_dir: Path, *, verbose: bool = True) -> Dict[str, object]:
    """Тот же счёт на backtest-блоке — база, против которой читается forward-число.

    Отдельная функция и отдельная дверь (`plb_load`): блоки НЕ склеиваются (#125), и число
    здесь — про ДРУГОЕ окно, а не продолжение того же.

    ⚠️ ПОРОГ ЗАКАЗА СЮДА НЕ ПЕРЕНОСИТСЯ, И ЭТО НЕ КОСМЕТИКА. «≥ 30 дней» объявлено заказом
    #187 для forward-окна (131 дн.) и есть АБСОЛЮТНЫЙ счёт: 30 из 131 — это 22,9 %, 30 из
    852 — 3,5 %. Приложить его к другому окну значило бы ответить на другой вопрос под тем же
    именем (ровно класс «зелёный ответ сторожа на СВОЙ вопрос»). Поэтому здесь печатается и
    счёт, и ДОЛЯ, а поле `order_verdict` отсутствует намеренно: приёмку заказа решает ТОЛЬКО
    forward-окно, а эти числа — диагностика.
    """
    say = print if verbose else (lambda *a, **k: None)
    from edge_real_panel_ensemble import plb_load  # локально: backtest — другая дверь
    try:
        axis, rets, books = plb_load(panel_dir)
    except Exception as exc:
        say(f"backtest-база НЕ ИЗМЕРЕНА: {exc}")
        return {"verdict": UNMEASURED, "why": str(exc)}
    n = len(axis)
    ex = [b for b in books if b != ETH_BOOK]
    a = int(stress_count(rets, books, 0, n)["stress_days"])
    e = int(stress_count(rets, ex, 0, n)["stress_days"]) if len(ex) >= 2 else None
    out: Dict[str, object] = {
        "axis": [axis[0], axis[-1], n],
        "stress_days_all": a, "share_all": a / n,
        "stress_days_ex_eth": e, "share_ex_eth": None if e is None else e / n,
    }
    say(f"backtest-база: ось {axis[0]} … {axis[-1]} · {n} дн. · U_all {a} ({a / n * 100:.1f} %) · "
        f"U_ex_eth {'НЕ ИЗМЕРЕНО' if e is None else f'{e} ({e / n * 100:.1f} %)'}")
    if e is not None and len(ex) >= 3:
        loo = leave_one_out(rets, ex, 0, n)
        out["leave_one_out_ex_eth"] = [{"excluded": b, "stress_days": c, "share": c / n}
                                       for b, c in loo]
        out["loo_worst_ex_eth"] = {"book": loo[0][0], "stress_days": loo[0][1],
                                   "share": loo[0][1] / n}
        say("  вторая книга-носитель оси (leave-one-out ВНУТРИ U_ex_eth):")
        say("  " + " · ".join(f"−{b}:{c}" for b, c in loo))
    return out


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="#188 FSC — перепись стресс-дней forward-блока")
    ap.add_argument("--panel-dir", required=True, type=Path,
                    help="read-only КОПИЯ data/aggressive_lab (прод-каталог не читается)")
    ap.add_argument("--json", type=Path, default=None)
    ap.add_argument("--no-baseline", action="store_true")
    ns = ap.parse_args(list(argv) if argv is not None else None)

    rep = run(ns.panel_dir)
    if not ns.no_baseline:
        rep["backtest_baseline"] = backtest_baseline(ns.panel_dir)
    if ns.json:
        ns.json.write_text(json.dumps(rep, ensure_ascii=False, indent=2), encoding="utf-8")
    return 2 if rep.get("verdict") == UNMEASURED else 0


if __name__ == "__main__":
    raise SystemExit(main())

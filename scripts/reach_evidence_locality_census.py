#!/usr/bin/env python3
"""reach_evidence_locality_census.py — население класса «вердикт верен, улика ЧУЖАЯ».

Заказ G1119 п. 4 приказа владельца «Portfolio CIO» назвал класс и честно сказал, что
население его **НЕ ИЗМЕРЕНО и нулём не считается**. Прибор отвечает ровно на этот
вопрос и ни на какой другой.

Предмет
=======
У оси читателя §34 (``spa_core.analytics.daily_report_census``) две половины: точный
рендер ПОДСТРОКОЙ по всему видимому тексту отчёта и привязка к ярлыку пункта со
сверкой равенства (ADR-1159). Первая половина отвечает «такая цифра в тексте есть», а
НЕ «она стои́т у этого пункта». Замер #1306: у ``Break-even`` = 1613.26 вердикт
``True`` даёт рендер «1613», найденный в строке ПУНКТА ``Reason``
(«… payback_too_long:1613.3d …»), — вердикт верен, улика ЧУЖАЯ.

Две оси чтения, и они РАЗНЫЕ
============================
* **локальность улики** — ``own`` (хоть одно вхождение в строке с ярлыком пункта) ·
  ``foreign`` (вхождения есть, своего ни одного) · ``unmeasured`` с названной причиной;
* **посадка рендера в токен** — ``whole`` (улика есть ЦЕЛЬНОЕ напечатанное число) ·
  ``partial`` (улика — ПРЕФИКС чужого числа: «3,82» внутри «3,825») · ``None`` (к
  словесному значению посадка не применима).

Смешать их значило бы выдать одно число за ответ о двух вопросах: улика может стоять в
своей строке и при этом быть префиксом (живой замер: так у двух пунктов из четырёх).

Что прибор НЕ делает
====================
Только ЧИТАЕТ. Порог ``MIN_SIGNIFICANT_DIGITS`` не трогает ни на единицу (инв. #16) и
ПОРЯДОК осей вердикта не меняет (G1119 п. 3): локальность — отдельное чтение, вердикт
доходимости от неё не зависит ни одним полем. Отчёт не отправляет, ленту, дайджест,
очередь событий и витрину не правит (``drain=False``), карточку владельцу не заводит.
Разбор рендеров и числовых токенов ВВЕЗЕН из ``daily_report_census`` — своей копии нет
намеренно: разойдись она с писателем, прибор судил бы о другой мере, чем та, которая
отвечает владельцу (класс «одно имя — один объект», ``.claude/rules/adapters.md``).

Храповика по живому числу у класса НЕТ намеренно
===============================================
Население меряется на ЖИВОМ утреннем отчёте, а он пересобирается каждые сутки из новой
записи ленты: база «только вниз» по такому числу была бы бомбой из
``.claude/rules/deployment.md`` § «Время в тестах» — краснела бы от смены дня, а не от
кода. Класс держат эта перепись (код 1 на находке) и батарея
``spa_core/tests/test_reach_evidence_locality.py``, у которой каждая сцена синтетична и
потому воспроизводима на любой машине в любой день.

Коды возврата
=============
``0`` — находок нет · ``1`` — находки НАЗВАНЫ · ``2`` — НЕ ИЗМЕРЕНО с причиной.
Находки И неизмеренное вместе дают ``1`` и СКАЗАННУЮ нижнюю границу.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import sys
from typing import Any, Dict, List, Optional

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

OK, FINDINGS, UNMEASURED_RC = 0, 1, 2


def parse_now(raw: Optional[str]) -> Optional[dt.datetime]:
    """Момент сборки отчёта — ВХОД, и он переходит границу процесса (ADR-897).

    ``None`` — входа не было, судят стенные часы: это боевой путь и он верен. Пустое и
    неразбираемое значение — ОТКАЗ с причиной, а не молчаливый возврат к календарю:
    подстановка часов вместо названного момента и есть тот дефект, против которого вход
    написан (инв. #17).
    """
    if raw is None:
        return None
    text = str(raw).strip()
    if not text:
        raise ValueError("--now передан пустым: «сейчас» не названо и не отказано")
    try:
        got = dt.datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError(f"--now {text!r} не разобран как ISO-8601: {exc}") from exc
    return got if got.tzinfo else got.replace(tzinfo=dt.timezone.utc)


def measure(data_dir: str, now: Optional[dt.datetime] = None,
            reader: Optional[Any] = None) -> Dict[str, Any]:
    """Перепись класса на ОДНОМ собранном отчёте.

    ``reader`` — сборщик отчёта, ВХОД: по умолчанию живой
    (``daily_report_census.live_report_reader``), сцена батареи подаёт свой. Ворота,
    достижимые только при живом каталоге трека, иначе остались бы дырой покрытия ПО
    ПОСТРОЕНИЮ (урок G1119 п. 5).
    """
    try:
        from spa_core.analytics import daily_report_census as drc
    except Exception as exc:  # noqa: BLE001 — нечем мерить ≠ «класс пуст»
        return {"measured": False,
                "reason": f"дверь daily_report_census не ввезена: {type(exc).__name__}: {exc}"}
    moment = now or dt.datetime.now(dt.timezone.utc)
    read = reader or (lambda d, n: drc.live_report_reader(d, n))
    try:
        headline, details, _data, why = read(data_dir, moment)
    except Exception as exc:  # noqa: BLE001
        return {"measured": False, "reason": f"сборщик отчёта упал: {type(exc).__name__}: {exc}"}
    if why:
        return {"measured": False, "reason": f"отчёт не собран: {why}"}
    text = drc.owner_visible_text("\n".join(x for x in (headline, details) if x))
    if text is None:
        return {"measured": False, "reason": "видимый текст отчёта пуст — улику искать негде"}
    try:
        carriers = drc.load_carriers(data_dir)
        brief, _ = drc.brief_for(carriers.get("records") or [])
        measured = drc.measure_items(carriers, text, brief)
    except Exception as exc:  # noqa: BLE001
        return {"measured": False, "reason": f"пункты §34 не измерены: {type(exc).__name__}: {exc}"}

    rows: List[Dict[str, Any]] = []
    for name, r in measured["items"].items():
        if r.get("report_reach") is not True:
            continue                                   # вердикта «доходит» не было
        rows.append({"item": name, "how": r.get("reach_how"),
                     "token": r.get("reach_token"),
                     "locality": r.get("reach_locality"),
                     "token_fit": r.get("reach_token_fit"),
                     "reported_locality": r.get("reach_reported_locality"),
                     "reported_token_fit": r.get("reach_reported_token_fit"),
                     "locality_reason": r.get("reach_locality_reason")})
    own = [x for x in rows if x["locality"] == drc.EVIDENCE_OWN]
    foreign = [x for x in rows if x["locality"] == drc.EVIDENCE_FOREIGN]
    unmeasured = [x for x in rows if x["locality"] not in (drc.EVIDENCE_OWN, drc.EVIDENCE_FOREIGN)]
    partial = [x for x in rows if x["token_fit"] == "partial"]
    rep_foreign = [x for x in rows if x["reported_locality"] == drc.EVIDENCE_FOREIGN]
    rep_unmeasured = [x for x in rows
                      if x["reported_locality"] not in (drc.EVIDENCE_OWN, drc.EVIDENCE_FOREIGN)]
    rep_partial = [x for x in rows if x["reported_token_fit"] == "partial"]
    return {"measured": True, "data_dir": data_dir, "measured_at": moment.isoformat(),
            "surface": len(rows), "rows": rows,
            "own": [x["item"] for x in own], "foreign": [x["item"] for x in foreign],
            "unmeasured": [x["item"] for x in unmeasured],
            "partial_token_fit": [x["item"] for x in partial],
            "reported_foreign": [x["item"] for x in rep_foreign],
            "reported_unmeasured": [x["item"] for x in rep_unmeasured],
            "reported_partial": [x["item"] for x in rep_partial],
            "lower_bound": len(foreign),
            "upper_bound": len(foreign) + len(unmeasured),
            "reported_lower_bound": len(rep_foreign),
            "reported_upper_bound": len(rep_foreign) + len(rep_unmeasured)}


def _print(doc: Dict[str, Any]) -> None:
    if not doc.get("measured"):
        print(f"НЕ ИЗМЕРЕНО: {doc.get('reason')}")
        return
    print(f"Локальность улики точной оси §34 (каталог {doc['data_dir']}, "
          f"собран {doc['measured_at']}):")
    print(f"  поверхность — пунктов с вердиктом «доходит»: {doc['surface']}")
    print(f"  улика СВОЯ: {len(doc['own'])} · улика ЧУЖАЯ: {len(doc['foreign'])} · "
          f"НЕ ИЗМЕРЕНО: {len(doc['unmeasured'])}")
    print(f"  население класса «вердикт верен, улика ЧУЖАЯ» — ВИЛКА "
          f"{doc['lower_bound']} … {doc['upper_bound']} "
          f"(НЕ ИЗМЕРЕНО нулём не считается, инв. #17)")
    for x in doc["rows"]:
        mark = {"foreign": "🚨 ЧУЖАЯ ", "own": "✅ своя   "}.get(x["locality"], "⬜ НЕ ИЗМ ")
        fit = {"partial": " [ПРЕФИКС чужого числа]", "whole": ""}.get(x["token_fit"], "")
        print(f"    {mark}«{x['item']}» ({x['how']}, улика {x['token']!r}){fit}: "
              f"{x['locality_reason']}")
    print(f"  ВТОРАЯ ось того же класса — улика, которую мера ПЕЧАТАЕТ: своя "
          f"{doc['surface'] - len(doc['reported_foreign']) - len(doc['reported_unmeasured'])} · "
          f"ЧУЖАЯ {len(doc['reported_foreign'])} · НЕ ИЗМЕРЕНО "
          f"{len(doc['reported_unmeasured'])} — ВИЛКА {doc['reported_lower_bound']} … "
          f"{doc['reported_upper_bound']}")
    if doc["reported_foreign"]:
        print(f"    🚨 печатаемая улика ЧУЖАЯ у: {', '.join(doc['reported_foreign'])} — "
              f"вердикт верен, а читатель переписи отослан в чужую строку")
    if doc["reported_partial"]:
        print(f"    🚨 печатаемая улика — ПРЕФИКС чужого числа у: "
              f"{', '.join(doc['reported_partial'])}")
    if doc["partial_token_fit"]:
        print(f"  ОТДЕЛЬНАЯ ось — посадка рендера в токен: ПРЕФИКСОМ чужого числа стои́т "
              f"улика у {len(doc['partial_token_fit'])} пункт(ов): "
              f"{', '.join(doc['partial_token_fit'])}. Это НЕ ошибка вердикта (на "
              f"напечатанной точности число то же), и смешивать её с локальностью нельзя")
    print("— прибор только ЧИТАЕТ: порог значащих цифр и порядок осей вердикта не тронуты —")


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--data-dir", required=True,
                    help="каталог живого data/ прод-дерева: из worktree его нет по построению")
    ap.add_argument("--now", default=None,
                    help="момент сборки отчёта, ISO-8601 (вход; без него — стенные часы)")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    try:
        now = parse_now(args.now)
    except ValueError as exc:
        print(f"НЕ ИЗМЕРЕНО: {exc}", file=sys.stderr)
        return UNMEASURED_RC
    if not os.path.isdir(args.data_dir):
        print(f"НЕ ИЗМЕРЕНО: каталога данных нет: {args.data_dir}", file=sys.stderr)
        return UNMEASURED_RC
    doc = measure(args.data_dir, now)
    if args.json:
        print(json.dumps(doc, ensure_ascii=False, indent=2, default=str))
    else:
        _print(doc)
    if not doc.get("measured"):
        return UNMEASURED_RC
    if (doc["foreign"] or doc["unmeasured"] or doc["reported_foreign"]
            or doc["reported_unmeasured"] or doc["reported_partial"]):
        return FINDINGS
    return OK


if __name__ == "__main__":
    raise SystemExit(main())

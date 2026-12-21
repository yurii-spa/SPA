# -*- coding: utf-8 -*-
"""ЕДИНСТВЕННАЯ дверь к вопросу «отвечает ли ОДИН документ под ОДНИМ именем
ДВУМЯ родами» (ADR-1326 — форма; ADR-1327 — население формы).

Дверь жила внутри `test_one_name_one_kind_in_slo_document.py` и отвечала о
ОДНОМ документе — `data/slo_keepability.json`. ADR-1326 назвал свой предел
вслух: **население формы у ДРУГИХ производителей НЕ ИЗМЕРЕНО**, и нулём это не
считается. Перепись `scripts/one_name_two_kinds_census.py` задаёт тот же вопрос
всем объявленным артефактам конституции — поэтому дверь и переехала сюда:
своя копия у переписи означала бы, что она пускает через себя ровно те формы,
из-за которых понадобилась (урок ADR-1073 п. 3, ADR-1112 п. 5).

## Перечни строк СПРАШИВАЮТСЯ У ДОКУМЕНТА, а не набраны именами

Прежняя редакция `_row_lists` перечисляла ровно два имени — `rows` и
`findings`. Для ОДНОГО документа это было верно, для класса — **ДВА
утверждения вместо вопроса**, и цена ИЗМЕРЕНА (замер #1508 по 167 объявленным
артефактам): именами находится **2** носителя, вопросом к документу — **7**.
Пять из семи несут строки под собственными именами (`protocols`, `controls`,
`components`, `assertions`, `records`) и прошли бы мимо пары имён МОЛЧА — ровно
та форма, против которой написан докстринг самого ADR-1326: «список из трёх был
бы ТРЕМЯ утверждениями, и четвёртый носитель, заведённый завтра, прошёл бы мимо
него молча».

Поэтому перечнем строк здесь считается **любое значение верхнего уровня,
которое есть список и содержит хотя бы один словарь**. Это ВЕРХНЯЯ граница
формы, а не её смысл: дверь судит КОЛЛИЗИЮ ИМЕНИ внутри одного документа, и
для этого вопроса безразлично, зовётся перечень «строками» или «протоколами».

## Чего дверь НЕ видит (объявленный предел)

Перечни ищутся на ОДИН ХОП — только у ключей верхнего уровня. Список словарей,
лежащий внутри вложенного словаря, этой дверью не судится, и **население такой
формы НЕ ИЗМЕРЕНО** (та же граница одного хопа, что у сторожа претензии
`injected-clock`). Дверь не знает и о СМЫСЛЕ рода: имя, под которым оба рода
верны по замыслу, она назовёт предметом — это вопрос к читателю документа, а
не к мерке.
"""
from __future__ import annotations

#: Рода, которыми значение отвечает читателю. Имена — те же слова, которыми о
#: роде говорит перепись `scripts/axis_verdict_reader_census.py`, чтобы находку
#: этой меры можно было прочитать её словарём, а не переводить.
NESTED = "nested"
COLLECTION = "collection"
VERDICT = "verdict"
NUMBER = "number"
#: НЕ род, а его отсутствие. Отдельным значением, а не пустотой (инв. #17).
ABSENT = "absent"


def kind_of(value) -> str:
    """Род ОДНОГО значения. `None` — не род, а отсутствие наблюдения."""
    if value is None:
        return ABSENT
    if isinstance(value, dict):
        return NESTED
    if isinstance(value, (list, tuple)):
        return COLLECTION
    if isinstance(value, str):
        return VERDICT
    if isinstance(value, (bool, int, float)):
        return NUMBER
    return ABSENT


def row_lists(doc) -> list:
    """Все перечни строк документа — СПРОШЕННЫЕ У НЕГО, а не названные именами.

    Перечнем считается значение верхнего уровня, которое есть список и несёт
    хотя бы один словарь. Порядок обхода — порядок ключей документа, то есть
    детерминирован.
    """
    out = []
    for value in doc.values():
        if isinstance(value, list) and any(isinstance(r, dict) for r in value):
            out.extend(r for r in value if isinstance(r, dict))
    return out


def one_name_two_kinds(doc) -> dict:
    """Имена, под которыми ОДИН документ отвечает ДВУМЯ родами.

    Отдаёт три РАЗЛИЧИМЫХ ответа (инв. #17), а не один:
      * ``collisions`` — шапка и строка отвечают РАЗНЫМИ родами (ПРЕДМЕТ);
      * ``agree``      — имя общее, рода СОШЛИСЬ (замер, а не молчание);
      * ``unmeasured`` — хотя бы одна сторона отсутствует либо `None`.
    """
    rows = row_lists(doc)
    header = {k: kind_of(v) for k, v in doc.items()}
    collisions: dict = {}
    agree: dict = {}
    unmeasured: dict = {}
    for name, head_kind in header.items():
        seen = {kind_of(row[name]) for row in rows if name in row}
        if not seen:
            continue                      # имя шапки строкой не используется
        if head_kind == ABSENT or ABSENT in seen:
            unmeasured[name] = {"header": head_kind, "rows": sorted(seen)}
        elif seen != {head_kind}:
            collisions[name] = {"header": head_kind, "rows": sorted(seen)}
        else:
            agree[name] = head_kind
    return {"collisions": collisions, "agree": agree, "unmeasured": unmeasured,
            "rows_seen": len(rows)}

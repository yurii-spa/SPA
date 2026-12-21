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

## ГЛУБИНА — ВХОД, а не константа (ADR-1328)

До `ADR-1328` перечни искались на ОДИН ХОП — только у ключей верхнего уровня, —
и список словарей внутри вложенного словаря этой дверью не судился. Предел был
объявлен вслух и это честно, но **спросить «а за хопом?» было нечем**: предел
жил КОНСТАНТОЙ в теле двери (урок `ADR-1219` — охват переписи обязан быть
ВХОДОМ). Теперь он ВХОД: `one_name_two_kinds(doc, max_depth=N)`.

**Умолчание `DEPTH_ONE_HOP` оставлено прежним НАМЕРЕННО.** Боевой путь не
меняется ни одним вызовом: сторож формы (`test_one_name_one_kind_in_slo_document.py`)
зовёт дверь одним аргументом и обязан отвечать ДОСЛОВНО то же, что отвечал до
правки, — это и есть положительный контроль сохранности (инв. #16: усиление, а
не ослабление).

**Цена предела ИЗМЕРЕНА** (замер #1510, 167 объявленных артефактов конституции,
прод-каталог `data/`):

| глубина | документов-носителей | коллизий (адрес+имя) |
|---|---|---|
| **1** (прежний предел) | **7** | **10** |
| 2 | 9 | 19 |
| 3 | 10 | 21 |
| 6 (насыщение) | **10** | **22** |

Три носителя (`list_identity_census`, `rule_second_copy_census`,
`claim_release_census`) живут ТОЛЬКО за первым хопом и прежней дверью не
судились НИ ОДНИМ вопросом.

## Адрес области — часть находки, а не украшение

За первым хопом ОДНО имя может отвечать по-разному в РАЗНЫХ областях документа,
и «имя `usd`» без адреса перестаёт быть находкой: `capital_evidence_coverage`
несёт его в шапке И в трёх вложенных книгах. Поэтому `by_scope` называет адрес
(`$`, `$.books[0]`, `$.counts.candidate_denominator`) у КАЖДОЙ находки, а
имя-ключевые словари остаются для совместимости и для глубины в один хоп.

## Чего дверь НЕ видит (объявленный предел)

Дверь не знает о СМЫСЛЕ рода: имя, под которым оба рода верны по замыслу, она
назовёт предметом — это вопрос к читателю документа, а не к мерке. И глубина
судит ВЛОЖЕННОСТЬ СЛОВАРЕЙ И СТРОК, а не длину пути в байтах: документ, чья
спорная форма лежит глубже названного предела, остаётся НЕ ИЗМЕРЕННЫМ, и нулём
это не считается — именно поэтому предел стал входом, а не вырос до
бесконечности молча.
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

#: Прежний предел двери — ОДИН ХОП (только ключи верхнего уровня). С ADR-1328
#: он остаётся УМОЛЧАНИЕМ и перестаёт быть константой: глубина есть ВХОД.
DEPTH_ONE_HOP = 1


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


def scopes(doc, max_depth: int = DEPTH_ONE_HOP):
    """Все словари документа до глубины `max_depth` — `(адрес, словарь)`.

    Адрес НАЗЫВАЕТСЯ (`$`, `$.books[0]`, `$.counts.candidate_denominator`), а не
    подразумевается: за первым хопом одно имя отвечает по-разному в РАЗНЫХ
    областях, и находка без адреса перестаёт быть находкой.

    `max_depth=1` отдаёт РОВНО одну область — сам документ, то есть дословно
    прежнее поведение двери (ADR-1326/1327). Порядок обхода — порядок ключей,
    то есть детерминирован.
    """
    yield "$", doc
    if max_depth <= DEPTH_ONE_HOP:
        return
    for key, value in doc.items():
        if isinstance(value, dict):
            for addr, nested in scopes(value, max_depth - 1):
                yield (f"$.{key}" if addr == "$" else f"$.{key}{addr[1:]}"), nested
        elif isinstance(value, list):
            for index, row in enumerate(value):
                if isinstance(row, dict):
                    head = f"$.{key}[{index}]"
                    for addr, nested in scopes(row, max_depth - 1):
                        yield (head if addr == "$" else f"{head}{addr[1:]}"), nested


def one_name_two_kinds(doc, max_depth: int = DEPTH_ONE_HOP) -> dict:
    """Имена, под которыми ОДИН документ отвечает ДВУМЯ родами.

    Отдаёт три РАЗЛИЧИМЫХ ответа (инв. #17), а не один:
      * ``collisions`` — шапка и строка отвечают РАЗНЫМИ родами (ПРЕДМЕТ);
      * ``agree``      — имя общее, рода СОШЛИСЬ (замер, а не молчание);
      * ``unmeasured`` — хотя бы одна сторона отсутствует либо `None`.

    `max_depth` — ВХОД (ADR-1328), а не константа. Умолчание `DEPTH_ONE_HOP`
    оставлено прежним НАМЕРЕННО: зов одним аргументом обязан отвечать дословно
    то же, что отвечал до правки.

    За первым хопом ОДНО имя может быть предметом в одной области и сошедшимся
    в другой. Имя-ключевые словари в этом случае отдают ПРЕДМЕТ (он старше
    согласия — иначе находка утонула бы в соседнем согласии), а полную правду с
    адресами несёт ``by_scope``.
    """
    collisions: dict = {}
    agree: dict = {}
    unmeasured: dict = {}
    by_scope: list = []
    rows_seen = 0
    scopes_seen = 0
    for address, scope in scopes(doc, max_depth):
        scopes_seen += 1
        rows = row_lists(scope)
        rows_seen += len(rows)
        if not rows:
            continue
        for name, head_value in scope.items():
            head_kind = kind_of(head_value)
            seen = {kind_of(row[name]) for row in rows if name in row}
            if not seen:
                continue                  # имя шапки строкой не используется
            found = {"header": head_kind, "rows": sorted(seen)}
            if head_kind == ABSENT or ABSENT in seen:
                verdict = "unmeasured"
                unmeasured.setdefault(name, found)
            elif seen != {head_kind}:
                verdict = "collisions"
                collisions[name] = found
            else:
                verdict = "agree"
                if name not in collisions:
                    agree[name] = head_kind
            by_scope.append({"scope": address, "name": name,
                             "verdict": verdict, **found})
    for name in collisions:               # ПРЕДМЕТ старше согласия (см. докстринг)
        agree.pop(name, None)
        unmeasured.pop(name, None)
    return {"collisions": collisions, "agree": agree, "unmeasured": unmeasured,
            "rows_seen": rows_seen, "scopes_seen": scopes_seen,
            "by_scope": by_scope, "max_depth": max_depth}

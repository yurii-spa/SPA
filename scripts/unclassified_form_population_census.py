#!/usr/bin/env python3
"""ПОТОЛОК ДОСТИЖИМОСТИ ФОРМЫ В «НЕ РАЗОБРАНО» — верх вилки ADR-1377 мерен, а не принят.

ЗАЧЕМ. Перепись форм заголовка (`heading_form_census.py`, ADR-1377…1380) отдаёт
ВИЛКУ населения: низ — формы идентичности, которых ось не знает; верх — он же
ПЛЮС `unclassified`, «потому что за неразобранным может стоять ещё одна форма
идентичности». Замер 2027-01-01 (#1571): низ **2 715**, верх **14 381**, и
верхняя граница держалась на ДОПУЩЕНИИ — что за любым из 11 666 неразобранных
заголовков форма стоять МОЖЕТ. Допущение ИЗМЕРЕНО и оказалось ЛОЖНЫМ для
большинства: **9 071 заголовок (77,8 %) не несёт НИ ОДНОЙ ЦИФРЫ**, а КАЖДАЯ
числовая форма переписи цифру ТРЕБУЕТ — значит за ними не может стоять ни
`registry`, ни `moment`, ни `date`, ни `doc_number`, ни `ordinal`. Достижимый
потолок поэтому **5 310**, а не 14 381.

ЧТО ЭТО НЕ ЕСТЬ. Прибор НЕ утверждает, что неразобранное разобрано, и формы не
принимает. Он отвечает на ОДИН вопрос: **сколько из `unclassified` числовая
форма способна достать ВООБЩЕ** — то есть какой верх у вилки на самом деле, и
какая из названных кандидатских форм какое население имеет. Решение «принять
форму» остаётся ОДНОЙ строкой в `heading_form_census`, и замер цены единицы
(`heading_unit_cost_census.py`, ADR-1381) остаётся ВТОРЫМ гейтом на него:
население говорит «сколько», цена — «какой ценой».

⚠️ ПОСЫЛКА ПЕРЕМЕРЯЕТСЯ КАЖДЫЙ ПРОГОН, А НЕ ПРИНИМАЕТСЯ НА ВЕРУ. Весь потолок
стои́т на утверждении «числовая форма требует цифру». Перестань хоть один образец
переписи её требовать — и «без цифры» перестанет что-либо ограничивать, МОЛЧА.
Поэтому `numeral_is_required()` щупает КАЖДЫЙ числовой образец и ось строкой БЕЗ
ЦИФР, и сработавший образец есть **НЕ ИЗМЕРЕНО с названной причиной** (код 2), а
не потолок. Это канарейка посылки — дословно приём ADR-898.

⚠️ НЕЧИСЛОВЫЕ ФОРМЫ У ЭТОГО НАСЕЛЕНИЯ ИСКЛЮЧЕНЫ НЕ ДОПУЩЕНИЕМ, А ЗАМЕРОМ.
`path` и `code_name` цифры не требуют, но `classify` спрашивает их РАНЬШЕ
`unclassified`, поэтому у населения они ложны ПО ПОСТРОЕНИЮ. «По построению» —
тоже претензия, и она МЕРИТСЯ (`nonnumeric_forms_excluded`): замер #1571 — 0 и 0
из 11 666. Сработай хоть один — потолок неверен, и это код 2.

⚠️ «НЕ СОВПАЛО НИ С ОДНИМ КАНДИДАТОМ» — ЭТО НЕ НОЛЬ. Перечень кандидатских форм
(`CANDIDATE_SHAPES`) есть ПЕРЕЧЕНЬ, а не замер: заголовок с цифрой, не попавший
ни в одну форму, получает род `numeral_unnamed` — **НЕ ИЗМЕРЕНО, какая там
форма** (инв. #17). Сложи его с `no_numeral` — и прибор соврал бы в сторону
«потолок ниже», то есть ровно в ту сторону, ради которой его и писали бы
недобросовестно.

ДВЕРИ. Своих образцов заголовка, охвата и рода у прибора НЕТ НИ ОДНОГО: ось,
головы путей, обход, заголовки и РОД спрашиваются у `heading_form_census`
(ЕДИНСТВЕННАЯ дверь `census_door()`). Разойдись копия с переписью — прибор мерил
бы население СВОЕГО `unclassified`, а не того, чью вилку он сужает. Меряется AST
(`spa_core/tests/test_unclassified_form_population.py`).

КОДЫ: 0 — ЗАМЕР (в т. ч. ЗАМЕР НУЛЯ) · 1 — ПОТОЛОК НАЗВАН и кандидат есть ·
2 — НЕ ИЗМЕРЕНО с названной причиной.
"""

import argparse
import collections
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))

EXIT_MEASURED = 0
EXIT_CEILING_NAMED = 1
EXIT_UNMEASURED = 2

#: Сколько заголовков печатается поимённо у каждого рода; остальные — числом.
SAMPLES_NAMED = 4

#: Род носителя. ТРИ, и третий во второй НЕ схлопывается (инв. #17).
BEARING_NONE = "no_numeral"          # цифры нет ⇒ числовая форма НЕДОСТИЖИМА
BEARING_CANDIDATE = "candidate"      # совпал с НАЗВАННОЙ кандидатской формой
BEARING_UNNAMED = "numeral_unnamed"  # цифра есть, кандидат не назван — НЕ ИЗМЕРЕНО
BEARING_ORDER = (BEARING_NONE, BEARING_CANDIDATE, BEARING_UNNAMED)

#: Есть ли в строке ЦИФРА. Единственный образец, который прибор держит сам, —
#: и он же единственный, который держать СВОИМ можно: «цифра» не есть форма
#: переписи, это свойство БАЙТОВ, от чужой грамматики не зависящее.
NUMERAL = r"\d"

#: Кандидатские формы — ПЕРЕЧЕНЬ, объявленный ОДИН раз, а не замер населения.
#: Каждая есть РЕЕСТР с внешним номером, то есть претендент на идентичность.
#: Населению каждой прибор даёт СВОЁ число: «формы названы» и «форму стои́т
#: принять» — разные утверждения, и второе решает ещё и цена (ADR-1381).
CANDIDATE_SHAPES = (
    ("invariant", r"\bинв(?:ариант[аы]?)?\.?\s*#?\s*\d+",
     "номер инварианта CLAUDE.md"),
    ("cycle", r"\bцикл\w*\s+#\d+",
     "номер цикла оркестратора"),
    ("phase", r"(?:\bWS-\d+(?:\.\d+)?\b|\bPhase\s+\d+\b)",
     "номер этапа плана"),
    ("version", r"\bv\d+\.\d+",
     "номер версии"),
    ("task", r"\b[A-Z]{2,}-\d{3,}\b",
     "номер задачи (MP-xxx / ALLOC-xxx)"),
    ("clause", r"(?:\bп\.?\s*\d+\b|§\s*\d+)",
     "номер пункта правила"),
    ("step", r"(?:\bШаг\s+\d|\bStep\s+\d)",
     "номер шага цикла"),
    ("criterion", r"№\s*\d+",
     "номер критерия"),
)

#: Строка-щуп для канарейки посылки: печатные ASCII БЕЗ цифр плюс приставки
#: реестров и русские слова кандидатских форм. Числовой образец, сработавший
#: ЗДЕСЬ, цифру не требует — и потолок тогда не ограничивает ничего.
NUMERAL_FREE_PROBE = (
    "".join(chr(c) for c in range(32, 127) if not chr(c).isdigit())
    + " Рубрика Заголовок инвариант инв цикл Шаг Step Phase WS версия пункт"
    + " ADR ADR- G- AP- · — «» §"
)


def census_door():
    """ЕДИНСТВЕННАЯ дверь к переписи форм — ввозится, а не копируется.

    Возвращает (модуль, причина-НЕ-ИЗМЕРЕНО). Исключение НЕ поднимается:
    «прибор переписи не ввезён» обязано дойти до читателя третьим исходом.
    """
    if HERE not in sys.path:
        sys.path.insert(0, HERE)
    try:
        import heading_form_census as census
    except Exception as exc:                                # noqa: BLE001
        return None, (f"перепись форм не ввезена ({exc}) — население "
                      f"`unclassified` спросить НЕЧЕМ, а своей копии рода у "
                      f"прибора нет намеренно: он мерил бы СВОЙ unclassified, "
                      f"а не тот, чью вилку сужает")
    # ⚠️ ДВЕРИ СПРАШИВАЮТСЯ ПОИМЁННО: прибор стои́т на ПЯТИ чужих дверях, и
    # пропажа любой сделала бы его ответ ответом о другой мере.
    for name in ("axis_door", "tree_heads", "_walk", "headings_of", "classify",
                 "FORM_NONE", "DEFAULT_SURFACE", "DEFAULT_RUBRIC_PAGES",
                 "MOMENT_PATTERN", "DATE_PATTERNS", "DOC_NUMBER_PATTERN",
                 "ORDINAL_PATTERNS", "_is_path", "_is_code_name"):
        if not hasattr(census, name):
            return None, (f"у переписи нет двери {name!r} — прибор мерил бы "
                          f"СВОЮ грамматику вместо грамматики переписи")
    return census, None


def numeral_is_required(census, axis):
    """КАНАРЕЙКА ПОСЫЛКИ: каждая ЧИСЛОВАЯ форма требует цифру?

    Возвращает (словарь-замер, причина-НЕ-ИЗМЕРЕНО). Весь потолок стои́т на этом
    утверждении, поэтому оно ПЕРЕМЕРЯЕТСЯ, а не принимается: сработавший на
    строке без цифр образец означает, что «цифры нет» больше НИЧЕГО не
    ограничивает, и честный ответ тогда — НЕ ИЗМЕРЕНО, а не потолок.
    """
    shapes = {"MOMENT_PATTERN": census.MOMENT_PATTERN,
              "DOC_NUMBER_PATTERN": census.DOC_NUMBER_PATTERN}
    for i, pat in enumerate(census.DATE_PATTERNS):
        shapes[f"DATE_PATTERNS[{i}]"] = pat
    for i, pat in enumerate(census.ORDINAL_PATTERNS):
        shapes[f"ORDINAL_PATTERNS[{i}]"] = pat
    fired = []
    for name, pat in shapes.items():
        try:
            hit = re.search(pat, NUMERAL_FREE_PROBE)
        except re.error as exc:                             # noqa: BLE001
            return None, (f"образец {name} не разобран ({exc}) — требует ли он "
                          f"цифру, НЕ ИЗМЕРЕНО")
        if hit:
            fired.append((name, hit.group(0)))
    # Ось — тоже числовая форма, и спрашивается она СВОЕЙ дверью.
    axis_names, why = census._registry_names(axis, NUMERAL_FREE_PROBE)
    if why:
        return None, (f"ось о строке без цифр не ответила ({why}) — НЕ ИЗМЕРЕНО")
    if axis_names:
        fired.append(("ось (registry)", ", ".join(sorted(axis_names))[:60]))
    return {"shapes_probed": len(shapes) + 1, "fired": fired}, None


def nonnumeric_forms_excluded(census, heads, headings):
    """ЗАМЕР (а не допущение): ложны ли `path`/`code_name` у населения.

    `classify` спрашивает их РАНЬШЕ `unclassified`, поэтому у населения они
    обязаны быть ложны ПО ПОСТРОЕНИЮ. «По построению» — претензия, и она
    меряется: сработай хоть одна, потолок по цифре неверен, потому что форма
    идентичности без цифры у населения БЫЛА БЫ.
    """
    path_hits, code_hits = [], []
    for rel, num, head in headings:
        if census._is_path(head, heads):
            path_hits.append((rel, num, head))
        if census._is_code_name(head):
            code_hits.append((rel, num, head))
    return {"path": path_hits, "code_name": code_hits}


def bearing(head, shapes):
    """(род, имя кандидата) ОДНОГО неразобранного заголовка.

    Порядок вопросов объявлен и ПЕЧАТАЕТСЯ: нет цифры → кандидат → НЕ ИЗМЕРЕНО.
    Первое совпадение побеждает, а совпадения с НЕСКОЛЬКИМИ кандидатами
    считаются ОТДЕЛЬНО — иначе сумма населений форм разошлась бы с населением
    рода, и читатель не узнал бы, какая из двух форм его достаёт.
    """
    if not re.search(NUMERAL, head):
        return BEARING_NONE, None
    for name, pat, _why in shapes:
        if re.search(pat, head, re.I):
            return BEARING_CANDIDATE, name
    return BEARING_UNNAMED, None


def measure(root, patterns, *, rubric_pages=None, shapes=CANDIDATE_SHAPES):
    """Замер потолка. Ничего не пишет и не исполняет."""
    root = os.path.abspath(root)
    report = {
        "root": root,
        "surface": list(patterns),
        "shapes": [(n, w) for n, _p, w in shapes],
        "bearing_order": list(BEARING_ORDER),
        "pages": 0, "headings": 0, "unclassified": 0,
        "tally": {name: 0 for name in BEARING_ORDER},
        "samples": {name: [] for name in BEARING_ORDER},
        "by_shape": collections.OrderedDict((n, 0) for n, _p, _w in shapes),
        "shape_samples": collections.OrderedDict((n, []) for n, _p, _w in shapes),
        "multi_shape": 0,
        "canary": None,
        "nonnumeric": None,
        "unmeasured": [],
    }
    census, why = census_door()
    if census is None:
        report["unmeasured"].append(why)
        return report
    if rubric_pages is None:
        rubric_pages = census.DEFAULT_RUBRIC_PAGES
    report["rubric_pages"] = rubric_pages

    axis, axis_why = census.axis_door()
    if axis is None:
        report["unmeasured"].append(axis_why)
        return report
    heads, heads_why = census.tree_heads(root)
    if heads_why:
        report["unmeasured"].append(heads_why)
        return report

    # ⚠️ КАНАРЕЙКА ПОСЫЛКИ — ДО сцен, а не после: при сломанной посылке ответ о
    # потолке НЕ ВЫДАЁТСЯ вовсе (урок ADR-898).
    canary, canary_why = numeral_is_required(census, axis)
    if canary_why:
        report["unmeasured"].append(canary_why)
        return report
    report["canary"] = canary
    if canary["fired"]:
        report["unmeasured"].append(
            "ПОСЫЛКА СЛОМАНА: числов(ой/ые) образец(ы) "
            + "; ".join(f"{n} → {s!r}" for n, s in canary["fired"])
            + " срабатывают на строке БЕЗ ЦИФР — значит «цифры нет» больше не "
              "ограничивает НИЧЕГО, и потолка по цифре НЕ СУЩЕСТВУЕТ")
        return report

    paths, walk_why = census._walk(root, patterns)
    report["unmeasured"] += list(walk_why)

    # Проход первый — заголовки и число РАЗНЫХ страниц у каждого (род рубрики
    # нельзя назвать, не дочитав охват: правило переписи, взятое её дверью).
    rows, pages_of = [], collections.defaultdict(set)
    for path in paths:
        rel = os.path.relpath(path, root)
        try:
            text = open(path, "rb").read().decode("utf-8")
        except (OSError, UnicodeDecodeError) as exc:        # noqa: BLE001
            report["unmeasured"].append(f"{rel}: страница не прочитана ({exc})"
                                        f" — НЕ ИЗМЕРЕНО")
            continue
        report["pages"] += 1
        for num, head in census.headings_of(text, axis):
            rows.append((rel, num, head))
            pages_of[head].add(rel)

    # Проход второй — РОД у переписи, потом носитель у нас.
    population = []
    for rel, num, head in rows:
        report["headings"] += 1
        kind, kind_why = census.classify(head, axis=axis, heads=heads,
                                         rubric_pages=rubric_pages,
                                         pages_seen=len(pages_of[head]))
        if kind_why and len(report["unmeasured"]) < 200:
            report["unmeasured"].append(f"{rel}:{num}: {kind_why}")
        if kind != census.FORM_NONE:
            continue
        population.append((rel, num, head))
        report["unclassified"] += 1
        name, shape = bearing(head, shapes)
        report["tally"][name] += 1
        if len(report["samples"][name]) < SAMPLES_NAMED:
            report["samples"][name].append(
                {"path": rel, "line": num, "heading": head[:110]})
        if shape is not None:
            report["by_shape"][shape] += 1
            if len(report["shape_samples"][shape]) < SAMPLES_NAMED:
                report["shape_samples"][shape].append(
                    {"path": rel, "line": num, "heading": head[:110]})
            if sum(1 for _n, p, _w in shapes
                   if re.search(p, head, re.I)) > 1:
                report["multi_shape"] += 1

    report["nonnumeric"] = nonnumeric_forms_excluded(census, heads, population)
    return report


def ceiling(report):
    """(достижимо, НЕДОСТИЖИМО) — верх вилки, мереный СВЕРХУ.

    Достижимо = всё, что несёт цифру: названный кандидат ПЛЮС НЕ ИЗМЕРЕНО.
    Сложить `numeral_unnamed` с недостижимым значило бы соврать в сторону
    «потолок ниже» (инв. #17).
    """
    t = report["tally"]
    return (t[BEARING_CANDIDATE] + t[BEARING_UNNAMED], t[BEARING_NONE])


def fork_door():
    """ЕДИНСТВЕННАЯ дверь к ВИЛКЕ соседней переписи — ввозится, а не копируется.

    Возвращает (модуль, причина-НЕ-ИЗМЕРЕНО). Исключение НЕ поднимается:
    «перепись не ввезена» обязано дойти до читателя третьим исходом.

    ⚠️ ВВОЗ ЛЕНИВЫЙ, И ЭТО НЕ СТИЛЬ, А УСЛОВИЕ РАБОТЫ — ровно как у
    ``heading_form_census.ceiling_door()`` с той стороны. Та перепись ввозит
    ЭТОТ прибор своей дверью ``ceiling_door()``; верхнеуровневый ввоз отсюда
    замкнул бы кольцо и уронил ОБА прибора на импорте.

    ⚠️ ДВЕРЬ СВОЯ, А НЕ РАСШИРЕНИЕ ``census_door()``. :func:`measure` стои́т на
    четырнадцати чужих дверях, и вилки среди них нет ни одной: потребуй он её —
    замер ПОТОЛКА уходил бы в НЕ ИЗМЕРЕНО из-за двери, которой не пользуется,
    то есть проводка ослабила бы меру, ради усиления которой заведена.

    ⚠️ СВОЕЙ ФОРМУЛЫ ВИЛКИ У ПРИБОРА НЕТ НИ ОДНОЙ. Скопируй её сюда — и под
    одним именем оказались бы ДВА ответа на один вопрос, расходящихся молча
    (урок ADR-1326): читатель кода не смог бы сказать, КОТОРЫЙ из них видит.
    """
    census, why = census_door()
    if census is None:
        # Причина соседа ПЕРЕНОСИТСЯ дословно, своей поверх неё не выдумывается.
        return None, why
    for name in ("census", "fork", "FORM_NONE"):
        if not hasattr(census, name):
            return None, (f"у переписи нет двери {name!r} — ВИЛКУ спросить "
                          f"НЕЧЕМ, и своей копии её формулы у прибора нет "
                          f"намеренно")
    return census, None


def rejection_door():
    """ЕДИНСТВЕННАЯ дверь к РЕЕСТРУ ОТВЕРГНУТОГО — ввозится, а не копируется.

    Возвращает (модуль, причина-НЕ-ИЗМЕРЕНО). Исключение НЕ поднимается:
    «гейт не ввезён» обязано дойти до читателя третьим исходом.

    ⚠️ ВВОЗ ЛЕНИВЫЙ, И ЭТО УСЛОВИЕ РАБОТЫ, А НЕ СТИЛЬ: гейт ввозит ЭТОТ прибор
    своей дверью ``population_door()`` (перечень кандидатских форм живёт здесь),
    и верхнеуровневый ввоз отсюда замкнул бы кольцо и уронил ОБА на импорте.

    ⚠️ СВОЕЙ КОПИИ РЕЕСТРА У ПРИБОРА НЕТ НИ ОДНОЙ. Скопируй его сюда — и под
    одним именем оказались бы ДВА перечня отвергнутого, расходящихся молча:
    читатель не смог бы сказать, КОТОРЫЙ из них видит (урок ADR-1326).
    """
    if HERE not in sys.path:
        sys.path.insert(0, HERE)
    try:
        import rejected_form_registry as gate
    except Exception as exc:                                # noqa: BLE001
        return None, (f"гейт отвергнутого не ввезён ({exc}) — спросить, не "
                      f"отвергнута ли форма уже, НЕЧЕМ")
    for name in ("rejection_verdict", "KIND_REJECTED", "KIND_NOT_ASKED",
                 "KIND_UNMEASURED"):
        if not hasattr(gate, name):
            return None, (f"у гейта отвергнутого нет двери {name!r} — "
                          f"ответ о форме спросить нечем, а своей копии "
                          f"реестра у прибора нет намеренно")
    return gate, None


def rejection_gate(report, root, *, gate=None):
    """ТРЕТИЙ ГЕЙТ, поставленный РЯДОМ С НАСЕЛЕНИЕМ каждой кандидатской формы.

    ЗАЧЕМ ЭТО ЗДЕСЬ. Прибор честно отвечает на СВОЙ вопрос — «сколько форма
    достаёт» — и называет крупнейшим кандидатом ``invariant`` (258 у #1573).
    А ADR-1378 **ровно эту форму измерил и ОТВЕРГ ПО СУЩЕСТВУ**, и запись об
    этом жила ПРОЗОЙ: читатель отчёта узнавал, что форма крупная, и не узнавал
    НИ ОДНИМ способом, что её уже проверяли и признали ложной. Цикл #1572 чуть
    не принял её заново.

    ⚠️ ВЕРДИКТА ПРИБОРА ЭТА ОСЬ НЕ МЕНЯЕТ, И ЭТО НАЗВАННЫЙ ВЫБОР. Население —
    ответ на вопрос «сколько», и он ВЕРЕН независимо от того, отвергнута форма
    или нет. Механизируется ВОПРОС, а не решение: гейт НАЗЫВАЕТ отвергнутое и
    называет крупнейшего НЕ ОТВЕРГНУТОГО кандидата, а принимать форму или нет —
    решает сессия своим ADR.

    ⚠️ «НЕ СПРАШИВАЛИ» НЕ СХЛОПЫВАЕТСЯ В «МОЖНО» (инв. #17): форма, которой
    реестр не называет, не разрешена — про неё просто нет наблюдения.
    """
    out = {"asked": 0, "by_form": {}, "rejected": [], "unmeasured": [],
           "largest_unrejected": None}
    if gate is None:
        gate, why = rejection_door()
        if gate is None:
            out["unmeasured"].append(why)
            return out
    # ⚠️ `report["shapes"]` НЕСЁТ ПАРЫ (имя, зачем), а не тройки объявления:
    # образец остаётся у `CANDIDATE_SHAPES` и в отчёт не попадает.
    for name, _why in report["shapes"]:
        kind, entry, reason = gate.rejection_verdict(name, root=root)
        out["asked"] += 1
        out["by_form"][name] = {
            "kind": kind, "adr": (entry or {}).get("adr"), "why": reason}
        if kind == gate.KIND_REJECTED:
            out["rejected"].append(name)
        elif kind == gate.KIND_UNMEASURED:
            out["unmeasured"].append(f"{name}: {reason}")
    # Крупнейший кандидат, про которого НЕ сказано «отвергнут». НЕ ИЗМЕРЕНО
    # сюда ВХОДИТ намеренно: «про эту форму спросить не вышло» и «эта форма
    # отвергнута» — разные утверждения, и вычесть первое значило бы соврать в
    # сторону «кандидатов меньше, чем есть».
    alive = [(n, report["by_shape"][n]) for n in report["by_shape"]
             if n not in out["rejected"] and report["by_shape"][n]]
    if alive:
        out["largest_unrejected"] = max(alive, key=lambda kv: kv[1])
    return out


def census_fork(report):
    """ВИЛКА ПЕРЕПИСИ — ответ СОСЕДНЕГО прибора, поставленный РЯДОМ с потолком.

    ЗАЧЕМ ЭТО ЗДЕСЬ. ADR-1383 провёл проводку В ОДНУ СТОРОНУ: читатель ВИЛКИ
    получил дверь к достижимому верху. Читатель ЭТОГО отчёта остался без
    обратной двери — он читал «достижимо ≤ N из M неразобранных» и не узнавал
    НИ ОДНИМ способом, из какой ВИЛКИ это верх и какое число стои́т её низом.
    Дефект ЗЕРКАЛЕН закрытому, и закрывается ТЕМ ЖЕ порядком.

    Печатаются ОБА верха, и каждый со СВОИМ вопросом: верх вилки — ГРАНИЦА
    ФОРМЫ («за неразобранным может стоять ещё одна»), верх достижимости — её
    ДОСЯГАЕМОСТЬ. Вердикта прибора эта ось НЕ меняет: это отдельное наблюдение.

    ⚠️ ПОРОГ РУБРИКИ БЕРЁТСЯ ИЗ СВОЕГО ЖЕ ОТЧЁТА, А НЕ ВТОРЫМ ПАРАМЕТРОМ.
    Два объявления одного порога суть ДВА ПРАВИЛА (урок ADR-1330 п. 4): разойдись
    они — сосед классифицировал бы то же дерево ИНАЧЕ, и рядом с этим потолком
    встала бы вилка от ДРУГОГО населения. Параметра поэтому нет намеренно.

    Возвращает dict; числа ОТВЕТА (``fork_lo``/``fork_hi``/``top``) либо есть
    все, либо нет ни одного — ``unmeasured`` с названной причиной (инв. #17).
    Числа СВЕРКИ печатаются и при отказе: ими отказ и объясняется.
    """
    out = {"fork_lo": None, "fork_hi": None, "top": None,
           "census_unclassified": None, "census_headings": None,
           "unmeasured": []}
    # ⚠️ ПРЕДПОСЫЛКА — ПЕРВЫМ ДЕЛОМ, И ДЕРЕВО ПРИ НЕЙ НЕ ОБХОДИТСЯ. Сверять
    # знаменатель против населения, которого никто не считал, бессмысленно:
    # вилка, напечатанная рядом с НЕСОСТОЯВШИМСЯ потолком, была бы числом о
    # ДРУГОМ населении, а цена за неё платилась бы целым обходом дерева.
    if report["canary"] is None or report["nonnumeric"] is None:
        out["unmeasured"].append(
            "собственный замер потолка НЕ СОСТОЯЛСЯ (канарейка посылки либо "
            "замер нечисловых форм не дошли) — знаменатель сверять НЕ С ЧЕМ")
        return out
    mod, why = fork_door()
    if mod is None:
        out["unmeasured"].append(why)
        return out
    neighbour = mod.census(report["root"], tuple(report["surface"]),
                           rubric_pages=report["rubric_pages"])
    if neighbour.get("unmeasured"):
        # Сосед уже назвал СВОЮ причину — своей поверх неё не выдумываем.
        out["unmeasured"] += list(neighbour["unmeasured"])[:SAMPLES_NAMED]
        return out
    seen = neighbour["tally"].get(mod.FORM_NONE, 0)
    out["census_unclassified"] = seen
    out["census_headings"] = neighbour.get("headings")
    mine = report["unclassified"]
    if seen != mine:
        # ⚠️ НЕСУЩИЙ ГЕЙТ ПРОВОДКИ, И ОН ЗЕРКАЛЕН ГЕЙТУ ADR-1383. Прибор ходит
        # по дереву СВОИМ проходом, перепись — своим, и совпадение двух проходов
        # есть УТВЕРЖДЕНИЕ, а не данность. Разойдись они — низ вилки был бы
        # посчитан от ДРУГОГО населения, а напечатан рядом с ЭТИМ потолком как
        # его рамка. Молчать об этом нельзя: обе стороны в причине.
        out["unmeasured"].append(
            f"перепись мерила ДРУГОЕ население НЕ РАЗОБРАНО: {seen} против "
            f"{mine} у прибора потолка — вилка от чужого знаменателя рамкой "
            f"ЭТОГО потолка не является")
        return out
    lo, hi = mod.fork(neighbour)
    out["fork_lo"], out["fork_hi"] = lo, hi
    reach, _blind = ceiling(report)
    out["top"] = lo + reach
    return out


def verdict(report):
    """(код, строка). Находки и НЕ ИЗМЕРЕНО не сливаются."""
    if report["canary"] is None or report["nonnumeric"] is None:
        why = report["unmeasured"][0] if report["unmeasured"] else \
            "замер не дошёл до сцен, причина не названа"
        return EXIT_UNMEASURED, f"НЕ ИЗМЕРЕНО: {why}"
    leak = (report["nonnumeric"]["path"] + report["nonnumeric"]["code_name"])
    if leak:
        rel, num, head = leak[0]
        return EXIT_UNMEASURED, (
            f"НЕ ИЗМЕРЕНО: у населения сработала НЕЧИСЛОВАЯ форма "
            f"идентичности ({rel}:{num} — {head[:60]!r}, всего {len(leak)}) — "
            f"значит форма БЕЗ ЦИФРЫ за неразобранным СТОИТ, и потолок по "
            f"цифре не ограничивает верх вилки")
    if not report["unclassified"]:
        return EXIT_MEASURED, (
            f"ЗАМЕР НУЛЯ: в охвате нет ни одного неразобранного заголовка "
            f"(страниц {report['pages']}, заголовков {report['headings']}) — "
            f"сужать нечего")
    reach, blind = ceiling(report)
    top = max(report["by_shape"].items(), key=lambda kv: kv[1], default=(None, 0))
    if top[1]:
        return EXIT_CEILING_NAMED, (
            f"ПОТОЛОК НАЗВАН: числовая форма достаёт не более {reach} из "
            f"{report['unclassified']} неразобранных "
            f"({100.0 * reach / report['unclassified']:.1f} %), "
            f"а {blind} НЕ НЕСУТ ЦИФРЫ ВОВСЕ и недостижимы ни одной из них; "
            f"крупнейший названный кандидат — {top[0]} с населением {top[1]}")
    return EXIT_MEASURED, (
        f"ИЗМЕРЕНО и ВАКУУМНО: ни одна названная кандидатская форма в "
        f"неразобранном НЕ ВСТРЕЧЕНА (населения {report['unclassified']}, из "
        f"них без цифры {blind}, с цифрой но без названной формы "
        f"{report['tally'][BEARING_UNNAMED]}) — «принимать нечего», а НЕ "
        f"«формы там нет»")


def render(report):
    out = []
    a = out.append
    a("ПОТОЛОК ДОСТИЖИМОСТИ ФОРМЫ В «НЕ РАЗОБРАНО» (верх вилки ADR-1377)")
    a(f"  дерево (ВЫБОР НАПЕЧАТАН): {report['root']}")
    a(f"  охват (ВХОД, ВЫБОР НАПЕЧАТАН): {', '.join(report['surface'])}")
    if "rubric_pages" in report:
        a(f"  порог РУБРИКИ (у переписи): {report['rubric_pages']}")
    a(f"  порядок вопросов: {' → '.join(report['bearing_order'])}")
    if report["canary"]:
        a(f"  канарейка посылки: числовых образцов опрошено "
          f"{report['canary']['shapes_probed']}, сработавших на строке БЕЗ ЦИФР "
          f"{len(report['canary']['fired'])}"
          + (" ✅" if not report["canary"]["fired"] else " 🚨"))
    if report["nonnumeric"] is not None:
        a(f"  нечисловые формы у населения (ЗАМЕР, не допущение): "
          f"path {len(report['nonnumeric']['path'])} · "
          f"code_name {len(report['nonnumeric']['code_name'])}")
    a(f"  страниц {report['pages']} · заголовков {report['headings']} · "
      f"НЕ РАЗОБРАНО {report['unclassified']}")
    if report["unclassified"]:
        reach, blind = ceiling(report)
        a(f"  ◻️ {BEARING_NONE:16s} {blind:6d}  цифры НЕТ ⇒ числовая форма "
          f"НЕДОСТИЖИМА (структурно)")
        for s in report["samples"][BEARING_NONE]:
            a(f"        {s['path']}:{s['line']} — {s['heading']}")
        a(f"  🚨 {BEARING_CANDIDATE:16s} "
          f"{report['tally'][BEARING_CANDIDATE]:6d}  совпал с НАЗВАННОЙ "
          f"кандидатской формой")
        for name, why in report["shapes"]:
            n = report["by_shape"][name]
            if not n:
                a(f"        ◻️ {name:11s} {n:5d}  {why} — ЗАМЕР НУЛЯ")
                continue
            a(f"        • {name:11s} {n:5d}  {why}")
            # ⚠️ ТРЕТИЙ ГЕЙТ СТОИ́Т РЯДОМ С НАСЕЛЕНИЕМ, А НЕ ПОД ОТЧЁТОМ
            # (ADR-1385): читатель, выбирающий форму, смотрит на число — и
            # отказ обязан попасться ему ТАМ ЖЕ, а не абзацем ниже.
            rg = (report.get("rejection_gate") or {}).get("by_form", {})
            ans = rg.get(name)
            if ans and ans["kind"] == "rejected":
                a(f"              🚨 ОТВЕРГНУТА ADR-{ans['adr']}: "
                  f"{ans['why'].split(': ', 1)[-1][:180]}")
            elif ans and ans["kind"] == "unmeasured":
                a(f"              ❌ ОТВЕРГНУТОСТЬ НЕ ИЗМЕРЕНА: "
                  f"{ans['why'][:160]}")
            for s in report["shape_samples"][name][:2]:
                a(f"              {s['path']}:{s['line']} — {s['heading'][:88]}")
        if report["multi_shape"]:
            a(f"        ⚠️ попало в НЕСКОЛЬКО кандидатских форм: "
              f"{report['multi_shape']} (род присуждён ПЕРВОЙ по порядку)")
        a(f"  ❔ {BEARING_UNNAMED:16s} "
          f"{report['tally'][BEARING_UNNAMED]:6d}  цифра ЕСТЬ, кандидат НЕ "
          f"НАЗВАН — НЕ ИЗМЕРЕНО, какая форма (нулём не считается)")
        for s in report["samples"][BEARING_UNNAMED]:
            a(f"        {s['path']}:{s['line']} — {s['heading']}")
        a(f"  ПОТОЛОК: достижимо ≤ {reach} · НЕДОСТИЖИМО {blind} "
          f"(их сумма есть население НЕ РАЗОБРАНО, а не вилка переписи)")
    # ⚠️ ОБРАТНАЯ ПОЛОВИНА ПРОВОДКИ (ADR-1384). Строка выше честно говорит
    # «а не вилка переписи» — и до этой проводки у читателя НЕ БЫЛО к той вилке
    # НИ ОДНОЙ двери: он узнавал, чем потолок НЕ является, и не узнавал, чем
    # является рамка, которую потолок сужает.
    cf = report.get("census_fork")
    if cf is not None:
        if cf.get("fork_lo") is not None:
            a(f"  ВИЛКА ПЕРЕПИСИ (соседний прибор ADR-1377): "
              f"{cf['fork_lo']} … {cf['fork_hi']} — низ есть ЗАМЕР форм "
              f"идентичности, которых ось не знает; верх — ГРАНИЦА ФОРМЫ: за "
              f"НЕ РАЗОБРАНО может стоять ещё одна")
            a(f"  С ЭТИМ ПОТОЛКОМ рамка сужается до {cf['fork_lo']} … "
              f"{cf['top']} (ДОСЯГАЕМОСТЬ) — и подменять друг друга эти два "
              f"верха не вправе: {cf['fork_hi']} отвечает «какой границей "
              f"ограничена форма», {cf['top']} — «сколько она достаёт ВООБЩЕ»")
        else:
            for cause in cf["unmeasured"][:3]:
                a(f"  ❌ ВИЛКА ПЕРЕПИСИ НЕ ИЗМЕРЕНА: {cause}")
            a("  (потолок напечатан выше и остаётся ВЕРНЫМ ответом на СВОЙ "
              "вопрос — НЕ ИЗМЕРЕНО здесь про вилку, а не про потолок)")
    if report["unmeasured"]:
        a(f"  ❌ НЕ ИЗМЕРЕНО {len(report['unmeasured'])}:")
        for why in report["unmeasured"][:SAMPLES_NAMED]:
            a(f"        {why}")
    code, line = verdict(report)
    a(f"  вердикт: {line} (код {code})")
    # ⚠️ ГЕЙТ ПОВТОРЯЕТСЯ ПОД ВЕРДИКТОМ, И ЭТО НЕ ДУБЛЬ. Строка вердикта
    # называет КРУПНЕЙШЕГО кандидата, и читатель, прочитавший её ОДНУ, унёс бы
    # отсюда ровно ту ошибку, против которой написан ADR-1385.
    rg = report.get("rejection_gate")
    if rg is not None:
        if rg["rejected"]:
            names = ", ".join(
                f"{n} (ADR-{rg['by_form'][n]['adr']})" for n in rg["rejected"])
            a(f"  🚨 ТРЕТИЙ ГЕЙТ (ADR-1385): ОТВЕРГНУТЫЕ формы среди "
              f"названных — {names}; принимать их значит повторять работу, "
              f"уже признанную ложной")
            lu = rg["largest_unrejected"]
            a(f"  крупнейший НЕ ОТВЕРГНУТЫЙ кандидат — "
              + (f"{lu[0]} с населением {lu[1]}" if lu else
                 "НИ ОДНОГО (все названные формы отвергнуты)")
              + "; «не спрашивали» ≠ «принимать можно»")
        elif rg["asked"]:
            a(f"  ◻️ ТРЕТИЙ ГЕЙТ (ADR-1385): из {rg['asked']} названных форм "
              f"реестр отвергнутого НЕ НАЗЫВАЕТ НИ ОДНОЙ — это «НЕ "
              f"СПРАШИВАЛИ» у всех, а НЕ «принимать можно»")
        for why in rg["unmeasured"][:2]:
            a(f"  ❌ ТРЕТИЙ ГЕЙТ НЕ ИЗМЕРЕН: {why}")
    a("— прибор только ЧИТАЕТ: форм не принимает, переписи не правит, "
      "ни карточек, ни risk-логики, ни data/ —")
    return "\n".join(out)


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="Потолок достижимости формы в `unclassified` "
                    "(верх вилки ADR-1377) — мерен, а не принят")
    ap.add_argument("--repo-root", default=os.path.dirname(HERE),
                    help="дерево замера (умолчание ПЕЧАТАЕТСЯ)")
    ap.add_argument("--surface", default=None,
                    help="образцы охвата через запятую; умолчание — охват "
                         "переписи, и выбор ПЕЧАТАЕТСЯ")
    ap.add_argument("--json", action="store_true", help="отчёт документом")
    args = ap.parse_args(argv)

    if args.surface is None:
        census, why = census_door()
        patterns = tuple(census.DEFAULT_SURFACE) if census else ("**/*.md",)
    else:
        patterns = tuple(p.strip() for p in args.surface.split(",") if p.strip())
        if not patterns:
            print("НЕ ИЗМЕРЕНО: вход --surface не назвал НИ ОДНОГО образца "
                  "охвата — это отказ с причиной, а не возврат к умолчанию",
                  file=sys.stderr)
            return EXIT_UNMEASURED
    report = measure(args.repo_root, patterns)
    # ⚠️ ВИЛКА СПРАШИВАЕТСЯ ВСЕГДА, И ФЛАГА «НЕ СПРАШИВАТЬ» У НЕЁ НЕТ
    # НАМЕРЕННО: дефект, который закрывает проводка, и состоял в том, что
    # ПОТОЛОК читался БЕЗ вилки. Рычаг был бы дверью обратно в него, а
    # отсутствие соседа — самостоятельный третий исход, не повод для флага.
    #
    # ⚠️ ЗОВ ЖИВЁТ ЗДЕСЬ, А НЕ В `measure()`, И ЭТО ЦЕНА, А НЕ СТИЛЬ. Ту
    # перепись ЭТОТ прибор зовёт из `measure()`, а она его — из `main()`
    # (`census()` потолок не зовёт намеренно). Позови вилку из `measure()` — и
    # КАЖДЫЙ чужой читатель замера (в том числе сама перепись, ADR-1383) платил
    # бы лишним обходом дерева на ровном месте, а пара приборов обходила бы его
    # ЧЕТЫРЕЖДЫ за два зова вместо двух. Замер цены — в ADR-1384.
    report["census_fork"] = census_fork(report)
    # ⚠️ ЗОВ ЖИВЁТ ЗДЕСЬ, А НЕ В `measure()`, ПО ТОЙ ЖЕ ПРИЧИНЕ, ЧТО И ВИЛКА
    # (ADR-1384): `measure()` зовёт перепись, перепись зовёт этот прибор —
    # позови гейт оттуда, и КАЖДЫЙ чужой читатель замера платил бы чтением
    # страниц решений, которых не спрашивал. Флага «не спрашивать» у гейта нет
    # намеренно: дефект, который он закрывает, и состоял в том, что населения
    # читались БЕЗ него.
    report["rejection_gate"] = rejection_gate(report, args.repo_root)
    if args.json:
        import json
        print(json.dumps(report, ensure_ascii=False, indent=1, default=list))
    else:
        print(render(report))
    return verdict(report)[0]


if __name__ == "__main__":
    sys.exit(main())

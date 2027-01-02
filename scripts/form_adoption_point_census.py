#!/usr/bin/env python3
"""НАСЕЛЕНИЕ ТОЧЕК ПРИНЯТИЯ ФОРМЫ — «сколько в дереве СТРОК-АКТОВ, которыми
форма заголовка входит в ось, и у скольких из них есть вопрос „а не отвергнута
ли она“».

**Зачем это понадобилось, и это ЗАМЕР, а не опасение.** ADR-1385 завёл реестр
ОТВЕРГНУТЫХ форм, ADR-1386 провёл его вопрос В ТОЧКУ ПРИНЯТИЯ — и точкой этой
была названа РОВНО ОДНА строка: ``heading_form_census.ADOPTED_UNIT_FORMS``.
Заказ G1339 п. 1 (2) назвал границу вслух: **принятие формы В ОСЬ есть ДРУГОЙ
акт** (образец — ``edit_subject_provenance_census.MARKUP_REGISTRIES``, пятая
строка таблицы реестров, ADR-1379), и вопроса «не отвергнута ли» у него нет НИ
ОДНОГО. Прежде чем вести гейт и туда, надо ИЗМЕРИТЬ, сколько таких строк-актов
в дереве ВООБЩЕ: гейт, проведённый к одной строке из неизвестного числа, даёт
зелёный ответ на СВОЙ вопрос, а не на нужный.

**Что именно меряется.** Объявление уровня модуля, чьи члены суть ФОРМЫ и чей
читатель применяет их к ЗАГОЛОВКУ. Обе половины — несущие, и каждая измерена на
известных членах:

``form_kind``
    член РАЗРЕШАЕТСЯ в РОД формы, названный дверью оси
    (``heading_form_census.FORM_ORDER``). Так устроен ``ADOPTED_UNIT_FORMS``:
    ``(FORM_REGISTRY, FORM_MOMENT)`` — имена, чьи значения суть ``'registry'`` и
    ``'moment'``.

``pattern``
    член несёт ОБРАЗЕЦ (строка, которую принимает ``re.compile`` и в которой
    есть метасимвол), а читатель зовёт регексп-дверь. Так устроен
    ``MARKUP_REGISTRIES``: кортежи ``(ярлык, образец, приставка)``.

⚠️ **РОДОВ ДВА, И ВТОРОЙ В ПЕРВЫЙ НЕ СХЛОПЫВАЕТСЯ.** Ось «член есть РОД формы»
теряет ``MARKUP_REGISTRIES``, ось «член есть ОБРАЗЕЦ» теряет
``ADOPTED_UNIT_FORMS``; форма, теряющая известного члена, класс не сужает, а
ПОДМЕНЯЕТ (урок ADR-1074). Поэтому спрашиваются ОБЕ, и род у находки НАЗВАН.

⚠️ **ТРЕБОВАНИЕ РЕГЕКСП-ДВЕРИ ЕСТЬ ЗАМЕР, А НЕ ВКУС.** Без него род
``pattern`` давал 17 объявлений вместо 10, и семь лишних — таблицы порогов
(``ARMS``, ``VERDICTS``, ``CRITERIA``, ``GAS_ANCHORS``…), попавшие в предмет
лишь потому, что в читающей функции нашлась переменная ``head``. Мера,
ошибающаяся находкой всегда, учит себя игнорировать.

⚠️ **СЛОВАРЬ ЗАГОЛОВКА — ВХОД, И СУЖАТЬ ЕГО БЕЗ ЗАМЕРА НЕЛЬЗЯ.** Снятие слова
``heads`` теряет ``ADOPTED_UNIT_FORMS``: его единственный читатель
(``heading_unit_cost_census``) зовёт голову не ``head``, а ``heads``. Замер
записан здесь, чтобы следующий цикл не «почистил» словарь по вкусу.

**Второй вопрос — про ГЕЙТ, и он задаётся ПОИМЁННО.** Точка считается
спрошенной, если в дереве есть ФУНКЦИЯ, которая читает это объявление И зовёт
дверь реестра отвергнутого. Вопрос функции, а не файла: в
``heading_form_census`` семь объявлений формы, а гейт ADR-1386 спрашивает РОВНО
про одно — мерка по файлу объявила бы спрошенными все семь и молчала бы о
предмете, ради которого написана.

⚠️ **ИМЕНА ДВЕРЕЙ РЕЕСТРА НЕ ПЕРЕЧИСЛЕНЫ ЗДЕСЬ НИ ОДНОГО.** Они ВЫВОДЯТСЯ:
публичные функции модуля реестра, чьё имя в поверхности БОЛЬШЕ НИКТО не
определяет. Отбор нужен против fail-OPEN: ``verdict``/``measure``/``main``
определены в десятках приборов (замер: 21 · 48 · 389), и прими их за дверь —
любая функция, зовущая свой собственный ``verdict``, числилась бы спрошенной
гейтом. Неоднозначное имя дверью НЕ становится, то есть ошибка идёт в сторону
НАХОДКИ, а не молчания.

Роды ответа о ОДНОМ объявлении — ПЯТЬ, и они РАЗЛИЧИМЫ (инв. #17):

``gated``      точка принятия, и гейт реестра её СПРАШИВАЕТ.
``ungated``    точка принятия, и вопроса «не отвергнута ли» у неё НЕТ — НАХОДКА.
``weak``       форму несёт, читателя-оси нет. **ВЕРХНЯЯ ГРАНИЦА**, не находка.
``not_a_form`` формы не несёт. Названный род, не находка.
``unmeasured`` байты не прочитаны либо не разобраны — с названной ПРИЧИНОЙ.

⚠️ **ПОЛОЖИТЕЛЬНЫЙ КОНТРОЛЬ СУДИТСЯ ПРОТИВ НАЗВАННОГО ОХВАТА, А НЕ ПРОТИВ
УМОЛЧАНИЯ (ADR-1389, замер #1578).** В первой редакции он перебирал ВСЕ
``KNOWN_ADOPTION_POINTS`` независимо от того, накрывает ли их охват, — и это
было ВЕРНО, пока охват был КОНСТАНТОЙ. Как только охват стал ВХОДОМ
(``--surface``, урок ADR-1219/1332), та же проверка начала отвечать на вопрос
«а включил ли ты ``scripts/``», а не на нужный «здоров ли замер на той
поверхности, которую ты НАЗВАЛ»: оба известных члена лежат в ``scripts/``,
поэтому ЛЮБОЙ другой охват давал код 2. Замер #1578 на вершине ``58610541e``:
``spa_core/**/*.py`` — 5173 файла, 23 точки предмета и 454 слабой оси сосчитаны
и ВЫБРОШЕНЫ под «НЕ ИЗМЕРЕНО»; ``tests/**/*.py`` — 386 файлов, то же; и
``studio_shell/**/*.py`` — 14 файлов, то же. Заказ G1341 п. 2 («население за
охватом НЕ ИЗМЕРЕНО, мерить ВХОДОМ по одной поверхности за раз») был
НЕИСПОЛНИМ этим прибором, и четыре заказа подряд этого не знали.

Родов ответа о ОДНОМ известном члене теперь ПЯТЬ, и они РАЗЛИЧИМЫ (инв. #17):

``found``        охват накрывает, мера НАЗВАЛА — контроль подтверждён.
``lost``         охват НАКРЫВАЕТ и байты РАЗОБРАНЫ, а мера не назвала —
                 **ДЕФЕКТ МЕРЫ**, код 2.
``unread``       охват накрывает и путь в поверхности, но байты не разобраны —
                 код 2 со СВОЕЙ причиной: чинится это другим, чем ``lost``.
``out_of_scope`` охват НЕ накрывает (файл в дереве ЕСТЬ) — **НЕ потеря**,
                 названный род, доставку и вердикт НЕ держит.
``absent``       файла нет в дереве ВОВСЕ, поэтому накрывает ли его охват —
                 НЕИЗВЕСТНО. Код 2, fail-CLOSED: «вне охвата» это НЕ то же.

⚠️ **НЕМОЙ КОНТРОЛЬ — ОТДЕЛЬНОЕ СОСТОЯНИЕ, И ОНО ЕДЕТ В САМОЙ СТРОКЕ
ВЕРДИКТА.** Охват, не накрывающий НИ ОДНОЙ известной точки, оставляет контроль
без работы: он ничего не подтвердил и ничего не потерял. Число при этом стои́т
(мера его сняла), но ручаться за него контролю нечем — и «контроль подтвердил»
обязано отличаться от «контролю нечего было подтверждать» в ОДНОЙ строке,
которую читатель и читает (урок «обратная половина, НИЧЕГО не увидевшая,
половиной не является»).

⚠️ **ВОПРОС «НАКРЫВАЕТ ЛИ ОХВАТ ЭТОТ ПУТЬ» ЗАДАЁТСЯ ПЕРЕЧНЮ САМОГО ЗАМЕРА, А
НЕ СВОЕМУ РАЗБОРУ ОБРАЗЦА** (``control_rod``: путь в ``paths`` ⇒ накрывает;
пути нет, а файл в дереве есть ⇒ НЕ накрывает; нет ни того, ни другого ⇒
``absent``). Своей копии разбора нет ни одной, и это ЗАМЕР, а не вкус:
``fnmatch`` не знает про ``**`` — у него ``*`` не переходит через разделитель
пути, поэтому собственный разбор ответил бы «не накрывает» там, где
поверхность замера файл НАКРЫВАЕТ, и мера разошлась бы сама с собой. Ни одного
байта записи при этом не делается: прибор только ЧИТАЕТ.

**Прибор только ЧИТАЕТ.** Он не проводит гейт, не правит ни одного объявления и
ничьего вердикта не меняет: он отвечает на вопрос о населении, а решение «вести
ли гейт туда» остаётся за сессией и её ADR.

Коды возврата: 0 — ЗАМЕР (в т. ч. ЗАМЕР НУЛЯ) · 1 — ТОЧКА БЕЗ ГЕЙТА НАЗВАНА ·
2 — НЕ ИЗМЕРЕНО с названной причиной (ПОТЕРЯ известного члена · его байты
НЕ ПРОЧИТАНЫ · его нет в дереве). «Вне охвата» кодом 2 НЕ является.
"""

from __future__ import annotations

import argparse
import ast
import glob
import inspect
import json
import os
import re
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))

EXIT_MEASURED = 0
EXIT_UNGATED_NAMED = 1
EXIT_UNMEASURED = 2

ROD_GATED = "gated"
ROD_UNGATED = "ungated"
ROD_WEAK = "weak"
ROD_NOT_A_FORM = "not_a_form"
ROD_UNMEASURED = "unmeasured"
ROD_ORDER = (ROD_GATED, ROD_UNGATED, ROD_WEAK, ROD_NOT_A_FORM, ROD_UNMEASURED)

#: Род ФОРМЫ внутри объявления. Два, и второй в первый не схлопывается.
FORM_BY_KIND = "form_kind"
FORM_BY_PATTERN = "pattern"

#: Поверхность — УМОЛЧАНИЕ, и оно ПЕЧАТАЕТСЯ. Вход `--surface` его заменяет
#: целиком: охват есть ВХОД, а не константа (урок ADR-1219/1332).
DEFAULT_SURFACE = ("scripts/*.py",)

#: Словарь ЗАГОЛОВКА. Вход `--heading-words`; умолчание ПЕЧАТАЕТСЯ. `heads`
#: здесь НЕСУЩЕЕ слово — см. шапку.
DEFAULT_HEADING_WORDS = ("head", "heading", "headings", "heads", "title")

#: Регексп-двери: по ним узнаётся, что образец ПРИМЕНЯЮТ, а не просто хранят.
REGEX_DOORS = ("findall", "search", "match", "fullmatch", "finditer",
               "sub", "subn", "split", "compile")

#: Метасимволы, по которым строка отличается от ярлыка. Без них `re.compile`
#: принял бы ЛЮБОЙ текст, и «образцом» стало бы каждое слово таблицы.
REGEX_META = frozenset("[]()|*+?^$\\{}")

#: ИЗВЕСТНЫЕ ЧЛЕНЫ — ПОЛОЖИТЕЛЬНЫЙ КОНТРОЛЬ, и он ЧАСТЬ ВЕРДИКТА. Потеряй меру
#: хоть одного — и её число есть ответ о поверхности, которой она не видела
#: (урок ADR-1074): тогда ОТКАЗ кодом 2, а не «предмета стало меньше».
KNOWN_ADOPTION_POINTS = (
    {"path": "scripts/heading_form_census.py",
     "name": "ADOPTED_UNIT_FORMS",
     "why": "точка принятия единицы-ИМЕНИ; гейт ADR-1386 проведён сюда"},
    {"path": "scripts/edit_subject_provenance_census.py",
     "name": "MARKUP_REGISTRIES",
     "why": "таблица реестров оси субъекта правки (ADR-1376/1379) — тот самый "
            "ДРУГОЙ акт принятия, названный заказом G1339 п. 1 (2)"},
)

#: Сколько находок называется поимённо. Остальные — числом (урок #367).
NAMES_NAMED = 12


def form_kinds_door():
    """ЕДИНСТВЕННАЯ дверь к РОДАМ формы — ввозится, не копируется.

    Возвращает (множество родов, причина-НЕ-ИЗМЕРЕНО). Исключение НЕ
    поднимается: «дверь не ввезена» обязано дойти до читателя третьим исходом.
    """
    if HERE not in sys.path:
        sys.path.insert(0, HERE)
    try:
        import heading_form_census as census                 # noqa: PLC0415
    except Exception as exc:                                 # noqa: BLE001
        return None, (f"дверь родов формы не ввезена ({type(exc).__name__}: "
                      f"{exc}) — чем отличать род формы от ярлыка, неизвестно")
    order = getattr(census, "FORM_ORDER", None)
    if not order:
        return None, ("перепись форм не объявляет `FORM_ORDER` — перечня "
                      "родов нет, и выдумывать его прибор не станет")
    return frozenset(order), None


def gate_doors(surface_defs):
    """ИМЕНА ДВЕРЕЙ РЕЕСТРА — ВЫВОДЯТСЯ, а не перечисляются.

    ``surface_defs`` — {имя публичной функции: множество путей, её
    определяющих}, СОБРАННОЕ по поверхности БЕЗ самого реестра. Дверью
    становится публичная функция реестра, чьё имя в поверхности больше НИКТО не
    определяет; неоднозначное имя дверью НЕ становится (fail-CLOSED: ошибка
    идёт в сторону НАХОДКИ, а не молчания).

    Возвращает (двери, отвергнутые-как-неоднозначные, причина-НЕ-ИЗМЕРЕНО).
    """
    if HERE not in sys.path:
        sys.path.insert(0, HERE)
    try:
        import rejected_form_registry as registry            # noqa: PLC0415
    except Exception as exc:                                 # noqa: BLE001
        return None, None, (
            f"реестр отвергнутого не ввезён ({type(exc).__name__}: {exc}) — "
            f"вопрос «спрашивает ли гейт» задать нечем")
    doors, ambiguous = set(), {}
    for name, obj in vars(registry).items():
        if name.startswith("_") or not inspect.isfunction(obj):
            continue
        if getattr(obj, "__module__", None) != registry.__name__:
            continue
        others = surface_defs.get(name) or set()
        if others:
            ambiguous[name] = len(others)
        else:
            doors.add(name)
    if not doors:
        return None, ambiguous, (
            "у реестра отвергнутого не осталось НИ ОДНОГО однозначного имени "
            "двери — спрошенность гейтом измерить нечем")
    return frozenset(doors), ambiguous, None


def surface_files(root, patterns):
    """Пути поверхности — отсортированные, относительные корню."""
    out = []
    for pattern in patterns:
        for hit in glob.glob(os.path.join(root, pattern), recursive=True):
            if os.path.isfile(hit):
                out.append(os.path.relpath(hit, root))
    return sorted(set(out))


CONTROL_FOUND = "found"
CONTROL_LOST = "lost"
CONTROL_UNREAD = "unread"
CONTROL_OUT_OF_SCOPE = "out_of_scope"
CONTROL_ABSENT = "absent"
CONTROL_RODS = (CONTROL_FOUND, CONTROL_LOST, CONTROL_UNREAD,
                CONTROL_OUT_OF_SCOPE, CONTROL_ABSENT)


def control_rod(rel, *, paths, parsed, emitted, root):
    """РОД ответа о ОДНОМ известном члене — ПРОТИВ НАЗВАННОГО ОХВАТА.

    Вопрос «накрывает ли охват этот путь» задаётся БЕЗ СВОЕГО РАЗБОРА ОБРАЗЦА
    и БЕЗ единого байта записи — тремя читающими вопросами:

    * путь ЕСТЬ в перечисленной поверхности (``paths`` пришёл из
      ``surface_files``) ⇒ охват его накрывает, и дальше решает разбор;
    * пути в поверхности НЕТ, а файл в дереве ЕСТЬ ⇒ охват его НЕ НАКРЫВАЕТ —
      это ``out_of_scope``, и потерей оно НЕ является;
    * пути в поверхности нет и файла в дереве нет ⇒ ``absent``: накрывает ли
      его охват, НЕИЗВЕСТНО, и это fail-CLOSED, а не «вне охвата».

    ⚠️ **СВОЕЙ КОПИИ РАЗБОРА ОБРАЗЦА ЗДЕСЬ НЕТ НИ ОДНОЙ, и это ЗАМЕР, а не
    вкус.** ``fnmatch`` не знает про ``**`` — у него ``*`` не переходит через
    разделитель пути, поэтому своя копия отвечала бы «не накрывает» на
    ``spa_core/**/*.py`` для файла в подкаталоге, то есть мера разошлась бы с
    собственной поверхностью. Спрашивается ровно тот перечень, по которому
    замер и шёл.
    """
    if rel in paths:
        if rel in emitted:
            return CONTROL_FOUND
        return CONTROL_LOST if rel in parsed else CONTROL_UNREAD
    if os.path.isfile(os.path.join(root, rel)):
        return CONTROL_OUT_OF_SCOPE
    return CONTROL_ABSENT


def module_strings(tree):
    """Строковые константы уровня модуля: {имя: значение}.

    Нужны, чтобы член ``(FORM_REGISTRY, FORM_MOMENT)`` разрешался в СВОЁ
    значение: читать имя как ярлык значило бы судить о другом множестве.
    """
    out = {}
    for node in tree.body:
        targets = _assign_targets(node)
        value = getattr(node, "value", None)
        if not targets or not isinstance(value, ast.Constant):
            continue
        if isinstance(value.value, str):
            for target in targets:
                out[target.id] = value.value
    return out


def _assign_targets(node):
    if isinstance(node, ast.Assign):
        return [t for t in node.targets if isinstance(t, ast.Name)]
    if isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
        return [node.target]
    return []


def is_pattern(text):
    """Строка есть ОБРАЗЕЦ: `re.compile` её принимает И метасимвол в ней есть."""
    if not isinstance(text, str) or not (set(text) & REGEX_META):
        return False
    try:
        re.compile(text)
    except re.error:
        return False
    return True


def collection_value(node):
    """ЕДИНСТВЕННАЯ дверь «объявление несёт литеральный НАБОР»: узел либо None.

    ⚠️ ДВЕРЬ ОДНА НАМЕРЕННО, И ЭТО ИЗМЕРЕНО. До #1577 тот же `isinstance` стоял
    ДВАЖДЫ — у рода формы и у счётчика кандидатов, — и мутация любого из двух
    ВЫЖИВАЛА: при двух рычагах на одно утверждение соседний рычаг держит ответ
    (мутация M24, эквивалентность ДОКАЗАНА прогоном, а не предположена).
    """
    value = getattr(node, "value", None)
    if isinstance(value, (ast.Tuple, ast.List, ast.Set, ast.Dict)):
        return value
    return None


def declaration_form(node, consts, kinds):
    """РОД ФОРМЫ объявления либо None. Дверь ОДНА на оба рода.

    Род ``form_kind`` СТАРШЕ ``pattern``: объявление, чей член есть род формы,
    остаётся таким, даже если рядом лежит образец.
    """
    value = collection_value(node)
    if value is None:
        return None
    found = None
    for sub in ast.walk(value):
        text = None
        if isinstance(sub, ast.Constant) and isinstance(sub.value, str):
            text = sub.value
        elif isinstance(sub, ast.Name) and sub.id in consts:
            text = consts[sub.id]
        if text is None:
            continue
        if text in kinds:
            return FORM_BY_KIND
        if found is None and is_pattern(text):
            found = FORM_BY_PATTERN
    return found


def function_profile(fn, heading_words, doors):
    """Профиль функции: (прочитанные НАБОРЫ, заголовок ли, регексп ли, гейт ли).

    «Набор» — имя в ЗАГЛАВНОМ регистре, прочитанное голым именем либо
    атрибутом: ``ADOPTED_UNIT_FORMS`` и ``census.ADOPTED_UNIT_FORMS`` суть одно
    чтение, и различать их значило бы терять читателя за границей модуля.
    """
    reads, on_head, rx_door, asks_gate = set(), False, False, False
    args = fn.args
    params = [a.arg for a in
              list(args.posonlyargs) + list(args.args) + list(args.kwonlyargs)]
    if args.vararg:
        params.append(args.vararg.arg)
    if args.kwarg:
        params.append(args.kwarg.arg)
    if set(params) & set(heading_words):
        on_head = True
    for sub in ast.walk(fn):
        if isinstance(sub, ast.Name):
            if sub.id in heading_words:
                on_head = True
            if isinstance(sub.ctx, ast.Load) and _is_set_name(sub.id):
                reads.add(sub.id)
            if sub.id in doors:
                asks_gate = True
        elif isinstance(sub, ast.Attribute):
            if _is_set_name(sub.attr):
                reads.add(sub.attr)
            if sub.attr in doors:
                asks_gate = True
        if isinstance(sub, ast.Call):
            func = sub.func
            if isinstance(func, ast.Attribute) and func.attr in REGEX_DOORS:
                rx_door = True
            elif isinstance(func, ast.Name) and func.id in REGEX_DOORS:
                rx_door = True
    return reads, on_head, rx_door, asks_gate


def _is_set_name(name):
    return bool(re.fullmatch(r"[A-Z][A-Z0-9_]*", name))


def measure(root, *, surface=DEFAULT_SURFACE,
            heading_words=DEFAULT_HEADING_WORDS, surface_source=None):
    """ЗАМЕР населения точек принятия формы. Ничего не правит."""
    started = time.time()
    root = os.path.abspath(root)
    report = {
        "root": root,
        "surface": list(surface),
        "surface_source": surface_source or "умолчание: scripts/*.py",
        "heading_words": list(heading_words),
        "files_read": 0,
        "candidates": 0,
        "by_rod": {rod: 0 for rod in ROD_ORDER},
        "points": [],
        "weak": [],
        "unmeasured": [],
        "gate_doors": [],
        "gate_doors_ambiguous": {},
        "control": dict({"expected": [], "mute": False},
                        **{rod: [] for rod in CONTROL_RODS}),
        "seconds": 0.0,
    }

    kinds, why = form_kinds_door()
    if kinds is None:
        report["unmeasured"].append(why)
        report["seconds"] = round(time.time() - started, 2)
        return report

    paths = surface_files(root, surface)
    trees, consts = {}, {}
    public_defs = {}
    for rel in paths:
        try:
            with open(os.path.join(root, rel), "r", encoding="utf-8") as fh:
                source = fh.read()
        except Exception as exc:                             # noqa: BLE001
            report["unmeasured"].append(
                f"{rel}: байты не прочитаны ({type(exc).__name__}: {exc})")
            report["by_rod"][ROD_UNMEASURED] += 1
            continue
        try:
            tree = ast.parse(source)
        except SyntaxError as exc:
            report["unmeasured"].append(
                f"{rel}: байты НЕ РАЗОБРАНЫ ({exc}) — объявлений этого файла "
                f"мера не видела, и нулём это не считается")
            report["by_rod"][ROD_UNMEASURED] += 1
            continue
        trees[rel] = tree
        consts[rel] = module_strings(tree)
        report["files_read"] += 1
        if os.path.basename(rel) == "rejected_form_registry.py":
            continue
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) \
                    and not node.name.startswith("_"):
                public_defs.setdefault(node.name, set()).add(rel)

    doors, ambiguous, why = gate_doors(public_defs)
    report["gate_doors_ambiguous"] = dict(sorted((ambiguous or {}).items()))
    if doors is None:
        report["unmeasured"].append(why)
        doors = frozenset()
    report["gate_doors"] = sorted(doors)

    readers = {}
    for rel, tree in trees.items():
        for fn in ast.walk(tree):
            if not isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            reads, on_head, rx_door, asks_gate = function_profile(
                fn, frozenset(heading_words), doors)
            for name in reads:
                readers.setdefault(name, []).append(
                    {"path": rel, "fn": fn.name, "on_head": on_head,
                     "rx_door": rx_door, "asks_gate": asks_gate})

    for rel, tree in trees.items():
        for node in tree.body:
            for target in _assign_targets(node):
                if not _is_set_name(target.id):
                    continue
                if collection_value(node) is None:
                    continue
                report["candidates"] += 1
                form = declaration_form(node, consts[rel], kinds)
                if form is None:
                    report["by_rod"][ROD_NOT_A_FORM] += 1
                    continue
                hits = readers.get(target.id) or []
                axis = [h for h in hits if h["on_head"]
                        and (form == FORM_BY_KIND or h["rx_door"])]
                if not axis:
                    report["by_rod"][ROD_WEAK] += 1
                    report["weak"].append(
                        {"path": rel, "name": target.id, "line": node.lineno,
                         "form": form})
                    continue
                asked = sorted({f"{h['path']}::{h['fn']}"
                                for h in hits if h["asks_gate"]})
                rod = ROD_GATED if asked else ROD_UNGATED
                report["by_rod"][rod] += 1
                report["points"].append({
                    "path": rel, "name": target.id, "line": node.lineno,
                    "form": form, "rod": rod,
                    "readers": sorted({f"{h['path']}::{h['fn']}" for h in axis}),
                    "asked_by": asked,
                })

    seen = {(p["path"], p["name"]) for p in report["points"]}
    in_paths = set(paths)
    parsed = set(trees)
    for known in KNOWN_ADOPTION_POINTS:
        key = (known["path"], known["name"])
        label = f"{key[0]}::{key[1]}"
        report["control"]["expected"].append(label)
        emitted = {p for p, n in seen if n == key[1]}
        report["control"][control_rod(
            key[0], paths=in_paths, parsed=parsed, emitted=emitted,
            root=root)].append(label)
    # НЕМОЙ контроль: охват не накрыл НИ ОДНОЙ известной точки, поэтому он
    # ничего не подтвердил И ничего не отверг. «Ничего не увидел» есть
    # отдельное состояние, а не подтверждение.
    report["control"]["mute"] = not (report["control"][CONTROL_FOUND]
                                     or report["control"][CONTROL_LOST]
                                     or report["control"][CONTROL_UNREAD]
                                     or report["control"][CONTROL_ABSENT])
    report["seconds"] = round(time.time() - started, 2)
    return report


def fork(report):
    """ВИЛКА населения: низ — предмет, верх — он же плюс слабая ось."""
    low = report["by_rod"][ROD_GATED] + report["by_rod"][ROD_UNGATED]
    return low, low + report["by_rod"][ROD_WEAK]


def control_note(report):
    """Хвост о ПОЛОЖИТЕЛЬНОМ КОНТРОЛЕ — он едет В САМОЙ СТРОКЕ вердикта.

    Читатель видит ОДНУ строку, и «контроль подтвердил» обязано отличаться в
    ней от «контролю нечего было подтверждать» (инв. #17). Спрячь это в
    соседнюю строку — и немой контроль читался бы как целый.
    """
    control = report["control"]
    if control["mute"]:
        return (f"; КОНТРОЛЬ НЕМ: названный охват не накрывает НИ ОДНОЙ из "
                f"{len(control['expected'])} известных точек "
                f"(вне охвата {len(control[CONTROL_OUT_OF_SCOPE])}) — число "
                f"стои́т, но положительный контроль за него НЕ РУЧАЕТСЯ")
    return (f"; контроль: подтверждено {len(control[CONTROL_FOUND])} из "
            f"{len(control['expected'])}, вне охвата "
            f"{len(control[CONTROL_OUT_OF_SCOPE])}")


def verdict(report):
    """(код, одна строка). Находки и НЕ ИЗМЕРЕНО НЕ сливаются."""
    control = report["control"]
    if control["lost"]:
        return EXIT_UNMEASURED, (
            f"НЕ ИЗМЕРЕНО: мера ПОТЕРЯЛА известные точки принятия "
            f"{control['lost']} — охват их НАКРЫВАЕТ и байты разобраны, а мера "
            f"не назвала, значит её число есть ответ о поверхности, которой "
            f"она не видела, и находкой о дереве не является")
    if control["absent"]:
        return EXIT_UNMEASURED, (
            f"НЕ ИЗМЕРЕНО: известных точек принятия {control['absent']} НЕТ В "
            f"ДЕРЕВЕ — файла нет вовсе, поэтому накрывает ли его названный "
            f"охват, НЕИЗВЕСТНО; это fail-CLOSED, а не «вне охвата»")
    if control["unread"]:
        return EXIT_UNMEASURED, (
            f"НЕ ИЗМЕРЕНО: байты известных точек принятия {control['unread']} "
            f"НЕ ПРОЧИТАНЫ — охват их накрывает и файл на месте, но разбора не "
            f"вышло; это НЕ «мера их потеряла», и чинится оно другим")
    if not report["points"] and report["unmeasured"]:
        return EXIT_UNMEASURED, (
            f"НЕ ИЗМЕРЕНО: ни одной точки не разобрано, причин "
            f"{len(report['unmeasured'])}")
    low, high = fork(report)
    ungated = [p for p in report["points"] if p["rod"] == ROD_UNGATED]
    if ungated:
        return EXIT_UNGATED_NAMED, (
            f"ТОЧКА БЕЗ ГЕЙТА НАЗВАНА: из {low} точек принятия формы гейт "
            f"реестра отвергнутого спрашивает {report['by_rod'][ROD_GATED]}, "
            f"а {len(ungated)} не спрашивает НИКТО (вилка {low} … {high}; "
            f"НЕ ИЗМЕРЕНО {len(report['unmeasured'])})"
            + control_note(report))
    return EXIT_MEASURED, (
        f"ЗАМЕР: точек принятия {low}, и гейт спрашивает КАЖДУЮ "
        f"(вилка {low} … {high}; НЕ ИЗМЕРЕНО {len(report['unmeasured'])})"
        + control_note(report))


def render(report):
    out = [
        f"ТОЧКИ ПРИНЯТИЯ ФОРМЫ — дерево {report['root']}",
        f"  охват (ВЫБОР НАПЕЧАТАН): {report['surface_source']} — "
        f"{report['surface']}; файлов прочитано {report['files_read']}",
        f"  словарь ЗАГОЛОВКА (ВХОД): {report['heading_words']}",
        f"  двери реестра ВЫВЕДЕНЫ: {report['gate_doors']}",
    ]
    if report["gate_doors_ambiguous"]:
        out.append(
            f"  дверью НЕ СТАЛИ (имя определяют и другие): "
            f"{report['gate_doors_ambiguous']}")
    if not report["points"] and report["unmeasured"]:
        out.append("  НЕ ИЗМЕРЕНО:")
        for why in report["unmeasured"]:
            out.append(f"    ⚠️ {why}")
        code, line = verdict(report)
        out.append(f"вердикт: {line} (код {code})")
        return "\n".join(out)
    out.append(
        f"  объявлений-кандидатов {report['candidates']} · формы не несут "
        f"{report['by_rod'][ROD_NOT_A_FORM]} · слабая ось "
        f"{report['by_rod'][ROD_WEAK]} · НЕ ИЗМЕРЕНО "
        f"{report['by_rod'][ROD_UNMEASURED]}")
    shown = 0
    for point in sorted(report["points"],
                        key=lambda p: (p["rod"] != ROD_UNGATED, p["path"],
                                       p["name"])):
        if shown >= NAMES_NAMED:
            break
        shown += 1
        badge = "🚨 БЕЗ ГЕЙТА" if point["rod"] == ROD_UNGATED else "✅ СПРОШЕНА"
        out.append(
            f"  {badge}  {point['path']}:{point['line']} {point['name']} "
            f"(род {point['form']}) — читатели {point['readers'][:3]}"
            + (f"; гейт {point['asked_by']}" if point["asked_by"] else ""))
    more = len(report["points"]) - shown
    if more > 0:
        out.append(f"  … и ещё {more} точк(и/ек) (`--json`, ключ `points`)")
    low, high = fork(report)
    out.append(
        f"  ВИЛКА населения: {low} … {high} — слабая ось есть ВЕРХНЯЯ "
        f"граница (форму несёт, читателя-оси нет), а не находка")
    control = report["control"]
    out.append(
        f"  ПОЛОЖИТЕЛЬНЫЙ КОНТРОЛЬ (судится ПРОТИВ НАЗВАННОГО ОХВАТА): "
        f"известных точек {len(control['expected'])} · "
        + " · ".join(f"{rod} {len(control[rod])}" for rod in CONTROL_RODS)
        + "".join(f" — {rod} {control[rod]}" for rod in CONTROL_RODS
                  if rod != CONTROL_FOUND and control[rod]))
    if control["mute"]:
        out.append(
            "  ⚠️ КОНТРОЛЬ НЕМ: названный охват не накрывает НИ ОДНОЙ "
            "известной точки — ничего не подтверждено и ничего не потеряно. "
            "Числа ВЫШЕ стоя́т, но положительный контроль за них НЕ РУЧАЕТСЯ, "
            "и молчание контроля подтверждением НЕ является")
    for why in report["unmeasured"][:NAMES_NAMED]:
        out.append(f"  ⚠️ НЕ ИЗМЕРЕНО: {why}")
    code, line = verdict(report)
    out.append(f"  цена: {report['seconds']}с")
    out.append(f"вердикт: {line} (код {code})")
    out.append("— прибор только ЧИТАЕТ: гейта не проводит, объявлений не "
               "правит, ничьего вердикта не меняет —")
    return "\n".join(out)


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Население точек принятия формы заголовка (ADR-1388)")
    parser.add_argument("--repo-root", default=os.path.dirname(HERE),
                        help="дерево замера (умолчание — дерево этого CLI)")
    parser.add_argument("--surface", default=None,
                        help="образцы поверхности через запятую; умолчание "
                             "ПЕЧАТАЕТСЯ")
    parser.add_argument("--heading-words", default=None,
                        help="словарь заголовка через запятую; умолчание "
                             "ПЕЧАТАЕТСЯ")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    source = None
    if args.surface is None:
        surface = DEFAULT_SURFACE
    else:
        surface = tuple(p.strip() for p in args.surface.split(",") if p.strip())
        if not surface:
            print("НЕ ИЗМЕРЕНО: вход --surface не назвал НИ ОДНОГО образца — "
                  "пустой охват не есть возврат к умолчанию")
            return EXIT_UNMEASURED
        source = "ВХОД --surface"

    if args.heading_words is None:
        words = DEFAULT_HEADING_WORDS
    else:
        words = tuple(w.strip() for w in args.heading_words.split(",")
                      if w.strip())
        if not words:
            print("НЕ ИЗМЕРЕНО: вход --heading-words не назвал НИ ОДНОГО "
                  "слова — пустой словарь не есть возврат к умолчанию")
            return EXIT_UNMEASURED

    report = measure(args.repo_root, surface=surface, heading_words=words,
                     surface_source=source)
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print(render(report))
    return verdict(report)[0]


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""scripts/unread_probe_form_census.py — ШИРИНА ВЕРХНЕЙ ГРАНИЦЫ КЛАССА ADR-1114.

# LLM_FORBIDDEN

Вопрос, на который отвечает прибор
----------------------------------
«Сколько приборов, которых перепись ADR-1114
(`spa_core/monitoring/known_member_probe_census.py`) назвала ЧЛЕНАМИ класса
(исход ``no_probe``), несут в батарее НАСТОЯЩУЮ пробу «ЖИВОЕ дерево +
ИЗВЕСТНЫЙ член» — просто в форме, которую ЗАКРЫТЫЙ перечень форм детектора
НЕ ЧИТАЕТ?»

Откуда взят вопрос
------------------
Сама перепись ADR-1114 объявляет направление своей ошибки вслух:

    «Форма пробы ЗАКРЫТА перечнями, поэтому настоящая проба в неузнанной
     форме попадёт в ``no_probe``:  население класса ≤ counts[no_probe]».

Объявлено НАПРАВЛЕНИЕ, но НИКОГДА не измерена ШИРИНА. А на этой ширине стои́т
красный храповик `test_the_declared_class_has_not_grown`: на чистой вершине
он красен **21** именем сверх объявленного (замер #1467, два полных прогона в
РАЗНЫХ деревьях: 44 объявлено / 65 измерено, ПРИШЛО 0, УШЛО 0). Если
бо́льшая часть этих имён несёт пробу, которой детектор не читает, то храповик
красен на ЧАСТИЧНО ВЕРНОМ состоянии — ровно то условие, которое по всему
`.claude/rules/deployment.md` учит дописывать в базу (инв. #16), а дописывать
в неё ЗАПРЕЩЕНО.

ЧТО РАЗЛИЧАЕТ ЭТОТ ПРИБОР ОТ ДЕТЕКТОРА — ИМЯ против СОДЕРЖИМОГО
----------------------------------------------------------------
Детектор спрашивает об ИМЕНИ объявленного перечня: переменная цикла считается
именем известного члена, только если выражение, по которому цикл бежит, несёт
в тексте `KNOWN|DECLARED|EXPECTED|SCENES|MEMBERS`
(`known_member_probe_census.declared_loop_vars`). Этот прибор спрашивает о
СОДЕРЖИМОМ: бежит ли цикл по РУКОПИСНОМУ набору, чьи элементы ВЫГЛЯДЯТ как
имена членов (путь либо ЗАГЛАВНАЯ константа), как бы сам набор ни звался.

Замеренный член, ради которого различие и проведено, —
`scripts/known_member_list_census.py`: его батарея держит
`hand = {"scripts/cartographer/brief.py::REQUIRED_DIFF_KEYS": kmlc.EXTERNAL_READ, …}`
и утверждает о ЖИВОМ ответе прибора (`measure_sources(REPO, entries)`) по
КАЖДОМУ ключу этого набора. Это проба «живое дерево + известный член» по
существу — и детектор её не видит, потому что набор назван `hand`.

Три рода «неузнанной формы», и перечень ЗАМКНУТ
-----------------------------------------------
``loop_over_hand_written_items``  цикл по рукописному набору с члено-подобными
                                 элементами (сильнейший род: имя члена
                                 ПРЕДЪЯВЛЕНО, просто не литералом).
``literal_outside_item_forms``    в самом утверждении есть рукописный строковый
                                 литерал, не подошедший ни под одну закрытую
                                 форму (`'external_read'`, `'haystack'`).
``foreign_declared_constant``     в утверждении есть НЕ запятнанное ответом имя,
                                 привязанное к набору (`kmlc.ADJUDICATED`).

Предметом ЭТОГО замера являются ровно эти три рода. Остальные два исхода —
НАСТОЯЩИЕ члены класса ADR-1114, и они отделены, потому что чинятся разным:

``no_hand_operand``               утверждение о живом ответе ЕСТЬ, но каждый его
                                  операнд происходит от того же ответа — это
                                  сверка ответа с самим собой (ADR-913), и
                                  пробой известного члена она не является.
``no_assertion_over_live_answer`` ни одного утверждения о живом ответе нет
                                  вовсе — ядро класса ADR-1114.

``unmeasured``                    батарея/прибор не прочитаны либо батареи нет.
                                  НЕ ноль и НЕ «проба есть».

Ошибка ЭТОГО прибора идёт в сторону БОЛЬШЕГО предмета — и это другой выбор,
чем у детектора
--------------------------------------------------------------------------
Детектор ошибается в сторону большего НАСЕЛЕНИЯ (лишний кандидат дешевле
объявленной законченности). Этот прибор мерит ШИРИНУ той ошибки, поэтому его
собственная ошибка обязана идти в ту же сторону — в сторону большего ПРЕДМЕТА,
то есть большей заявленной ширины. Иначе он объявил бы красноту храповика
более заслуженной, чем она есть. Поэтому «рукописный операнд» признаётся по
слабому признаку, а каждый род НАЗЫВАЕТСЯ поимённо: читатель видит не число,
а адреса, и может проверить каждый руками.

ЧЕГО ПРИБОР НЕ ДОКАЗЫВАЕТ
-------------------------
* ``loop_over_hand_written_items`` НЕ означает «проба верна». Он означает
  «батарея предъявляет живому ответу рукописное имя». Верна ли проба — вопрос
  следующий, и здесь он не измерен ВОВСЕ.
* Прибор НЕ ЧИНИТ ни детектор, ни его базу: учить детектор новой форме
  разрешено только ПОСЛЕ замера класса, а замер — вот он. Одна строка в
  `known_member_probe_baseline.json` этим прибором не правится ни при каком
  исходе (инв. #16).
* Население за ОБЪЯВЛЕННЫМ охватом батарей (`BATTERY_DIRS` детектора) НЕ
  ИЗМЕРЕНО — это граница ОХВАТА, а не замер его пустоты.
"""
from __future__ import annotations

import argparse
import ast
import importlib.util
import json
import pathlib
import sys
from typing import Any, Dict, List, Optional, Sequence, Tuple

HERE = pathlib.Path(__file__).resolve().parent
#: Дерево ЗАПУЩЕННОГО файла (ADR-796): детектор ввозится отсюда, а не из судимого клона.
RUNNING_TREE = HERE.parent

#: Единственная дверь разбора — детектор класса ADR-1114. Своей копии у прибора НЕТ
#: НИ ОДНОЙ: разойдись она с детектором, прибор называл бы «неузнанной формой» то,
#: что детектор прекрасно читает, то есть отвечал бы на СВОЙ вопрос.
DETECTOR_REL = "spa_core/monitoring/known_member_probe_census.py"

# ── РОДА ─────────────────────────────────────────────────────────────────────

#: Ни одна батарея не привязывает прибор ИМПОРТОМ, а хотя бы одна ввозит его
#: ЗАГРУЗЧИКОМ по пути (`importlib.util.spec_from_file_location`). `battery_bindings`
#: читает ТОЛЬКО `ast.Import`/`ast.ImportFrom`, поэтому ни одно имя такой батареи
#: не пятнается живым ответом, и детектору НЕ ВИДНО НИ ОДНОГО её утверждения.
#: Вердикт `no_probe` о таком приборе утверждением о ПРОБЕ не является вовсе.
BINDING_NOT_SEEN = "binding_not_seen"
#: Привязка видна, утверждение о живом ответе с РУКОПИСНЫМ операндом есть, но
#: форма имени члена закрытым перечнем форм не читается. Подрод — в `evidence`.
ITEM_FORM_UNREAD = "item_form_unread"
UNREAD_LOOP_ITEMS = "loop_over_hand_written_items"
UNREAD_LITERAL = "literal_outside_item_forms"
UNREAD_CONSTANT = "foreign_declared_constant"
#: Подрода второго рода — от сильнейшего предъявления к слабейшему.
UNREAD_SUBGENERA: Tuple[str, ...] = (UNREAD_LOOP_ITEMS, UNREAD_LITERAL, UNREAD_CONSTANT)
TRUE_SELF_COMPARISON = "no_hand_operand"
TRUE_NO_ASSERTION = "no_assertion_over_live_answer"
GENUS_UNMEASURED = "unmeasured"

#: ПРЕДМЕТ замера, и порядок РОДОВ есть порядок МЕСТА ПОТЕРИ: сперва дверь
#: ввоза, потом форма имени. Переставь — и ранняя потеря пряталась бы за
#: поздней, то есть прибор отвечал бы о форме там, где формы никто не спросил.
SUBJECT_GENERA: Tuple[str, ...] = (BINDING_NOT_SEEN, ITEM_FORM_UNREAD)
#: НАСТОЯЩИЕ члены — не предмет этого прибора, но и не «чисто»: их два рода, и
#: схлопывать их нельзя, потому что чинятся они разным.
TRUE_GENERA: Tuple[str, ...] = (TRUE_SELF_COMPARISON, TRUE_NO_ASSERTION)
ALL_GENERA: Tuple[str, ...] = SUBJECT_GENERA + TRUE_GENERA + (GENUS_UNMEASURED,)

#: Имена, которыми батарея ввозит прибор НЕ оператором `import`. Перечень ЗАМКНУТ:
#: он и есть вся дверь, которой `battery_bindings` не видит по построению.
LOADER_CALLS: Tuple[str, ...] = ("spec_from_file_location", "module_from_spec",
                                 "exec_module")


#: Имена, которыми батарея ввозит прибор ПО ИМЕНИ ИЗ РАНТАЙМА. Перечень
#: ЗАМКНУТ. Такая привязка не читается статикой ПО ПОСТРОЕНИЮ — имя модуля
#: тексту не дано вовсе, — и с 17.12 именно она держит род `binding_not_seen`
#: достижимым: дверь загрузчика по пути детектор ЧИТАЕТ с ADR-1292, и условие
#: «привязки не видно И загрузчик есть» стало НЕВЫПОЛНИМЫМ (замер: род 12 → 0,
#: собственный положительный контроль прибора перестал его воспроизводить).
#: Аргумент обязан быть НЕ ЛИТЕРАЛОМ: литеральное имя статике дано, и считать
#: его невидимым значило бы раздувать род на ровном месте.
DYNAMIC_BINDING_CALLS: Tuple[str, ...] = ("import_module", "__import__")


def dynamic_binding_calls_in(tree: ast.AST) -> List[str]:
    """Зовы ввоза ПО ИМЕНИ ИЗ РАНТАЙМА — привязка есть, статике её не видно.

    Пустой перечень есть ЗАМЕР («таких зовов нет»), а не умолчание: род
    `binding_not_seen` этим перечнем и держится, и молчаливое «нет» сделало бы
    недостижимость рода неотличимой от его отсутствия в батарее (инв. #17).
    """
    found: List[str] = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        func = node.func
        name = func.attr if isinstance(func, ast.Attribute) else (
            func.id if isinstance(func, ast.Name) else None)
        if name not in DYNAMIC_BINDING_CALLS or not node.args:
            continue
        first = node.args[0]
        if isinstance(first, ast.Constant) and isinstance(first.value, str):
            continue           # имя дано ТЕКСТОМ — статике оно читается
        found.append(name)
    return found


class Refused(Exception):
    """Предпосылка замера не обеспечена — отказ с названной причиной."""


# ── ИЗВЕСТНЫЕ ЧЛЕНЫ ПО ОБЕ СТОРОНЫ (вычитаны руками, каждый с адресом) ───────
#
# Прибор, печатающий ширину верхней границы и НЕ предъявивший известного члена,
# был бы ровно тем дефектом, который мерит класс ADR-1114. Поэтому перед печатью
# числа `calibrate()` предъявляет ОБЕ стороны, и форма, потерявшая известного
# члена, ОПРОВЕРГНУТА: прибор тогда ОТКАЗЫВАЕТ (код 2, поимённо), а не печатает
# число.

KNOWN_UNREAD: Dict[str, Tuple[str, str]] = {
    "scripts/delivery_door_probe_census.py": (
        ITEM_FORM_UNREAD,
        "батарея spa_core/tests/test_delivery_door_probe_census.py, класс "
        "`TheLiveTreeKeepsTheFoundDefectClosed`: `setUp` зовёт "
        "`CENSUS.census(ROOT, …)` на ЖИВОМ дереве (`ROOT` = parents[2] файла) и "
        "ПАДАЕТ ГРОМКО, если живое дерево НЕ ИЗМЕРЕНО, а "
        "`test_the_door_called_by_a_named_door_is_not_the_subject` утверждает о "
        "ЖИВОМ ответе по РУКОПИСНОМУ члену "
        "`enforce_delivery_parses_under_declared_python` — настоящей двери "
        "`push_to_github.py:1452` (вычитано руками 17.12). Детектор молчит о ней "
        "с причиной «батарея есть, живого зова с названным членом в ней нет», и "
        "это ЛОЖЬ: зов есть, не читается ФОРМА имени — строчный литерал, "
        "называющий `def`, вне закрытого набора `ITEM_FORMS` (ни пути с `/`, ни "
        "ЗАГЛАВНОГО, ни переменной цикла по ОБЪЯВЛЕННОМУ перечню, ни точечного "
        "модуля ADR-1293)"),
}

#: СНЯТЫЕ члены контроля — НИ ОДИН не удалён молча (карточка
#: `inbox-kontrol-pribora-shiriny-ostalsya-s-pusto`, п. 3). Причина есть
#: утверждение о СОСТОЯНИИ, и у каждой названа ДАТА замера: члена, ушедшего из
#: класса, классифицировать нечем, и держать его в контроле значило бы держать
#: сторону, которая НИЧЕГО не утверждает.
RETIRED_CONTROL: Dict[str, str] = {
    "scripts/known_member_list_census.py":
        "был ЕДИНСТВЕННЫМ членом прямой стороны. Ушёл из класса ЧЕСТНО: замер "
        "17.12 — `probes_in_battery` даёт ТРИ пробы его СОБСТВЕННОЙ батареи, "
        "то есть исход детектора `has_probe`, и классифицировать его нечем. "
        "Прежняя причина («`battery_bindings` даёт пустые `mods/funcs`») была "
        "верна ДО ADR-1292 и 17.12 ЛОЖНА: дверь загрузчика детектор читает",
}


# ⚠️ ЧЛЕН КОНТРОЛЯ НЕ НАЗЫВАЕТСЯ ЛИТЕРАЛОМ-ПУТЁМ НИ В ОДНОЙ БАТАРЕЕ.
# Замер 17.12 (цикл #1472): `batteries_of` привязывает батарею к прибору ПО
# УПОМИНАНИЮ его пути, а `probes_in_battery` потом засчитывает субъекту ЛЮБУЮ
# пробу этой батареи — поэтому строка `subjects=["spa_core/monitoring/
# tier_data_name_leak.py"]`, стоявшая в СОБСТВЕННОЙ батарее ЭТОГО прибора,
# одна выдала детектору исход `has_probe` и ВЫТОЛКНУЛА члена из класса, который
# он был заведён контролировать: своя батарея даёт ему 0 проб, чужая — 1.
# Контроль так УНИЧТОЖИЛ САМ СЕБЯ. Члена берут из `KNOWN_UNREAD` /
# `KNOWN_BINDING_SEEN` ИМЕНЕМ СЛОВАРЯ, а не литералом; сторож —
# `test_the_battery_names_no_control_member_by_literal`.

#: ОБРАТНАЯ половина, и она утверждает РОВНО то, ради чего заведена: батарею
#: этого прибора детектор ВИДИТ (она ввозит его оператором `import`, загрузчика
#: по пути в ней нет ни одного — вычитано руками), поэтому родом
#: `binding_not_seen` он быть НЕ ДОЛЖЕН. Какой именно род у него выйдет, контроль
#: НЕ утверждает НАМЕРЕННО: сверять ожидание с ответом прибора — известный класс
#: дефекта (ADR-913), и контроль, подогнанный под ответ, контролем не является.
KNOWN_BINDING_SEEN: Dict[str, str] = {
    "spa_core/monitoring/tier_data_name_leak.py":
        "spa_core/tests/test_tier_data_name_leak.py ввозит прибор строкой "
        "`from spa_core.monitoring import tier_data_name_leak as leak`; зовов "
        "загрузчика по пути в батарее НЕТ",
    "spa_core/tests/_mtime_clock_door.py":
        "spa_core/tests/test_mtime_clock_door_census.py и test_mtime_door_probe.py "
        "ввозят дверь оператором `import`; загрузчика по пути нет ни в одной",
}


# ── ДВЕРЬ К ДЕТЕКТОРУ ────────────────────────────────────────────────────────


def detector_door(running_tree: pathlib.Path = RUNNING_TREE,
                  rel: str = DETECTOR_REL) -> Tuple[Optional[Any], str]:
    """Детектор класса ADR-1114, ввезённый ИЗ ДЕРЕВА ЗАПУЩЕННОГО ФАЙЛА.

    Вторая половина ответа — ПРИЧИНА: «двери нет» есть НЕ ИЗМЕРЕНО с
    названной причиной, а не пустой перечень форм (инв. #17).
    """
    path = running_tree / rel
    if not path.is_file():
        return None, f"детектора нет по пути {path}"
    try:
        spec = importlib.util.spec_from_file_location("upfc_detector", path)
        mod = importlib.util.module_from_spec(spec)      # type: ignore[arg-type]
        sys.modules["upfc_detector"] = mod
        spec.loader.exec_module(mod)                     # type: ignore[union-attr]
    except BaseException as exc:                         # noqa: BLE001
        return None, f"детектор не импортируется: {type(exc).__name__}: {exc}"
    missing = missing_doors(mod)
    if missing:
        return None, f"у детектора нет дверей {missing} — форму спросить нечем"
    return mod, ""


def missing_doors(door: Any) -> List[str]:
    """Двери `DETECTOR_DOORS`, которых у объекта НЕТ. Вопрос ОДИН — читателя два.

    Своей копии перечня ни у одного из читателей нет: разойдись они — один путь
    отказывал бы с причиной, а второй падал бы на полпути `AttributeError`-ом,
    то есть «не измерено» стало бы неотличимо от поломки (инв. #17). Дыру нашла
    сцена `test_the_missing_door_is_unmeasured_and_not_a_clean_verdict`: до неё
    перечень читал ТОЛЬКО `detector_door`, и ВВЕЗЁННАЯ вызовом дверь не
    проверялась ничем.
    """
    return [name for name in DETECTOR_DOORS if not hasattr(door, name)]


#: Двери детектора, которыми прибор пользуется. Перечень ОБЪЯВЛЕН: пропажа любой
#: означает НЕ ИЗМЕРЕНО, а не «неузнанных форм не нашлось».
DETECTOR_DOORS: Tuple[str, ...] = (
    "NO_PROBE", "batteries_of", "battery_bindings", "subject_keys",
    "helpers_making_disposable", "disposable_names", "live_root_names",
    "subject_live_default_funcs", "_helpers_reaching_instrument",
    "_class_fixture_seeds", "_test_scopes", "_tainted_by_live_answer",
    "_assertion_parts", "_item_form_outside_answer", "_names",
    "declared_loop_vars", "_PATH_ITEM", "_UPPER_ITEM", "names_a_module",
)


# ── РУКОПИСНЫЙ НАБОР: содержимое, а не имя ───────────────────────────────────


def member_like(door: Any, value: Any) -> bool:
    """Выглядит ли строка именем известного члена.

    Признак берётся У ДЕТЕКТОРА (`_PATH_ITEM`, `_UPPER_ITEM`) — своей копии
    регулярного выражения здесь нет: разойдись они, «члено-подобным» стало бы
    то, чего детектор членом не считает.
    """
    if not isinstance(value, str):
        return False
    head = value.split("::")[0]
    return bool(door._PATH_ITEM.match(head) or "/" in head
                or door._UPPER_ITEM.match(value))


def collection_items(node: ast.AST, door: Any) -> List[str]:
    """Члено-подобные строковые элементы НАБОРА-ЛИТЕРАЛА."""
    if not isinstance(node, (ast.Dict, ast.Set, ast.List, ast.Tuple)):
        return []
    elts: List[ast.expr] = []
    if isinstance(node, ast.Dict):
        elts = [k for k in node.keys if k is not None]
    else:
        elts = list(node.elts)
    out: List[str] = []
    for elt in elts:
        if isinstance(elt, ast.Constant) and member_like(door, elt.value):
            out.append(str(elt.value))
    return out


def hand_written_loop_items(fn: ast.AST, door: Any,
                            tainted: frozenset) -> Dict[str, List[str]]:
    """Переменные цикла по РУКОПИСНОМУ набору члено-подобных элементов.

    Отличие от `declared_loop_vars` детектора несущее и ровно одно: тот
    спрашивает ИМЯ выражения, по которому цикл бежит, этот — СОДЕРЖИМОЕ
    набора, к которому имя привязано. Набор, происходящий от ответа прибора,
    рукописным НЕ является: сверять ответ с его же ответом — известный класс
    дефекта (ADR-913).
    """
    bound: Dict[str, List[str]] = {}
    for node in ast.walk(fn):
        if isinstance(node, ast.Assign) and len(node.targets) == 1 \
                and isinstance(node.targets[0], ast.Name):
            items = collection_items(node.value, door)
            if items and not (door._names(node.value) & tainted):
                bound[node.targets[0].id] = items
    out: Dict[str, List[str]] = {}
    for node in ast.walk(fn):
        if not isinstance(node, (ast.For, ast.AsyncFor)):
            continue
        src_names = door._names(node.iter)
        if src_names & tainted:
            continue
        items: List[str] = []
        for name in sorted(src_names):
            items += bound.get(name, [])
        for sub in ast.walk(node.iter):
            items += collection_items(sub, door)
        if not items:
            continue
        for name in sorted(door._names(node.target)):
            out.setdefault(name, [])
            out[name] = sorted(set(out[name]) | set(items))
    return out


def hand_written_names(fn: ast.AST, door: Any,
                       tainted: frozenset) -> Dict[str, List[str]]:
    """Имена, привязанные к рукописному набору члено-подобных элементов.

    Нужны для рода `foreign_declared_constant`: `kmlc.ADJUDICATED` в
    утверждении есть предъявление набора известных членов, но имени этого
    детектор не читает — его закрытая форма спрашивает `(known|declared|
    expected|member)` в имени ключа.
    """
    out: Dict[str, List[str]] = {}
    for node in ast.walk(fn):
        if isinstance(node, ast.Assign) and len(node.targets) == 1 \
                and isinstance(node.targets[0], ast.Name):
            items = collection_items(node.value, door)
            if items and not (door._names(node.value) & tainted):
                out[node.targets[0].id] = items
    return out


#: Сколько ПЕРВЫХ позиционных аргументов метода-утверждения являются СРАВНИВАЕМЫМИ
#: значениями. Остальное — СООБЩЕНИЕ, и операндом оно не является: член обязан быть
#: предъявлен В ВЫРАЖЕНИИ, а не в тексте пояснения (это же правило детектор
#: соблюдает у `ast.Assert`, где читает только `node.test`).
#:
#: Перечень отвечает на ДРУГОЙ вопрос, чем закрытые формы детектора («сколько
#: значений у метода» против «как выглядит имя члена»), поэтому второй копией
#: чужой двери он не является. Дефект, ради которого он заведён, нашла ОБРАТНАЯ
#: половина положительного контроля: `assertEqual(…, …, 'правило ввоза спрашивают
#: не те: появилась вторая дорога…')` читался как рукописный операнд, то есть
#: ПРОЗА пояснения зачитывалась за предъявление известного члена.
ASSERT_VALUE_ARITY: Dict[str, int] = {
    "assertIn": 2, "assertNotIn": 2, "assertEqual": 2, "assertSetEqual": 2,
    "assertCountEqual": 2, "assertGreater": 2, "assertGreaterEqual": 2,
    "assertLess": 2, "assertTrue": 1,
}


def compared_parts(node: ast.AST, door: Any) -> Optional[ast.AST]:
    """СРАВНИВАЕМАЯ часть утверждения — без сообщения.

    Детектор о своём вопросе судит по ВСЕМ аргументам (`_assertion_parts`), и
    это его право: он ищет форму имени, а не операнд. Этот прибор спрашивает
    именно об ОПЕРАНДЕ, поэтому сообщение обязан отрезать — иначе любая
    батарея с прозаическим пояснением стала бы предметом.
    """
    if isinstance(node, ast.Assert):
        return node.test
    if isinstance(node, ast.Call):
        func = node.func
        name = func.attr if isinstance(func, ast.Attribute) else (
            func.id if isinstance(func, ast.Name) else None)
        if name in door._ASSERT_METHODS and node.args:
            arity = ASSERT_VALUE_ARITY.get(name or "", 1)
            return ast.Tuple(elts=list(node.args[:arity]), ctx=ast.Load())
    return None


def loader_calls_in(tree: ast.AST) -> List[str]:
    """Зовы ЗАГРУЗЧИКА — двери ввоза, которой `battery_bindings` не видит.

    `battery_bindings` читает ТОЛЬКО `ast.Import`/`ast.ImportFrom`. Батарея
    прибора-скрипта (`scripts/*.py`) иначе ввезти его и НЕ МОЖЕТ: пакетом он
    не является, и дом ввозит такие приборы `spec_from_file_location`. То есть
    промах детектора здесь не редкость, а ПРАВИЛО для целого рода приборов.
    """
    names: List[str] = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        func = node.func
        name = func.attr if isinstance(func, ast.Attribute) else (
            func.id if isinstance(func, ast.Name) else None)
        if name in LOADER_CALLS:
            names.append(name)
    return names


def answer_subscript_keys(claim: ast.AST, door: Any,
                          tainted: frozenset) -> set:
    """Литералы, которыми ЧИТАЮТ ответ прибора, а не предъявляют ему член.

    `doc['calibration_blind']` — это ключ В ОТВЕТ, и рукописным операндом он не
    является ни в каком смысле: строка названа не ради сверки, а ради доступа.
    Без этого отсева род `literal_outside_item_forms` сработал бы у каждой
    батареи, читающей свой ответ словарём, — то есть почти у всех, и число
    перестало бы что-либо различать (замер этого цикла: 7 из 7 кандидатов рода
    были такими ключами у четырёх приборов из семи).

    Условие «ключ ИМЕННО в ответ» несущее: тот же литерал в словаре, который
    батарея набрала РУКАМИ, предъявлением остаётся.
    """
    out = set()
    for sub in ast.walk(claim):
        if isinstance(sub, ast.Subscript):
            if not (door._names(sub.value) & tainted):
                continue
            key = sub.slice
            if isinstance(key, ast.Constant) and isinstance(key.value, str):
                out.add(id(key))
        elif isinstance(sub, ast.Call) and isinstance(sub.func, ast.Attribute) \
                and sub.func.attr in ("get", "pop") and sub.args:
            # `shown.get('reason')` — ТОТ ЖЕ доступ к ответу, записанный
            # методом. Отсеять квадратные скобки и не отсеять `.get` значило бы
            # судить о СПОСОБЕ ЗАПИСИ, а не о том, читают ответ или предъявляют
            # член (замер этого цикла: так уцелел ровно один ложный кандидат).
            if not (door._names(sub.func.value) & tainted):
                continue
            key = sub.args[0]
            if isinstance(key, ast.Constant) and isinstance(key.value, str):
                out.add(id(key))
    return out


def claim_genus(claim: ast.AST, door: Any, tainted: frozenset,
                loop_items: Dict[str, List[str]],
                hand_names: Dict[str, List[str]]) -> Tuple[Optional[str], str]:
    """Род НЕУЗНАННОЙ формы у ОДНОГО утверждения, либо ``None``.

    Порядок родов — от сильнейшего к слабейшему: сперва предъявленное ИМЯ
    члена (цикл по рукописному набору), потом рукописный литерал, потом
    рукописное имя набора. Переставь порядок — и сильнейшее предъявление
    пряталось бы за слабейшим, то есть ширина мерилась бы слабее, чем есть.
    """
    referenced = door._names(claim)
    for name in sorted(referenced & set(loop_items)):
        if name in tainted:
            continue
        items = loop_items[name]
        return UNREAD_LOOP_ITEMS, f"{name} ∈ {items[:3]}"
    keys_into_answer = answer_subscript_keys(claim, door, tainted)
    for sub in ast.walk(claim):
        if isinstance(sub, ast.Constant) and isinstance(sub.value, str) \
                and sub.value.strip() and not member_like(door, sub.value) \
                and id(sub) not in keys_into_answer:
            return UNREAD_LITERAL, repr(sub.value[:48])
    for name in sorted(referenced & set(hand_names)):
        if name not in tainted:
            return UNREAD_CONSTANT, f"{name} ∈ {hand_names[name][:3]}"
    for sub in ast.walk(claim):
        if isinstance(sub, ast.Attribute) and isinstance(sub.value, ast.Name) \
                and sub.value.id not in tainted and sub.attr.isupper() \
                and len(sub.attr) > 2:
            return UNREAD_CONSTANT, f"{sub.value.id}.{sub.attr}"
    return None, ""


# ── РАЗБОР ОДНОГО ПРИБОРА ────────────────────────────────────────────────────


def classify_subject(door: Any, repo_root: pathlib.Path, rel: str,
                     batteries: Sequence[str]) -> Dict[str, Any]:
    """Род ОДНОГО члена класса ADR-1114 по его батареям."""
    if not batteries:
        return {"rel": rel, "genus": GENUS_UNMEASURED, "why": "батареи нет вовсе",
                "battery": None, "test": None, "evidence": None}
    try:
        subject_source = (repo_root / rel).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        return {"rel": rel, "genus": GENUS_UNMEASURED,
                "why": f"прибор не прочитан: {type(exc).__name__}: {exc}",
                "battery": None, "test": None, "evidence": None}

    live_defaults = door.subject_live_default_funcs(subject_source)
    keys = door.subject_keys(rel)
    path_strs = frozenset({rel, pathlib.PurePath(rel).name})

    def in_tree(literal: str) -> bool:
        """Дверь провенанса формы `ITEM_DOTTED_MODULE` — ВВЕЗЁННАЯ, не своя.

        Своей копии здесь нет ни одной: разойдись она с детектором — прибор
        называл бы «неузнанной формой» ровно то, что детектор читает.
        """
        return door.names_a_module(repo_root, literal)

    # ── ПЕРВЫЙ вопрос — ДВЕРЬ ВВОЗА, и он задаётся РАНЬШЕ вопроса о форме.
    # Ранняя потеря переписывает позднюю: спроси форму там, где привязки не
    # видно вовсе, и ответ был бы о форме утверждений, которых детектор не
    # читает ни одного.
    import_bound: List[str] = []
    loader_bound: List[str] = []
    unmeasured: List[str] = []
    trees: Dict[str, ast.AST] = {}
    for battery in batteries:
        try:
            tree = ast.parse((repo_root / battery).read_text(encoding="utf-8"))
        except (OSError, SyntaxError, UnicodeDecodeError) as exc:
            unmeasured.append(f"{battery}: {type(exc).__name__}: {exc}")
            continue
        trees[battery] = tree
        mods, funcs = door.battery_bindings(tree, keys)
        if mods or funcs:
            import_bound.append(battery)
        elif loader_calls_in(tree) or dynamic_binding_calls_in(tree):
            loader_bound.append(battery)
    if not trees:
        return {"rel": rel, "genus": GENUS_UNMEASURED,
                "why": "; ".join(unmeasured[:3]) or "ни одна батарея не прочитана",
                "battery": None, "test": None, "evidence": None}
    if not import_bound and loader_bound:
        forms = sorted({form for battery in loader_bound
                        for form in (loader_calls_in(trees[battery])
                                     + dynamic_binding_calls_in(trees[battery]))})
        return {"rel": rel, "genus": BINDING_NOT_SEEN,
                "why": ("ни одна батарея не привязывает прибор `import`-ом; "
                        f"невидимая привязка в {len(loader_bound)} батарее(ях)"),
                "battery": loader_bound[0], "test": None,
                "evidence": f"невидимая привязка: {', '.join(forms)}",
                "assertion": ""}

    saw_tainted = False
    #: Находки ВСЕХ батарей и ВСЕХ тестов, а не первая встреченная. Первая
    #: редакция возвращалась на первом совпадении — и СОБСТВЕННЫЙ положительный
    #: контроль её ОПРОВЕРГ: у известного члена слабый род (`literal_outside_
    #: item_forms`) лежал в ТЕСТЕ ВЫШЕ, чем сильный (`loop_over_hand_written_
    #: items`), и ответ вышел слабее истины. Порядок родов внутри ОДНОГО
    #: утверждения мерой не является, если по батарее он не соблюдён тоже.
    hits: Dict[str, Dict[str, Any]] = {}

    for battery, tree in trees.items():
        mods, funcs = door.battery_bindings(tree, keys)
        makers = door.helpers_making_disposable(tree)
        mod_disposable = door.disposable_names(tree, makers=makers)
        mod_live = door.live_root_names(tree, disposable=mod_disposable)
        helpers = door._helpers_reaching_instrument(
            tree, mods, funcs, path_strs, mod_live, live_defaults,
            mod_disposable, makers)
        seeds = door._class_fixture_seeds(tree, mods, funcs, path_strs, mod_live,
                                         mod_disposable, makers, helpers,
                                         live_defaults)
        for fn, outer_live, outer_disposable in door._test_scopes(
                tree, mod_live, mod_disposable, makers):
            disposable = door.disposable_names(fn, outer_disposable, makers)
            live = door.live_root_names(fn, outer_live, disposable)
            tainted = door._tainted_by_live_answer(
                fn, mods, funcs, path_strs, live, helpers, live_defaults,
                disposable, seed=seeds.get(fn, frozenset()))
            if not tainted:
                continue
            saw_tainted = True
            declared_vars = door.declared_loop_vars(fn)
            loop_items = hand_written_loop_items(fn, door, tainted)
            hand_names = hand_written_names(fn, door, tainted)
            for node in ast.walk(fn):
                # Вопрос ДЕТЕКТОРА задаётся его собственной дверью и его claim-ом
                # (все аргументы), вопрос ЭТОГО прибора — своей, сравниваемой
                # частью. Подмени одно другим — и ответ был бы о чужом вопросе.
                seen_by_detector = door._assertion_parts(node)
                claim = compared_parts(node, door)
                if seen_by_detector is None or claim is None:
                    continue
                if not (door._names(claim) & tainted):
                    continue
                if door._item_form_outside_answer(seen_by_detector, tainted,
                                                  declared_vars, in_tree):
                    # Детектор эту форму ЧИТАЕТ — предметом она не является.
                    continue
                genus, evidence = claim_genus(claim, door, tainted, loop_items,
                                              hand_names)
                if genus is None:
                    continue
                hits.setdefault(genus, {
                    "rel": rel, "genus": ITEM_FORM_UNREAD, "why": "",
                    "battery": battery, "test": fn.name,
                    "evidence": f"{genus}: {evidence}",
                    "assertion": ast.unparse(node)[:160]})

    for subgenus in UNREAD_SUBGENERA:
        if subgenus in hits:
            return hits[subgenus]

    if unmeasured and not saw_tainted:
        return {"rel": rel, "genus": GENUS_UNMEASURED,
                "why": "; ".join(unmeasured[:3]), "battery": None,
                "test": None, "evidence": None}
    if saw_tainted:
        return {"rel": rel, "genus": TRUE_SELF_COMPARISON,
                "why": "утверждение о живом ответе есть, рукописного операнда нет",
                "battery": None, "test": None, "evidence": None}
    return {"rel": rel, "genus": TRUE_NO_ASSERTION,
            "why": "ни одного утверждения о живом ответе прибора",
            "battery": None, "test": None, "evidence": None}


# ── ЗАМЕР ────────────────────────────────────────────────────────────────────


def default_subjects(door: Any, repo_root: pathlib.Path) -> Tuple[List[str], str]:
    """Умолчание охвата — ИЗМЕРЕНО детектором, а не набрано списком.

    Список членов класса есть ответ ДЕТЕКТОРА, и переписывать его сюда значило
    бы завести вторую копию поверхности (урок ADR-1219: охват — ВХОД, а
    умолчание ИЗМЕРЯЕТСЯ и ПЕЧАТАЕТСЯ).
    """
    census = door.calibrated_measure(repo_root)
    rels = [row.rel for row in census.rows if row.outcome == door.NO_PROBE]
    return sorted(rels), (f"ИЗМЕРЕНО детектором: {len(rels)} член(ов) класса "
                          f"(исход {door.NO_PROBE})")


def measure(*, repo_root: pathlib.Path, subjects: Optional[Sequence[str]] = None,
            door: Optional[Any] = None) -> Dict[str, Any]:
    """Перепись ширины верхней границы класса ADR-1114."""
    why_door = ""
    if door is None:
        door, why_door = detector_door()
    if door is None:
        raise Refused(f"НЕ ИЗМЕРЕНО: {why_door}")
    absent = missing_doors(door)
    if absent:
        raise Refused(f"НЕ ИЗМЕРЕНО: у детектора нет дверей {absent} — "
                      "форму спросить нечем")

    if subjects is None:
        subjects, subject_source = default_subjects(door, repo_root)
    else:
        subjects = sorted(subjects)
        subject_source = f"ВХОД: {len(subjects)} прибор(ов) названы вызовом"

    found, unparsed = door.batteries_of(repo_root, subjects)
    rows = [classify_subject(door, repo_root, rel, sorted(found.get(rel, {})))
            for rel in subjects]

    counts = {genus: 0 for genus in ALL_GENERA}
    for row in rows:
        counts[row["genus"]] += 1
    subject_n = sum(counts[g] for g in SUBJECT_GENERA)
    return {
        "repo_root": str(repo_root),
        "detector": str(RUNNING_TREE / DETECTOR_REL),
        "subject_source": subject_source,
        "population": len(subjects),
        "counts": counts,
        "subject": subject_n,
        "fork": (subject_n, subject_n + counts[GENUS_UNMEASURED]),
        "rows": rows,
        "unparsed_batteries": unparsed,
    }


#: Имена СТОРОН контроля — их две, и вакуум меряется У КАЖДОЙ ОТДЕЛЬНО:
#: сторона, у которой в охвате не осталось НИ ОДНОГО члена, не утверждает
#: НИЧЕГО, и «вторая сторона цела» этого не возмещает.
SIDE_UNREAD = "прямая (детектор НЕ читает пробу)"
SIDE_BINDING_SEEN = "обратная (детектор ВИДИТ привязку)"
CONTROL_SIDES: Tuple[str, ...] = (SIDE_UNREAD, SIDE_BINDING_SEEN)


def calibrate(report: Dict[str, Any]) -> Dict[str, List[str]]:
    """Известные члены ПО ОБЕ СТОРОНЫ — иначе число мерой класса не является.

    Исходов у КАЖДОЙ стороны ТРИ, и третий не схлопывается во второй (инв. #17):

    * **подтверждена** — член в охвате и род тот, что объявлен;
    * **ОПРОВЕРГНУТА** (`lost`) — член в охвате, а род не тот: форма потеряла
      известного члена;
    * **ВАКУУМНА** (`vacuous`) — в охвате не осталось НИ ОДНОГО члена стороны.
      Это НЕ «опровергнута» и НЕ «чисто»: сторона просто перестала что-либо
      утверждать, и печатать под ней ширину верхней границы значит печатать
      число без контроля — ровно тот дефект, который мерит класс ADR-1114.

    Почему ВАКУУМ отдельным родом, а не `lost`: член, ушедший из класса (исход
    детектора `has_probe`), классифицировать НЕЧЕМ, и объявить это
    опровержением формы значило бы краснеть на ВЕРНОМ состоянии — чужая
    починка детектора читалась бы как поломка прибора (урок ADR-1073).
    """
    by_rel = {row["rel"]: row for row in report["rows"]}
    lost: List[str] = []
    out_of_scope: List[str] = []
    in_scope = {side: 0 for side in CONTROL_SIDES}
    declared = {SIDE_UNREAD: len(KNOWN_UNREAD),
                SIDE_BINDING_SEEN: len(KNOWN_BINDING_SEEN)}
    for rel, (genus, reason) in KNOWN_UNREAD.items():
        row = by_rel.get(rel)
        if row is None:
            out_of_scope.append(f"{rel}: в охвате замера его нет — {reason}")
            continue
        in_scope[SIDE_UNREAD] += 1
        if row["genus"] != genus:
            lost.append(f"{rel}: ждали род {genus!r}, вышел {row['genus']!r} — {reason}")
    for rel, reason in KNOWN_BINDING_SEEN.items():
        row = by_rel.get(rel)
        if row is None:
            out_of_scope.append(f"{rel}: в охвате замера его нет — {reason}")
            continue
        in_scope[SIDE_BINDING_SEEN] += 1
        if row["genus"] == BINDING_NOT_SEEN:
            lost.append(f"{rel}: род вышел {BINDING_NOT_SEEN!r} у прибора, чью "
                        f"батарею детектор ВИДИТ — {reason}")
    vacuous: List[str] = []
    for side in CONTROL_SIDES:
        if declared[side] and not in_scope[side]:
            vacuous.append(f"сторона {side}: объявлено членов {declared[side]}, "
                           f"в охвате замера НЕ ОСТАЛОСЬ НИ ОДНОГО — она не "
                           f"утверждает НИЧЕГО, и число ширины под ней не "
                           f"является мерой класса")
    return {"lost": lost, "out_of_scope": out_of_scope, "vacuous": vacuous}


def control_verdict(control: Dict[str, List[str]]) -> Tuple[int, List[str]]:
    """Код возврата ПО КОНТРОЛЮ и его причина — ЕДИНСТВЕННАЯ дверь решения.

    Своей копии этого решения у `main()` нет НАМЕРЕННО: разойдись они — прибор
    печатал бы число ровно в том случае, ради которого контроль и заведён.
    Опровержение и вакуум дают ОДИН код (2 = НЕ ИЗМЕРЕНО), но РАЗНУЮ причину:
    склей причины — и «форму опровергли» стало бы неотличимо от «контроля
    больше нет».
    """
    lines: List[str] = []
    if control["lost"]:
        lines.append("⚠️  НЕ ИЗМЕРЕНО: форма ОПРОВЕРГНУТА — потерян известный член:")
        lines += [f"    {line}" for line in control["lost"]]
    if control["vacuous"]:
        lines.append("⚠️  НЕ ИЗМЕРЕНО: контроль ВАКУУМЕН — сторона без единого "
                     "члена в охвате:")
        lines += [f"    {line}" for line in control["vacuous"]]
        lines.append("    починка — ВЫЧИТАТЬ РУКАМИ нового члена этой стороны и "
                     "объявить его вместе с ПРИЧИНОЙ; снятого НЕ удалять молча "
                     "(`RETIRED_CONTROL`)")
    return (2 if lines else 0), lines


def exit_code(report: Dict[str, Any]) -> int:
    if report["counts"][GENUS_UNMEASURED] or report["unparsed_batteries"]:
        return 1 if report["subject"] else 2
    return 1 if report["subject"] else 0


def render(report: Dict[str, Any], control: Dict[str, List[str]]) -> str:
    out: List[str] = []
    out.append(f"дерево: {report['repo_root']}")
    out.append(f"детектор (дверь ОДНА, ввезена из дерева запущенного файла): "
               f"{report['detector']}")
    out.append(f"охват: {report['subject_source']}")
    for line in control["out_of_scope"]:
        out.append(f"  ⚪ известный член ВНЕ охвата: {line}")
    for rel, reason in RETIRED_CONTROL.items():
        out.append(f"  ⬜ СНЯТ из контроля: {rel} — {reason}")
    out.append("")
    out.append(f"ЧЛЕНОВ КЛАССА ADR-1114 в охвате: {report['population']}")
    for genus in SUBJECT_GENERA:
        out.append(f"  [предмет] {genus}: {report['counts'][genus]}")
    for genus in TRUE_GENERA:
        out.append(f"  [настоящий член] {genus}: {report['counts'][genus]}")
    out.append(f"  [НЕ ИЗМЕРЕНО] {report['counts'][GENUS_UNMEASURED]}")
    out.append("")
    for row in report["rows"]:
        if row["genus"] not in SUBJECT_GENERA:
            continue
        out.append(f"  ◼️ {row['rel']}  [{row['genus']}]")
        out.append(f"      {row['battery']}::{row['test']} — {row['evidence']}")
        out.append(f"      {row.get('assertion', '')}")
    for row in report["rows"]:
        if row["genus"] != GENUS_UNMEASURED:
            continue
        out.append(f"  ◻️ НЕ ИЗМЕРЕНО {row['rel']}: {row['why']}")
    out.append("")
    low, high = report["fork"]
    out.append(f"ВИЛКА ширины: {low} … {high} — НЕ ИЗМЕРЕННОЕ нулём не считается")
    if report["subject"]:
        out.append(f"вердикт: предмет НАЗВАН — {report['subject']} из "
                   f"{report['population']} член(ов) класса несут пробу в форме, "
                   "которую детектор НЕ ЧИТАЕТ (код 1)")
    else:
        out.append("вердикт: ИЗМЕРЕННЫЙ ноль — ни один член класса пробы в "
                   "неузнанной форме не несёт (код 0)")
    out.append("— прибор только ЧИТАЕТ: ни детектора, ни его базы, ни карточек, "
               "ни risk-логики, ни data/ он не правит; дописывать строку в "
               "known_member_probe_baseline.json ЗАПРЕЩЕНО (инв. #16) —")
    return "\n".join(out)


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    ap.add_argument("--repo-root", default=str(RUNNING_TREE),
                    help="судимое дерево (умолчание — дерево запущенного файла)")
    ap.add_argument("--subjects", nargs="*", default=None,
                    help="охват — ВХОД; без него он ИЗМЕРЯЕТСЯ детектором и ПЕЧАТАЕТСЯ")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)

    try:
        report = measure(repo_root=pathlib.Path(args.repo_root).resolve(),
                         subjects=args.subjects)
    except Refused as exc:
        print(f"⚠️  {exc}")
        return 2
    control = calibrate(report)
    code, lines = control_verdict(control)
    if code:
        for line in lines:
            print(line)
        for rel, reason in RETIRED_CONTROL.items():
            print(f"    ⬜ СНЯТ РАНЕЕ {rel}: {reason}")
        return code
    if args.json:
        print(json.dumps({**report, "control": control}, ensure_ascii=False, indent=1))
    else:
        print(render(report, control))
    return exit_code(report)


if __name__ == "__main__":
    raise SystemExit(main())

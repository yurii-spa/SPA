#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ВЕРДИКТ, ДОСТАВАЕМЫЙ ЖЁСТКИМ ИНДЕКСОМ У БАЗЫ-АТРИБУТА — третья ось ADR-1308.

ЗАЧЕМ. ADR-1308 (цикл #1489) назвал у своего предмета две половины, и обе
измерены: вердикт У СТРОКИ (``t["leaf"]["ground"]``) прибором
``scripts/row_axis_index_census.py`` (ADR-1309) и КЛЮЧ ОСИ У ПАРАМЕТРА
(``census["leaf_axis"]``) прибором ``scripts/param_axis_index_census.py``
(ADR-1310). Заказ G1264 п. 5 назвал ПЕРВЫМ кандидатом ТРЕТЬЮ форму того же
класса — **базу-АТРИБУТ** (``self.census["ключ"]``), и сказал о ней прямо:
«ни прибор ADR-1309, ни прибор ADR-1310 её не судят ПО ПОСТРОЕНИЮ, и
население НЕ ИЗМЕРЕНО, нулём не считается». Этот прибор мерит ЕЁ.

**«ПО ПОСТРОЕНИЮ» ЗДЕСЬ — ЗАМЕР, А НЕ ПЕРЕСКАЗ.** У соседа по строке
кандидат собирается при ``isinstance(base, ast.Name)``
(``row_axis_index_census.py``, ветка двойного ``Subscript``), у соседа по
параметру — при ``isinstance(node.value, ast.Name)``
(``param_axis_index_census.py``, запись кандидата). ``self.census`` есть
``ast.Attribute``, поэтому обе мерки на этой форме МОЛЧАТ, а не ошибаются.
Проба ``the_siblings_are_blind_to_an_attribute_base`` держит это утверждение
на НАСТОЯЩИХ соседях, а не на пересказе: сцену с базой-атрибутом обе их двери
обязаны вернуть пустой, а её же с базой-именем — непустой. Сверка одного
утверждения с САМИМ СОБОЙ ничего не доказывает (урок ADR-1286).

**ФОРМА ТРЕТЬЯ, И СХЛОПНУТЬ ЕЁ В СОСЕДНЮЮ НЕЛЬЗЯ.** У строки базу связывает
цель ``for``, и производителя видно по КОЛЛЕКЦИИ. У параметра базу связывает
ЗОВ, и производитель разрешается АДРЕСОМ ВЫЗОВА. У атрибута базу связывает
ПРИСВАИВАНИЕ ``self.<атрибут> = …`` где-то в ТОМ ЖЕ КЛАССЕ — чаще всего в
``__init__``/``setUp``, то есть в ДРУГОЙ функции, чем чтение. Ни коллекции, ни
адреса зова у этой формы нет вовсе; область производителя — ``ast.ClassDef``,
и спрашивать её у функции значило бы не найти производителя НИКОГДА.

**ГРЕПОМ НЕЛЬЗЯ** (урок ADR-1074/1309/1310): имя атрибута набирают и внутри
f-строк, и одинарными кавычками, а слова ``self.result``/``self.doc`` стоят в
прозе половины дерева. Здесь всё меряется AST.

ТРИ СОСТОЯНИЯ ЗАЩИТЫ, И СРЕДНЕЕ НЕ СХЛОПЫВАЕТСЯ НИ В ОДНО ИЗ КРАЙНИХ —
дословно порядок соседей, потому что предмет тот же:

* защита ПО КЛЮЧУ — ``if "ключ" in self.x`` · ``self.x.get("ключ")`` ·
  перехват ``KeyError`` объемлющим ``try``;
* защита СЛАБАЯ — объемлющее условие называет АТРИБУТ, но не КЛЮЧ. Это
  ВЕРХНЯЯ ГРАНИЦА защиты, а не защита: ключ может проверяться внутри
  названной функции, а может и нет;
* защиты НЕТ — падение возможно ровно здесь.

ОХРАНА РАННИМ ВЫХОДОМ и КОРОТКОЕ ЗАМЫКАНИЕ ``and`` считаются защитой — обе
ветки стоят у соседа по параметру НЕ ДЛЯ КРАСОТЫ: замер #1491 показал, что без
первой пятнадцать находок из двадцати пяти были ЛОЖНЫ, а без второй — три из
восьми. Форма, уже отвергнутая замером у соседа, здесь не перемеряется заново.

ПРОИЗВОДИТЕЛЬ — ПРИСВАИВАНИЕ АТРИБУТА В ТОМ ЖЕ КЛАССЕ, И ТОЛЬКО ОНО. Форма
берётся у значения, присвоенного ``self.<атрибут>``: словарный литерал на
месте · имя, которому в ОБЛАСТИ ПРИСВАИВАНИЯ присвоен словарный литерал ·
результат функции ТОГО ЖЕ модуля, возвращающей словарный литерал (ОДИН ХОП —
тот же, что у обоих соседей, и по той же причине). Ключи, дописанные ПОСЛЕ
создания (``self.<атрибут>["k"] = …`` где угодно в классе), считаются
присутствующими. ``.update(...)`` / ``**`` делают форму НЕ РАЗОБРАННОЙ, а не
пустой.

**ВЛОЖЕННЫЙ КЛАСС СВОЙ ``self`` НЕ ОТДАЁТ.** Обход производителей идёт по
телу класса и В ЧУЖОЙ ``ClassDef`` НЕ ЗАХОДИТ: там ``self`` — другой объект, и
считать его присваивание производителем значило бы ВЫДУМАТЬ ключ (ровно урок
ADR-1298 про ОБЛАСТЬ имени).

ОХВАТ — ВХОД, А НЕ КОНСТАНТА (урок ADR-1219): ``--surface-root`` можно назвать
сколько угодно раз, умолчание ПЕЧАТАЕТСЯ. Корень без единого ``*.py`` — ТРЕТИЙ
исход, а не ноль.

ЧЕГО ПРИБОР НЕ ЗАКРЫВАЕТ.

* **База, корень которой НЕ ``self``** (``os.environ["X"]`` ·
  ``ca.PROBES["k"]`` · ``res.detail["k"]``), судится ОТДЕЛЬНЫМ родом
  ``base_not_self`` и идёт в НЕ ИЗМЕРЕНО: производителя у чужого объекта
  разрешать нечем — ни класса, ни зова. Нулём этот род не считается и
  ПЕЧАТАЕТСЯ своей строкой.
* Чтение ``self.<атрибут>[…]`` ВНЕ класса (``outside_class``) — свой род:
  ``self`` там обычное имя, и производителя у него нет по построению.
* Атрибут, присвоенный в БАЗОВОМ классе или извне объекта, даёт
  ``no_producer`` — «не нашёл» и «нет» РАЗЛИЧИМЫ.
* Прибор судит ПРИСУТСТВИЕ ключа у производителя, а не ПРАВОТУ значения.
* Защита, разнесённая по булеву выражению без ``and`` (``or``), защитой не
  считается — ошибка в сторону НАХОДКИ, и она названа.
* Прибор только ЧИТАЕТ: ни карточек (инв. #14), ни ``data/``, ни risk-логики.

Только stdlib. Коды возврата: **0** — ЗАМЕР нуля · **1** — предмет либо
названная верхняя граница · **2** — НЕ ИЗМЕРЕНО (охват пуст либо известный
член класса не измерен).
"""
from __future__ import annotations

import argparse
import ast
import json
import pathlib
import sys

_HERE = pathlib.Path(__file__).resolve().parent
if str(_HERE.parent) not in sys.path:  # pragma: no cover - проводка импорта
    sys.path.insert(0, str(_HERE.parent))
if str(_HERE) not in sys.path:  # pragma: no cover - проводка импорта
    sys.path.insert(0, str(_HERE))

from spa_core.utils.observation import observed  # noqa: E402

# Двери разбора, общие с ДВУМЯ соседними осями, ВВОЗЯТСЯ, а не переписываются:
# разойдись они — прибор пускал бы через себя ровно ту форму, из-за которой
# понадобился (урок ADR-1060 п. 3 про единственную дверь разбора).
import row_axis_index_census as _rowaxis  # noqa: E402
import param_axis_index_census as _paramaxis  # noqa: E402

_string_key = _rowaxis._string_key
_dict_keys = _rowaxis._dict_keys
module_functions = _rowaxis.module_functions
surface_files = _rowaxis.surface_files
_rel = _rowaxis._rel

_is_terminal = _paramaxis._is_terminal
_handler_names = _paramaxis._handler_names
returned_shape = _paramaxis.returned_shape
_KEY_CATCHES = _paramaxis._KEY_CATCHES

#: Умолчание охвата. ПЕЧАТАЕТСЯ всегда — молча подставленный корень хуже
#: ошибки: читатель не узнает, о чьём дереве ему ответили.
DEFAULT_SURFACE = ("scripts", "spa_core")

VERDICT_CLEAN = "clean"
VERDICT_RED = "subject_red"
VERDICT_GUARDED = "guarded"
VERDICT_GUARD_WEAK = "guard_weak"
VERDICT_SELF = "self_written"
VERDICT_NO_PRODUCER = "no_producer"
VERDICT_SHAPE = "shape_unresolved"
VERDICT_NOT_SELF = "base_not_self"
VERDICT_OUTSIDE = "outside_class"

#: Род, который СЧИТАЕТСЯ предметом (нижняя граница вилки).
SUBJECT_KINDS = (VERDICT_RED,)
#: Верхняя граница: защита названа, но КЛЮЧ ею не назван.
WEAK_KINDS = (VERDICT_GUARD_WEAK,)
#: Роды, которые НЕ ИЗМЕРЕНЫ и нулём не считаются (тоже верх вилки).
UNMEASURED_KINDS = (VERDICT_NO_PRODUCER, VERDICT_SHAPE, VERDICT_NOT_SELF,
                    VERDICT_OUTSIDE)

GUARD_NONE = "none"
GUARD_KEY = "key"
GUARD_WEAK = "weak"

WHY_SELF = ("ключ кладёт в атрибут САМА читающая функция ВЫШЕ чтения — "
            "производитель здесь ни при чём")
WHY_NO_PRODUCER = ("присваивания `self.<атрибут> = …` в этом классе нет — "
                   "атрибут приходит из базового класса либо извне объекта")
WHY_SHAPE = "присвоенное значение не сводится к словарю с известными ключами"
WHY_NOT_SELF = ("корень базы не `self` — производителя чужого объекта "
                "разрешать нечем ни классом, ни зовом")
WHY_OUTSIDE = ("чтение вне класса: `self` здесь обычное имя, класса-области "
               "у него нет")
WHY_EMPTY_SURFACE = "в названном охвате нет ни одного *.py"
WHY_UPDATE = "форму дособирают `.update(...)` либо `**` — ключи НЕ РАЗОБРАНЫ"

#: Известные члены класса. Пусто означает «ни одного члена НЕ НАЗВАНО сегодня»,
#: и это ЗАМЕР состояния реестра, а не забывчивость: ADR-1308 назвал у своего
#: предмета ДВЕ половины, и обе лежат на формах соседей (строка и параметр), а
#: не на атрибуте. Член, найденный ЭТИМ замером, вписывается сюда доставляющей
#: сессией — тогда позднейшее ослепление мерки станет ОТКАЗОМ (код 2), а не
#: тихим нулём (урок ADR-1310 п. 4, двадцать второй урок о приёмке).
KNOWN_MEMBERS: tuple[dict, ...] = ()


# --------------------------------------------------------------------------- #
#                      ЕДИНСТВЕННЫЕ ДВЕРИ РАЗБОРА (AST)                        #
# --------------------------------------------------------------------------- #
def attr_path(node: ast.expr) -> str | None:
    """Точечный путь базы-атрибута (``self.a.b``) — или ``None``.

    Путь собирается ТОЛЬКО из имени и атрибутов: любой зов или индекс внутри
    базы делает путь неизвестным, и выдумывать для него имя значило бы
    сравнивать потом разные объекты как один.
    """
    parts: list[str] = []
    cur: ast.expr = node
    while isinstance(cur, ast.Attribute):
        parts.append(cur.attr)
        cur = cur.value
    if not isinstance(cur, ast.Name) or not parts:
        return None
    parts.append(cur.id)
    return ".".join(reversed(parts))


def is_self_rooted(path: str) -> bool:
    """Корень пути — ``self``: только у такой базы область есть КЛАСС."""
    return path.split(".")[0] == "self"


def _guard_of_test(test: ast.expr, base: str, key: str) -> str:
    """Что объемлющее условие говорит о паре «база-атрибут · ключ».

    Возвращает ``GUARD_KEY`` (назван и атрибут, и ключ), ``GUARD_WEAK``
    (назван только атрибут) либо ``GUARD_NONE``. Склеить средний ответ с
    крайним значило бы либо выдумать защиту, либо выдумать находку.
    """
    weak = False
    for node in ast.walk(test):
        if isinstance(node, ast.Compare) and isinstance(
                node.ops[0], (ast.In, ast.NotIn)):
            left = _string_key(node.left)
            right = node.comparators[0]
            if left == key and isinstance(right, ast.Attribute) and (
                    attr_path(right) == base):
                return GUARD_KEY
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
            holder = node.func.value
            if (node.func.attr in ("get", "setdefault")
                    and isinstance(holder, ast.Attribute)
                    and attr_path(holder) == base
                    and node.args and _string_key(node.args[0]) == key):
                return GUARD_KEY
        if isinstance(node, ast.Attribute) and attr_path(node) == base:
            weak = True
    return GUARD_WEAK if weak else GUARD_NONE


def _class_body_nodes(cls: ast.ClassDef) -> list[ast.AST]:
    """Узлы тела класса, НЕ ЗАХОДЯ во вложенные ``ClassDef``.

    Вложенный класс свой ``self`` не отдаёт: там это другой объект, и считать
    его присваивание производителем значило бы ВЫДУМАТЬ ключ (ADR-1298).
    """
    out: list[ast.AST] = []
    stack: list[ast.AST] = list(cls.body)
    while stack:
        node = stack.pop()
        out.append(node)
        if isinstance(node, ast.ClassDef):
            continue
        stack.extend(ast.iter_child_nodes(node))
    return out


def attr_reads(tree: ast.AST) -> list[dict]:
    """Жёсткие чтения ``<база-атрибут>["КЛЮЧ"]`` с состоянием защиты.

    Обход ОБЛАСТНОЙ: читающая функция и класс запоминаются у КАЖДОГО чтения,
    потому что производитель этой формы живёт в ДРУГОЙ функции того же класса,
    а защита — в объемлющем блоке ЭТОЙ.
    """
    out: list[dict] = []

    def record(node: ast.Subscript, func: str, cls: str, tries: int,
               tests: list[ast.expr]) -> None:
        key = _string_key(node.slice)
        if key is None:
            return
        base = attr_path(node.value)
        if base is None:
            return
        if tries:
            guard, why = GUARD_KEY, "перехват KeyError объемлющим try"
        else:
            guard, why = GUARD_NONE, ""
            for test in tests:
                got = _guard_of_test(test, base, key)
                if got == GUARD_KEY:
                    guard = GUARD_KEY
                    why = "условие называет и атрибут, и ключ"
                    break
                if got == GUARD_WEAK:
                    guard = GUARD_WEAK
                    why = ("условие называет АТРИБУТ, но не КЛЮЧ — верхняя "
                           "граница защиты")
        out.append({"func": func, "cls": cls, "base": base, "key": key,
                    "line": node.lineno, "guard": guard, "guard_why": why})

    def visit_block(stmts: list[ast.stmt], func: str, cls: str, tries: int,
                    tests: list[ast.expr]) -> None:
        here = list(tests)
        for stmt in stmts:
            visit(stmt, func, cls, tries, here)
            if (isinstance(stmt, ast.If) and not stmt.orelse
                    and _is_terminal(stmt.body)):
                here = here + [stmt.test]

    def visit(node: ast.AST, func: str, cls: str, tries: int,
              tests: list[ast.expr]) -> None:
        if isinstance(node, ast.ClassDef):
            for child in node.body:
                visit(child, func, node.name, 0, [])
            return
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            visit_block(list(node.body), node.name, cls, 0, [])
            return
        if isinstance(node, ast.Module):
            visit_block(list(node.body), func, cls, tries, tests)
            return
        if isinstance(node, ast.Try):
            caught = any(
                name in _KEY_CATCHES
                for handler in node.handlers
                for name in _handler_names(handler))
            visit_block(list(node.body), func, cls,
                        tries + (1 if caught else 0), tests)
            for child in (list(node.handlers) + list(node.orelse)
                          + list(node.finalbody)):
                visit(child, func, cls, tries, tests)
            return
        if isinstance(node, ast.If):
            visit(node.test, func, cls, tries, tests)
            visit_block(list(node.body), func, cls, tries, tests + [node.test])
            visit_block(list(node.orelse), func, cls, tries, tests)
            return
        if isinstance(node, ast.BoolOp) and isinstance(node.op, ast.And):
            # КОРОТКОЕ ЗАМЫКАНИЕ — защита: до правого операнда исполнение не
            # доходит, если левый ложен. Род отвергнут замером у соседа
            # (#1491: без него 3 находки из 8 ложны), здесь не перемеряется.
            seen: list[ast.expr] = []
            for operand in node.values:
                visit(operand, func, cls, tries, tests + seen)
                seen = seen + [operand]
            return
        if isinstance(node, (ast.For, ast.AsyncFor, ast.While, ast.With,
                             ast.AsyncWith)):
            for field, value in ast.iter_fields(node):
                if field in ("body", "orelse"):
                    visit_block(list(value), func, cls, tries, tests)
                elif isinstance(value, list):
                    for item in value:
                        if isinstance(item, ast.AST):
                            visit(item, func, cls, tries, tests)
                elif isinstance(value, ast.AST):
                    visit(value, func, cls, tries, tests)
            return
        if isinstance(node, ast.Subscript) and isinstance(node.ctx, ast.Load):
            # Форму базы отсеивает ЕДИНСТВЕННАЯ дверь `attr_path` внутри
            # `record`: у не-атрибута она возвращает `None`, и строка не
            # кладётся. Явного `isinstance(node.value, ast.Attribute)` здесь
            # НЕТ намеренно — он был ИЗБЫТОЧНЫМ ГЕЙТОМ: мутация M33 цикла
            # #1492, расширявшая его до `(ast.Attribute, ast.Name)`, пережила
            # ДВА прогона, и равенство ИЗМЕРЕНО на живой поверхности —
            # 4790 строк и один и тот же отпечаток набора
            # `4bf33d33af0a3318a9189c65747a25d5` у целого кода и у мутанта.
            # Избыточный гейт СНИМАЮТ (урок ADR-1073): оставленный, он
            # выглядит как проверка, которой ни одна мутация не убьёт.
            record(node, func, cls, tries, tests)
        for child in ast.iter_child_nodes(node):
            visit(child, func, cls, tries, tests)

    visit(tree, "", "", 0, [])
    return out


def class_scopes(tree: ast.AST) -> dict[str, ast.ClassDef]:
    """Классы файла по имени. Одно имя — один объект (иначе неоднозначность)."""
    out: dict[str, ast.ClassDef] = {}
    seen: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.ClassDef):
            if node.name in seen:
                out.pop(node.name, None)  # одноимённых классов ДВА — область
                continue                  # неоднозначна, и выдумывать нельзя
            seen.add(node.name)
            out[node.name] = node
    return out


def _enclosing_function(cls: ast.ClassDef, node: ast.AST) -> ast.AST | None:
    """Функция тела класса, внутри которой лежит узел."""
    for item in _class_body_nodes(cls):
        if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
            if any(child is node for child in ast.walk(item)):
                return item
    return None


def attr_producers(cls: ast.ClassDef, base: str,
                   mod_funcs: set[str],
                   tree: ast.AST) -> tuple[set[str] | None, list[dict]]:
    """Ключи, которые производитель атрибута кладёт, и адреса присваиваний.

    ``None`` в первом элементе значит «форма НЕ РАЗОБРАНА», пустой список во
    втором — «производителя не нашлось». Эти два ответа РАЗНЫЕ, и склеить их
    значило бы выдать «не нашёл» за «ключа нет».
    """
    keys: set[str] | None = set()
    sites: list[dict] = []
    nodes = _class_body_nodes(cls)
    for node in nodes:
        target = _attr_assign_target(node)
        if target is None or attr_path(target) != base:
            continue
        sites.append({"line": node.lineno, "kind": "attribute"})
        got = _shape_of_value(node.value, cls, node, mod_funcs, tree)
        if got is None:
            keys = None
        elif keys is not None:
            keys |= got
    for node in _class_variable_binds(cls, base):
        sites.append({"line": node.lineno, "kind": "class_variable"})
        got = _shape_of_value(node.value, cls, node, mod_funcs, tree)
        if got is None:
            keys = None
        elif keys is not None:
            keys |= got
    if not sites:
        return set(), []
    if keys is None:
        return None, sites
    later = _later_attr_keys(nodes, base)
    if later is None:
        return None, sites
    return keys | later, sites


def _attr_assign_target(node: ast.AST) -> ast.Attribute | None:
    """Цель присваивания атрибуту — ``self.x = …`` ИЛИ ``self.x: T = …``.

    ``AnnAssign`` сюда входит не для полноты: замер #1492 нашёл этим чтением
    ЛОЖНЫЙ род у `ApyMilestoneTracker._data` — производитель стои́т строкой
    ``self._data: dict = self._load()``, и редакция, знавшая только ``Assign``,
    объявляла «производителя нет» у класса, где он есть. Ошибка шла в сторону
    НЕ ИЗМЕРЕНО, то есть была ТИШЕ находки, и нашло её чтение глазами.
    """
    if isinstance(node, ast.Assign):
        if len(node.targets) != 1:
            return None
        target = node.targets[0]
    elif isinstance(node, ast.AnnAssign):
        if node.value is None:
            return None
        target = node.target
    else:
        return None
    return target if isinstance(target, ast.Attribute) else None


def _class_variable_binds(cls: ast.ClassDef, base: str) -> list[ast.AST]:
    """Привязки КЛАССОВОЙ переменной, которую читают как ``self.<имя>``.

    ``COMPONENT_QUALITY = {…}`` в теле класса есть ПОЛНОЦЕННЫЙ производитель
    для чтения ``self.COMPONENT_QUALITY["tbills"]``, и мерка, искавшая только
    ``self.<имя> = …``, объявляла такой класс беспроизводительным. Замер #1492:
    род найден чтением глазами, а не тестом.

    Путь глубже одного уровня (``self.a.b``) классовой переменной не
    соответствует: ``a`` там объект, и выдумывать ему тело нельзя.
    """
    parts = base.split(".")
    if len(parts) != 2:
        return []
    name = parts[1]
    out: list[ast.AST] = []
    for node in cls.body:
        target: ast.expr | None = None
        if isinstance(node, ast.Assign) and len(node.targets) == 1:
            target = node.targets[0]
        elif isinstance(node, ast.AnnAssign) and node.value is not None:
            target = node.target
        if isinstance(target, ast.Name) and target.id == name:
            out.append(node)
    return out


def _shape_of_value(value: ast.expr, cls: ast.ClassDef, assign: ast.AST,
                    mod_funcs: set[str], tree: ast.AST) -> set[str] | None:
    """Ключи словаря, присвоенного атрибуту этим выражением, — или ``None``."""
    if isinstance(value, ast.Dict):
        return _dict_keys(value)
    if isinstance(value, ast.Name):
        scope = _enclosing_function(cls, assign) or cls
        return _paramaxis._assigned_shape(scope, value.id)
    if isinstance(value, ast.Call):
        callee = value.func
        name = callee.id if isinstance(callee, ast.Name) else None
        if name is None and isinstance(callee, ast.Attribute):
            # ОДИН ХОП: `self.<метод>()` того же класса либо `mod.func()`.
            name = callee.attr
        if name and name in mod_funcs:
            for node in ast.walk(tree):
                if (isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
                        and node.name == name):
                    return returned_shape(node)
        for node in _class_body_nodes(cls):
            if (isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
                    and node.name == name):
                return returned_shape(node)
        return None
    return None


def _later_attr_keys(nodes: list[ast.AST], base: str) -> set[str] | None:
    """Ключи, дописанные в атрибут ПОСЛЕ создания, — или ``None``.

    ``None`` значит «дособирают неразборчиво» (``.update``/``**``): считать
    такой словарь закрытым значило бы ВЫДУМАТЬ находку.
    """
    out: set[str] = set()
    for node in nodes:
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if (isinstance(target, ast.Subscript)
                        and isinstance(target.value, ast.Attribute)
                        and attr_path(target.value) == base):
                    key = _string_key(target.slice)
                    if key is None:
                        return None
                    out.add(key)
        if (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                and node.func.attr in ("update", "setdefault")
                and isinstance(node.func.value, ast.Attribute)
                and attr_path(node.func.value) == base):
            return None
    return out


def locally_written(cls: ast.ClassDef, func_name: str, base: str, key: str,
                    line: int) -> bool:
    """Кладёт ли САМА читающая функция этот ключ ВЫШЕ чтения.

    Тогда производитель здесь ни при чём, и род у чтения свой: иначе починка
    «ключ дописали рядом» читалась бы как находка.
    """
    for node in _class_body_nodes(cls):
        if not (isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
                and node.name == func_name):
            continue
        for child in ast.walk(node):
            if not isinstance(child, ast.Assign):
                continue
            for target in child.targets:
                if (isinstance(target, ast.Subscript)
                        and isinstance(target.value, ast.Attribute)
                        and attr_path(target.value) == base
                        and _string_key(target.slice) == key
                        and child.lineno < line):
                    return True
    return False


def verdict_of(row: dict) -> str:
    """Вердикт строки переписи — через каноническую ``observed`` (инв. #17).

    Строка без вердикта есть НАЗВАННОЕ отсутствие, а не ``KeyError``: прибор
    про этот класс не вправе быть его же членом (урок ADR-1308).
    """
    verdict = observed(row, "verdict", kind=str)
    if verdict is None:
        return VERDICT_SHAPE
    return verdict


def known_member_state(census: dict) -> list[dict]:
    """Где в переписи оказался КАЖДЫЙ известный член класса.

    Потерять известный член молча — худший исход меры: «починено» и «мерка
    ослепла» обязаны быть РАЗЛИЧИМЫ (урок ADR-1309/1310).
    """
    rows = observed(census, "rows", kind=list) or []
    unparsed = {u.get("file") for u in (observed(census, "unparsed", kind=list)
                                        or [])}
    out: list[dict] = []
    for member in KNOWN_MEMBERS:
        found = [r for r in rows
                 if r.get("file") == member["file"]
                 and r.get("cls") == member["cls"]
                 and r.get("base") == member["attr"]
                 and r.get("key") == member["key"]]
        if found:
            state, why = "в поверхности", verdict_of(found[0])
        elif member["file"] in unparsed:
            state, why = "НЕ ИЗМЕРЕНО", "файл не разобран"
        else:
            state, why = "снят дверью", (
                "чтения этой формы в файле НЕТ — индекс заменён дверью")
        out.append({**member, "state": state, "why": why})
    return out


# --------------------------------------------------------------------------- #
#                                  ПЕРЕПИСЬ                                     #
# --------------------------------------------------------------------------- #
def measure(repo_root: pathlib.Path,
            roots: list[pathlib.Path] | None = None,
            surface_source: str = "") -> dict:
    """Перепись ТРЕТЬЕЙ оси класса ADR-1308 по названному охвату."""
    if roots is None:
        roots = [repo_root / part for part in DEFAULT_SURFACE]
        surface_source = surface_source or (
            "умолчание: " + " · ".join(DEFAULT_SURFACE))
    files = surface_files(roots)
    rows: list[dict] = []
    unparsed: list[dict] = []
    parsed = 0
    for path in files:
        rel = _rel(path, repo_root)
        try:
            tree = ast.parse(path.read_text(encoding="utf-8"))
        except (SyntaxError, UnicodeDecodeError, OSError) as exc:
            unparsed.append({"file": rel, "why": f"{type(exc).__name__}: {exc}"})
            continue
        parsed += 1
        classes = class_scopes(tree)
        mod_funcs = module_functions(tree)
        for read in attr_reads(tree):
            rows.append(_judge(read, rel, classes, mod_funcs, tree))
    return {"surface_source": surface_source, "files_seen": len(files),
            "files_parsed": parsed, "rows": rows, "unparsed": unparsed,
            "repo_root": str(repo_root)}


def _judge(read: dict, rel: str, classes: dict[str, ast.ClassDef],
           mod_funcs: set[str], tree: ast.AST) -> dict:
    """Вердикт одному чтению. Порядок родов — от САМОГО частного к общему."""
    row = {**read, "file": rel, "producers": []}
    base = read["base"]
    if not is_self_rooted(base):
        return {**row, "verdict": VERDICT_NOT_SELF, "why": WHY_NOT_SELF}
    cls = classes.get(read["cls"] or "")
    if cls is None:
        return {**row, "verdict": VERDICT_OUTSIDE, "why": WHY_OUTSIDE}
    if locally_written(cls, read["func"], base, read["key"], read["line"]):
        return {**row, "verdict": VERDICT_SELF, "why": WHY_SELF}
    if read["guard"] == GUARD_KEY:
        return {**row, "verdict": VERDICT_GUARDED, "why": read["guard_why"]}
    keys, sites = attr_producers(cls, base, mod_funcs, tree)
    row["producers"] = sites
    if not sites:
        return {**row, "verdict": VERDICT_NO_PRODUCER, "why": WHY_NO_PRODUCER}
    if keys is None:
        return {**row, "verdict": VERDICT_SHAPE, "why": WHY_SHAPE}
    if read["key"] in keys:
        return {**row, "verdict": VERDICT_CLEAN,
                "why": "производитель кладёт этот ключ"}
    if read["guard"] == GUARD_WEAK:
        return {**row, "verdict": VERDICT_GUARD_WEAK, "why": read["guard_why"]}
    return {**row, "verdict": VERDICT_RED,
            "why": "производитель этот ключ НЕ кладёт, защиты нет"}


def report(census: dict) -> list[str]:
    """Строки отчёта. Числа РАЗНОГО рода в одно не складываются."""
    rows = observed(census, "rows", kind=list) or []
    unparsed = observed(census, "unparsed", kind=list) or []
    kinds = [verdict_of(r) for r in rows]
    counts = {kind: kinds.count(kind) for kind in (
        VERDICT_RED, VERDICT_GUARD_WEAK, VERDICT_GUARDED, VERDICT_CLEAN,
        VERDICT_SELF, VERDICT_NO_PRODUCER, VERDICT_SHAPE, VERDICT_NOT_SELF,
        VERDICT_OUTSIDE)}
    unmeasured = sum(counts[k] for k in UNMEASURED_KINDS)
    out = [
        f"охват: {census.get('surface_source')} "
        f"(файлов {census.get('files_seen')}, разобрано "
        f"{census.get('files_parsed')})",
        "ВЕРДИКТ ЖЁСТКИМ ИНДЕКСОМ У БАЗЫ-АТРИБУТА — третья ось ADR-1308",
        f"  кандидатов формы: {len(rows)}",
        f"  🚨 ПРЕДМЕТ (падение возможно сегодня): {counts[VERDICT_RED]}",
        f"  ◻️ СЛАБАЯ защита (условие назвало атрибут, не ключ): "
        f"{counts[VERDICT_GUARD_WEAK]}",
        f"  🛡 защищено ПО КЛЮЧУ: {counts[VERDICT_GUARDED]}",
        f"  ✅ чисто: {counts[VERDICT_CLEAN]}",
        f"  ✍️ ключ кладёт САМ читатель выше чтения: {counts[VERDICT_SELF]}",
        f"  НЕ ИЗМЕРЕНО: {unmeasured} (корень базы не `self` "
        f"{counts[VERDICT_NOT_SELF]} · производителя нет "
        f"{counts[VERDICT_NO_PRODUCER]} · форма не разобрана "
        f"{counts[VERDICT_SHAPE]} · чтение вне класса "
        f"{counts[VERDICT_OUTSIDE]})",
        f"  ВИЛКА населения: {counts[VERDICT_RED]} … "
        f"{counts[VERDICT_RED] + counts[VERDICT_GUARD_WEAK] + unmeasured}",
    ]
    for member in known_member_state(census):
        out.append(f"  известный член {member['adr']}: {member['file']}::"
                   f"{member['cls']}.{member['attr']}[\"{member['key']}\"] — "
                   f"{member['state']} ({member['why']})")
    for row in rows:
        if verdict_of(row) != VERDICT_RED:
            continue
        where = ", ".join(str(p.get("line")) for p in row["producers"][:3])
        out.append(f"  🚨 ПРЕДМЕТ  {row['file']}:{row['line']} "
                   f"{row['cls']}.{row['func']} "
                   f"{row['base']}[\"{row['key']}\"] — "
                   f"производитель без ключа, строки: {where}")
    for row in rows:
        if verdict_of(row) != VERDICT_GUARD_WEAK:
            continue
        out.append(f"  ◻️ СЛАБАЯ защита  {row['file']}:{row['line']} "
                   f"{row['base']}[\"{row['key']}\"]")
    for item in unparsed:
        out.append(f"  НЕ ИЗМЕРЕНО: {item['file']} — {item['why']}")
    out.append("— прибор только ЧИТАЕТ: ни карточек (инв. #14), ни data/, "
               "ни risk-логики —")
    return out


def verdict_code(census: dict) -> tuple[int, str]:
    """Код возврата и его причина. Исходы различимы (инв. #17)."""
    if observed(census, "files_seen", kind=int) in (None, 0):
        return 2, WHY_EMPTY_SURFACE
    rows = observed(census, "rows", kind=list) or []
    unparsed = observed(census, "unparsed", kind=list) or []
    kinds = [verdict_of(r) for r in rows]
    for member in known_member_state(census):
        if member["state"] == "НЕ ИЗМЕРЕНО" or (
                member["state"] == "в поверхности"
                and member["why"] in UNMEASURED_KINDS):
            return 2, (f"ИЗВЕСТНЫЙ ЧЛЕН класса не измерен "
                       f"({member['file']}::{member['cls']} — "
                       f"{member['state']}, {member['why']}): число предмета "
                       f"есть ответ о поверхности, которой мера не видела")
    if VERDICT_RED in kinds:
        return 1, "предмет НАЗВАН"
    if unparsed:
        return 2, f"НЕ ИЗМЕРЕНО: не разобрано файлов {len(unparsed)}"
    if VERDICT_GUARD_WEAK in kinds:
        return 1, "предмета нет, есть кандидаты СЛАБОЙ защиты"
    if any(k in UNMEASURED_KINDS for k in kinds):
        return 1, "предмета нет, но есть НЕ ИЗМЕРЕННОЕ — верхняя граница названа"
    return 0, "ЗАМЕР нуля: предмета нет и неизмеренного нет"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--repo-root", default=str(_HERE.parent),
                        help="дерево, о котором отвечаем (умолчание ПЕЧАТАЕТСЯ)")
    parser.add_argument("--surface-root", action="append", default=None,
                        help="охват: каталог с *.py; можно назвать несколько")
    parser.add_argument("--json", action="store_true",
                        help="машинный отчёт вместо строк")
    args = parser.parse_args(argv)

    repo_root = pathlib.Path(args.repo_root).resolve()
    if args.surface_root:
        roots = [pathlib.Path(r).resolve() for r in args.surface_root]
        source = "названо входом --surface-root"
    else:
        roots = [repo_root / part for part in DEFAULT_SURFACE]
        source = "умолчание: " + " · ".join(DEFAULT_SURFACE)

    census = measure(repo_root, roots, source)
    code, why = verdict_code(census)
    if args.json:
        print(json.dumps({**census, "code": code, "code_why": why},
                         ensure_ascii=False, indent=2, default=str))
    else:
        for line in report(census):
            print(line)
        print(f"  вердикт: {why} (код {code})")
    return code


if __name__ == "__main__":  # pragma: no cover - CLI
    raise SystemExit(main())

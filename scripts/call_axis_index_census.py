#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ВЕРДИКТ, ДОСТАВАЕМЫЙ ЖЁСТКИМ ИНДЕКСОМ У БАЗЫ-ЗОВА — четвёртая ось ADR-1308.

ЗАЧЕМ. ADR-1308 (цикл #1489) назвал класс «вердикт достают ИНДЕКСОМ, и
отсутствие становится `KeyError`, у которого нет причины вовсе» (инв. #17).
Три формы того же класса измерены: база-СТРОКА (``t["leaf"]["ground"]``,
ADR-1309, ``scripts/row_axis_index_census.py``) · база-ПАРАМЕТР
(``census["leaf_axis"]``, ADR-1310, ``scripts/param_axis_index_census.py``) ·
база-АТРИБУТ (``self.census["ключ"]``, ADR-1311,
``scripts/attr_axis_index_census.py``). Заказ G1265 п. 5 назвал ПЕРВЫМ
кандидатом ЧЕТВЁРТУЮ форму — **базу-ЗОВ** (``self.load()["ключ"]`` ·
``build()["k"]``) — и сказал о ней прямо: «её не судит НИ ОДИН из трёх
приборов семьи (строка требует ``ast.Name``, параметр требует ``ast.Name``,
атрибут требует ``attr_path``), и население НЕ ИЗМЕРЕНО, нулём не считается».
Этот прибор мерит ЕЁ.

**«НЕ СУДИТ НИ ОДИН» ЗДЕСЬ — ЗАМЕР, А НЕ ПЕРЕСКАЗ ЗАКАЗА.** Сверка
утверждения с самим собой ничего не доказывает (урок ADR-1286), поэтому проба
``the_three_siblings_are_blind_to_a_call_base`` подаёт НАСТОЯЩИМ дверям
``row_axis_index_census.axis_reads`` · ``param_axis_index_census.param_reads``
· ``attr_axis_index_census.attr_reads`` ОДНУ сцену в ЧЕТЫРЁХ написаниях и
требует РАЗНЫХ ответов. Замер цикла #1457 на тех самых дверях:

===================== ======== ========== =========
сцена                  row      param      attr
===================== ======== ========== =========
база-ЗОВ                    0          0         0
база-ИМЯ (параметр)         0          1         0
база-АТРИБУТ                0          0         1
база-СТРОКА (``for``)       1          0         0
===================== ======== ========== =========

Нули в первой строке и есть «по построению»; единицы по диагонали — обратная
половина, без которой «молчат все» было бы неотличимо от «двери сломаны»
(урок: обратная половина, ничего не увидевшая, половиной не является).

**ФОРМА ЧЕТВЁРТАЯ, И СХЛОПНУТЬ ЕЁ В СОСЕДНЮЮ НЕЛЬЗЯ — ПРОИЗВОДИТЕЛЬ
РАЗРЕШАЕТСЯ ИНАЧЕ.** У строки базу связывает цель ``for``, и производителя
видно по КОЛЛЕКЦИИ. У параметра базу связывает зов, и производитель
разрешается АДРЕСОМ ВЫЗОВА — словарь ПРИХОДИТ в функцию аргументом. У
атрибута базу связывает присваивание ``self.<атрибут> = …`` в том же классе.
Здесь словарь не связан НИ С ЧЕМ: он **ВОЗВРАЩЁН** из зова и прочитан на
месте, поэтому производитель есть САМ ЗВАНЫЙ — и разрешается он по ФОРМЕ
ЗОВА: ``self.<имя>()`` ведёт в метод ТОГО ЖЕ класса, голый ``<имя>()`` — в
функцию ТОГО ЖЕ модуля, а точка перед именем говорит о ЧУЖОМ объекте
(``callee_of``, урок ADR-1310: форма зова есть часть адреса).

**РОДА «КЛЮЧ КЛАДЁТ САМ ЧИТАТЕЛЬ» У ЭТОЙ ФОРМЫ НЕТ, И ЭТО СВОЙСТВО ФОРМЫ, А
НЕ ЗАБЫТЫЙ ИСХОД.** У трёх соседей словарь связан именем, поэтому между
созданием и чтением в него можно дописать ключ (``self.x["k"] = …``), и у
всех троих этот род объявлен. Возвращённый зовом словарь именем не связан
вовсе: дописать в него между зовом и индексом негде — следующий зов вернёт
ДРУГОЙ объект. Ключи, дописанные ВНУТРИ званого, уже учтены самим
``returned_shape``.

**ГРЕПОМ НЕЛЬЗЯ** (урок ADR-1074/1309/1310/1311): ``load()["k"]`` набирают и
в f-строках, и в прозе, и в докстрингах соседних приборов — в том числе в
этом. Здесь всё меряется AST.

ТРИ СОСТОЯНИЯ ЗАЩИТЫ, И СРЕДНЕЕ НЕ СХЛОПЫВАЕТСЯ НИ В ОДНО ИЗ КРАЙНИХ —
дословно порядок соседей, потому что предмет тот же:

* защита ПО КЛЮЧУ — ``if "ключ" in self.load()`` · ``self.load().get("ключ")``
  · перехват ``KeyError`` объемлющим ``try``;
* защита СЛАБАЯ — объемлющее условие называет ТОТ ЖЕ ЗОВ, но не КЛЮЧ. Это
  ВЕРХНЯЯ ГРАНИЦА защиты, а не защита;
* защиты НЕТ — падение возможно ровно здесь.

ОХРАНА РАННИМ ВЫХОДОМ и КОРОТКОЕ ЗАМЫКАНИЕ ``and`` считаются защитой: обе
формы отвергнуты ЗАМЕРОМ у соседа по параметру (#1491 — без первой 15 находок
из 25 ложны, без второй 3 из 8) и здесь не перемеряются заново.

ОХВАТ — ВХОД, А НЕ КОНСТАНТА (урок ADR-1219): ``--surface-root`` можно
назвать сколько угодно раз, умолчание ПЕЧАТАЕТСЯ. Корень без единого ``*.py``
— ТРЕТИЙ исход (код 2), а не ноль.

ЧЕГО ПРИБОР НЕ ЗАКРЫВАЕТ.

* **Зов ЧУЖОГО объекта** (``json.loads(s)["k"]`` · ``resp.json()["k"]`` ·
  ``mod.build()["k"]``) судится родом ``callee_foreign`` и идёт в НЕ
  ИЗМЕРЕНО: званого в этом модуле нет, а разрешать его значило бы выдумать
  производителя. Нулём этот род не считается и ПЕЧАТАЕТСЯ своей строкой.
* **Зов зова** (``factory()()["k"]``) и зов выражения (``(a or b)()["k"]``)
  дают ``call_shape_unknown``: адреса у такого званого нет вовсе.
* ``self.<имя>()``, прочитанный ВНЕ класса, — род ``outside_class``: ``self``
  там обычное имя, и класса-области у него нет по построению.
* **ОДИН ХОП, как у всех трёх соседей**: форма берётся у ``return`` самого
  званого. Званый, возвращающий результат ЕЩЁ одного зова, даёт
  ``shape_unresolved`` — «не разобрано», а не «пусто».
* **Званый, объявленный в БАЗОВОМ классе** либо подмешанный извне, даёт
  ``no_producer``: «не нашёл» и «нет ключа» РАЗЛИЧИМЫ, и выдумывать
  производителя у чужой иерархии нельзя. То же у голого имени, пришедшего
  ``from x import build``: адрес ведёт за пределы модуля.
* Прибор судит ПРИСУТСТВИЕ ключа у производителя, а не ПРАВОТУ значения.
* Защита, разнесённая по булеву выражению через ``or``, защитой не считается
  — ошибка в сторону НАХОДКИ, и она названа.
* Прибор только ЧИТАЕТ: ни карточек (инв. #14), ни ``data/``, ни risk-логики.

Только stdlib. Коды возврата: **0** — ЗАМЕР нуля · **1** — предмет либо
названная верхняя граница · **2** — НЕ ИЗМЕРЕНО (охват пуст, файл не
разобран либо известный член класса не измерен).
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

# Двери разбора, общие с ТРЕМЯ соседними осями, ВВОЗЯТСЯ, а не переписываются:
# разойдись они — прибор пускал бы через себя ровно ту форму, из-за которой
# понадобился (урок ADR-1060 п. 3 про ЕДИНСТВЕННУЮ дверь разбора).
import row_axis_index_census as _rowaxis  # noqa: E402
import param_axis_index_census as _paramaxis  # noqa: E402
import attr_axis_index_census as _attraxis  # noqa: E402

_string_key = _rowaxis._string_key
surface_files = _rowaxis.surface_files
_rel = _rowaxis._rel

_is_terminal = _paramaxis._is_terminal
_handler_names = _paramaxis._handler_names
_KEY_CATCHES = _paramaxis._KEY_CATCHES
returned_shape = _paramaxis.returned_shape
callee_of = _paramaxis.callee_of

attr_path = _attraxis.attr_path
_class_body_nodes = _attraxis._class_body_nodes
class_scopes = _attraxis.class_scopes

DEFAULT_SURFACE = ("scripts", "spa_core")

VERDICT_CLEAN = "clean"
VERDICT_RED = "subject_red"
VERDICT_GUARDED = "guarded"
VERDICT_GUARD_WEAK = "guard_weak"
VERDICT_NO_PRODUCER = "no_producer"
VERDICT_SHAPE = "shape_unresolved"
VERDICT_FOREIGN = "callee_foreign"
VERDICT_UNKNOWN_CALL = "call_shape_unknown"
VERDICT_OUTSIDE = "outside_class"

#: Предмет — ровно один род: падение возможно сегодня.
SUBJECT_KINDS = (VERDICT_RED,)
#: Верхняя граница защиты. В предмет НЕ входит и в «чисто» НЕ входит.
WEAK_KINDS = (VERDICT_GUARD_WEAK,)
#: НЕ ИЗМЕРЕНО — каждый род со СВОЕЙ причиной, и ни один не ноль.
UNMEASURED_KINDS = (VERDICT_NO_PRODUCER, VERDICT_SHAPE, VERDICT_FOREIGN,
                    VERDICT_UNKNOWN_CALL, VERDICT_OUTSIDE)

GUARD_NONE = "none"
GUARD_KEY = "key"
GUARD_WEAK = "weak"

WHY_NO_PRODUCER = ("званого с этим именем в модуле/классе нет — «не нашёл» и "
                   "«нет ключа» РАЗЛИЧИМЫ")
WHY_SHAPE = "возвращаемое званым не сводится к словарю с известными ключами"
WHY_FOREIGN = ("зовут ЧУЖОЙ объект (точка перед именем) — производителя вне "
               "этого модуля разрешать нечем")
WHY_UNKNOWN_CALL = ("у званого нет адреса: зовут зов либо выражение, а не имя "
                    "и не `self.<имя>`")
WHY_OUTSIDE = ("`self.<имя>()` прочитан вне класса: `self` здесь обычное имя, "
               "класса-области нет")
WHY_EMPTY_SURFACE = "в названном охвате нет ни одного *.py"

#: Известные члены класса — ЗАМЕР цикла #1457 (вершина `4bf2f235d`). Член,
#: вписанный сюда, превращает позднейшее ослепление мерки в ОТКАЗ (код 2), а
#: не в тихий ноль (урок ADR-1310 п. 4, двадцать второй урок о приёмке).
#: Пустой кортеж означал бы «ни одного члена НЕ НАЗВАНО», и это было бы
#: ЗАМЕРОМ состояния реестра, а не забывчивостью.
KNOWN_MEMBERS: tuple[dict, ...] = ()


# --------------------------------------------------------------------------- #
#                      ЕДИНСТВЕННЫЕ ДВЕРИ РАЗБОРА (AST)                        #
# --------------------------------------------------------------------------- #
def call_path(node: ast.expr) -> str | None:
    """Адрес зова как текст (``self.load()`` · ``build()``) — или ``None``.

    Личность базы-зова есть АДРЕС ЗВАНОГО, а не весь текст зова: аргументы в
    неё не входят намеренно — форма возвращаемого словаря берётся у ``return``
    званого и от аргументов не зависит, а считать два зова одного званого
    разными объектами значило бы развалить и защиту, и производителя.
    """
    if not isinstance(node, ast.Call):
        return None
    func = node.func
    if isinstance(func, ast.Name):
        return f"{func.id}()"
    path = attr_path(func)
    if path is None:
        return None
    return f"{path}()"


def callee_scope(node: ast.Call) -> str:
    """Где искать званого: ``"class"`` · ``"module"`` · ``"foreign"``.

    Это НЕ избыточный гейт к ``callee_of``: тот отвечает ИМЕНЕМ званого, а
    область, в которой имя надо искать, у двух своих форм РАЗНАЯ — метод
    живёт в ``ClassDef``, функция модуля в ``Module``. Спроси одну вместо
    другой — и производитель либо не найдётся никогда, либо найдётся чужой.
    """
    func = node.func
    if isinstance(func, ast.Name):
        return "module"
    if isinstance(func, ast.Attribute):
        base = func.value
        if isinstance(base, ast.Name) and base.id == "self":
            return "class"
        return "foreign"
    return "foreign"


def _guard_of_test(test: ast.expr, base: str, key: str) -> str:
    """Что объемлющее условие говорит о паре «адрес зова · ключ».

    Возвращает ``GUARD_KEY`` (назван и зов, и ключ), ``GUARD_WEAK`` (назван
    только зов) либо ``GUARD_NONE``. Склеить средний ответ с крайним значило
    бы либо выдумать защиту, либо выдумать находку.
    """
    weak = False
    for node in ast.walk(test):
        if isinstance(node, ast.Compare) and isinstance(
                node.ops[0], (ast.In, ast.NotIn)):
            left = _string_key(node.left)
            right = node.comparators[0]
            if left == key and call_path(right) == base:
                return GUARD_KEY
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
            holder = node.func.value
            if (node.func.attr in ("get", "setdefault")
                    and call_path(holder) == base
                    and node.args and _string_key(node.args[0]) == key):
                return GUARD_KEY
        if isinstance(node, ast.Call) and call_path(node) == base:
            weak = True
    return GUARD_WEAK if weak else GUARD_NONE


def call_reads(tree: ast.AST) -> list[dict]:
    """Жёсткие чтения ``<зов>["КЛЮЧ"]`` с состоянием защиты.

    Обход ОБЛАСТНОЙ: читающая функция и класс запоминаются у КАЖДОГО чтения —
    у формы ``self.<имя>()`` производитель живёт в ТОМ ЖЕ классе, а защита в
    объемлющем блоке ЭТОЙ функции.
    """
    out: list[dict] = []

    def record(node: ast.Subscript, func: str, cls: str, tries: int,
               tests: list[ast.expr]) -> None:
        key = _string_key(node.slice)
        if key is None:
            return
        call = node.value
        if not isinstance(call, ast.Call):
            return
        base = call_path(call)
        scope = callee_scope(call)
        if tries:
            guard, why = GUARD_KEY, "перехват KeyError объемлющим try"
        else:
            guard, why = GUARD_NONE, ""
            if base is not None:
                for test in tests:
                    got = _guard_of_test(test, base, key)
                    if got == GUARD_KEY:
                        guard = GUARD_KEY
                        why = "условие называет и зов, и ключ"
                        break
                    if got == GUARD_WEAK:
                        guard = GUARD_WEAK
                        why = ("условие называет ТОТ ЖЕ ЗОВ, но не КЛЮЧ — "
                               "верхняя граница защиты")
        out.append({"func": func, "cls": cls, "base": base, "key": key,
                    "callee": callee_of(call.func, foreign=False),
                    "scope": scope, "line": node.lineno,
                    "guard": guard, "guard_why": why})

    def visit_block(stmts: list[ast.stmt], func: str, cls: str, tries: int,
                    tests: list[ast.expr]) -> None:
        here = list(tests)
        for stmt in stmts:
            visit(stmt, func, cls, tries, here)
            if (isinstance(stmt, ast.If) and not stmt.orelse
                    and _is_terminal(stmt.body)):
                # ОХРАНА РАННИМ ВЫХОДОМ: ниже по блоку условие ложно.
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
            # доходит, если левый ложен. Род отвергнут замером у соседа по
            # параметру (#1491), здесь не перемеряется.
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
            # Форму базы отсеивает `record`: у не-зова он выходит молча.
            # Отдельного `isinstance(node.value, ast.Call)` здесь НЕТ
            # намеренно — он был бы ИЗБЫТОЧНЫМ ГЕЙТОМ ровно того рода, что
            # мутация M33 цикла #1492 (ADR-1311): гейт, который не убьёт ни
            # одна мутация, выглядит как проверка и ею не является.
            record(node, func, cls, tries, tests)
        for child in ast.iter_child_nodes(node):
            visit(child, func, cls, tries, tests)

    visit(tree, "", "", 0, [])
    return out


def module_function_nodes(tree: ast.AST) -> dict[str, ast.AST]:
    """Функции модуля верхнего уровня по имени — адреса ОДНОГО хопа.

    Одноимённых функций быть не должно; если они есть, область неоднозначна и
    ВЫДУМЫВАТЬ производителя нельзя (дословно порядок ``class_scopes``).
    """
    out: dict[str, ast.AST] = {}
    seen: set[str] = set()
    for node in ast.iter_child_nodes(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            if node.name in seen:
                out.pop(node.name, None)
                continue
            seen.add(node.name)
            out[node.name] = node
    return out


def class_method_nodes(cls: ast.ClassDef) -> dict[str, ast.AST]:
    """Методы класса по имени, НЕ ЗАХОДЯ во вложенные ``ClassDef``.

    Вложенный класс свой ``self`` не отдаёт: там это другой объект, и считать
    его метод званым значило бы ВЫДУМАТЬ производителя (урок ADR-1298 про
    ОБЛАСТЬ имени; у соседа по атрибуту тот же порядок).
    """
    out: dict[str, ast.AST] = {}
    seen: set[str] = set()
    for node in _class_body_nodes(cls):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            if node.name in seen:
                out.pop(node.name, None)
                continue
            seen.add(node.name)
            out[node.name] = node
    return out


def verdict_of(row: dict) -> str:
    """Вердикт строки переписи — через каноническую ``observed`` (инв. #17).

    Строка, которую произвёл зовущий без вердикта, есть НАЗВАННОЕ отсутствие,
    а не ``KeyError``: прибор про этот класс не вправе быть его же членом
    (урок ADR-1308 — ровно тем падением класс и открылся).
    """
    verdict = observed(row, "verdict", kind=str)
    if verdict is None:
        return VERDICT_SHAPE
    return verdict


def known_member_state(census: dict) -> list[dict]:
    """Где в переписи оказался КАЖДЫЙ известный член класса.

    Потерять известный член молча — худший исход меры: «починено» и «мерка
    ослепла» обязаны быть РАЗЛИЧИМЫ (урок ADR-1309/1310/1311).
    """
    rows = observed(census, "rows", kind=list) or []
    unparsed = {u.get("file") for u in (observed(census, "unparsed", kind=list)
                                       or [])}
    out: list[dict] = []
    for member in KNOWN_MEMBERS:
        found = [r for r in rows
                 if r.get("file") == member["file"]
                 and r.get("base") == member["base"]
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
    """Перепись ЧЕТВЁРТОЙ оси класса ADR-1308 по названному охвату."""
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
        mod_funcs = module_function_nodes(tree)
        for read in call_reads(tree):
            rows.append(_judge(read, rel, classes, mod_funcs))
    return {"surface_source": surface_source, "files_seen": len(files),
            "files_parsed": parsed, "rows": rows, "unparsed": unparsed,
            "repo_root": str(repo_root)}


def _judge(read: dict, rel: str, classes: dict[str, ast.ClassDef],
           mod_funcs: dict[str, ast.AST]) -> dict:
    """Вердикт одному чтению. Порядок родов — от САМОГО частного к общему."""
    row = {**read, "file": rel, "producer_line": None}
    if read["base"] is None:
        return {**row, "verdict": VERDICT_UNKNOWN_CALL,
                "why": WHY_UNKNOWN_CALL}
    if read["callee"] is None:
        # Дверь ОДНА. Плечо `read["scope"] == "foreign" or …` стояло здесь и
        # было ИЗБЫТОЧНЫМ ГЕЙТОМ: `callee_of` возвращает имя ТОЛЬКО у голого
        # зова и у `self.<имя>`, то есть при `scope == "foreign"` оно всегда
        # `None`. Равенство ИЗМЕРЕНО на живой поверхности (цикл #1457): 5735
        # строк и ОДИН отпечаток вердиктов `135a1b86…` у кода с плечом и без
        # него. Избыточный гейт СНИМАЮТ (урок ADR-1073 и M33 цикла #1492):
        # оставленный, он выглядит как проверка, которой не убьёт ни одна
        # мутация. Ответ `"foreign"` у `callee_scope` остаётся ОТЧЁТНЫМ полем
        # строки, и его держит отдельная сцена приёмки.
        return {**row, "verdict": VERDICT_FOREIGN, "why": WHY_FOREIGN}
    if read["scope"] == "class":
        cls = classes.get(read["cls"] or "")
        if cls is None:
            return {**row, "verdict": VERDICT_OUTSIDE, "why": WHY_OUTSIDE}
        callees = class_method_nodes(cls)
    else:
        callees = mod_funcs
    if read["guard"] == GUARD_KEY:
        return {**row, "verdict": VERDICT_GUARDED, "why": read["guard_why"]}
    callee = callees.get(read["callee"])
    if callee is None:
        return {**row, "verdict": VERDICT_NO_PRODUCER, "why": WHY_NO_PRODUCER}
    row["producer_line"] = getattr(callee, "lineno", None)
    keys = returned_shape(callee)
    if keys is None:
        return {**row, "verdict": VERDICT_SHAPE, "why": WHY_SHAPE}
    if read["key"] in keys:
        return {**row, "verdict": VERDICT_CLEAN,
                "why": "званый возвращает этот ключ"}
    if read["guard"] == GUARD_WEAK:
        return {**row, "verdict": VERDICT_GUARD_WEAK, "why": read["guard_why"]}
    return {**row, "verdict": VERDICT_RED,
            "why": "званый этот ключ НЕ возвращает, защиты нет"}


def report(census: dict) -> list[str]:
    """Строки отчёта. Числа РАЗНОГО рода в одно не складываются."""
    rows = observed(census, "rows", kind=list) or []
    unparsed = observed(census, "unparsed", kind=list) or []
    kinds = [verdict_of(r) for r in rows]
    counts = {kind: kinds.count(kind) for kind in (
        VERDICT_RED, VERDICT_GUARD_WEAK, VERDICT_GUARDED, VERDICT_CLEAN,
        VERDICT_NO_PRODUCER, VERDICT_SHAPE, VERDICT_FOREIGN,
        VERDICT_UNKNOWN_CALL, VERDICT_OUTSIDE)}
    unmeasured = sum(counts[k] for k in UNMEASURED_KINDS)
    out = [
        f"охват: {census.get('surface_source')} "
        f"(файлов {census.get('files_seen')}, разобрано "
        f"{census.get('files_parsed')})",
        "ВЕРДИКТ ЖЁСТКИМ ИНДЕКСОМ У БАЗЫ-ЗОВА — четвёртая ось ADR-1308",
        f"  кандидатов формы: {len(rows)}",
        f"  🚨 ПРЕДМЕТ (падение возможно сегодня): {counts[VERDICT_RED]}",
        f"  ◻️ СЛАБАЯ защита (условие назвало зов, не ключ): "
        f"{counts[VERDICT_GUARD_WEAK]}",
        f"  🛡 защищено ПО КЛЮЧУ: {counts[VERDICT_GUARDED]}",
        f"  ✅ чисто: {counts[VERDICT_CLEAN]}",
        f"  НЕ ИЗМЕРЕНО: {unmeasured} (зовут ЧУЖОЙ объект "
        f"{counts[VERDICT_FOREIGN]} · званого в модуле/классе нет "
        f"{counts[VERDICT_NO_PRODUCER]} · форма возвращаемого не разобрана "
        f"{counts[VERDICT_SHAPE]} · у званого нет адреса "
        f"{counts[VERDICT_UNKNOWN_CALL]} · чтение вне класса "
        f"{counts[VERDICT_OUTSIDE]})",
        f"  ВИЛКА населения: {counts[VERDICT_RED]} … "
        f"{counts[VERDICT_RED] + counts[VERDICT_GUARD_WEAK] + unmeasured}",
    ]
    for member in known_member_state(census):
        out.append(f"  известный член {member['adr']}: {member['file']}::"
                   f"{member['base']}[\"{member['key']}\"] — "
                   f"{member['state']} ({member['why']})")
    for row in rows:
        if verdict_of(row) != VERDICT_RED:
            continue
        out.append(f"  🚨 ПРЕДМЕТ  {row['file']}:{row['line']} "
                   f"{row['cls']}.{row['func']} "
                   f"{row['base']}[\"{row['key']}\"] — званый без ключа, "
                   f"строка званого: {row['producer_line']}")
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
                       f"({member['file']}::{member['base']} — "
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

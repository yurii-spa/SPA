#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ВЕРДИКТ, ДОСТАВАЕМЫЙ ЖЁСТКИМ ИНДЕКСОМ У ПАРАМЕТРА — вторая ось ADR-1308.

ЗАЧЕМ. ADR-1308 (цикл #1489) назвал у своего предмета ДВЕ половины: вердикт
У СТРОКИ (``t["leaf"]["ground"]``) и КЛЮЧ ОСИ У ПЕРЕПИСИ
(``census["leaf_axis"]``). Население первой измерил прибор
``scripts/row_axis_index_census.py`` (ADR-1309), и он сам объявил, чего не
судит: «ось КЛЮЧА ОСИ У ПЕРЕПИСИ этим прибором НЕ судится: там база —
ПАРАМЕТР функции, а не переменная цикла. Население этой формы НЕ ИЗМЕРЕНО».
Этот прибор мерит ЕЁ.

**ФОРМА ДРУГАЯ, И СХЛОПНУТЬ ЕЁ В СОСЕДНЮЮ НЕЛЬЗЯ.** У строки база связана
целью ``for``/comprehension, и производителя видно по КОЛЛЕКЦИИ. У параметра
базу связывает ЗОВ, поэтому вопрос «кто подал этот словарь» разрешается
адресом вызова, а не коллекцией; индекс при этом ОДИН (``census["ключ"]``), а
не два. Мерка соседа на этой форме молчит ПО ПОСТРОЕНИЮ, а не ошибается.

**ГРЕПОМ НЕЛЬЗЯ** (урок ADR-1074/1309): слово ``census`` стои́т в прозе почти
каждого прибора дерева, а ключ оси набирают и одинарными кавычками внутри
f-строки — ровно так ADR-1309 нашёл одиннадцатый жёсткий индекс, которого
``grep`` не видел. Здесь всё меряется AST.

ТРИ СОСТОЯНИЯ ЗАЩИТЫ, И СРЕДНЕЕ НЕ СХЛОПЫВАЕТСЯ НИ В ОДНО ИЗ КРАЙНИХ.
Жёсткий индекс падает только у НЕЗАЩИЩЁННОГО чтения, поэтому защита есть
отдельная ось, а не оговорка:

* защита ПО КЛЮЧУ — ``if "ключ" in param`` · ``param.get("ключ")`` ·
  перехват ``KeyError``: падения нет, и это ЗАМЕР, а не догадка;
* защита СЛАБАЯ — объемлющее условие называет ПАРАМЕТР, но не КЛЮЧ
  (``if is_protocol_context(protocols): protocols["protocol"]``). Это ВЕРХНЯЯ
  ГРАНИЦА защиты: ключ может проверяться внутри названной функции, а может и
  нет, и прибор об этом не знает. Замер #1491: без этого рода ВОСЕМЬ находок
  семейства ``spa_core/analytics/*`` были ЛОЖНЫ при чтении — род отвергнут
  ЗАМЕРОМ, а не вкусом, и понижен, а не выброшен;
* защиты НЕТ — падение возможно ровно здесь.

ПРОИЗВОДИТЕЛЬ — АДРЕС ЗОВА, И ТОЛЬКО ОН. Форма словаря берётся у аргумента,
связанного с параметром в зове функции: словарный литерал на месте · имя,
которому в ОБЛАСТИ ЗОВА присвоен словарный литерал · имя, которому присвоен
результат функции ТОГО ЖЕ модуля, возвращающей словарный литерал. Ключи,
дописанные ПОСЛЕ создания (``name["k"] = ...``), считаются присутствующими —
иначе прибор выдумывал бы находку там, где словарь дособирают построчно.
``.update(...)`` / ``**`` делают форму НЕ РАЗОБРАННОЙ, а не пустой.

ОДИН ХОП — тот же, что у соседа и по той же причине: сцена живёт в чужом
файле, который называет разбираемый ``*.py`` СТРОКОВЫМ ЛИТЕРАЛОМ (так его
грузят все приборы дерева) и отдаёт свой словарь в зов функции этого модуля.
Производитель за общим помощником числится ВНЕ поверхности.

ОХВАТ — ВХОД, А НЕ КОНСТАНТА (урок ADR-1219): ``--surface-root`` можно назвать
сколько угодно раз, умолчание ПЕЧАТАЕТСЯ. Корень без единого ``*.py`` — ТРЕТИЙ
исход, а не ноль.

ЧЕГО ПРИБОР НЕ ЗАКРЫВАЕТ.

* Прибор судит ПРИСУТСТВИЕ ключа у производителя, а не ПРАВОТУ значения.
* Параметр, который в теле ПЕРЕПРИСВОЕН, снимается в ``param_rebound``: форма
  у чтения тогда не есть форма аргумента, и судить её нечем.
* Защита, разнесённая по булеву выражению (``param.get(k) and param[k]``),
  защитой не считается — ошибка в сторону НАХОДКИ, и она названа.
* Производитель за ДВУМЯ хопами и зов через общего помощника вне поверхности.
* Прибор только ЧИТАЕТ: ни карточек (инв. #14), ни ``data/``, ни risk-логики.

Только stdlib. Коды возврата: **0** — ЗАМЕР нуля · **1** — предмет либо
названная верхняя граница · **2** — НЕ ИЗМЕРЕНО (охват пуст).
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

# Двери разбора, общие с соседней осью, ВВОЗЯТСЯ, а не переписываются: разойдись
# они — прибор пускал бы через себя ровно ту форму, из-за которой понадобился
# (урок ADR-1060 п. 3 про единственную дверь разбора).
import row_axis_index_census as _rowaxis  # noqa: E402

_string_key = _rowaxis._string_key
_dict_keys = _rowaxis._dict_keys
py_names_mentioned = _rowaxis.py_names_mentioned
module_functions = _rowaxis.module_functions
surface_files = _rowaxis.surface_files
_rel = _rowaxis._rel
_scope_nodes = _rowaxis._scope_nodes

#: Умолчание охвата. ПЕЧАТАЕТСЯ всегда — молча подставленный корень хуже
#: ошибки: читатель не узнает, о чьём дереве ему ответили.
DEFAULT_SURFACE = ("scripts", "spa_core")

VERDICT_CLEAN = "clean"
VERDICT_RED = "subject_red"
VERDICT_GUARDED = "guarded"
VERDICT_GUARD_WEAK = "guard_weak"
VERDICT_REBOUND = "param_rebound"
VERDICT_NO_CALL = "no_call_site"
VERDICT_SHAPE = "shape_unresolved"
VERDICT_SELF = "self_written"

WHY_SELF = ("ключ кладёт в параметр САМА читающая функция ВЫШЕ чтения — "
            "производитель здесь ни при чём")

#: Род, который СЧИТАЕТСЯ предметом (нижняя граница вилки).
SUBJECT_KINDS = (VERDICT_RED,)
#: Верхняя граница: защита названа, но КЛЮЧ ею не назван.
WEAK_KINDS = (VERDICT_GUARD_WEAK,)
#: Роды, которые НЕ ИЗМЕРЕНЫ и нулём не считаются (тоже верх вилки).
UNMEASURED_KINDS = (VERDICT_REBOUND, VERDICT_NO_CALL, VERDICT_SHAPE)

GUARD_NONE = "none"
GUARD_KEY = "key"
GUARD_WEAK = "weak"

WHY_NO_CALL = "зова этой функции не нашлось ни в файле, ни за один хоп"
WHY_SHAPE = "аргумент зова не сводится к словарю с известными ключами"
WHY_REBOUND = "параметр ПЕРЕПРИСВОЕН в теле — форма чтения не есть форма аргумента"
WHY_EMPTY_SURFACE = "в названном охвате нет ни одного *.py"
WHY_UPDATE = "форму дособирают `.update(...)` либо `**` — ключи НЕ РАЗОБРАНЫ"

#: Известный член класса — вторая половина ADR-1308. На вершине, где чтение
#: уже идёт ЧЕРЕЗ ДВЕРЬ (`_axis_of`), члена в поверхности нет ПО ПОСТРОЕНИЮ, и
#: прибор обязан сказать это РАЗДЕЛЬНО с «не нашёл»: иначе «починено» и
#: «мерка ослепла» выглядели бы одинаково.
KNOWN_MEMBERS = (
    {"file": "scripts/dynamic_import_battery_census.py",
     "func": "_leaf_report", "param": "census", "key": "leaf_axis",
     "adr": "ADR-1308 (вторая половина)"},
)

#: Исключения, перехват которых делает жёсткий индекс защищённым.
_KEY_CATCHES = {"KeyError", "LookupError", "Exception", "BaseException"}


# --------------------------------------------------------------------------- #
#                      ЕДИНСТВЕННЫЕ ДВЕРИ РАЗБОРА (AST)                        #
# --------------------------------------------------------------------------- #
def declared_params(node: ast.AST) -> set[str]:
    """Имена параметров функции — ТОЛЬКО те, чьё значение есть один объект.

    ``*args``/``**kwargs`` исключены намеренно: ``kwargs["ключ"]`` спрашивает
    не поданный словарь, а СОБРАННЫЙ интерпретатором, и производителя у него
    нет по построению.
    """
    if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
        return set()
    args = node.args
    named = list(args.posonlyargs) + list(args.args) + list(args.kwonlyargs)
    return {a.arg for a in named}


def rebound_params(node: ast.AST) -> set[str]:
    """Параметры, которым в теле присвоено НОВОЕ значение.

    Присваивание имени целиком (``param = ...``, ``for param in ...``) рвёт
    связь с аргументом; дозапись ключа (``param["k"] = ...``) — не рвёт.
    """
    out: set[str] = set()
    for child in ast.walk(node):
        targets: list[ast.expr] = []
        if isinstance(child, ast.Assign):
            targets = list(child.targets)
        elif isinstance(child, (ast.AugAssign, ast.AnnAssign)):
            targets = [child.target]
        elif isinstance(child, (ast.For, ast.AsyncFor)):
            targets = [child.target]
        elif isinstance(child, ast.withitem):
            targets = [child.optional_vars] if child.optional_vars else []
        for target in targets:
            if isinstance(target, ast.Name):
                out.add(target.id)
            elif isinstance(target, (ast.Tuple, ast.List)):
                for item in target.elts:
                    if isinstance(item, ast.Name):
                        out.add(item.id)
    return out


def _guard_of_test(test: ast.expr, param: str, key: str) -> str:
    """Что объемлющее условие говорит о ПАРЕ «параметр · ключ».

    Возвращает ``GUARD_KEY`` (назван и параметр, и ключ), ``GUARD_WEAK``
    (назван только параметр) либо ``GUARD_NONE``. Склеить средний ответ с
    крайним значило бы либо выдумать защиту, либо выдумать находку.
    """
    weak = False
    for node in ast.walk(test):
        if isinstance(node, ast.Compare) and isinstance(
                node.ops[0], (ast.In, ast.NotIn)):
            left = _string_key(node.left)
            right = node.comparators[0]
            if left == key and isinstance(right, ast.Name) and right.id == param:
                return GUARD_KEY
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
            base = node.func.value
            if (node.func.attr in ("get", "setdefault")
                    and isinstance(base, ast.Name) and base.id == param
                    and node.args and _string_key(node.args[0]) == key):
                return GUARD_KEY
        if isinstance(node, ast.Name) and node.id == param:
            weak = True
    return GUARD_WEAK if weak else GUARD_NONE


def _is_terminal(stmts: list[ast.stmt]) -> bool:
    """Кончается ли ветка выходом: ``return``/``raise``/``continue``/``break``.

    Нужно для ОХРАНЫ РАННИМ ВЫХОДОМ — самой частой формы защиты в дереве
    (замер #1491: 15 из 25 первых находок были ею, и все пятнадцать ЛОЖНЫ).
    """
    return bool(stmts) and isinstance(
        stmts[-1], (ast.Return, ast.Raise, ast.Continue, ast.Break))


def param_reads(tree: ast.AST) -> list[dict]:
    """Жёсткие чтения ``param["КЛЮЧ"]`` с измеренным состоянием защиты.

    Обход ОБЛАСТНОЙ: параметры принадлежат функции, и спрашивать их по имени
    на весь файл значило бы приписать чтению чужую сигнатуру — дословно урок
    ADR-1298/1309 про область имени.

    **ОХРАНА РАННИМ ВЫХОДОМ — защита, и не считать её защитой значит ВЫДУМАТЬ
    находку.** ``if not result.get("measured"): return …`` защищает ВЕСЬ
    остаток блока, а не вложенную ветку; замер #1491 на вершине
    ``8fbb9682a``: редакция, видевшая только ветку, объявила предметом 15
    чтений ``render(result)`` в ``scripts/git_path_coordinate_census.py``, и
    все пятнадцать защищены ровно такой охраной.
    """
    out: list[dict] = []

    def record(node: ast.Subscript, params: set[str], rebound: set[str],
               func: str, tries: int, tests: list[ast.expr]) -> None:
        key = _string_key(node.slice)
        if key is None:
            return
        param = node.value.id
        if tries:
            guard, why = GUARD_KEY, "перехват KeyError объемлющим try"
        else:
            guard, why = GUARD_NONE, ""
            for test in tests:
                got = _guard_of_test(test, param, key)
                if got == GUARD_KEY:
                    guard = GUARD_KEY
                    why = "условие называет и параметр, и ключ"
                    break
                if got == GUARD_WEAK:
                    guard = GUARD_WEAK
                    why = ("условие называет ПАРАМЕТР, но не КЛЮЧ — верхняя "
                           "граница защиты")
        out.append({"func": func, "param": param, "key": key,
                    "line": node.lineno, "guard": guard, "guard_why": why,
                    "rebound": param in rebound})

    def visit_block(stmts: list[ast.stmt], params: set[str],
                    rebound: set[str], func: str, tries: int,
                    tests: list[ast.expr]) -> None:
        here = list(tests)
        for stmt in stmts:
            visit(stmt, params, rebound, func, tries, here)
            if (isinstance(stmt, ast.If) and not stmt.orelse
                    and _is_terminal(stmt.body)):
                here = here + [stmt.test]

    def visit(node: ast.AST, params: set[str], rebound: set[str],
              func: str, tries: int, tests: list[ast.expr]) -> None:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            inner = declared_params(node)
            inner_rebound = rebound_params(node) & inner
            visit_block(list(node.body), inner, inner_rebound, node.name, 0, [])
            return
        if isinstance(node, ast.Module):
            visit_block(list(node.body), params, rebound, func, tries, tests)
            return
        if isinstance(node, ast.Try):
            caught = any(
                name in _KEY_CATCHES
                for handler in node.handlers
                for name in _handler_names(handler))
            visit_block(list(node.body), params, rebound, func,
                        tries + (1 if caught else 0), tests)
            for child in (list(node.handlers) + list(node.orelse)
                          + list(node.finalbody)):
                visit(child, params, rebound, func, tries, tests)
            return
        if isinstance(node, ast.If):
            visit(node.test, params, rebound, func, tries, tests)
            visit_block(list(node.body), params, rebound, func, tries,
                        tests + [node.test])
            visit_block(list(node.orelse), params, rebound, func, tries, tests)
            return
        if isinstance(node, ast.BoolOp) and isinstance(node.op, ast.And):
            # КОРОТКОЕ ЗАМЫКАНИЕ — защита: до правого операнда исполнение не
            # доходит, если левый ложен. Замер #1491: без этой ветки ТРИ из
            # восьми находок (`spa_core/tests/test_tournament_tab.py`, форма
            # `if "k" in s and s["k"] is not None`) были ЛОЖНЫ.
            seen: list[ast.expr] = []
            for operand in node.values:
                visit(operand, params, rebound, func, tries, tests + seen)
                seen = seen + [operand]
            return
        if isinstance(node, (ast.For, ast.AsyncFor, ast.While, ast.With,
                             ast.AsyncWith)):
            for field, value in ast.iter_fields(node):
                if field in ("body", "orelse"):
                    visit_block(list(value), params, rebound, func, tries,
                                tests)
                elif isinstance(value, list):
                    for item in value:
                        if isinstance(item, ast.AST):
                            visit(item, params, rebound, func, tries, tests)
                elif isinstance(value, ast.AST):
                    visit(value, params, rebound, func, tries, tests)
            return
        if (isinstance(node, ast.Subscript)
                and isinstance(node.value, ast.Name)
                and isinstance(node.ctx, ast.Load)
                and node.value.id in params):
            record(node, params, rebound, func, tries, tests)
        for child in ast.iter_child_nodes(node):
            visit(child, params, rebound, func, tries, tests)

    visit(tree, set(), set(), "", 0, [])
    return out


def _handler_names(handler: ast.ExceptHandler) -> set[str]:
    """Имена, перечисленные в ``except`` — поимённо, а не «что-нибудь»."""
    kind = handler.type
    if kind is None:
        return {"BaseException"}
    nodes = list(kind.elts) if isinstance(kind, ast.Tuple) else [kind]
    out: set[str] = set()
    for node in nodes:
        if isinstance(node, ast.Name):
            out.add(node.id)
        elif isinstance(node, ast.Attribute):
            out.add(node.attr)
    return out


def returned_shape(func: ast.AST) -> set[str] | None:
    """Ключи словаря, который функция ВОЗВРАЩАЕТ, — или ``None``.

    Объединение по всем ``return``: словарь, собранный в одной ветке и не
    собранный в другой, обязан считаться НЕ РАЗОБРАННЫМ, а не пустым.
    """
    got: set[str] | None = None
    for node in ast.walk(func):
        if not isinstance(node, ast.Return) or node.value is None:
            continue
        keys: set[str] | None = None
        if isinstance(node.value, ast.Dict):
            keys = _dict_keys(node.value)
        elif isinstance(node.value, ast.Name):
            keys = _assigned_shape(func, node.value.id)
        if keys is None:
            return None
        got = keys if got is None else (got | keys)
    return got


def _assigned_shape(scope: ast.AST, name: str) -> set[str] | None:
    """Ключи словаря, присвоенного ``name`` в этой области, — или ``None``."""
    got: set[str] | None = None
    for node in ast.walk(scope):
        if not isinstance(node, ast.Assign) or len(node.targets) != 1:
            continue
        target = node.targets[0]
        if not (isinstance(target, ast.Name) and target.id == name):
            continue
        if not isinstance(node.value, ast.Dict):
            return None
        keys = _dict_keys(node.value)
        if keys is None:
            return None
        got = keys if got is None else (got | keys)
    if got is None:
        return None
    later = later_keys(scope, name)
    if later is None:
        return None
    return got | later


def later_keys(scope: ast.AST, name: str) -> set[str] | None:
    """Ключи, дописанные В ЭТУ ЖЕ переменную после создания — или ``None``.

    ``None`` значит «дособирают неразборчиво» (``.update``/``**``): считать
    такой словарь закрытым значило бы ВЫДУМАТЬ находку.
    """
    out: set[str] = set()
    for node in ast.walk(scope):
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if (isinstance(target, ast.Subscript)
                        and isinstance(target.value, ast.Name)
                        and target.value.id == name):
                    key = _string_key(target.slice)
                    if key is None:
                        return None
                    out.add(key)
        if (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                and node.func.attr == "update"
                and isinstance(node.func.value, ast.Name)
                and node.func.value.id == name):
            return None
    return out


def _trailing_name(node: ast.expr | None) -> str | None:
    """Хвостовое имя выражения: ``mod`` у ``mod`` и у ``self.mod``."""
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        return node.attr
    return None


def module_holders(tree: ast.AST, filename: str) -> dict[int, set[str]]:
    """Имена, которыми в ЧУЖОМ файле держат ЭТОТ модуль, ПО ОБЛАСТЯМ.

    **Привязка хопа по ИМЕНИ ФУНКЦИИ отвергнута ЗАМЕРОМ, а не вкусом.**
    Замер #1491 на вершине ``8fbb9682a``: первая редакция засчитывала в чужом
    файле любой зов по совпадению имени функции, и
    ``spa_core/monitoring/card_acceptance.py`` (284 названных ``*.py``,
    строка 49969 ``guard.render(report)``) стала «производителем» сразу для
    ``bounded_countdown_probe.render``, ``check_card_claim.render`` и ещё
    десятка чужих ``render``. Предмет при этой редакции — **312**; находки
    ВЫДУМАНЫ привязкой, а не найдены в мире (урок ADR-1309 про именной род).

    **ОБЛАСТЬ ОБЯЗАТЕЛЬНА, и это тоже ИЗМЕРЕНО.** Вторая редакция разрешала
    держателя по ЦЕПИ загрузки, но ФАЙЛОВОЙ картой имён — и на том же
    ``card_acceptance.py`` (50 тыс. строк, десятки проб со своими
    ``_load_*``) цепь замкнулась через чужие функции: предмет **183**, и
    строка 49969 осталась на месте. Держатель живёт в ОБЛАСТИ ФУНКЦИИ
    (дословно урок ADR-1298/1309 про область имени), поэтому разрешается он
    пообластно, а имена объемлющей области наследуются.

    Цепь та же, которой приборы дерева и грузятся: имя пути несёт литерал
    имени файла → ``spec_from_file_location(path)`` → ``module_from_spec``.
    Не разрешилось ⇒ хопа НЕТ, и строка уходит в НЕ ИЗМЕРЕНО, а не в находку.
    """
    out: dict[int, set[str]] = {}
    via_funcs: set[str] = set()
    attr_holders: set[str] = set()

    def scope(node: ast.AST, inherited: set[str]) -> None:
        own, nested = _scope_nodes(node)
        holders = set(inherited)
        for child in own:
            if not isinstance(child, (ast.Assign, ast.AnnAssign)):
                continue
            value = child.value
            if value is None:
                continue
            if any(isinstance(sub, ast.Constant) and sub.value == filename
                   for sub in ast.walk(value)):
                for target in _targets_of(child):
                    name = _trailing_name(target)
                    if name:
                        holders.add(name)
                        if isinstance(target, ast.Attribute):
                            attr_holders.add(name)
        for _ in range(4):  # цепь path → spec → mod короче четырёх шагов
            grew = False
            for child in own:
                if not isinstance(child, (ast.Assign, ast.AnnAssign)):
                    continue
                value = child.value
                if not isinstance(value, ast.Call):
                    continue
                reads = {sub.id for sub in ast.walk(value)
                         if isinstance(sub, ast.Name)} | {
                    sub.attr for sub in ast.walk(value)
                    if isinstance(sub, ast.Attribute)}
                if not (reads & (holders | via_funcs)):
                    continue
                for target in _targets_of(child):
                    name = _trailing_name(target)
                    if name and name not in holders:
                        holders.add(name)
                        grew = True
                        if isinstance(target, ast.Attribute):
                            attr_holders.add(name)
            if not grew:
                break
        out[id(node)] = holders
        for sub in nested:
            scope(sub, holders)

    # ДВА ЗВЕНА ЦЕПИ, КОТОРЫХ НЕ ХВАТАЛО, И ОБА ИЗМЕРЕНЫ на вершине
    # ``4c4541a9``: без них ИЗВЕСТНЫЙ ЧЛЕН класса
    # (``_leaf_report(census)["leaf_axis"]``) оставался в ``shape_unresolved``
    # — то есть мера не видела ровно того члена, ради которого написана.
    # (1) загрузчик, ЗАВЁРНУТЫЙ В ФУНКЦИЮ модуля: ``def _reader(): … return
    #     mod`` и ``self.mod = _reader()`` — имени файла в области зова нет;
    # (2) держатель, положенный в АТРИБУТ (``self.mod``): ``setUp`` и проба
    #     суть СОСЁДНИЕ области, и по дереву областей держатель до пробы не
    #     доходит, хотя у экземпляра он один по построению. Поэтому имя
    #     атрибута видно всему файлу — и ТОЛЬКО атрибута: тот же приём для
    #     обычного локального имени и есть отвергнутая замером файловая карта.
    applied: set[str] | None = None
    last_via: set[str] = set()
    for _ in range(4):
        if applied == attr_holders and last_via == via_funcs and out:
            break
        applied, last_via = set(attr_holders), set(via_funcs)
        out = {}
        scope(tree, set(applied))
        for node in ast.walk(tree):
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            here = out.get(id(node)) or set()
            for child in ast.walk(node):
                if not isinstance(child, ast.Return) or child.value is None:
                    continue
                reads = {_trailing_name(child.value)} | {
                    sub.id for sub in ast.walk(child.value)
                    if isinstance(sub, ast.Name)} | {
                    sub.attr for sub in ast.walk(child.value)
                    if isinstance(sub, ast.Attribute)}
                # Правило ТО ЖЕ, что у замыкания присваиваний: держатель может
                # уехать и ВЫРАЖЕНИЕМ (`return module_from_spec(spec)`), а не
                # только именем. Разные правила у одной цепи и есть та самая
                # половина починки, что оставляет второй сайт открытым.
                if reads & here:
                    via_funcs.add(node.name)
    return out


def _targets_of(node: ast.AST) -> list[ast.expr]:
    """Цели присваивания — одним списком для обеих форм узла."""
    if isinstance(node, ast.Assign):
        return list(node.targets)
    if isinstance(node, ast.AnnAssign):
        return [node.target]
    return []


def callee_of(func: ast.expr, foreign: bool) -> str | None:
    """Имя функции ЭТОГО модуля, которую зовут, — или ``None``.

    **ФОРМА ЗОВА ЕСТЬ ЧАСТЬ АДРЕСА, и считать её украшением значит ВЫДУМАТЬ
    производителя.** Замер #1491 на вершине ``8fbb9682a``: редакция, бравшая у
    ``ast.Attribute`` одно лишь хвостовое имя, разрешила
    ``rates_portfolio.build_report(write=False)`` в ЧУЖОМ модуле против
    СВОЕГО ``build_report`` (``spa_core/strategy_lab/portfolio_capacity.py``,
    строки 310 и 335) — и обе находки о ``_rates_desk_family`` были ЛОЖНЫ: у
    параметра стоя́ла форма чужого отчёта. Своё имя есть ГОЛЫЙ зов (и
    ``self.имя`` у метода); точка перед именем говорит о ЧУЖОМ модуле, и это
    НЕ ИЗМЕРЕНО, а не находка.

    В ЧУЖОМ файле (``foreign``) всё наоборот: там своё имя носит ДЕРЖАТЕЛЬ
    модуля, поэтому засчитывается ровно атрибутная форма, а голый зов значит
    чужую одноимённую функцию (см. ``module_holders``).
    """
    if isinstance(func, ast.Name):
        return None if foreign else func.id
    if isinstance(func, ast.Attribute):
        base = func.value
        if foreign:
            return func.attr
        if isinstance(base, ast.Name) and base.id == "self":
            return func.attr
        return None
    return None


def locally_written(func: ast.AST | None, param: str,
                    before: int) -> tuple[set[str], bool]:
    """Ключи, которые САМА читающая функция кладёт в параметр ВЫШЕ чтения.

    **Не спросить об этом значит ВЫДУМАТЬ находку.** Замер #1491 на вершине
    ``8fbb9682a``: все ТРИ оставшихся находки
    (``spa_core/trading_research/alpha_sleeve.py::_finish``) суть чтения
    ``doc["clusters"]`` / ``doc["net_return"]`` СРАЗУ ПОСЛЕ того, как их туда
    положила эта же функция — производитель у них правильно не несёт ключа, и
    падения нет ни на одном пути.

    Второй член кортежа — РАЗОБРАНО ли: ``param.update(<не литерал>)`` кладёт
    неизвестные ключи, и считать такой параметр закрытым значило бы вернуть
    ровно ту ошибку в сторону находки. Тогда ``False`` ⇒ НЕ ИЗМЕРЕНО.

    Порядок меряется НОМЕРОМ СТРОКИ: запись в ветке, которой чтение не
    принадлежит, зачтётся — ошибка в сторону ЧИСТО, и она названа.
    """
    if func is None:
        return set(), True
    keys: set[str] = set()
    resolved = True
    for node in ast.walk(func):
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if (isinstance(target, ast.Subscript)
                        and isinstance(target.value, ast.Name)
                        and target.value.id == param
                        and getattr(node, "lineno", 0) < before):
                    key = _string_key(target.slice)
                    if key is None:
                        resolved = False
                    else:
                        keys.add(key)
        if (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                and node.func.attr in ("update", "setdefault")
                and isinstance(node.func.value, ast.Name)
                and node.func.value.id == param):
            if node.func.attr == "setdefault" and node.args:
                key = _string_key(node.args[0])
                if key is not None:
                    keys.add(key)
                    continue
            arg = node.args[0] if node.args else None
            got = _dict_keys(arg) if isinstance(arg, ast.Dict) else None
            if got is None:
                resolved = False
            else:
                keys |= got
    return keys, resolved


def call_sites(tree: ast.AST, funcs: set[str],
               holders: dict[int, set[str]] | None = None,
               where: str = "") -> list[dict]:
    """Зовы функций разбираемого модуля — с ОБЛАСТЬЮ, где связаны их имена.

    Область нужна по той же причине, что соседу (ADR-1309): файловая карта
    имён слила бы сцены разных проб и ВЫДУМАЛА бы производителя.

    ``holders`` назван ТОЛЬКО для чужого файла (хоп): там зов засчитывается
    лишь через ДЕРЖАТЕЛЯ модуля (``mod.func(...)``), а не по совпадению имени
    функции — см. ``module_holders``. В своём файле держателя нет и быть не
    должно: там имя функции и есть адрес.
    """
    out: list[dict] = []

    def scope(node: ast.AST) -> None:
        own, nested = _scope_nodes(node)
        for child in own:
            if not isinstance(child, ast.Call):
                continue
            func = child.func
            callee = callee_of(func, foreign=holders is not None)
            if callee not in funcs:
                continue
            if holders is not None:
                base = func.value if isinstance(func, ast.Attribute) else None
                here = holders.get(id(node)) or set()
                if _trailing_name(base) not in here:
                    continue
            out.append({"callee": callee, "call": child, "scope": node,
                        "line": getattr(child, "lineno", 0),
                        "file": where})
        for sub in nested:
            scope(sub)

    scope(tree)
    return out


def bound_argument(call: ast.Call, signature: list[str],
                   param: str) -> ast.expr | None:
    """Аргумент, связанный с ЭТИМ параметром в ЭТОМ зове, — или ``None``.

    **ПРИЁМНИК МЕТОДА СВЯЗЫВАЕТ ПЕРВЫЙ ПАРАМЕТР, и сдвиг на единицу ВЫДУМЫВАЕТ
    находку.** У ``self.m(ep, cfg)`` при сигнатуре ``(self, episode, values)``
    позиция ``episode`` есть НОЛЬ среди аргументов зова, а не единица. Замер
    #1491: без этой поправки ``spa_core/tests/test_drawdown_attribution.py``
    дал ДВЕ находки, у которых форма взята от СОСЕДНЕГО параметра.
    """
    for keyword in call.keywords:
        if keyword.arg == param:
            return keyword.value
    if param not in signature:
        return None
    if (isinstance(call.func, ast.Attribute) and signature
            and signature[0] in ("self", "cls")):
        signature = signature[1:]
        if param not in signature:
            return None
    index = signature.index(param)
    if any(isinstance(a, ast.Starred) for a in call.args):
        return None
    if index < len(call.args):
        return call.args[index]
    return None


def shape_of(arg: ast.expr, scope: ast.AST,
             funcs: dict[str, ast.AST]) -> tuple[set[str] | None, str]:
    """Ключи словаря, который подан аргументом, и ПОЧЕМУ, если не разобран."""
    if isinstance(arg, ast.Dict):
        keys = _dict_keys(arg)
        if keys is None:
            return None, WHY_UPDATE
        return keys, ""
    if isinstance(arg, ast.Name):
        keys = _assigned_shape(scope, arg.id)
        if keys is not None:
            return keys, ""
        call_keys = _shape_from_call(scope, arg.id, funcs)
        if call_keys is not None:
            return call_keys, ""
        return None, WHY_SHAPE
    return None, WHY_SHAPE


def _shape_from_call(scope: ast.AST, name: str,
                     funcs: dict[str, ast.AST]) -> set[str] | None:
    """Ключи словаря, полученного из зова функции ТОГО ЖЕ модуля."""
    got: set[str] | None = None
    seen = False
    for node in ast.walk(scope):
        if not isinstance(node, ast.Assign) or len(node.targets) != 1:
            continue
        target = node.targets[0]
        if not (isinstance(target, ast.Name) and target.id == name):
            continue
        if not isinstance(node.value, ast.Call):
            return None
        callee = callee_of(node.value.func, foreign=False)
        if callee not in funcs:
            return None
        keys = returned_shape(funcs[callee])
        if keys is None:
            return None
        seen = True
        got = keys if got is None else (got | keys)
    if not seen or got is None:
        return None
    later = later_keys(scope, name)
    if later is None:
        return None
    return got | later


# --------------------------------------------------------------------------- #
#                     ЧИТАТЕЛЬ ВЕРДИКТА — ТОЖЕ ЧЕРЕЗ ДВЕРЬ                     #
# --------------------------------------------------------------------------- #
def verdict_of(row: dict) -> str:
    """Вердикт строки переписи — через каноническую ``observed`` (инв. #17).

    Строка, которую произвёл зовущий без вердикта, есть НАЗВАННОЕ отсутствие,
    а не ``KeyError``: прибор про этот класс не вправе быть его же членом.
    """
    verdict = observed(row, "verdict", kind=str)
    if verdict is None:
        return VERDICT_SHAPE
    return verdict


def known_member_state(census: dict) -> list[dict]:
    """Где в переписи оказался КАЖДЫЙ известный член класса.

    Потерять известный член молча — худший исход меры: «починено» и «мерка
    ослепла» обязаны быть РАЗЛИЧИМЫ (урок ADR-1309 про 3 из 3).
    """
    rows = observed(census, "rows", kind=list) or []
    unparsed = {u.get("file") for u in (observed(census, "unparsed", kind=list)
                                        or [])}
    out: list[dict] = []
    for member in KNOWN_MEMBERS:
        found = [r for r in rows
                 if r.get("file") == member["file"]
                 and r.get("func") == member["func"]
                 and r.get("param") == member["param"]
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
    """Перепись второй оси класса ADR-1308 по названному охвату."""
    if roots is None:
        roots = [repo_root / part for part in DEFAULT_SURFACE]
        surface_source = surface_source or (
            "умолчание: " + " · ".join(DEFAULT_SURFACE))
    files = surface_files(roots)

    trees: dict[str, ast.AST] = {}
    unparsed: list[dict] = []
    for path in files:
        try:
            trees[str(path)] = ast.parse(path.read_bytes())
        except (SyntaxError, ValueError, OSError) as exc:
            unparsed.append({"file": _rel(path, repo_root),
                             "why": f"{type(exc).__name__}: {exc}"})

    # Один проход вместо квадрата: кто кого называет литералом имени файла.
    mentions: dict[str, list[pathlib.Path]] = {}
    for path in files:
        tree = trees.get(str(path))
        if tree is None:
            continue
        for name in py_names_mentioned(tree):
            mentions.setdefault(name, []).append(path)

    rows: list[dict] = []
    for path in files:
        tree = trees.get(str(path))
        if tree is None:
            continue
        reads = param_reads(tree)
        if not reads:
            continue
        rel = _rel(path, repo_root)
        funcs = {node.name: node for node in ast.walk(tree)
                 if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))}
        signatures = {name: _signature(node) for name, node in funcs.items()}
        top = module_functions(tree)
        sites = list(call_sites(tree, set(funcs), where=rel))
        hop_funcs = {name: funcs[name] for name in top if name in funcs}
        for other in mentions.get(path.name, []):
            if other == path:
                continue
            other_tree = trees.get(str(other))
            if other_tree is None:
                continue
            holders = module_holders(other_tree, path.name)
            if not any(holders.values()):
                continue
            sites.extend(call_sites(other_tree, top, holders,
                                    where=_rel(other, repo_root)))

        for read in reads:
            rows.append(_judge(read, rel, sites, signatures, funcs, hop_funcs))

    return {
        "repo_root": str(repo_root),
        "surface_roots": [str(r) for r in roots],
        "surface_source": surface_source or "названо входом --surface-root",
        "files_seen": len(files),
        "files_parsed": len(trees),
        "unparsed": unparsed,
        "rows": rows,
    }


def _signature(node: ast.AST) -> list[str]:
    """Позиционные имена параметров в ПОРЯДКЕ объявления."""
    if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
        return []
    args = node.args
    return [a.arg for a in list(args.posonlyargs) + list(args.args)]


def _judge(read: dict, rel: str, sites: list[dict],
           signatures: dict[str, list[str]], funcs: dict[str, ast.AST],
           hop_funcs: dict[str, ast.AST]) -> dict:
    """Род ОДНОГО чтения. Исходы различимы и ни один не схлопнут (инв. #17)."""
    row = {"file": rel, "func": read["func"], "param": read["param"],
           "key": read["key"], "line": read["line"], "guard": read["guard"],
           "guard_why": read["guard_why"]}
    if read["guard"] == GUARD_KEY:
        return {**row, "verdict": VERDICT_GUARDED,
                "why": read["guard_why"], "producers": []}
    if read["rebound"]:
        return {**row, "verdict": VERDICT_REBOUND, "why": WHY_REBOUND,
                "producers": []}

    written, write_known = locally_written(funcs.get(read["func"]),
                                           read["param"], read["line"])
    if read["key"] in written:
        return {**row, "verdict": VERDICT_SELF, "why": WHY_SELF,
                "producers": []}

    signature = signatures.get(read["func"], [])
    shapes: list[dict] = []
    unresolved = ""
    for site in sites:
        if site["callee"] != read["func"]:
            continue
        arg = bound_argument(site["call"], signature, read["param"])
        if arg is None:
            continue
        keys, why = shape_of(arg, site["scope"], hop_funcs or funcs)
        if keys is None:
            unresolved = why or WHY_SHAPE
            continue
        shapes.append({"keys": sorted(keys), "line": site["line"],
                       "file": site["file"]})

    if not shapes:
        if unresolved:
            return {**row, "verdict": VERDICT_SHAPE, "why": unresolved,
                    "producers": []}
        return {**row, "verdict": VERDICT_NO_CALL, "why": WHY_NO_CALL,
                "producers": []}

    missing = [s for s in shapes if read["key"] not in s["keys"]]
    if missing and not write_known:
        return {**row, "verdict": VERDICT_SHAPE,
                "why": ("читающая функция дописывает в параметр ключи, "
                        "которых прибор не разобрал (`update` не литералом)"),
                "producers": []}
    if not missing:
        return {**row, "verdict": VERDICT_CLEAN,
                "why": "ключ ставят ВСЕ найденные производители",
                "producers": shapes}
    if read["guard"] == GUARD_WEAK:
        return {**row, "verdict": VERDICT_GUARD_WEAK,
                "why": read["guard_why"], "producers": missing}
    return {**row, "verdict": VERDICT_RED,
            "why": ("производитель подаёт словарь БЕЗ этого ключа, а чтение "
                    "не защищено — падение возможно сегодня"),
            "producers": missing}


# --------------------------------------------------------------------------- #
#                                   ОТЧЁТ                                       #
# --------------------------------------------------------------------------- #
def report(census: dict) -> list[str]:
    """Строки отчёта. Числа РАЗНОГО рода в одно не складываются."""
    rows = observed(census, "rows", kind=list) or []
    unparsed = observed(census, "unparsed", kind=list) or []
    kinds = [verdict_of(r) for r in rows]
    counts = {kind: kinds.count(kind) for kind in (
        VERDICT_RED, VERDICT_GUARD_WEAK, VERDICT_GUARDED, VERDICT_CLEAN,
        VERDICT_SELF, VERDICT_REBOUND, VERDICT_NO_CALL, VERDICT_SHAPE)}
    unmeasured = sum(counts[k] for k in UNMEASURED_KINDS)
    out = [
        f"охват: {census.get('surface_source')} "
        f"(файлов {census.get('files_seen')}, разобрано "
        f"{census.get('files_parsed')})",
        "ВЕРДИКТ ЖЁСТКИМ ИНДЕКСОМ У ПАРАМЕТРА — вторая ось ADR-1308",
        f"  кандидатов формы: {len(rows)}",
        f"  🚨 ПРЕДМЕТ (падение возможно сегодня): {counts[VERDICT_RED]}",
        f"  ◻️ СЛАБАЯ защита (условие назвало параметр, не ключ): "
        f"{counts[VERDICT_GUARD_WEAK]}",
        f"  🛡 защищено ПО КЛЮЧУ: {counts[VERDICT_GUARDED]}",
        f"  ✅ чисто: {counts[VERDICT_CLEAN]}",
        f"  ✍️ ключ кладёт САМ читатель выше чтения: {counts[VERDICT_SELF]}",
        f"  НЕ ИЗМЕРЕНО: {unmeasured} (зова нет {counts[VERDICT_NO_CALL]} · "
        f"форма не разобрана {counts[VERDICT_SHAPE]} · параметр переприсвоен "
        f"{counts[VERDICT_REBOUND]})",
        f"  ВИЛКА населения: {counts[VERDICT_RED]} … "
        f"{counts[VERDICT_RED] + counts[VERDICT_GUARD_WEAK] + unmeasured}",
    ]
    for member in known_member_state(census):
        out.append(f"  известный член {member['adr']}: {member['file']}::"
                   f"{member['func']}({member['param']})[{member['key']}] — "
                   f"{member['state']} ({member['why']})")
    for row in rows:
        if verdict_of(row) != VERDICT_RED:
            continue
        where = ", ".join(f"{p.get('file') or '?'}:{p['line']}"
                          for p in row["producers"][:3])
        out.append(f"  🚨 ПРЕДМЕТ  {row['file']}:{row['line']} "
                   f"{row['func']}({row['param']})[\"{row['key']}\"] — "
                   f"производитель без ключа: {where}")
    for row in rows:
        if verdict_of(row) != VERDICT_GUARD_WEAK:
            continue
        out.append(f"  ◻️ СЛАБАЯ защита  {row['file']}:{row['line']} "
                   f"{row['func']}({row['param']})[\"{row['key']}\"]")
    for item in unparsed:
        out.append(f"  НЕ ИЗМЕРЕНО: {item['file']} — {item['why']}")
    out.append("— прибор только ЧИТАЕТ: ни карточек (инв. #14), ни data/, "
               "ни risk-логики —")
    return out


def verdict_code(census: dict) -> tuple[int, str]:
    """Код возврата и его причина. Три исхода различимы (инв. #17)."""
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
                       f"({member['file']}::{member['func']} — "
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

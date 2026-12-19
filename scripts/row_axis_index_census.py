#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ВЕРДИКТ ОСИ, ДОСТАВАЕМЫЙ ЖЁСТКИМ ИНДЕКСОМ — население класса ADR-1308.

ЗАЧЕМ. Цикл #1489 (ADR-1308) нашёл у читателя отчёта
``scripts/dynamic_import_battery_census.py`` пятнадцать позиций вида
``t["leaf"]["ground"]``: у строки, которую произвёл зовущий БЕЗ оси листа, это
не третий исход, а ``KeyError`` — отчёт умирает целиком и **уносит ось
СОСЕДА**, к листу отношения не имеющую. Падение не есть ни «измерено», ни
«измерено и равно нулю», ни «не измерено с названной причиной»: причины у него
нет вовсе (инв. #17). Решение закрыло ОДНУ дверь у ОДНОГО читателя, а население
класса объявило **НЕ ИЗМЕРЕННЫМ**, нулём это не считая. Прибор его мерит.

**ГРЕПОМ НЕЛЬЗЯ, и это не предпочтение стиля** (урок ADR-1074): совпадение по
ИМЕНИ даёт ЛОЖНУЮ поверхность — слово ``leaf`` стои́т и в прозе того же файла,
и в докстринге двери, которая класс как раз ЗАКРЫВАЕТ. Здесь всё меряется AST.

ДВЕ ОСИ, И ВТОРАЯ НЕ СХЛОПЫВАЕТСЯ В ПЕРВУЮ.

* ось **РАЗБОРА** — ``row["ОСЬ"]["поле"]``, где ``row`` связан целью ``for``
  или ``comprehension``. Это ВЕРХНЯЯ граница: жёсткий индекс по оси, которую
  КАЖДЫЙ производитель строки ставит всегда, вреда не несёт и находкой не
  является.
* ось **ПРОИЗВОДИТЕЛЯ** — строит ли хоть один зовущий строку ТОЙ ЖЕ КОЛЛЕКЦИИ
  без этой оси. Ровно она отличает предмет от верхней границы, и ровно её у
  класса никто не спрашивал: авария #1489 пришла из СЦЕНЫ СОСЕДНЕЙ БАТАРЕИ, а
  не из ``measure`` разбираемого модуля.

**ТОЖДЕСТВО СТРОКИ — КОЛЛЕКЦИЯ, А НЕ ПОХОЖЕСТЬ КЛЮЧЕЙ, и это ИЗМЕРЕНО.**
Первая редакция прибора опознавала «строку того же вида» пересечением ключей
со словарём читателя (порог 2). Замер на вершине ``af8c25142``: предмет **123**
при 423 кандидатах — и в нём ЛОЖНО лежали, например, оба ``rows.append`` самого
``dynamic_import_battery_census`` (ключи ``battery``/``line`` совпадают, а
коллекция ДРУГАЯ: ``rows``, не ``third``). Мерка по похожести ключей
отвечает на вопрос «бывают ли рядом словари с такими же именами», а не на
«кто строит ЭТУ строку», поэтому редакция отвергнута ЗАМЕРОМ, а не вкусом.

**ТОЖДЕСТВО ПРОИЗВОДИТЕЛЯ — АДРЕС ЗОВА, а имя коллекции лишь ВЕРХНЯЯ
ГРАНИЦА, и это тоже ИЗМЕРЕНО.** Вторая редакция считала находкой и производителя,
опознанного ИМЕНЕМ коллекции внутри того же файла. На вершине ``af8c25142``
такой род дал РОВНО ДВЕ находки, и **обе ложны при чтении**:
``risk_block_breakdown_census`` держит ДВА разных ``rows`` в разных функциях, а
в ``backtesting/tier1/var.py`` «производитель» есть словарь, который
comprehension СТРОИТ из ``s``, а не производит входную коллекцию. Поэтому
именно́й род объявлен СЛАБОЙ осью (``subject_weak``) — верхней границей, а не
находкой; находку даёт только АДРЕСНЫЙ род: список отдан в зов функции модуля.

ЧЕТЫРЕ РОДА ОТВЕТА, И НИ ОДИН НЕ СХЛОПЫВАЕТСЯ В СОСЕДНИЙ (инв. #17):

* ``subject_red`` — список отдан зову функции, которая ЭТУ ось читает, и оси
  в строке нет: падение ВОЗМОЖНО сегодня. **НАХОДКА.**
* ``subject_latent`` — список отдан модулю, но только функциям, которые ЭТУ
  ось не читают. Ровно этим родом ADR-1308 описал свой собственный названный
  долг («сегодня он не красен») — склеить его с ``subject_red`` значило бы
  объявить красным то, что красным не является, а выбросить — потерять долг,
  который станет падением от первого же нового читателя.
* ``subject_weak`` — производитель опознан только ИМЕНЕМ коллекции в том же
  файле: ВЕРХНЯЯ граница (см. замер выше).
* ``clean`` — ось ставят ВСЕ найденные производители.

И отдельно НЕ ИЗМЕРЕННОЕ, которое нулём не считается:

* ``no_producer`` — производителей строки не нашлось вовсе (коллекция
  приходит параметром, собирается за чужим помощником, строится не литералом);
* ``collection_unresolved`` — итерируемое выражение не сводится к имени
  коллекции (зов, распаковка, выражение);
* ``unparsed`` — файл не разобран.

ОХВАТ — ВХОД, А НЕ КОНСТАНТА (урок ADR-1219): ``--surface-root`` можно назвать
сколько угодно раз, умолчание ПЕЧАТАЕТСЯ. Корень без единого ``*.py`` — ТРЕТИЙ
исход, а не ноль: «в охвате нечего судить» и «судили, чисто» — разные ответы.

ЧЕГО ПРИБОР НЕ ЗАКРЫВАЕТ.

* Ось **КЛЮЧА ОСИ У ПЕРЕПИСИ** (вторая половина ADR-1308,
  ``census["leaf_axis"]``) этим прибором НЕ судится: там база — параметр
  функции, а не переменная цикла. Население этой формы **НЕ ИЗМЕРЕНО**.
* Производители ищутся в САМОМ файле и за ОДИН ХОП — в файлах, которые
  называют разбираемый файл СТРОКОВЫМ ЛИТЕРАЛОМ (так его грузят все приборы
  дерева) И отдают свой список в зов функции этого модуля. Производитель за
  общим помощником числится вне поверхности — та же граница, о которую
  споткнулся сторож претензии ``injected-clock``.
* «Доходит ли производитель до читателя оси» меряется ПО ФУНКЦИИ ЦЕЛИКОМ: ось,
  прочитанная где угодно в теле принимающей функции, считается прочитанной. Это
  ошибка в сторону находки, и она названа.
* Прибор судит ПРИСУТСТВИЕ оси у производителя, а не ПРАВОТУ вердикта: строка
  с выдуманным значением вердикта пройдёт.
* Прибор только ЧИТАЕТ: ни карточек (инв. #14), ни ``data/``, ни risk-логики.

Только stdlib. Коды возврата: **0** — ЗАМЕР нуля · **1** — предмет назван ·
**2** — НЕ ИЗМЕРЕНО с причиной.
"""
# LLM_FORBIDDEN
from __future__ import annotations

import argparse
import ast
import json
import pathlib
import sys

_HERE = pathlib.Path(__file__).resolve().parent
if str(_HERE.parent) not in sys.path:  # pragma: no cover - проводка импорта
    sys.path.insert(0, str(_HERE.parent))

from spa_core.utils.observation import observed  # noqa: E402

#: Умолчание охвата. ПЕЧАТАЕТСЯ всегда — молча подставленный корень хуже
#: ошибки: читатель не узнает, о чьём дереве ему ответили.
DEFAULT_SURFACE = ("scripts", "spa_core")

VERDICT_CLEAN = "clean"
VERDICT_RED = "subject_red"
VERDICT_LATENT = "subject_latent"
VERDICT_WEAK = "subject_weak"
VERDICT_NO_PRODUCER = "no_producer"
VERDICT_UNRESOLVED = "collection_unresolved"

#: Роды, которые СЧИТАЮТСЯ предметом (нижняя граница вилки).
SUBJECT_KINDS = (VERDICT_RED,)
#: Роды, которые НЕ ИЗМЕРЕНЫ и нулём не считаются (верх вилки).
UNMEASURED_KINDS = (VERDICT_NO_PRODUCER, VERDICT_UNRESOLVED)

WHY_NO_PRODUCER = ("производителей строки этой коллекции не нашлось ни в "
                   "файле, ни за один хоп")
WHY_UNRESOLVED = "итерируемое не сводится к имени коллекции"
WHY_WEAK = ("производитель без оси опознан только по ИМЕНИ коллекции в том же "
            "файле — разные коллекции делят имя, это ВЕРХНЯЯ граница")
WHY_EMPTY_SURFACE = "в названном охвате нет ни одного *.py"


# --------------------------------------------------------------------------- #
#                      ЕДИНСТВЕННЫЕ ДВЕРИ РАЗБОРА (AST)                        #
# --------------------------------------------------------------------------- #
def _string_key(node: ast.expr | None) -> str | None:
    """Строковый литерал индекса — или ``None``, если индекс не литерал."""
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    return None


def collection_key(node: ast.expr) -> str | None:
    """Имя коллекции, которую обходит цикл, — или ``None``, если не сводится.

    ``third`` · ``census["third"]`` · ``self.rows`` сводятся к имени; зов
    (``sorted(...)``, ``f()``) не сводится, и это ТРЕТИЙ исход, а не догадка.
    """
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Subscript):
        return _string_key(node.slice)
    if isinstance(node, ast.Attribute):
        return node.attr
    return None


def loop_rows(tree: ast.AST) -> list[dict]:
    """Переменные цикла и коллекции, которые они обходят.

    Один и тот же идентификатор может обходить разные коллекции в разных
    местах файла — поэтому возвращается СПИСОК пар, а не словарь: слить их
    значило бы приписать строке чужого производителя.
    """
    out: list[dict] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.comprehension):
            target, iterable = node.target, node.iter
        elif isinstance(node, (ast.For, ast.AsyncFor)):
            target, iterable = node.target, node.iter
        else:
            continue
        if not isinstance(target, ast.Name):
            continue
        out.append({"var": target.id, "collection": collection_key(iterable),
                    "line": getattr(node, "lineno", 0)})
    return out


def function_scopes(tree: ast.AST) -> dict[int, str]:
    """Номер строки → имя объемлющей функции верхнего уровня разбора.

    Нужна, чтобы спросить «читает ли ось функция, которой отдали строку», а
    не «встречается ли ось где-то в файле».
    """
    owner: dict[int, str] = {}

    def walk(node: ast.AST, name: str) -> None:
        for child in ast.iter_child_nodes(node):
            here = name
            if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                here = child.name
            line = getattr(child, "lineno", None)
            if line is not None:
                owner.setdefault(line, here)
            walk(child, here)

    walk(tree, "")
    return owner


def axis_reads(tree: ast.AST) -> list[dict]:
    """Жёсткие чтения вердикта ОСИ: ``row["ОСЬ"]["поле"]``.

    Внешний индекс обязан быть строковым литералом тоже: ``row["ОСЬ"][i]`` —
    это обращение к последовательности, а не к вердикту, и считать его тем же
    вопросом значило бы ошибиться в сторону находки.

    **Коллекция берётся у БЛИЖАЙШЕГО связывающего цикла, а не у имени файла
    целиком, и это ИЗМЕРЕНО.** Первая редакция собирала коллекции по ИМЕНИ
    переменной на весь файл: в ``dynamic_import_battery_census`` одна и та же
    ``t`` обходит и ``third``, и ``named``, поэтому кандидат получал «коллекция
    не сведена» — то есть прибор ТЕРЯЛ ровно тот член класса, который ADR-1308
    назвал своим долгом. Областной обход это чинит.
    """
    out: list[dict] = []

    def visit(node: ast.AST, bindings: dict[str, str | None]) -> None:
        if isinstance(node, (ast.For, ast.AsyncFor)):
            visit(node.iter, bindings)
            inner = dict(bindings)
            if isinstance(node.target, ast.Name):
                inner[node.target.id] = collection_key(node.iter)
            for stmt in list(node.body) + list(node.orelse):
                visit(stmt, inner)
            return
        if isinstance(node, (ast.ListComp, ast.SetComp, ast.GeneratorExp,
                             ast.DictComp)):
            inner = dict(bindings)
            for gen in node.generators:
                visit(gen.iter, inner)
                if isinstance(gen.target, ast.Name):
                    inner[gen.target.id] = collection_key(gen.iter)
                for cond in gen.ifs:
                    visit(cond, inner)
            if isinstance(node, ast.DictComp):
                visit(node.key, inner)
                visit(node.value, inner)
            else:
                visit(node.elt, inner)
            return
        if isinstance(node, ast.Subscript) and isinstance(node.value,
                                                          ast.Subscript):
            sub = node.value
            base = sub.value
            if isinstance(base, ast.Name) and base.id in bindings:
                axis = _string_key(sub.slice)
                field = _string_key(node.slice)
                if axis is not None and field is not None:
                    out.append({"var": base.id, "axis": axis, "field": field,
                                "line": node.lineno,
                                "collection": bindings[base.id]})
        for child in ast.iter_child_nodes(node):
            visit(child, bindings)

    visit(tree, {})
    return out


def _dict_keys(node: ast.expr) -> set[str] | None:
    """Строковые ключи словарного литерала — или ``None``, если не литерал.

    ``{**other}`` делает состав ключей неизвестным, поэтому такой литерал
    производителем НЕ объявляется: «ключа не вижу» не есть «ключа нет».
    Отдельного гейта на ``None`` в ``node.keys`` здесь НЕТ, и это не упущение:
    мутация M6 цикла #1490 его сняла и ВЫЖИЛА, а равенство доказано не одной
    сценой, а областью значений — у ``**spread`` ключ есть ``None``, а
    ``_string_key(None)`` возвращает ``None`` для ЛЮБОГО не-литерала, то есть
    цикл ниже отвечает тем же самым. Избыточный гейт СНИМАЮТ (урок ADR-1073):
    оставленный, он выглядит как проверка, которой ни одна мутация не убьёт.
    """
    if not isinstance(node, ast.Dict):
        return None
    keys = set()
    for key in node.keys:
        name = _string_key(key)
        if name is None:
            return None
        keys.add(name)
    return keys or None


def _list_of_dicts(node: ast.expr) -> list[ast.Dict]:
    """Словарные литералы, лежащие элементами списка (или телом ListComp)."""
    if isinstance(node, (ast.List, ast.Tuple)):
        return [e for e in node.elts if isinstance(e, ast.Dict)]
    if isinstance(node, (ast.ListComp, ast.GeneratorExp)):
        return [node.elt] if isinstance(node.elt, ast.Dict) else []
    return []


def own_producers(tree: ast.AST) -> dict[str, list[dict]]:
    """Производители строк, сгруппированные по ИМЕНИ КОЛЛЕКЦИИ.

    Четыре формы, и все четыре живут в дереве: ``C.append({...})``,
    ``C.extend([{...}])``, ``C = [{...}]`` и ``{"C": [{...}]}`` — последняя
    есть форма сцены, через которую читателю подают готовую перепись.
    """
    found: dict[str, list[dict]] = {}

    def add(name: str, node: ast.Dict) -> None:
        keys = _dict_keys(node)
        if keys is None:
            return
        found.setdefault(name, []).append(
            {"keys": sorted(keys), "line": node.lineno, "where": "(сам файл)"})

    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
            base = node.func.value
            name = base.id if isinstance(base, ast.Name) else (
                base.attr if isinstance(base, ast.Attribute) else None)
            if name and node.func.attr == "append" and len(node.args) == 1:
                if isinstance(node.args[0], ast.Dict):
                    add(name, node.args[0])
            elif name and node.func.attr == "extend" and len(node.args) == 1:
                for item in _list_of_dicts(node.args[0]):
                    add(name, item)
        elif isinstance(node, ast.Assign):
            for target in node.targets:
                key = collection_key(target) if isinstance(
                    target, (ast.Name, ast.Attribute)) else None
                if key:
                    for item in _list_of_dicts(node.value):
                        add(key, item)
        elif isinstance(node, ast.AnnAssign) and node.value is not None:
            key = collection_key(node.target) if isinstance(
                node.target, (ast.Name, ast.Attribute)) else None
            if key:
                for item in _list_of_dicts(node.value):
                    add(key, item)
        elif isinstance(node, ast.Dict):
            for key_node, value in zip(node.keys, node.values):
                name = _string_key(key_node)
                if name is None:
                    continue
                for item in _list_of_dicts(value):
                    add(name, item)
    return found


def module_functions(tree: ast.AST) -> set[str]:
    """Имена функций модуля верхнего уровня — адреса ОДНОГО хопа."""
    return {node.name for node in ast.iter_child_nodes(tree)
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))}


def handed_to_module(tree: ast.AST, funcs: set[str]) -> list[dict]:
    """Списки словарей, отданные в зов функции разбираемого модуля.

    Это ОДИН ХОП и единственный, который разрешим без графа зовов дерева:
    сцена строит список (``third_live = [{...}]``) и отдаёт его читателю
    (``census.excluded_by_leaf(third_live)``). Имя списка при этом совпадать с
    именем коллекции НЕ обязано — спрашивается адрес, а не похожесть имени.

    **Связка имени СО СПИСКОМ живёт в ОБЛАСТИ ФУНКЦИИ, и это ИЗМЕРЕНО.**
    Файловая карта имён на ``card_acceptance.py`` (50 тыс. строк, десятки проб
    со своей локальной ``third``) слила сцены РАЗНЫХ проб: строка 30587 со
    связкой ``{battery, leaf, line}`` приписалась зову ``excluded_by_prefix``
    из другой пробы, то есть находка была ВЫДУМАНА областью, а не найдена в
    мире (дословно урок ADR-1298 про область имени).
    """
    out: list[dict] = []

    def scope(node: ast.AST) -> None:
        own, nested = _scope_nodes(node)
        lists: dict[str, list[ast.Dict]] = {}
        for child in own:
            if not isinstance(child, ast.Assign):
                continue
            items = _list_of_dicts(child.value)
            if not items:
                continue
            for target in child.targets:
                if isinstance(target, ast.Name):
                    lists.setdefault(target.id, []).extend(items)
        for child in own:
            if not isinstance(child, ast.Call):
                continue
            func = child.func
            callee = func.attr if isinstance(func, ast.Attribute) else (
                func.id if isinstance(func, ast.Name) else None)
            if callee not in funcs:
                continue
            args = list(child.args) + [kw.value for kw in child.keywords]
            for arg in args:
                holders: list[ast.Dict] = []
                if isinstance(arg, ast.Name):
                    holders = lists.get(arg.id, [])
                else:
                    holders = _list_of_dicts(arg)
                    if not holders and isinstance(arg, ast.Dict):
                        for value in arg.values:
                            holders.extend(_list_of_dicts(value))
                            if isinstance(value, ast.Name):
                                holders.extend(lists.get(value.id, []))
                for item in holders:
                    keys = _dict_keys(item)
                    if keys is None:
                        continue
                    out.append({"keys": sorted(keys), "line": item.lineno,
                                "callee": callee})
        for sub in nested:
            scope(sub)

    scope(tree)
    return out


def _scope_nodes(node: ast.AST) -> tuple[list[ast.AST], list[ast.AST]]:
    """Узлы СВОЕЙ области и НЕПОСРЕДСТВЕННО вложенные функции.

    Обход останавливается на границе функции: иначе одна и та же сцена
    считалась бы дважды — своей областью и областью родителя.
    """
    own: list[ast.AST] = []
    nested: list[ast.AST] = []
    stack = [node]
    first = True
    while stack:
        current = stack.pop()
        if not first and isinstance(current, (ast.FunctionDef,
                                              ast.AsyncFunctionDef)):
            nested.append(current)
            continue
        first = False
        own.append(current)
        stack.extend(ast.iter_child_nodes(current))
    return own, nested


def py_names_mentioned(tree: ast.AST) -> set[str]:
    """Имена ``*.py``-файлов, названные в этом файле СТРОКОВЫМ ЛИТЕРАЛОМ."""
    out: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            if node.value.endswith(".py"):
                out.add(node.value.rsplit("/", 1)[-1])
    return out


# --------------------------------------------------------------------------- #
#                   ЧИТАТЕЛЬ ВЕРДИКТА СТРОКИ — ТОЖЕ ЧЕРЕЗ ДВЕРЬ                #
# --------------------------------------------------------------------------- #
def verdict_of(row: dict) -> str:
    """Вердикт строки переписи — через каноническую ``observed`` (инв. #17).

    Прибор, который мерит класс «вердикт достают жёстким индексом», не имеет
    права читать СВОЙ вердикт жёстким индексом: это был бы тот самый предмет
    внутри самой меры (урок ADR-1283 п. 9 — якорь, ослепляющий ось на себе).
    Строка БЕЗ поля вердикта есть ``no_producer``: «не измерено», а не падение.
    """
    value = observed(row, "verdict", kind=str)
    return value if value is not None else VERDICT_NO_PRODUCER


# --------------------------------------------------------------------------- #
#                                   ЗАМЕР                                      #
# --------------------------------------------------------------------------- #
def surface_files(roots: list[pathlib.Path]) -> list[pathlib.Path]:
    """Все ``*.py`` названного охвата, без повторов и в устойчивом порядке."""
    seen: dict[str, pathlib.Path] = {}
    for base in roots:
        if not base.exists():
            continue
        for path in base.rglob("*.py"):
            seen[str(path)] = path
    return [seen[k] for k in sorted(seen)]


def _rel(path: pathlib.Path, repo_root: pathlib.Path) -> str:
    try:
        return str(path.relative_to(repo_root))
    except ValueError:
        return str(path)


def measure(repo_root: pathlib.Path,
            roots: list[pathlib.Path] | None = None,
            surface_source: str = "") -> dict:
    """Перепись класса ADR-1308 по названному охвату."""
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
    # Квадратичный обход на 5 600 файлах до ответа не доходит вовсе, а «прибор
    # не дождались» и «предмета нет» неразличимы по построению.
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
        reads = axis_reads(tree)
        if not reads:
            continue
        scopes = function_scopes(tree)
        own = own_producers(tree)
        funcs = module_functions(tree)
        hop = _hop_producers(path, mentions, trees, funcs)
        axes_in_func = _axes_by_function(reads, scopes)

        for entry in _group(reads, _rel(path, repo_root), scopes):
            rows.append(_judge(entry, own, hop, axes_in_func))

    return {
        "repo_root": str(repo_root),
        "surface_roots": [str(r) for r in roots],
        "surface_source": surface_source or "названо входом --surface-root",
        "files_seen": len(files),
        "files_parsed": len(trees),
        "unparsed": unparsed,
        "rows": rows,
    }


def _axes_by_function(reads: list[dict], scopes: dict[int, str]
                      ) -> dict[str, set[str]]:
    """Какие оси читает КАЖДАЯ функция модуля."""
    out: dict[str, set[str]] = {}
    for read in reads:
        out.setdefault(scopes.get(read["line"], ""), set()).add(read["axis"])
    return out


def _group(reads: list[dict], rel: str,
           scopes: dict[int, str]) -> list[dict]:
    """Чтения, собранные в кандидатов (файл · коллекция · ось)."""
    grouped: dict[tuple[str, str], dict] = {}
    for read in reads:
        collection = read["collection"]
        key = (collection or f"?{read['var']}", read["axis"])
        entry = grouped.setdefault(key, {
            "file": rel, "var": read["var"], "collection": collection,
            "axis": read["axis"], "sites": [], "fields": set(),
            "readers": set()})
        entry["sites"].append(read["line"])
        entry["fields"].add(read["field"])
        entry["readers"].add(scopes.get(read["line"], ""))
    return [grouped[k] for k in sorted(grouped)]


def _judge(entry: dict, own: dict[str, list[dict]], hop: list[dict],
           axes_in_func: dict[str, set[str]]) -> dict:
    """Вердикт одного кандидата. Шесть исходов, и ни один не схлопнут."""
    axis = entry["axis"]
    base = {
        "file": entry["file"], "var": entry["var"],
        "collection": entry["collection"], "axis": axis,
        "fields": sorted(entry["fields"]),
        "sites": sorted(entry["sites"]),
        "readers": sorted(entry["readers"]),
    }
    if entry["collection"] is None:
        return {**base, "producers": 0, "producers_without_axis": [],
                "verdict": VERDICT_UNRESOLVED, "why": WHY_UNRESOLVED}

    same = own.get(entry["collection"], [])
    reached = [p for p in hop if axis in axes_in_func.get(p["callee"], set())]
    aside = [p for p in hop if p not in reached]
    producers = same + hop
    if not producers:
        return {**base, "producers": 0, "producers_without_axis": [],
                "verdict": VERDICT_NO_PRODUCER, "why": WHY_NO_PRODUCER}

    # ДВА РОДА ТОЖДЕСТВА, и они НЕ равны по силе. Хоп спрашивает АДРЕС (чей
    # зов получил этот список), имя в файле — только ПОХОЖЕСТЬ. Замер на
    # вершине `af8c25142` рассудил их: обе находки именно́го рода оказались
    # ЛОЖНЫ при чтении (`risk_block_breakdown_census` — два РАЗНЫХ `rows` в
    # разных функциях; `var.py` — словарь, который comprehension СТРОИТ из
    # `s`, а не производит входную коллекцию). Поэтому именно́й род даёт
    # ВЕРХНЮЮ границу, а не находку.
    same_red = [p for p in same if axis not in p["keys"]]
    reached_red = [p for p in reached if axis not in p["keys"]]
    red = reached_red
    weak = same_red
    latent = [p for p in aside if axis not in p["keys"]]
    if red:
        verdict = VERDICT_RED
        why = (f"{len(red)} из {len(producers)} производител(я/ей) строят "
               f"строку коллекции `{entry['collection']}` БЕЗ оси `{axis}`, "
               f"и читатель этой оси их обходит")
        missing = red
    elif weak:
        verdict = VERDICT_WEAK
        why = (f"{len(weak)} производител(я/ей) коллекции "
               f"`{entry['collection']}` строят строку БЕЗ оси "
               f"`{axis}`: {WHY_WEAK}")
        missing = weak
    elif latent:
        verdict = VERDICT_LATENT
        why = (f"{len(latent)} производител(я/ей) строят строку коллекции "
               f"`{entry['collection']}` БЕЗ оси `{axis}`, но сегодня отдают "
               f"её только читателям других осей — названный долг, не падение")
        missing = latent
    else:
        verdict = VERDICT_CLEAN
        why = f"все {len(producers)} производител(я/ей) ставят ось `{axis}`"
        missing = []
    return {**base, "producers": len(producers),
            "producers_without_axis": [
                {"where": p.get("where") or p.get("callee", ""),
                 "line": p["line"], "keys": p["keys"]} for p in missing[:3]],
            "verdict": verdict, "why": why}


def _hop_producers(path: pathlib.Path,
                   mentions: dict[str, list[pathlib.Path]],
                   trees: dict[str, ast.AST], funcs: set[str]) -> list[dict]:
    """Производители за ОДИН ХОП: сцены, называющие файл и зовущие его функции."""
    out: list[dict] = []
    for other in mentions.get(path.name, []):
        if other == path:
            continue
        tree = trees.get(str(other))
        if tree is None:
            continue
        for item in handed_to_module(tree, funcs):
            out.append({**item, "where": other.name})
    return out


# --------------------------------------------------------------------------- #
#                                   ОТЧЁТ                                      #
# --------------------------------------------------------------------------- #
def report(census: dict) -> list[str]:
    """Строки отчёта. Все поля читаются дверью, а не индексом (ADR-1308)."""
    rows = observed(census, "rows", kind=list) or []
    unparsed = observed(census, "unparsed", kind=list) or []
    red = [r for r in rows if verdict_of(r) == VERDICT_RED]
    latent = [r for r in rows if verdict_of(r) == VERDICT_LATENT]
    weak = [r for r in rows if verdict_of(r) == VERDICT_WEAK]
    clean = [r for r in rows if verdict_of(r) == VERDICT_CLEAN]
    silent = [r for r in rows if verdict_of(r) in UNMEASURED_KINDS]

    out = [
        "ВЕРДИКТ ОСИ, ДОСТАВАЕМЫЙ ЖЁСТКИМ ИНДЕКСОМ — население класса ADR-1308",
        f"  охват: {observed(census, 'surface_source', kind=str) or 'НЕ НАЗВАН'}"
        f" → {', '.join(observed(census, 'surface_roots', kind=list) or [])}",
        f"  файлов в охвате: {observed(census, 'files_seen', kind=int)} ·"
        f" разобрано {observed(census, 'files_parsed', kind=int)} ·"
        f" НЕ РАЗОБРАНО {len(unparsed)}",
        f"  кандидатов оси РАЗБОРА (row[\"ОСЬ\"][\"поле\"]): {len(rows)}"
        f" — это ВЕРХНЯЯ граница, а не находка",
        f"  🚨 ПРЕДМЕТ (падение возможно сегодня): {len(red)}",
        f"  ⚠️ НАЗВАННЫЙ ДОЛГ (производитель есть, читателя оси у него нет):"
        f" {len(latent)}",
        f"  ◻️ кандидаты СЛАБОЙ оси (производитель опознан ИМЕНЕМ коллекции):"
        f" {len(weak)}",
        f"  чисто (ось ставят ВСЕ производители): {len(clean)}",
        f"  НЕ ИЗМЕРЕНО (производителя не нашлось · коллекция не сведена):"
        f" {len(silent)}",
    ]
    for row in sorted(red, key=lambda r: (r["file"], r["axis"])):
        sites = ", ".join(str(s) for s in row["sites"])
        out.append(f"  🚨 ПРЕДМЕТ  {row['file']}:"
                   f" `{row['var']}[\"{row['axis']}\"]` в строк(е/ах) {sites}"
                   f" — {row['why']}")
        for producer in row["producers_without_axis"]:
            out.append(f"       производитель без оси: {producer['where']}:"
                       f"{producer['line']} — ключи {producer['keys']}")
    for row in sorted(latent, key=lambda r: (r["file"], r["axis"])):
        out.append(f"  ⚠️ ДОЛГ  {row['file']}:"
                   f" `{row['var']}[\"{row['axis']}\"]` — {row['why']}")
        for producer in row["producers_without_axis"]:
            out.append(f"       производитель без оси: {producer['where']}:"
                       f"{producer['line']} — ключи {producer['keys']}")
    for row in sorted(weak, key=lambda r: (r["file"], r["axis"]))[:10]:
        out.append(f"  ◻️ СЛАБАЯ ОСЬ  {row['file']}:"
                   f" `{row['var']}[\"{row['axis']}\"]` — {row['why']}")
    if len(weak) > 10:
        out.append(f"  … и ещё {len(weak) - 10} кандидат(ов) слабой оси"
                   f" (`--json`, ключ `rows`)")
    for item in unparsed[:5]:
        out.append(f"  ◻️ НЕ РАЗОБРАН  {item['file']} — {item['why']}")
    low = len(red)
    high = low + len(latent) + len(weak) + len(silent)
    out.append(f"  ВИЛКА населения: {low} … {high}"
               f" — НЕ ИЗМЕРЕННОЕ нулём не считается (инв. #17)")
    out.append("— прибор только ЧИТАЕТ: ни карточек (инв. #14), ни data/,"
               " ни risk-логики —")
    return out


def verdict_code(census: dict) -> tuple[int, str]:
    """Код возврата и его причина. Три исхода различимы (инв. #17)."""
    if observed(census, "files_seen", kind=int) in (None, 0):
        return 2, WHY_EMPTY_SURFACE
    rows = observed(census, "rows", kind=list) or []
    unparsed = observed(census, "unparsed", kind=list) or []
    kinds = [verdict_of(r) for r in rows]
    if VERDICT_RED in kinds:
        return 1, "предмет НАЗВАН"
    if unparsed:
        return 2, f"НЕ ИЗМЕРЕНО: не разобрано файлов {len(unparsed)}"
    if VERDICT_LATENT in kinds:
        return 1, "падений сегодня нет, НАЗВАННЫЙ ДОЛГ есть"
    if VERDICT_WEAK in kinds:
        return 1, "падений и долга нет, есть кандидаты СЛАБОЙ оси"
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
                         ensure_ascii=False, indent=2))
    else:
        for line in report(census):
            print(line)
        print(f"  вердикт: {why} (код {code})")
    return code


if __name__ == "__main__":  # pragma: no cover - CLI
    raise SystemExit(main())

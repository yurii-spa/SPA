#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ВЕРДИКТ, ДОСТАВАЕМЫЙ ЖЁСТКИМ ИНДЕКСОМ У БАЗЫ-ИНДЕКСА — пятая ось ADR-1308.

ЗАЧЕМ. ADR-1308 (цикл #1489) назвал класс «вердикт достают ИНДЕКСОМ, и
отсутствие становится ``KeyError``, у которого нет причины вовсе» (инв. #17).
Четыре формы того же класса измерены: база-СТРОКА (``t["leaf"]["ground"]``,
ADR-1309, ``scripts/row_axis_index_census.py``) · база-ПАРАМЕТР
(``census["leaf_axis"]``, ADR-1310, ``scripts/param_axis_index_census.py``) ·
база-АТРИБУТ (``self.census["ключ"]``, ADR-1311,
``scripts/attr_axis_index_census.py``) · база-ЗОВ (``self.load()["ключ"]``,
ADR-1312, ``scripts/call_axis_index_census.py``). Заказ G1266 п. 6 назвал
ПЕРВЫМ кандидатом ПЯТУЮ форму — **базу-ИНДЕКС** (``cfg["a"]["b"]`` ·
``doc["x"]["y"]``) — и сказал о ней прямо: «её не судит НИ ОДИН из четырёх
приборов семьи (строка требует цель ``for``, параметр и строка требуют
``ast.Name``, атрибут требует ``attr_path``, зов требует ``ast.Call``), и
население НЕ ИЗМЕРЕНО, нулём не считается». Этот прибор мерит ЕЁ.

**«НЕ СУДИТ НИ ОДИН» ЗДЕСЬ — ЗАМЕР, А НЕ ПЕРЕСКАЗ ЗАКАЗА.** Сверка
утверждения с самим собой ничего не доказывает (урок ADR-1286), поэтому проба
``the_four_siblings_are_blind_to_a_nested_base`` подаёт НАСТОЯЩИМ дверям
``row_axis_index_census.axis_reads`` · ``param_axis_index_census.param_reads``
· ``attr_axis_index_census.attr_reads`` · ``call_axis_index_census.call_reads``
ОДНУ сцену в ВОСЬМИ написаниях и требует РАЗНЫХ ответов (таблица ниже): нули
в строках «база-ИНДЕКС» и есть «по построению», а единицы по диагонали —
обратная половина, без которой «молчат все» было бы неотличимо от «двери
сломаны» (урок: обратная половина, ничего не увидевшая, половиной не
является).

**ФОРМА ПЯТАЯ, И СХЛОПНУТЬ ЕЁ В СОСЕДНЮЮ НЕЛЬЗЯ — ПРОИЗВОДИТЕЛЬ РАЗРЕШАЕТСЯ
ИНАЧЕ.** У строки базу связывает цель ``for``, и производителя видно по
КОЛЛЕКЦИИ. У параметра базу связывает зов, и производитель разрешается
АДРЕСОМ ВЫЗОВА. У атрибута — присваивание ``self.<атрибут> = …`` в том же
классе. У зова производитель есть САМ ЗВАНЫЙ. Здесь базу не связывает ни
имя, ни зов: она сама есть ЧТЕНИЕ ПО ПУТИ, и производителя приходится искать
СПУСКОМ ПО ЦЕПОЧКЕ КЛЮЧЕЙ внутрь словарного литерала корня — либо прямым
присваиванием всей цепочке (``cfg["a"] = {…}``). Ни одна соседняя дверь
такого спуска не делает и делать не может: у неё база — ОДИН узел, а здесь
их столько, сколько ключей в пути.

**ВНУТРЕННЕЕ ЧТЕНИЕ — ЧУЖОЙ ПРЕДМЕТ, И ПУТАТЬ ИХ НЕЛЬЗЯ.** У выражения
``cfg["a"]["b"]`` чтений ДВА: внутреннее ``cfg["a"]`` (о нём отвечает сосед по
имени — параметр, строка либо атрибут, смотря чем связан ``cfg``) и внешнее
``…["b"]`` (о нём отвечает этот прибор). Поэтому «корень не разобран» здесь
НЕ находка о корне: о корне уже спрошено другой дверью.

**СОСЕД ПО СТРОКЕ УЖЕ СУДИТ ЧАСТЬ ЭТОЙ ФОРМЫ, И ЭТО НАШЁЛ ЗАМЕР, А НЕ
ЧТЕНИЕ ЗАКАЗА.** Заказ назвал пятую форму «не судит НИ ОДИН из четырёх», и о
трёх дверях это верно, а о ЧЕТВЁРТОЙ — нет: ``axis_reads`` (ADR-1309) по
построению требует РОВНО ДВУХ уровней индекса, то есть ``t["leaf"]["ground"]``
есть база-ИНДЕКС с корнем-ПЕРЕМЕННОЙ ЦИКЛА. Дифференциал на настоящих дверях
(восемь написаний, цикл #1494):

================================== ======== ===== ======= ====== ======
сцена                               nested   row   param   attr   call
================================== ======== ===== ======= ====== ======
база-ИНДЕКС (корень-модуль)               1     0       0      0      0
база-ИНДЕКС (корень-параметр)             1     0       1      0      0
база-ИНДЕКС (корень-атрибут)              1     0       0      1      0
база-ИНДЕКС (корень-зов)                  1     0       0      0      1
**база-СТРОКА (for, 2 уровня)**           1   **1**     0      0      0
база-ИМЯ (параметр)                       0     0       1      0      0
база-АТРИБУТ                              0     0       0      1      0
база-ЗОВ                                  0     0       0      0      1
================================== ======== ===== ======= ====== ======

Единицы соседей в строках 2–4 — про ВНУТРЕННЕЕ чтение (``cfg["a"]``,
``self.c["a"]``, ``load()["a"]``), у него ДРУГОЙ ключ; единица в строке 5 —
про ТО ЖЕ САМОЕ внешнее чтение. Поэтому у чтения, которое называет сосед,
здесь СВОЙ род ``judged_by_row_axis``: он не предмет и не «чисто», он
ПЕРЕДАН. Границу проводит СОБСТВЕННАЯ дверь соседа (``axis_reads``), а не
моя копия его правила — разойдись они, население либо раздулось бы чужим
предметом, либо потеряло бы свой (урок ADR-1060 п. 3 и ADR-1220 п. 8).

**ГРЕПОМ НЕЛЬЗЯ** (урок ADR-1074/1309/1310/1311/1312): ``cfg["a"]["b"]``
набирают и в f-строках, и в прозе, и в докстрингах соседних приборов — в том
числе в этом. Здесь всё меряется AST.

ТРИ СОСТОЯНИЯ ЗАЩИТЫ, И СРЕДНЕЕ НЕ СХЛОПЫВАЕТСЯ НИ В ОДНО ИЗ КРАЙНИХ —
дословно порядок соседей, потому что предмет тот же:

* защита ПО КЛЮЧУ — ``if "ключ" in cfg["a"]`` · ``cfg["a"].get("ключ")`` ·
  перехват ``KeyError`` объемлющим ``try``;
* защита СЛАБАЯ — объемлющее условие называет ТУ ЖЕ БАЗУ, но не КЛЮЧ. Это
  ВЕРХНЯЯ ГРАНИЦА защиты, а не защита;
* защиты НЕТ — падение возможно ровно здесь.

ОХРАНА РАННИМ ВЫХОДОМ и КОРОТКОЕ ЗАМЫКАНИЕ ``and`` считаются защитой: обе
формы отвергнуты ЗАМЕРОМ у соседа по параметру (#1491 — без первой 15 находок
из 25 ложны, без второй 3 из 8) и здесь не перемеряются заново.

**ПУСТОЙ СЛОВАРНЫЙ ЛИТЕРАЛ ПЕРЕМЕРЕН НА СВОЁМ ПРЕДМЕТЕ, А НЕ ВЗЯТ У СОСЕДА
ДОСЛОВНО** (урок ADR-1220 п. 8: правило, взятое у соседа дословно, приносит и
его дефект). Общая дверь ``_rowaxis._dict_keys`` отвечает ``None`` и на
«не словарь», и на ``{}`` — у соседей это безразлично, потому что там
``{}`` в позиции производителя почти не встречается, а здесь ``cfg["a"] = {}``
с последующим ``cfg["a"]["b"] = …`` есть обычное письмо. Склей их — и
настоящая находка («словарь пуст, дописывания нет») стала бы тихим
«НЕ ИЗМЕРЕНО». Поэтому у литерала спрашивается ``literal_keys``: ``{}`` даёт
ИЗМЕРЕННЫЙ пустой набор, ``{**other}`` по-прежнему ``None``. Дверь соседа при
этом не тронута ни байтом.

ОХВАТ — ВХОД, А НЕ КОНСТАНТА (урок ADR-1219): ``--surface-root`` можно
назвать сколько угодно раз, умолчание ПЕЧАТАЕТСЯ. Корень без единого ``*.py``
— ТРЕТИЙ исход (код 2), а не ноль.

ЧЕГО ПРИБОР НЕ ЗАКРЫВАЕТ.

* **Нестроковый ключ ВНУТРИ базы** (``cfg[name]["b"]``) даёт род
  ``chain_not_literal``: личности у такой базы нет, сравнивать её потом не с
  чем. Это НЕ ``root_not_a_path`` — причины разные, и склеить их значило бы
  потерять, какая именно дверь не ответила.
* **Корень, который не имя и не точечный путь** (``load()["a"]["b"]`` ·
  ``(a or b)["a"]["b"]``) даёт ``root_not_a_path``.
* **ОДИН ХОП, как у всех четырёх соседей**: корень, присвоенный зовом,
  разрешается до ``return`` званого функции ТОГО ЖЕ модуля; дальше —
  ``shape_unresolved``, то есть «не разобрано», а не «пусто».
* **Спуск идёт только по СЛОВАРНЫМ ЛИТЕРАЛАМ.** Путь, упирающийся в зов,
  в имя либо в литерал без этого ключа, даёт ``shape_unresolved``: о внешнем
  ключе сказать нечего, пока неизвестно, во что он вложен. В частности,
  «у корня нет ключа пути» — предмет ВНУТРЕННЕГО чтения, а не этой оси.
* **Дописывание неразборчивое** (``.update(…)`` · ``**`` · индекс-переменная
  ``base[k] = …``) делает состав ключей неизвестным ⇒ ``shape_unresolved``.
  «Ключа не вижу» не есть «ключа нет».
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
from typing import NamedTuple

_HERE = pathlib.Path(__file__).resolve().parent
if str(_HERE.parent) not in sys.path:  # pragma: no cover - проводка импорта
    sys.path.insert(0, str(_HERE.parent))
if str(_HERE) not in sys.path:  # pragma: no cover - проводка импорта
    sys.path.insert(0, str(_HERE))

from spa_core.utils.observation import observed  # noqa: E402

# Двери разбора, общие с ЧЕТЫРЬМЯ соседними осями, ВВОЗЯТСЯ, а не
# переписываются: разойдись они — прибор пускал бы через себя ровно ту форму,
# из-за которой понадобился (урок ADR-1060 п. 3 про ЕДИНСТВЕННУЮ дверь).
import row_axis_index_census as _rowaxis  # noqa: E402
import param_axis_index_census as _paramaxis  # noqa: E402
import attr_axis_index_census as _attraxis  # noqa: E402

_string_key = _rowaxis._string_key
axis_reads = _rowaxis.axis_reads
surface_files = _rowaxis.surface_files
_rel = _rowaxis._rel
_scope_nodes = _rowaxis._scope_nodes

_is_terminal = _paramaxis._is_terminal
_handler_names = _paramaxis._handler_names
_KEY_CATCHES = _paramaxis._KEY_CATCHES
returned_shape = _paramaxis.returned_shape
_assigned_shape = _paramaxis._assigned_shape

attr_path = _attraxis.attr_path
is_self_rooted = _attraxis.is_self_rooted
_class_body_nodes = _attraxis._class_body_nodes
class_scopes = _attraxis.class_scopes

DEFAULT_SURFACE = ("scripts", "spa_core")

VERDICT_CLEAN = "clean"
VERDICT_RED = "subject_red"
VERDICT_GUARDED = "guarded"
VERDICT_GUARD_WEAK = "guard_weak"
VERDICT_SELF = "self_written"
VERDICT_NO_PRODUCER = "no_producer"
VERDICT_SHAPE = "shape_unresolved"
VERDICT_CHAIN = "chain_not_literal"
VERDICT_ROOT = "root_not_a_path"
VERDICT_ROW = "judged_by_row_axis"

#: Предмет — ровно один род: падение возможно сегодня.
SUBJECT_KINDS = (VERDICT_RED,)
#: Верхняя граница защиты. В предмет НЕ входит и в «чисто» НЕ входит.
WEAK_KINDS = (VERDICT_GUARD_WEAK,)
#: НЕ ИЗМЕРЕНО — каждый род со СВОЕЙ причиной, и ни один не ноль.
UNMEASURED_KINDS = (VERDICT_NO_PRODUCER, VERDICT_SHAPE, VERDICT_CHAIN,
                    VERDICT_ROOT)

GUARD_NONE = "none"
GUARD_KEY = "key"
GUARD_WEAK = "weak"

WHY_SELF = ("ключ кладёт по этому пути САМА читающая функция ВЫШЕ чтения — "
            "производитель здесь ни при чём")
WHY_NO_PRODUCER = ("присваивания ни корню, ни всей цепочке в области чтения, "
                   "классе и модуле нет — «не нашёл» и «нет ключа» РАЗЛИЧИМЫ")
WHY_SHAPE = ("путь не сводится к словарному литералу с известными ключами "
             "(зов, имя, неразборчивое дописывание либо нет ключа пути)")
WHY_CHAIN = ("индекс ВНУТРИ базы не строковый литерал — личности у такой базы "
             "нет")
WHY_ROOT = ("корень базы не имя и не точечный путь — производителя разрешать "
            "нечем")
WHY_ROW = ("это чтение называет СОБСТВЕННАЯ дверь соседа по строке "
           "(`row_axis_index_census.axis_reads`, ADR-1309) — оно ПЕРЕДАНО, а "
           "не измерено здесь: считать его дважды значило бы раздуть "
           "население чужим предметом")
WHY_EMPTY_SURFACE = "в названном охвате нет ни одного *.py"

#: Известные члены класса — ЗАМЕР цикла #1494 (вершина `7cf2ad014`). Член,
#: вписанный сюда, превращает позднейшее ослепление мерки в ОТКАЗ (код 2), а
#: не в тихий ноль (урок ADR-1310 п. 4, двадцать второй урок о приёмке).
#: Пустой кортеж означал бы «ни одного члена НЕ НАЗВАНО», и это было бы
#: ЗАМЕРОМ состояния реестра, а не забывчивостью.
KNOWN_MEMBERS: tuple[dict, ...] = ()


class Chain(NamedTuple):
    """Разбор базы-индекса: корень, цепочка ключей и НАЗВАННАЯ неудача.

    Поля, а не словарь, НАМЕРЕННО: прибор про класс «вердикт достают
    индексом» не вправе быть его же членом — у словаря без ключа это
    ``KeyError``, то есть ровно тот дефект, которым класс и открылся
    (ADR-1308).
    """

    root: str | None
    keys: tuple[str, ...]
    fault: str | None


# --------------------------------------------------------------------------- #
#                      ЕДИНСТВЕННЫЕ ДВЕРИ РАЗБОРА (AST)                        #
# --------------------------------------------------------------------------- #
def root_path(node: ast.expr) -> str | None:
    """Корень цепочки как текст: ``cfg`` либо ``self.census`` — или ``None``.

    Это НЕ вторая копия ``attr_path``: точечный путь спрашивается У НЕГО, а
    здесь добавлен РОВНО один случай, которого у соседа нет по построению —
    голое имя (``attr_path`` требует хотя бы один атрибут и на ``ast.Name``
    отвечает ``None``). Своя копия разбора точек означала бы, что две двери
    однажды разойдутся.
    """
    if isinstance(node, ast.Name):
        return node.id
    return attr_path(node)


def index_chain(node: ast.expr) -> Chain:
    """Корень и цепочка строковых ключей у выражения-пути.

    ``cfg["a"]["b"]`` → ``Chain("cfg", ("a", "b"), None)``. Неудача НАЗЫВАЕТСЯ
    своей причиной: ``chain_not_literal`` (индекс не литерал) либо
    ``root_not_a_path`` (корень не имя и не точечный путь). Склеить их значило
    бы потерять, какая дверь не ответила.
    """
    keys: list[str] = []
    cur: ast.expr = node
    while isinstance(cur, ast.Subscript):
        key = _string_key(cur.slice)
        if key is None:
            return Chain(None, (), VERDICT_CHAIN)
        keys.append(key)
        cur = cur.value
    root = root_path(cur)
    if root is None:
        return Chain(None, (), VERDICT_ROOT)
    keys.reverse()
    return Chain(root, tuple(keys), None)


def base_text(root: str, keys: tuple[str, ...]) -> str:
    """Канонический текст пути — личность базы для защиты и производителя."""
    return root + "".join(f'["{key}"]' for key in keys)


def expr_text(node: ast.expr) -> str | None:
    """Текст выражения-пути в ТОЙ ЖЕ форме, что ``base_text`` — или ``None``.

    Одна дверь на обе стороны сравнения: разойдись написание цели
    присваивания с написанием базы чтения — производитель не нашёлся бы
    никогда, и прибор отвечал бы «не измерено» о дереве, где всё названо.
    """
    if isinstance(node, ast.Subscript):
        chain = index_chain(node)
        if chain.fault is not None or chain.root is None:
            return None
        return base_text(chain.root, chain.keys)
    return root_path(node)


def literal_keys(node: ast.expr) -> set[str] | None:
    """Строковые ключи словарного литерала; ``{}`` — ИЗМЕРЕННЫЙ пустой набор.

    Отличие от общей двери ``_rowaxis._dict_keys`` ровно одно и оно
    ПЕРЕМЕРЕНО на своём предмете (см. шапку модуля): пустой литерал здесь не
    «не разобрано», а «ключей нет». ``{**other}`` по-прежнему ``None`` —
    «ключа не вижу» не есть «ключа нет».
    """
    if not isinstance(node, ast.Dict):
        return None
    keys: set[str] = set()
    for key in node.keys:
        name = _string_key(key)
        if name is None:
            return None
        keys.add(name)
    return keys


def _bindings(node: ast.AST) -> list[tuple[ast.expr, ast.expr]]:
    """Пары «цель · присвоенное» у одного узла.

    ``AnnAssign`` входит сюда не для полноты: замер #1492 у соседа по
    атрибуту нашёл ЛОЖНЫЙ род там, где производитель объявлен с аннотацией,
    и ошибка шла в сторону НЕ ИЗМЕРЕНО, то есть была тише находки.
    """
    if isinstance(node, ast.Assign):
        return [(target, node.value) for target in node.targets]
    if isinstance(node, ast.AnnAssign) and node.value is not None:
        return [(node.target, node.value)]
    return []


def _descend(value: ast.expr, path: tuple[str, ...]) -> ast.expr | None:
    """Спуск по цепочке ключей внутри словарных ЛИТЕРАЛОВ — или ``None``.

    ``None`` значит «дальше не словарь либо этого ключа в литерале нет». Про
    внешний ключ в таком случае сказать нечего: он вложен неизвестно во что.
    """
    cur: ast.expr = value
    for key in path:
        if not isinstance(cur, ast.Dict):
            return None
        nxt: ast.expr | None = None
        for node_key, node_value in zip(cur.keys, cur.values):
            if _string_key(node_key) == key:
                nxt = node_value
        if nxt is None:
            return None
        cur = nxt
    return cur


def _shape_of_value(value: ast.expr, scope: ast.AST,
                    mod_funcs: dict[str, ast.AST]) -> set[str] | None:
    """Ключи словаря, присвоенного этим выражением, — или ``None``.

    ОДИН ХОП, как у всех четырёх соседей: имя разрешается присваиванием в той
    же области, зов — ``return``-ом званого функции того же модуля.
    """
    if isinstance(value, ast.Dict):
        return literal_keys(value)
    if isinstance(value, ast.Name):
        return _assigned_shape(scope, value.id)
    if isinstance(value, ast.Call):
        func = value.func
        name = func.id if isinstance(func, ast.Name) else None
        if name is None and isinstance(func, ast.Attribute):
            name = func.attr
        callee = mod_funcs.get(name or "")
        if callee is not None:
            return returned_shape(callee)
        return None
    return None


def _later_keys(nodes: list[ast.AST], base: str) -> set[str] | None:
    """Ключи, дописанные по этому пути ПОСЛЕ создания, — или ``None``.

    ``None`` значит «дособирают неразборчиво» (``.update`` · ``setdefault`` ·
    индекс-переменная): считать такой словарь закрытым значило бы ВЫДУМАТЬ
    находку.
    """
    out: set[str] = set()
    for node in nodes:
        for target, _value in _bindings(node):
            if not isinstance(target, ast.Subscript):
                continue
            if expr_text(target.value) != base:
                continue
            key = _string_key(target.slice)
            if key is None:
                return None
            out.add(key)
        if (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                and node.func.attr in ("update", "setdefault")
                and expr_text(node.func.value) == base):
            return None
    return out


def chain_producers(nodes: list[ast.AST], scope: ast.AST, root: str,
                    path: tuple[str, ...],
                    mod_funcs: dict[str, ast.AST]
                    ) -> tuple[set[str] | None, list[dict]]:
    """Ключи, которые производитель базы кладёт, и адреса присваиваний.

    ``None`` в первом элементе значит «форма НЕ РАЗОБРАНА», пустой список во
    втором — «производителя не нашлось». Эти два ответа РАЗНЫЕ, и склеить их
    значило бы выдать «не нашёл» за «ключа нет».
    """
    want = base_text(root, path)
    direct: list[tuple[dict, ast.expr]] = []
    rooted: list[tuple[dict, ast.expr | None]] = []
    for node in nodes:
        for target, value in _bindings(node):
            text = expr_text(target)
            line = getattr(node, "lineno", None)
            if text == want:
                direct.append(({"line": line, "kind": "direct"}, value))
            elif text == root and path:
                inner = _descend(value, path)
                kind = "root" if inner is not None else "root_no_path"
                rooted.append(({"line": line, "kind": kind}, inner))
    # ПРЯМОЕ присваивание всей цепочке СТАРШЕ спуска по корню, и это НАЗВАННЫЙ
    # выбор, а не склейка: `d = {}` рядом с `d["a"] = {…}` иначе отвечал бы
    # «ключа пути в литерале корня нет» и превращал ИЗМЕРЕННУЮ форму в
    # «НЕ ИЗМЕРЕНО» — тише находки, то есть в опасную сторону.
    chosen = direct if direct else rooted
    sites = [site for site, _value in chosen]
    if not sites:
        return set(), []
    keys: set[str] | None = set()
    for _site, value in chosen:
        got = (None if value is None
               else _shape_of_value(value, scope, mod_funcs))
        if got is None:
            keys = None
        elif keys is not None:
            keys |= got
    if keys is None:
        return None, sites
    later = _later_keys(nodes, want)
    if later is None:
        return None, sites
    return keys | later, sites


def _guard_of_test(test: ast.expr, base: str, key: str) -> str:
    """Что объемлющее условие говорит о паре «путь · ключ».

    Возвращает ``GUARD_KEY`` (назван и путь, и ключ), ``GUARD_WEAK`` (назван
    только путь) либо ``GUARD_NONE``. Склеить средний ответ с крайним значило
    бы либо выдумать защиту, либо выдумать находку.
    """
    weak = False
    for node in ast.walk(test):
        if isinstance(node, ast.Compare) and isinstance(
                node.ops[0], (ast.In, ast.NotIn)):
            left = _string_key(node.left)
            if left == key and expr_text(node.comparators[0]) == base:
                return GUARD_KEY
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
            holder = node.func.value
            if (node.func.attr in ("get", "setdefault")
                    and expr_text(holder) == base
                    and node.args and _string_key(node.args[0]) == key):
                return GUARD_KEY
        if isinstance(node, ast.Subscript) and expr_text(node) == base:
            weak = True
    return GUARD_WEAK if weak else GUARD_NONE


def nested_reads(tree: ast.AST) -> list[dict]:
    """Жёсткие чтения ``<путь>["КЛЮЧ"]``, где база САМА есть индекс.

    Обход ОБЛАСТНОЙ: читающая функция и класс запоминаются у КАЖДОГО чтения —
    производитель живёт в области чтения, в классе либо в модуле, а защита в
    объемлющем блоке ЭТОЙ функции.
    """
    out: list[dict] = []

    def record(node: ast.Subscript, func: str, cls: str, tries: int,
               tests: list[ast.expr]) -> None:
        key = _string_key(node.slice)
        if key is None:
            return
        if not isinstance(node.value, ast.Subscript):
            # База — ОДИН узел: о ней отвечают четыре соседние оси.
            return
        chain = index_chain(node)
        base = (None if chain.fault is not None or chain.root is None
                else base_text(chain.root, chain.keys[:-1]))
        if tries:
            guard, why = GUARD_KEY, "перехват KeyError объемлющим try"
        else:
            guard, why = GUARD_NONE, ""
            if base is not None:
                for test in tests:
                    got = _guard_of_test(test, base, key)
                    if got == GUARD_KEY:
                        guard = GUARD_KEY
                        why = "условие называет и путь, и ключ"
                        break
                    if got == GUARD_WEAK:
                        guard = GUARD_WEAK
                        why = ("условие называет ТОТ ЖЕ ПУТЬ, но не КЛЮЧ — "
                               "верхняя граница защиты")
        out.append({"func": func, "cls": cls, "base": base, "key": key,
                    "root": chain.root,
                    "path": list(chain.keys[:-1]) if chain.root else [],
                    "fault": chain.fault, "line": node.lineno,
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
            record(node, func, cls, tries, tests)
        for child in ast.iter_child_nodes(node):
            visit(child, func, cls, tries, tests)

    visit(tree, "", "", 0, [])
    return out


def enclosing_scopes(tree: ast.AST) -> dict[int, ast.AST]:
    """Для каждой строки — ближайшая объемлющая функция (по её узлу).

    Область чтения нужна и производителю, и дописыванию: словарь, собранный в
    теле функции, в модуле не виден вовсе.
    """
    out: dict[int, ast.AST] = {}
    for node in ast.walk(tree):
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        own, _nested = _scope_nodes(node)
        for child in own:
            line = getattr(child, "lineno", None)
            if line is None:
                continue
            prev = out.get(line)
            if prev is None or getattr(node, "lineno", 0) > getattr(
                    prev, "lineno", 0):
                out[line] = node
    return out


def module_function_nodes(tree: ast.AST) -> dict[str, ast.AST]:
    """Функции модуля верхнего уровня по имени — адреса ОДНОГО хопа.

    Одноимённых функций быть не должно; если они есть, область неоднозначна и
    ВЫДУМЫВАТЬ производителя нельзя (урок M30 цикла #1457: побеждает
    ПОСЛЕДНЕЕ определение, то есть производитель был бы выдуман).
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


def _own_nodes(scope: ast.AST,
               cache: dict[int, list[ast.AST]] | None = None) -> list[ast.AST]:
    """Узлы СВОЕЙ области через общую дверь ``_scope_nodes``, с запоминанием.

    Запоминание — про ЦЕНУ, а не про ответ: у файла с сотней чтений в одной
    функции обход иначе повторился бы сто раз. Ключ — ``id`` узла, живущего
    ровно столько, сколько дерево файла.
    """
    if cache is None:
        return _scope_nodes(scope)[0]
    got = cache.get(id(scope))
    if got is None:
        got = _scope_nodes(scope)[0]
        cache[id(scope)] = got
    return got


def locally_written(scope: ast.AST | None, base: str, key: str, line: int,
                    cache: dict[int, list[ast.AST]] | None = None) -> bool:
    """Кладёт ли САМА читающая область этот ключ по этому пути ВЫШЕ чтения.

    Тогда производитель здесь ни при чём, и род у чтения свой: иначе починка
    «ключ дописали рядом» читалась бы как находка.
    """
    if scope is None:
        return False
    for node in _own_nodes(scope, cache):
        for target, _value in _bindings(node):
            if (isinstance(target, ast.Subscript)
                    and expr_text(target.value) == base
                    and _string_key(target.slice) == key
                    and getattr(node, "lineno", 0) < line):
                return True
    return False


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
    ослепла» обязаны быть РАЗЛИЧИМЫ (урок ADR-1309/1310/1311/1312).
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
    """Перепись ПЯТОЙ оси класса ADR-1308 по названному охвату."""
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
        scopes = enclosing_scopes(tree)
        module_own, _ = _scope_nodes(tree)
        cache: dict[int, list[ast.AST]] = {}
        # Границу с соседом по строке проводит ЕГО СОБСТВЕННАЯ дверь.
        handed = {(r["line"], r["field"], r["var"]) for r in axis_reads(tree)}
        for read in nested_reads(tree):
            rows.append(_judge(read, rel, classes, mod_funcs, scopes,
                               module_own, cache, handed))
    return {"surface_source": surface_source, "files_seen": len(files),
            "files_parsed": parsed, "rows": rows, "unparsed": unparsed,
            "repo_root": str(repo_root)}


def _judge(read: dict, rel: str, classes: dict[str, ast.ClassDef],
           mod_funcs: dict[str, ast.AST], scopes: dict[int, ast.AST],
           module_own: list[ast.AST],
           cache: dict[int, list[ast.AST]] | None = None,
           handed: set[tuple] | None = None) -> dict:
    """Вердикт одному чтению. Порядок родов — от САМОГО частного к общему."""
    row = {**read, "file": rel, "producers": []}
    if handed and (read["line"], read["key"], read["root"]) in handed:
        return {**row, "verdict": VERDICT_ROW, "why": WHY_ROW}
    if read["fault"] is not None:
        why = WHY_CHAIN if read["fault"] == VERDICT_CHAIN else WHY_ROOT
        return {**row, "verdict": read["fault"], "why": why}
    base = read["base"]
    scope = scopes.get(read["line"])
    if locally_written(scope, base, read["key"], read["line"], cache):
        return {**row, "verdict": VERDICT_SELF, "why": WHY_SELF}
    if read["guard"] == GUARD_KEY:
        return {**row, "verdict": VERDICT_GUARDED, "why": read["guard_why"]}
    nodes: list[ast.AST] = []
    if scope is not None:
        nodes += _own_nodes(scope, cache)
    cls = classes.get(read["cls"] or "")
    if cls is not None and is_self_rooted(read["root"] or ""):
        # ТЕЛО КЛАССА спрашивается ТОЛЬКО у корня `self.…`, и это ЗАМЕР, а не
        # осторожность. Первая редакция спрашивала его у ЛЮБОГО корня, и все
        # ПЯТЬ названных ею предметов оказались ЛОЖНЫМИ: производителем
        # местного имени `doc`/`report` она объявляла присваивание из
        # СОСЕДНЕГО МЕТОДА того же тест-класса (`test_red_set_delta.py` 244
        # против чтений 252/259; `test_duplicate_subject_census.py` 1291
        # против 1268/1269/1305) — разные объекты, живущие в разных вызовах.
        # У атрибута межметодный производитель ЗАКОНЕН (`self.x = …` в
        # `__init__`), у местного имени — ВЫДУМАН. Форму корня спрашивает
        # ВВЕЗЁННАЯ дверь соседа по атрибуту, а не своя копия правила.
        nodes += _class_body_nodes(cls)
    nodes += module_own
    keys, sites = chain_producers(nodes, scope or cls or ast.Module(
        body=[], type_ignores=[]), read["root"], tuple(read["path"]),
        mod_funcs)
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
        VERDICT_RED, VERDICT_GUARD_WEAK, VERDICT_GUARDED, VERDICT_SELF,
        VERDICT_CLEAN, VERDICT_NO_PRODUCER, VERDICT_SHAPE, VERDICT_CHAIN,
        VERDICT_ROOT, VERDICT_ROW)}
    unmeasured = sum(counts[k] for k in UNMEASURED_KINDS)
    out = [
        f"охват: {census.get('surface_source')} "
        f"(файлов {census.get('files_seen')}, разобрано "
        f"{census.get('files_parsed')})",
        "ВЕРДИКТ ЖЁСТКИМ ИНДЕКСОМ У БАЗЫ-ИНДЕКСА — пятая ось ADR-1308",
        f"  кандидатов формы: {len(rows)}",
        f"  🚨 ПРЕДМЕТ (падение возможно сегодня): {counts[VERDICT_RED]}",
        f"  ◻️ СЛАБАЯ защита (условие назвало путь, не ключ): "
        f"{counts[VERDICT_GUARD_WEAK]}",
        f"  🛡 защищено ПО КЛЮЧУ: {counts[VERDICT_GUARDED]}",
        f"  ✍️ ключ кладёт САМ читатель выше: {counts[VERDICT_SELF]}",
        f"  ✅ чисто: {counts[VERDICT_CLEAN]}",
        f"  ↪️ ПЕРЕДАНО соседу по строке (ADR-1309): {counts[VERDICT_ROW]}",
        f"  НЕ ИЗМЕРЕНО: {unmeasured} (производителя пути нет "
        f"{counts[VERDICT_NO_PRODUCER]} · форма пути не разобрана "
        f"{counts[VERDICT_SHAPE]} · индекс внутри базы не литерал "
        f"{counts[VERDICT_CHAIN]} · корень не путь {counts[VERDICT_ROOT]})",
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
                   f"{row['base']}[\"{row['key']}\"] — производитель без "
                   f"ключа, адреса: {row['producers']}")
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

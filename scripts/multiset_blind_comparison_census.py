#!/usr/bin/env python3
"""Перепись населения класса «мера, слепая к КРАТНОСТИ там, где кратность значима».

Зачем прибор существует
=======================
Цикл #1385 (ADR-1220) закрыл ОДНУ дверь класса: карточка приказа владельца несла ДВА
РАЗНЫХ тела под ОДНИМ заголовком живого заказа, а СЧЁТ заголовков отвечал ``5 = 5`` и
сверка МНОЖЕСТВАМИ молчала **по построению** — множество двойника схлопывает, и «ничего
не потеряно» остаётся ВЕРНЫМ ответом на ДРУГОЙ вопрос.

`.claude/rules/deployment.md` § «ДВОЙНИК ЗАГОЛОВКА В ТЕТРАДИ» назвал остаток дословно:
«**население класса „производная мера, слепая к КРАТНОСТИ там, где кратность значима“ за
пределами тетради НЕ ИЗМЕРЕНО** — закрыта одна дверь». Карточка
`inbox-izmerit-naselenie-klassa-mnozhestvo-vmes` держит этот остаток, чтобы он не читался
как ноль, и она же задаёт приёмку: «прибор перечисляет сверки, где кратность значима, и
печатает ВИЛКУ населения с названным охватом; „класс ПУСТ“ без названного охвата ответом
не считается (ADR-1179)».

Единица класса — СВЕРКА, а не файл
==================================
Предмет не «файл, где встречается ``set()``» (таких зовов в дереве шесть тысяч, и
сверками они не являются), а **сравнение ДВУХ коллекций через дверь множества или счёта**:
``set(a) == set(b)`` · ``set(a) - set(b)`` · ``len(a) == len(b)`` ·
``sorted(set(a)) == sorted(set(b))`` · сравнение множественных литералов и включений.
Односторонние зовы (``len(x) > 3``, ``set(x) == {"a"}`` против константы) единицей НЕ
являются: у них нет второй коллекции, чью кратность можно потерять.

Охват — ВХОД, а не константа (урок ADR-1219)
============================================
Цикл #1384 нашёл форму «названная граница читается как ЗАКРЫТАЯ, а она лишь НАЗВАНА»:
прибор честно печатал «за границами НЕ ИЗМЕРЕНО», но границы жили константой, и **вопрос
нельзя было ЗАДАТЬ, не правя прибор**. Поэтому охват здесь — повторяемый ``--surface-root``,
умолчание ПЕЧАТАЕТСЯ, а корень БЕЗ ни одного ``*.py`` — **третий исход** с названной
причиной, а не ноль находок (ADR-1219: `landing` 0 против 42 и 14 давали ОДИН ноль).

Умолчание несёт и КОРЕНЬ репозитория верхним уровнем: обе двери доставки
(``push_to_github.py``) лежат там, и охват из одних пакетов не увидел бы их НИ ОДНОЙ
сверки — то есть отвечал бы о поверхности, на которой класс #1385 и родился.

Пять родов, и они ЗАМКНУТЫ
==========================
* ``UNIQUE_BY_CONSTRUCTION`` — элементы уникальны ПО ПОСТРОЕНИЮ (путь, sha/md5, ключи
  словаря): кратность потерять нечем, и сверка множествами здесь ВЕРНА.
* ``MULTIPLICITY_HONOURED`` — кратность у сверки УЧТЕНА: сайт её либо объявляет словом
  (``мультимножеств`` / ``multiset`` / ``кратность``) в своей docstring либо в комментарии
  рядом, либо гасит вхождения поштучно (``.pop(`` внутри цикла сопоставления). Образец
  в живом дереве — ``push_to_github.classify_missing_entries``; он ВНЕ этой поверхности
  по построению (сопоставляет попарно, не множествами), и граница названа ниже.
* ``DISPOSABLE_SCENE`` — сверка живёт в тест-файле: это ожидание ОДНОРАЗОВОЙ сцены, а не
  производная мера. Род отдельный по той же причине, что у ``derived_artifact_census``:
  смешать сцену с мерой значит раздуть предмет чужими числами.
* ``SUBJECT`` — МЕРА (не тест), коллекции происходят из ТЕКСТА, кратность НЕ учтена, **и
  сайт САМ называет свой вопрос вопросом о ТОЖДЕСТВЕ** (``уникал`` / ``однознач`` /
  ``тожд`` / ``двойник`` / ``дубл`` / ``повтор`` / ``collision`` / ``unique`` / ``dedup``
  в имени функции либо в её docstring). Это НИЖНЯЯ граница населения: про такую сверку
  известно, что кратность для её собственного вопроса ЗНАЧИМА.
* ``CANDIDATE`` — то же, но вопрос о тождестве НЕ НАЗВАН. Значима ли кратность для вопроса
  сверки, статически НЕ РАЗРЕШИМО, и это сказано вслух: такая сверка идёт в ВЕРХНЮЮ
  границу, а не в предмет.

Шестой исход — ``UNMEASURED``: происхождение коллекции не разобрано либо файл не читается.
Нулём это не считается (инв. #17) и в верхнюю границу входит.

Почему нельзя обойтись ОДНИМ числом
===================================
Крайний случай ADR-1220 показал оба направления ошибки. Сосед ``guard_card_section_loss``
сверяет заголовки и к двойнику слеп — но **молчит ВЕРНО**: он спрашивает ПОТЕРЮ раздела, а
двойник не убирает ни одного. Объяви его членом — и правка пошла бы в ВЕРНЫЙ код (урок
ADR-1180: «„член“ бывает ЛОЖНЫМ, и ошибка в сторону НАХОДКИ зовёт правку ВЕРНОГО кода»).
Поэтому население ЕСТЬ ВИЛКА, а не скаляр: снизу — сверки, чей собственный вопрос о
тождестве НАЗВАН; сверху — все, у кого значимость кратности не разрешена.

Происхождение коллекции — до НЕПОДВИЖНОЙ ТОЧКИ
==============================================
Первая редакция прибора читала только само выражение сверки и отвечала «не разобрано» у
1328 сверок из 1618 — вилка ``0…1618`` ответом не является. Происхождение разрешается по
привязкам имени (присваивание, цикл, включение, ``with``) ДО неподвижной точки, как у
``spa_core/tests/_injected_clock.py``. Один хоп через помощника — по АРГУМЕНТУ зова.

Смешанное происхождение — НЕ «уникально»
========================================
Если у коллекции разрешились И признак уникальности (путь/sha), И текст, предпочесть
«уникально» значило бы ошибиться в сторону «чисто» — молча снять сверку с учёта. Такая
коллекция объявляется ``ambiguous`` и уходит в ``UNMEASURED``, то есть в ВЕРХНЮЮ границу.

Чего прибор НЕ делает
=====================
Только ЧИТАЕТ: ни одного файла не правит, ``data/`` не открывает, подпроцессов не
поднимает, сети и часов не спрашивает. Он не судит, КАКОЙ сверке быть множеством, а
какой мультимножеством — это вопрос предмета каждой меры. И он не исполняет сверки:
дифференциальная половина метода карточки (подать коллекцию с ДУБЛЕМ и смотреть, меняется
ли вердикт) требует прогона каждого кандидата и ЗДЕСЬ НЕ ПРОВЕДЕНА — это названная
граница, а не ноль.
"""
from __future__ import annotations

import argparse
import ast
import collections
import json
import os
import pathlib
import sys
from typing import Any, Dict, Iterable, List, Optional, Sequence, Set, Tuple

# ───────────────────────────── объявленный охват ──────────────────────────────

#: Умолчание охвата. КОРЕНЬ (``.``) берётся верхним уровнем намеренно: обе двери доставки
#: лежат в корне репозитория, и охват из одних пакетов не увидел бы их ни одной сверки.
DEFAULT_SURFACE_ROOTS: Tuple[str, ...] = (".", "scripts", "spa_core")

#: Корень, взятый НЕ рекурсивно (иначе ``.`` поглотил бы остальные и охват стал бы одним).
FLAT_ROOTS: Tuple[str, ...] = (".",)

# ───────────────────────────── замкнутый словарь родов ────────────────────────

UNIQUE_BY_CONSTRUCTION = "UNIQUE_BY_CONSTRUCTION"
MULTIPLICITY_HONOURED = "MULTIPLICITY_HONOURED"
DISPOSABLE_SCENE = "DISPOSABLE_SCENE"
SUBJECT = "SUBJECT"
CANDIDATE = "CANDIDATE"
UNMEASURED = "UNMEASURED"

KINDS: Tuple[str, ...] = (UNIQUE_BY_CONSTRUCTION, MULTIPLICITY_HONOURED, DISPOSABLE_SCENE,
                          SUBJECT, CANDIDATE, UNMEASURED)

#: Рода, входящие в ВЕРХНЮЮ границу населения помимо предмета.
UPPER_ONLY: Tuple[str, ...] = (CANDIDATE, UNMEASURED)

# ───────────────────────────── двери, по которым опознаётся сверка ─────────────

SET_DOORS: Tuple[str, ...] = ("set", "frozenset")
COUNT_DOOR = "len"
SORT_DOOR = "sorted"

#: Дверь МУЛЬТИМНОЖЕСТВА. Сверка через неё кратность учитывает ПО ПОСТРОЕНИЮ, и сайт
#: остаётся в поверхности НАМЕРЕННО: исчезни он — прибор лишился бы живого
#: положительного контроля («ось видна») и показывал бы только падение числа.
MULTISET_DOOR = "Counter"

#: Двери, за которыми коллекция происходит из ТЕКСТА.
TEXT_DOORS: Tuple[str, ...] = ("findall", "finditer", "splitlines", "split", "rsplit",
                               "read_text", "readlines", "search", "match", "fullmatch",
                               "group", "groups", "partition")
#: Двери, за которыми коллекция происходит из КАТАЛОГА.
FILE_DOORS: Tuple[str, ...] = ("glob", "rglob", "iterdir", "listdir", "walk", "scandir")
#: Двери, за которыми элементы — КЛЮЧИ словаря, то есть уникальны по построению.
KEY_DOORS: Tuple[str, ...] = ("keys", "items")

#: Имена, чьи элементы уникальны ПО ПОСТРОЕНИЮ.
UNIQUE_WORDS: Tuple[str, ...] = ("path", "sha", "md5", "digest", "uuid", "basename",
                                 "filename", "fingerprint")

#: Слова, которыми сайт САМ называет свой вопрос вопросом о ЧЛЕНСТВЕ или ТОЖДЕСТВЕ —
#: то есть «КАКИЕ именно», а не «СКОЛЬКО».
#:
#: **Этот перечень И ЕСТЬ мера нижней границы**, и расширять его значит расширять предмет,
#: а не «уточнять». Он объявлен здесь, а не выведен из ответа: контроль в обе стороны идёт
#: на ПОСАЖЕННЫХ сценах (вопрос о членстве ⇒ `SUBJECT`; вопрос о величине при той же
#: сверке ⇒ `CANDIDATE`), поэтому слово, добавленное ради одной живой находки, покраснит
#: сцену величины, а не тихо подрастит число.
IDENTITY_WORDS: Tuple[str, ...] = ("уникал", "однознач", "тожд", "двойник", "дубл",
                                   "повтор", "кратн", "collision", "unique", "dedup",
                                   "duplicate", "twin", "ambiguous",
                                   "исчез", "пропа", "потер", "не хватает", "перечень закрыт",
                                   "missing", "disappear", "ни одна", "ни один")

#: Слова, которыми сайт объявляет кратность УЧТЁННОЙ.
MULTISET_WORDS: Tuple[str, ...] = ("мультимножеств", "multiset", "кратность значима",
                                   "с кратностью", "multiplicity")

#: Происхождение коллекции (замкнуто).
ORIGIN_TEXT = "TEXT"
ORIGIN_FILE = "FILE"
ORIGIN_KEYS = "KEYS"
ORIGIN_UNIQUE = "UNIQUE"
ORIGIN_AMBIGUOUS = "ambiguous"
ORIGIN_UNRESOLVED = "unresolved"

#: «равенство длин И поштучное равенство элементов» — форма сверки ПОСЛЕДОВАТЕЛЬНОСТЕЙ.
_ZIP_ALL_RE = __import__("re").compile(r"\ball\s*\(.*\bzip\s*\(", __import__("re").S)

CMP_OPS = (ast.Eq, ast.NotEq, ast.Lt, ast.LtE, ast.Gt, ast.GtE)
#: Операции над МНОЖЕСТВАМИ, отвечающие «ЧЕГО не хватает / что РАЗОШЛОСЬ», то есть
#: вердикт-образные. Объединение и пересечение сюда НЕ входят: они ВЫЧИСЛЯЮТ значение,
#: а не судят («какие общие даты у двух серий» — не вопрос о потере).
SET_BINOPS = (ast.Sub, ast.BitXor)

#: Двери, за которыми стои́т МНОЖЕСТВО. Для операции над множествами обе стороны обязаны
#: быть такими: `len(a) - len(b)` есть АРИФМЕТИКА, а не разность множеств, и считать её
#: сверкой значило бы набрать в поверхность вычитание отступов (`len(line) - len(stripped)`)
#: и разность счётчиков. Замер #1386: так пришли 3 ложных кандидата из 16.
SET_SHAPED_DOORS: Tuple[str, ...] = ("set", "sorted_set", "setcomp", "setlit")

MAX_BIND_DEPTH = 6

# ───────────────────────────── исходы ─────────────────────────────────────────

EXIT_EMPTY = 0        #: предмет ПУСТ при названном охвате
EXIT_FOUND = 1        #: предмет НЕПУСТ — находки названы
EXIT_UNMEASURED = 2   #: НЕ ИЗМЕРЕНО с названной причиной


class Unreadable(Exception):
    """Названный корень не читается — третий исход, а не ноль."""


# ───────────────────────────── разбор ─────────────────────────────────────────

def _door_of(node: ast.AST) -> Tuple[Optional[str], Optional[ast.AST]]:
    """Дверь множества/счёта и КОЛЛЕКЦИЯ за ней. Не коллекция ⇒ ``(None, None)``."""
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
        name = node.func.id
        if name in SET_DOORS:
            return "set", node.args[0] if node.args else None
        if name == COUNT_DOOR:
            return "len", node.args[0] if node.args else None
        if name == MULTISET_DOOR:
            return "counter", node.args[0] if node.args else None
        if name == SORT_DOOR:
            inner = node.args[0] if node.args else None
            if (isinstance(inner, ast.Call) and isinstance(inner.func, ast.Name)
                    and inner.func.id in SET_DOORS):
                return "sorted_set", inner.args[0] if inner.args else None
    if (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
            and node.func.attr == MULTISET_DOOR):
        return "counter", node.args[0] if node.args else None
    if isinstance(node, ast.SetComp):
        return "setcomp", node
    if isinstance(node, ast.Set):
        return "setlit", node
    return None, None


class _Bindings:
    """``имя → выражения``, которыми имя связывалось. Не область видимости, а привязки."""

    def __init__(self) -> None:
        self.by_name: Dict[str, List[ast.AST]] = collections.defaultdict(list)

    def add(self, name: str, rhs: Optional[ast.AST]) -> None:
        if rhs is not None:
            self.by_name[name].append(rhs)

    def get(self, name: str) -> List[ast.AST]:
        return self.by_name.get(name, [])


def _collect_bindings(node: ast.AST) -> _Bindings:
    b = _Bindings()
    for n in ast.walk(node):
        if isinstance(n, ast.Assign):
            for t in n.targets:
                if isinstance(t, ast.Name):
                    b.add(t.id, n.value)
                elif isinstance(t, (ast.Tuple, ast.List)):
                    for el in t.elts:
                        if isinstance(el, ast.Name):
                            b.add(el.id, n.value)
        elif isinstance(n, (ast.AnnAssign, ast.AugAssign)) and isinstance(n.target, ast.Name):
            b.add(n.target.id, n.value)
        elif isinstance(n, (ast.For, ast.AsyncFor)) and isinstance(n.target, ast.Name):
            b.add(n.target.id, n.iter)
        elif isinstance(n, (ast.ListComp, ast.SetComp, ast.GeneratorExp, ast.DictComp)):
            for g in n.generators:
                if isinstance(g.target, ast.Name):
                    b.add(g.target.id, g.iter)
        elif isinstance(n, ast.withitem) and isinstance(n.optional_vars, ast.Name):
            b.add(n.optional_vars.id, n.context_expr)
    return b


def _origin_kinds(node: Optional[ast.AST], glob: _Bindings, local: _Bindings,
                  depth: int = 0, seen: Optional[Set[str]] = None) -> Set[str]:
    """Происхождение коллекции — ДО НЕПОДВИЖНОЙ ТОЧКИ по привязкам имени."""
    if node is None or depth > MAX_BIND_DEPTH:
        return set()
    if seen is None:
        seen = set()
    out: Set[str] = set()
    for n in ast.walk(node):
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute):
            attr = n.func.attr
            if attr in TEXT_DOORS:
                out.add(ORIGIN_TEXT)
            if attr in FILE_DOORS:
                out.add(ORIGIN_FILE)
            if attr in KEY_DOORS:
                out.add(ORIGIN_KEYS)
        if isinstance(n, ast.Attribute) and n.attr in KEY_DOORS:
            out.add(ORIGIN_KEYS)
        if isinstance(n, ast.Constant) and isinstance(n.value, str) and "\n" in n.value:
            out.add(ORIGIN_TEXT)
        if isinstance(n, ast.Name):
            low = n.id.lower()
            if any(w in low for w in UNIQUE_WORDS):
                out.add(ORIGIN_UNIQUE)
            if n.id in seen:
                continue
            seen.add(n.id)
            for rhs in list(local.get(n.id)) + list(glob.get(n.id)):
                out |= _origin_kinds(rhs, glob, local, depth + 1, seen)
    return out


def classify_origin(kinds: Set[str]) -> str:
    """Один ярлык происхождения из набора разрешённых признаков.

    Смешение «уникально по построению» с «из текста» НЕ схлопывается в «уникально»:
    такое предпочтение сняло бы сверку с учёта молча, то есть ошиблось бы в сторону
    «чисто». Смесь объявляется ``ambiguous`` и уходит в ВЕРХНЮЮ границу.
    """
    if not kinds:
        return ORIGIN_UNRESOLVED
    unique_side = {ORIGIN_UNIQUE, ORIGIN_KEYS} & kinds
    plural_side = {ORIGIN_TEXT, ORIGIN_FILE} & kinds
    if unique_side and plural_side:
        return ORIGIN_AMBIGUOUS
    if ORIGIN_UNIQUE in kinds:
        return ORIGIN_UNIQUE
    if ORIGIN_KEYS in kinds:
        return ORIGIN_KEYS
    if ORIGIN_TEXT in kinds:
        return ORIGIN_TEXT
    if ORIGIN_FILE in kinds:
        return ORIGIN_FILE
    return ORIGIN_UNRESOLVED


def _text_near(src_lines: Sequence[str], lineno: int, radius: int = 3) -> str:
    lo = max(0, lineno - 1 - radius)
    hi = min(len(src_lines), lineno + radius)
    return "\n".join(src_lines[lo:hi]).lower()


def _honours_multiplicity(fn: Optional[ast.AST], module_doc: str,
                          near: str) -> Optional[str]:
    """Учтена ли кратность НА САЙТЕ: словом в докстринге/рядом либо гашением вхождений."""
    doc = (ast.get_docstring(fn) or "") if isinstance(
        fn, (ast.FunctionDef, ast.AsyncFunctionDef)) else ""
    haystacks = ((doc.lower(), "docstring функции"), (near, "комментарий рядом"),
                 (module_doc.lower(), "докстринг модуля"))
    for text, where in haystacks:
        for word in MULTISET_WORDS:
            if word in text:
                return f"{where}: «{word}»"
    if isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)):
        for n in ast.walk(fn):
            if (isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
                    and n.func.attr == "pop" and n.args):
                return "вхождения гасятся поштучно (`.pop(` в сопоставлении)"
    if "zip(" in near and _ZIP_ALL_RE.search(near):
        return "сверка ПОЗИЦИОННАЯ рядом с равенством длин (`zip` + `all`) — это последовательности"
    return None


def _names_identity_question(fn: Optional[ast.AST], near: str) -> Optional[str]:
    """Называет ли сайт САМ свой вопрос вопросом о ТОЖДЕСТВЕ."""
    parts: List[Tuple[str, str]] = []
    if isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)):
        parts.append((fn.name.lower(), "имя функции"))
        parts.append(((ast.get_docstring(fn) or "").lower(), "docstring функции"))
    parts.append((near, "комментарий рядом"))
    for text, where in parts:
        for word in IDENTITY_WORDS:
            if word in text:
                return f"{where}: «{word}»"
    return None


def _is_scene_file(rel: str) -> bool:
    """Сцена опознаётся ИМЕНЕМ файла, а НЕ каталогом.

    Правило «всё под ``tests/`` — сцена» было бы ложным: там живут ПОМОЩНИКИ
    (``_injected_clock.py``, ``_subprocess_clock_door.py``), и это производные МЕРЫ,
    которые класс обязан судить. Каталог отвечает на вопрос «где лежит», а нужен ответ
    на «является ли файл одноразовой сценой» — его даёт имя, которым сцену опознаёт
    сам pytest.
    """
    base = os.path.basename(rel)
    return base.startswith("test_") or base.endswith("_test.py")


# ───────────────────────────── перепись ───────────────────────────────────────

class Comparison(dict):
    """Одна сверка. Словарь намеренно: печать, JSON и сравнение идут одним видом."""


def _files_under(root: pathlib.Path, rel: str) -> List[pathlib.Path]:
    base = (root / rel).resolve() if rel != "." else root.resolve()
    if not base.is_dir():
        raise Unreadable(f"корня `{rel}` нет либо он не каталог: {base}")
    if rel in FLAT_ROOTS:
        return sorted(p for p in base.glob("*.py") if p.is_file())
    return sorted(p for p in base.rglob("*.py") if p.is_file())


def measure_surface(repo_root: str | os.PathLike,
                    surface_roots: Sequence[str] = DEFAULT_SURFACE_ROOTS,
                    ) -> Dict[str, Any]:
    """Поверхность класса и ярлык у КАЖДОЙ сверки.

    Три исхода различимы у КАЖДОГО названного корня (инв. #17): корень разобран ·
    корня нет / он не каталог (отказ) · корень есть, а ``*.py`` в нём НИ ОДНОГО
    (``roots_without_python`` — именно третий исход, а не ноль находок).
    """
    root = pathlib.Path(repo_root).resolve()
    if not root.is_dir():
        raise Unreadable(f"названного дерева нет либо оно не каталог: {root}")
    if not surface_roots:
        raise Unreadable("охват ПУСТ: ни одного --surface-root — вопрос не задан")

    rows: List[Comparison] = []
    unread: List[Dict[str, str]] = []
    roots_without_python: List[str] = []
    per_root: Dict[str, int] = {}
    seen_files: Set[str] = set()
    total_files = 0

    for rel in surface_roots:
        files = _files_under(root, rel)
        if not files:
            roots_without_python.append(rel)
            per_root[rel] = 0
            continue
        fresh = [p for p in files if str(p) not in seen_files]
        seen_files.update(str(p) for p in fresh)
        per_root[rel] = len(fresh)
        total_files += len(fresh)
        for path in fresh:
            relname = os.path.relpath(path, root)
            try:
                src = path.read_text(encoding="utf-8")
                tree = ast.parse(src)
            except (OSError, UnicodeDecodeError, SyntaxError, ValueError) as exc:
                unread.append({"file": relname, "reason": f"{type(exc).__name__}: {exc}"})
                continue
            src_lines = src.splitlines()
            module_doc = ast.get_docstring(tree) or ""
            glob = _collect_bindings(tree)
            owner: Dict[int, ast.AST] = {}
            locals_by_fn: Dict[int, _Bindings] = {}
            for fnode in ast.walk(tree):
                if isinstance(fnode, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    locals_by_fn[id(fnode)] = _collect_bindings(fnode)
                    for child in ast.walk(fnode):
                        owner[id(child)] = fnode
            for node in ast.walk(tree):
                for left, right in _pairs_of(node):
                    fn = owner.get(id(node))
                    local = locals_by_fn.get(id(fn), _Bindings()) if fn is not None else _Bindings()
                    ldoor, lcoll = _door_through_bindings(left, glob, local)
                    rdoor, rcoll = _door_through_bindings(right, glob, local)
                    if ldoor is None or rdoor is None:
                        continue
                    # У ОПЕРАЦИИ над множествами обе стороны обязаны БЫТЬ множеством:
                    # `len(a) - len(b)` есть арифметика. Проверка стои́т ЗДЕСЬ, потому что
                    # только здесь дверь уже прослежена по привязкам.
                    if (isinstance(node, ast.BinOp)
                            and not (ldoor in SET_SHAPED_DOORS and rdoor in SET_SHAPED_DOORS)):
                        continue
                    lo = classify_origin(_origin_kinds(lcoll, glob, local))
                    ro = classify_origin(_origin_kinds(rcoll, glob, local))
                    near = _text_near(src_lines, getattr(node, "lineno", 1))
                    rows.append(_label(Comparison({
                        "file": relname, "line": getattr(node, "lineno", None),
                        "doors": f"{ldoor}|{rdoor}",
                        "left_origin": lo, "right_origin": ro,
                        "function": getattr(fn, "name", None),
                    }), fn, module_doc, near, relname))

    return {
        "repo_root": str(root),
        "surface_roots": list(surface_roots),
        "files_per_root": per_root,
        "roots_without_python": roots_without_python,
        "files": total_files,
        "files_unread": unread,
        "comparisons": rows,
    }


def _door_through_bindings(node: ast.AST, glob: "_Bindings", local: "_Bindings",
                           depth: int = 0, seen: Optional[Set[str]] = None,
                           ) -> Tuple[Optional[str], Optional[ast.AST]]:
    """Дверь множества/счёта — ПРОСЛЕЖИВАЯ привязки имени, не только внутри сверки.

    Первая редакция прибора спрашивала дверь только у САМОГО выражения сверки, и этим
    теряла самую частую форму: ``a = set(x)`` · ``b = set(y)`` · ``if a == b:``. То есть
    поверхность отвечала не «сверок множествами столько», а «сверок, написанных ОДНОЙ
    строкой, столько» — дословно та ошибка формы, на которой ADR-1074 поймал перепись
    производных артефактов (форма, теряющая известных членов, класс не сужает, а
    ПОДМЕНЯЕТ). Замер #1386 после починки: поверхность 1054 → см. вердикт.
    """
    direct = _door_of(node)
    if direct[0] is not None:
        return direct
    if depth > MAX_BIND_DEPTH or not isinstance(node, ast.Name):
        return None, None
    if seen is None:
        seen = set()
    if node.id in seen:
        return None, None
    seen.add(node.id)
    for rhs in list(local.get(node.id)) + list(glob.get(node.id)):
        door, coll = _door_through_bindings(rhs, glob, local, depth + 1, seen)
        if door is not None:
            return door, coll
    return None, None


def _pairs_of(node: ast.AST) -> List[Tuple[ast.AST, ast.AST]]:
    """Пары «коллекция против коллекции» у одного узла."""
    if isinstance(node, ast.Compare) and any(isinstance(o, CMP_OPS) for o in node.ops):
        sides = [node.left] + list(node.comparators)
        return [(sides[i], sides[i + 1]) for i in range(len(sides) - 1)]
    if isinstance(node, ast.BinOp) and isinstance(node.op, SET_BINOPS):
        # Фильтр «обе стороны ЕСТЬ множество» живёт НЕ здесь, а у вызывающего: здесь нет
        # привязок, и спроси дверь только у выражения — форма `a = set(x)` · `b = set(y)` ·
        # `a - b` не вошла бы в поверхность ВОВСЕ. Это ровно тот дефект, который этот же
        # цикл починил для `Compare`; оставить его у разности значило бы «половину починки,
        # оставившую второй сайт».
        return [(node.left, node.right)]
    return []


def _label(row: Comparison, fn: Optional[ast.AST], module_doc: str, near: str,
           relname: str) -> Comparison:
    """Ярлык ОДНОЙ сверки из замкнутого словаря родов, с названной причиной."""
    origins = {row["left_origin"], row["right_origin"]}

    # Порядок родов НЕ произволен и выбран ЗАМЕРОМ, а не удобством. «Кратность учтена»
    # есть свойство САЙТА, а «это одноразовая сцена» — свойство НОСИТЕЛЯ: оба верны
    # независимо от того, разобралось ли происхождение коллекций. Пока эти два вопроса
    # стояли ПОСЛЕ происхождения, 799 сверок из 1435 уходили в `UNMEASURED` из тест-файлов,
    # то есть «не разобрано» подменяло измеренный ответ «сценой не судим» (инв. #17
    # наизнанку: третий исход выдавался за ответ о предмете). На ВИЛКУ порядок среди
    # ИСКЛЮЧАЮЩИХ родов не влияет — он влияет на то, измерен ли ответ или назван неизмеренным.
    if row["doors"] == "counter|counter":
        row["kind"] = MULTIPLICITY_HONOURED
        row["why"] = ("кратность учтена РЕАЛИЗАЦИЕЙ: обе стороны идут через дверь "
                      "мультимножества (`Counter`) — слова здесь не нужны")
        return row

    honoured = _honours_multiplicity(fn, module_doc, near)
    if honoured:
        row["kind"] = MULTIPLICITY_HONOURED
        row["why"] = f"кратность УЧТЕНА на сайте — {honoured}"
        return row

    if _is_scene_file(relname):
        row["kind"] = DISPOSABLE_SCENE
        row["why"] = ("сверка живёт в тест-файле: ожидание ОДНОРАЗОВОЙ сцены, "
                      "а не производная мера")
        return row

    if ORIGIN_AMBIGUOUS in origins:
        row["kind"] = UNMEASURED
        row["why"] = ("происхождение СМЕШАНО (уникальное по построению и множественное "
                      "разом) — предпочесть «уникально» значило бы снять сверку с учёта молча")
        return row
    if ORIGIN_UNRESOLVED in origins:
        row["kind"] = UNMEASURED
        row["why"] = "происхождение хотя бы одной коллекции не разобрано — нулём это не считается"
        return row

    if origins <= {ORIGIN_UNIQUE, ORIGIN_KEYS}:
        row["kind"] = UNIQUE_BY_CONSTRUCTION
        row["why"] = ("элементы уникальны ПО ПОСТРОЕНИЮ (путь/слепок/ключи словаря) — "
                      "кратность потерять нечем")
        return row

    identity = _names_identity_question(fn, near)
    if identity:
        row["kind"] = SUBJECT
        row["why"] = (f"мера сверяет множествами, кратность НЕ учтена, а свой вопрос "
                      f"называет вопросом о ТОЖДЕСТВЕ — {identity}")
        return row

    row["kind"] = CANDIDATE
    row["why"] = ("мера сверяет множествами и кратность не учтена, но вопроса о тождестве "
                  "САМА не называет: значима ли кратность для ЕЁ вопроса — статически "
                  "не разрешимо")
    return row


def verdict(repo_root: str | os.PathLike,
            surface_roots: Sequence[str] = DEFAULT_SURFACE_ROOTS) -> Dict[str, Any]:
    """Вердикт о населении класса: ПРЕДМЕТ, ВИЛКА и названный охват."""
    try:
        surface = measure_surface(repo_root, surface_roots)
    except Unreadable as exc:
        return {"status": UNMEASURED, "reason": str(exc), "code": EXIT_UNMEASURED,
                "surface_roots": list(surface_roots), "repo_root": str(repo_root)}

    rows = surface["comparisons"]
    by_kind: Dict[str, List[Comparison]] = {k: [] for k in KINDS}
    for row in rows:
        by_kind[row["kind"]].append(row)
    counts = {k: len(v) for k, v in by_kind.items()}
    subject = counts[SUBJECT]
    upper = subject + sum(counts[k] for k in UPPER_ONLY)

    status = "FOUND" if subject else ("EMPTY" if upper == subject else "EMPTY_WITH_FORK")
    code = EXIT_FOUND if subject else EXIT_EMPTY
    if surface["files"] == 0:
        return {**surface, "status": UNMEASURED, "code": EXIT_UNMEASURED,
                "reason": ("ни одного *.py ни под одним названным корнем — "
                           "«находок нет» было бы ответом о пустоте, которой не мерили"),
                "counts": counts, "population": {"subject": 0, "fork": [0, 0]}}

    return {**surface, "status": status, "code": code,
            "counts": counts,
            "population": {"subject": subject, "fork": [subject, upper]},
            "by_kind": {k: v for k, v in by_kind.items()},
            "not_reported": [
                "ДИФФЕРЕНЦИАЛЬНУЮ половину метода карточки (подать дубль и смотреть, "
                "меняется ли вердикт): требует прогона каждого кандидата, здесь НЕ проведена",
                "значима ли кратность для вопроса КАНДИДАТА — статически не разрешимо",
                "сверки НЕ через дверь множества/счёта: попарное сопоставление "
                "(`push_to_github.classify_missing_entries`) кратность УЧИТЫВАЕТ и в эту "
                "поверхность не входит ПО ПОСТРОЕНИЮ — это граница ФОРМЫ, а не замер её пустоты",
            ]}


# ───────────────────────────── печать ─────────────────────────────────────────

def _print(doc: Dict[str, Any], limit: int) -> None:
    roots = ", ".join(doc.get("surface_roots") or []) or "—"
    default = list(doc.get("surface_roots") or []) == list(DEFAULT_SURFACE_ROOTS)
    print(f"охват: {'УМОЛЧАНИЕ' if default else 'НАЗВАН входом'} [{roots}] "
          f"в дереве {doc.get('repo_root')}")
    if doc["status"] == UNMEASURED:
        print(f"НЕ ИЗМЕРЕНО: {doc.get('reason')}")
        return
    per = doc.get("files_per_root") or {}
    print("  файлов по корням: " + " · ".join(f"{k}={v}" for k, v in per.items())
          + f" · всего {doc['files']}")
    for rel in doc.get("roots_without_python") or []:
        print(f"  [ТРЕТИЙ ИСХОД] корень `{rel}` ЕСТЬ, а *.py в нём НИ ОДНОГО — "
              "это не ноль находок")
    for bad in (doc.get("files_unread") or [])[:limit]:
        print(f"  [НЕ ПРОЧИТАНО] {bad['file']}: {bad['reason']}")

    c = doc["counts"]
    print(f"  сверок ДВУХ коллекций через дверь множества/счёта: "
          f"{sum(c.values())}")
    for kind in KINDS:
        print(f"     {kind:<24} {c[kind]}")

    pop = doc["population"]
    for row in (doc.get("by_kind", {}).get(SUBJECT) or [])[:limit]:
        print(f"  🚨 ПРЕДМЕТ {row['file']}:{row['line']} ({row['doors']}, "
              f"{row['left_origin']}/{row['right_origin']}, fn={row['function']}) — {row['why']}")
    print(f"  ИТОГ: ПРЕДМЕТ {pop['subject']} · население — ВИЛКА "
          f"{pop['fork'][0]}…{pop['fork'][1]}")
    print("     снизу — сверки, чей СОБСТВЕННЫЙ вопрос о тождестве НАЗВАН; сверху — они же "
          "плюс кандидаты и неразобранное")
    for line in doc.get("not_reported") or []:
        print(f"  НЕ ДОКЛАДЫВАЕТ: {line}")
    print("— прибор только ЧИТАЕТ: ни одного файла не правит, data/ не открывает, "
          "подпроцессов не поднимает —")


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__ and __doc__.splitlines()[0])
    ap.add_argument("--repo-root", default=str(pathlib.Path(__file__).resolve().parents[1]),
                    help="дерево, о котором отвечает прибор (умолчание ПЕЧАТАЕТСЯ)")
    ap.add_argument("--surface-root", action="append", dest="surface_roots", default=None,
                    help="охват — ВХОД, повторяемый; без него берётся объявленное умолчание")
    ap.add_argument("--json", action="store_true", help="машинный вид")
    ap.add_argument("--limit", type=int, default=20, help="сколько строк печатать")
    args = ap.parse_args(list(argv) if argv is not None else None)

    roots = tuple(args.surface_roots) if args.surface_roots else DEFAULT_SURFACE_ROOTS
    doc = verdict(args.repo_root, roots)
    if args.json:
        safe = {k: v for k, v in doc.items() if k != "by_kind"}
        safe["subject_rows"] = list(doc.get("by_kind", {}).get(SUBJECT) or [])
        json.dump(safe, sys.stdout, ensure_ascii=False, indent=1, default=str)
        sys.stdout.write("\n")
    else:
        _print(doc, args.limit)
    return int(doc["code"])


if __name__ == "__main__":          # pragma: no cover — CLI
    raise SystemExit(main())

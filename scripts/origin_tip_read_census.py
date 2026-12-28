#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ДВЕРЬ ДОСТАВКИ ЧИТАЕТ ВЕРШИНУ origin ПО СТРАНИЦЕ ЗА ЗОВ.

ЗАЧЕМ. Семейство дверей доставки растёт (`.claude/rules/deployment.md` — двадцать
одна дверь), и всё больше из них задают свой вопрос ПРО ORIGIN ПОСЛЕ ДОСТАВКИ:
«а что лежит по этому пути в вершине?». Цена такого вопроса — порождение процесса
`git`, и она бывает ДВУХ РОДОВ: одна на ВЕСЬ набор (`cat-file --batch`) либо одна
НА КАЖДУЮ страницу. Второе растёт ЛИНЕЙНО, и 21-я дверь это уже доказала живым
секундомером: **40,32 с → 3,09 с** на 1250 страницах (ADR-1333, цикл #1516), то
есть тринадцатикратно — при вердикте, совпавшем ДО СТРОКИ.

ДОЛГ, ради которого прибор написан (заказ G1285 п. 6, ПЕРВЫЙ кандидат, дословно):
«`card_on_origin` зовут ШЕСТЬ мест пушера, а пакетной дверью пользуется пока ОДНА
(21-я); сколько ещё дверей читают вершину ПО СТРАНИЦЕ ЗА ЗОВ — **НЕ ИЗМЕРЕНО**, и
нулём это не считается».

ПОЧЕМУ МЕРКА ЭМПИРИЧЕСКАЯ, А НЕ ПО ФОРМЕ КОДА. «Зов стои́т внутри цикла» ошибается
в ОБЕ стороны: зов в цикле бывает закэширован, а зов ВНЕ цикла порождает процесс на
страницу внутри помощника ЗА ХОПОМ — та же граница одного хопа, о которую спотыкался
сторож претензии ``injected-clock`` (ADR-897) и перепись ADR-1073. Поэтому дверь
ЗОВЁТСЯ, а порождения СЧИТАЮТСЯ у настоящей двери к ОС.

ДВЕРЬ СЧЁТА ОДНА, И ЭТО ИЗМЕРЕНО, А НЕ ОБЪЯВЛЕНО. Первая редакция замера считала И
``subprocess.run``, И ``subprocess.Popen`` — и каждое число вышло РОВНО ВДВОЕ
больше: ``run`` порождает процесс ЧЕРЕЗ ``Popen``, то есть две «двери» суть одна
дверь, посчитанная дважды. Поэтому считается ``run``, а вопрос «нет ли у модуля
ДРУГОЙ двери порождения» задаётся ОТДЕЛЬНО (AST), и находка там обращает весь
замер в **НЕ ИЗМЕРЕНО**: счёт был бы НИЖНЕЙ ГРАНИЦЕЙ под видом счёта (инв. #17).

РОДЫ (их ПЯТЬ, и третий во второй не схлопывается):

===========================  ====================================================
род                          когда
===========================  ====================================================
``page_per_call``            страниц ≥ 2 И порождений ≥ страниц — **ПРЕДМЕТ**
``batched``                  страниц ≥ 2 И порождений < страниц
``enumeration``              порождения есть, НИ ОДНОЙ страницы не НАЗВАНО
                             (``ls-tree -r``/``archive`` — один зов на всю вершину)
``no_tip_read``              порождений ноль — **ЗАМЕР НУЛЯ** на этой нагрузке
``unmeasured``               прочтена РОВНО ОДНА страница (роды на ней
                             НЕРАЗЛИЧИМЫ) · дверь подняла исключение · не та
                             сигнатура · у модуля вторая дверь порождения
===========================  ====================================================

«Прочтена одна страница» — именно ``unmeasured``, а не ``batched``: на одной
странице пакетный зов и зов-на-страницу дают ОДИН И ТОТ ЖЕ счёт по построению, и
назвать это «батчем» значило бы выдать неразличимое за измеренное.

ЧЕГО ПРИБОР НЕ ЗАКРЫВАЕТ. Он отвечает о НАГРУЗКЕ, которую ему дали: дверь, чьего
предмета в наборе нет, честно получает ``no_tip_read``, и это ответ О НАБОРЕ, а не
о двери. Поэтому население выходит ВИЛКОЙ: предмет + неразличённые. Охват (модуль
доставки) и нагрузка — ВХОДЫ, и ВЫБОР ПЕЧАТАЕТСЯ (урок ADR-1219: константа охвата
не даёт задать вопрос «а у соседа?»). Прибор только ЧИТАЕТ: карточек не двигает
(инв. #14), ни risk-логики, ни ``data/``, ни одного пуша.
"""
from __future__ import annotations

import argparse
import ast
import contextlib
import importlib.util
import io
import json
import re
import subprocess
import sys
from pathlib import Path

#: Умолчание охвата — модуль доставки. ВХОД, а не константа (`--delivery-module`).
DEFAULT_DELIVERY_MODULE = "push_to_github.py"

#: Умолчание нагрузки. ВХОД (`--payload`), и ВЫБОР ПЕЧАТАЕТСЯ.
DEFAULT_PAYLOAD = (
    # карточка приказа владельца — предмет дверей ADR-1220 и ADR-1243; в дереве
    # она ОДНА (замер 21.12: из 1831 карточки трекера заголовок заказа несёт
    # РОВНО одна), и без неё обе двери вышли бы «предмета в наборе нет».
    "nimbalyst-local/tracker/inbox-task-portfolio-cio-*.md",
    # прочие карточки — предмет двери ADR-1060. Образец НАМЕРЕННО не ловит
    # `_BOARD.md`: доска, попав в набор, читается из слепка, а не из вершины,
    # и дверь вышла бы «вершину не читает» по причине НАГРУЗКИ, а не кода.
    "nimbalyst-local/tracker/inbox-*.md",
    # свежие журналы недели — предмет дверей ADR-1126/1239/1283.
    "docs/journal/2026-W5*.md",
    "docs/journal/CARD-archive-*.md",
    # страницы, НЕСУЩИЕ заглушку в прозе (замер ADR-1283: предмет 10) — без них
    # дверь ADR-1283 вышла бы «вершину не читает», не имея ни одного кандидата.
    "docs/studio_shell_visual_review/*.md",
    "docs/rm_truth/*.md",
    "spa_core/analytics/*.py",
    "docs/decisions/INDEX.md",
)

#: Приставка имени двери доставки. Перечень дверей ИЗМЕРЯЕТСЯ по AST, не набран.
DOOR_PREFIX = "enforce_delivery"

#: Подкоманды `git`, которыми читают СОДЕРЖИМОЕ вершины.
TIP_READ_SUBCOMMANDS = frozenset({"cat-file", "ls-tree", "archive", "show"})

#: `<40 hex>:<путь>` — запрос содержимого у неизменяемой вершины.
_REVPATH_RE = re.compile(r"^([0-9a-f]{40}):(.+)$")

#: Подкоманды, обходящие вершину ЦЕЛИКОМ (цена со страницами не растёт).
TREE_WALK_SUBCOMMANDS = frozenset({"ls-tree", "archive"})

#: Метасимволы pathspec: `*.py` — ОБРАЗЕЦ, а не страница.
_GLOB_CHARS = "*?["


def _is_named_page(path: str) -> bool:
    """Назван ли ОДИН путь вершины (а не образец и не каталог-голова)."""
    path = path.strip()
    if not path or path.endswith("/"):
        return False
    return not any(ch in path for ch in _GLOB_CHARS)

#: Единственная дверь порождения, которую прибор СЧИТАЕТ.
COUNTED_SPAWN_DOOR = "run"

#: Двери порождения, наличие которых обращает замер в НЕ ИЗМЕРЕНО.
FOREIGN_SPAWN_DOORS = frozenset({"Popen", "check_output", "check_call", "call"})

CLEAN_EXIT, FOUND_EXIT, UNMEASURED_EXIT = 0, 1, 2


def foreign_spawn_doors(src: str) -> set:
    """Двери порождения модуля СВЕРХ посчитанной → множество имён.

    Вопрос задаётся ОТДЕЛЬНО от счёта и ДО него: рабочий счёт по одной двери
    ничего не говорит о том, не порождает ли модуль процессы ДРУГОЙ — ровно
    дословный урок `pyflakes` (`.claude/rules/deployment.md` § про pid).
    """
    found = set()
    for node in ast.walk(ast.parse(src)):
        if not isinstance(node, ast.Call):
            continue
        fn = node.func
        if isinstance(fn, ast.Attribute) and fn.attr in FOREIGN_SPAWN_DOORS:
            base = fn.value
            if isinstance(base, ast.Name) and base.id == "subprocess":
                found.add(fn.attr)
        elif isinstance(fn, ast.Name) and fn.id in FOREIGN_SPAWN_DOORS:
            found.add(fn.id)
    return found


def declared_doors(src: str, prefixes=None) -> list:
    """Имена дверей доставки модуля ПО AST → список.

    Набранный список был бы той же ошибкой, что константа охвата у прибора
    ADR-1217 (ADR-1219): новая дверь выпала бы из замера молча.

    ``prefixes`` — ОХВАТ ВХОДОМ (ADR-1346). Умолчание ``None`` означает
    ЕДИНСТВЕННЫЙ объявленный охват ``DOOR_PREFIX``, и ни один существующий
    зов поведения не меняет: параметр добавлен СО ЗНАЧЕНИЕМ. Вход нужен
    затем, что «что платит дверь доставки» и «что платят функции с
    приставкой ``enforce_delivery``» — РАЗНЫЕ утверждения: замер 28.12 нашёл
    ШЕСТЬ гейтов живого пушера, порождающих ребёнка и от этого охвата
    НЕДОСТИЖИМЫХ (пять зовутся прямо из ``main``, шестой — из
    ``enforce_no_delivered_mutant``).

    Дверь разбора остаётся ОДНА: расширяется её ВХОД, а не число копий
    правила — вторая копия означала бы, что охват читается РАЗНЫМИ правилами
    под одним словом (урок ADR-1073).
    """
    heads = tuple(prefixes) if prefixes else (DOOR_PREFIX,)
    names = []
    for node in ast.parse(src).body:
        if isinstance(node, ast.FunctionDef) and node.name.startswith(heads):
            names.append(node.name)
    return sorted(names)


# --------------------------------------------------------------------------
# ЧЕМ ИМЕННО ЗОВУТ ДВЕРЬ (ADR-1339)
# --------------------------------------------------------------------------
#: Род ПЕРВОГО параметра двери. Не «тип» — РОД: чем дверь зовут по смыслу.
ARG_PATH_LIST = "path_list"   #: набор ПУТЕЙ, которые уезжают
ARG_BYTE_PIN = "byte_pin"     #: СЛЕПОК `путь → bytes`, уже снятый дверью ADR-774

#: Объявление → род. Читается ТОЛЬКО с аннотации первого параметра: имя двери
#: о роде её аргумента не говорит НИЧЕГО, и догадка по имени была бы ровно той
#: подменой «претензия вместо замера», против которой написан § «ЛИЧНОСТЬ
#: ПРОЦЕССА» (`python3.11` в имени файла интерпретатором не является).
ARG_KIND_BY_ANNOTATION = {"list": ARG_PATH_LIST, "dict": ARG_BYTE_PIN}

#: Род ВТОРОГО позиционного параметра двери. Тот же вопрос, что у первого, но
#: о ДРУГОМ месте: `message` — СООБЩЕНИЕ коммита, и от его текста зависит,
#: какой путь дверь пройдёт (`Change-Record:`).
ARG_COMMIT_MESSAGE = "commit_message"

#: Объявление → род ВТОРОГО параметра. Словарь ОТДЕЛЬНЫЙ от первого
#: НАМЕРЕННО: `list` во второй позиции набором уезжающих путей не является, а
#: `str` в первой сообщением коммита не является тем более. Один словарь на обе
#: позиции означал бы, что род читается из АННОТАЦИИ В ОТРЫВЕ ОТ ПОЗИЦИИ, то
#: есть угадывается — ровно та подмена «претензия вместо замера», против
#: которой написан сам ADR-1339.
ARG_KIND_BY_ANNOTATION_2ND = {"str": ARG_COMMIT_MESSAGE}


def declared_arg_kind(src: str, door: str) -> dict:
    """Род ПЕРВОГО параметра двери, снятый с ОБЪЯВЛЕНИЯ → три исхода (инв. #17).

    Замер #1523 (13 дверей `push_to_github.py`): `list` у ДВЕНАДЦАТИ, `dict` у
    ОДНОЙ — `enforce_delivery_parses_under_declared_python`. Пока прибор звал
    все тринадцать ОДНИМ соглашением (список путей), тринадцатая поднимала
    ``AttributeError: 'list' object has no attribute 'items'`` и выходила
    ВЕЧНЫМ «НЕ ИЗМЕРЕНО» по ОБЕИМ осям у ОБОИХ приборов семейства.

    Исходы: ``declared`` (род назван) · ``unmeasured`` с НАЗВАННОЙ причиной
    (двери нет · первого параметра нет · аннотации нет · род незнаком). Ни в
    одной ветке род НЕ УГАДЫВАЕТСЯ: незнакомая аннотация есть «не измерено»,
    а не «наверное список» — подстановка списка и вернула бы предмет ADR-1339.
    """
    for node in ast.parse(src).body:
        if not (isinstance(node, ast.FunctionDef) and node.name == door):
            continue
        if not node.args.args:
            return {"state": "unmeasured",
                    "reason": f"у двери `{door}` нет ни одного позиционного "
                              f"параметра — звать её НЕЧЕМ: НЕ ИЗМЕРЕНО"}
        first = node.args.args[0]
        if first.annotation is None:
            return {"state": "unmeasured",
                    "reason": f"первый параметр `{first.arg}` двери `{door}` "
                              f"род не ОБЪЯВЛЯЕТ (аннотации нет), а по имени "
                              f"род не читается: НЕ ИЗМЕРЕНО"}
        shown = ast.unparse(first.annotation)
        kind = ARG_KIND_BY_ANNOTATION.get(shown)
        if kind is None:
            return {"state": "unmeasured",
                    "reason": f"род первого параметра двери `{door}` объявлен "
                              f"как `{shown}` — прибор такого рода не строит: "
                              f"НЕ ИЗМЕРЕНО"}
        return {"state": "declared", "kind": kind, "param": first.arg,
                "annotation": shown}
    return {"state": "unmeasured",
            "reason": f"двери `{door}` нет в разобранном модуле: НЕ ИЗМЕРЕНО"}


def declared_extra_arg_kind(src: str, door: str) -> dict:
    """Род ВТОРОГО позиционного параметра двери → три исхода (инв. #17).

    Вопрос ТОТ ЖЕ, что у :func:`declared_arg_kind`, но о ДРУГОМ месте, и
    словарь у него СВОЙ (:data:`ARG_KIND_BY_ANNOTATION_2ND`). Сливать словари
    значило бы читать род из АННОТАЦИИ в отрыве от ПОЗИЦИИ: `list` второй
    позиции набором уезжающих путей не является.

    Зачем он появился (восьмой долг заказа G1299, замер #1531). Прежде вопрос
    о втором параметре задавался ОДИН — об АРНОСТИ (:func:`unsatisfied_positionals`),
    и причина у него выходила одна на два РАЗНЫХ состояния: «род второго
    параметра не ОБЪЯВЛЕН» и «род ОБЪЯВЛЕН, а значения прибору никто не
    называл». Первое есть долг ДВЕРИ, второе — НЕНАЗВАННЫЙ ВХОД прибора, и
    печатались они ОДНОЙ строкой «рода которых прибор НЕ ЗНАЕТ», то есть
    собственная немота прибора докладывалась как свойство двери. Это дословно
    дефект ADR-897 п. 2, и ошибается он в ОПАСНУЮ сторону: пока причина звучит
    как «дверь такая», входа никто не ищет.

    Исходы: ``declared`` (род назван) · ``unmeasured`` с НАЗВАННОЙ причиной
    (двери нет · второго параметра нет · аннотации нет · род незнаком). Ни в
    одной ветке род НЕ УГАДЫВАЕТСЯ.
    """
    for node in ast.parse(src).body:
        if not (isinstance(node, ast.FunctionDef) and node.name == door):
            continue
        positional = list(node.args.posonlyargs) + list(node.args.args)
        if len(positional) < 2:
            return {"state": "unmeasured",
                    "reason": f"у двери `{door}` нет ВТОРОГО позиционного "
                              f"параметра — род спрашивать не у чего: НЕ ИЗМЕРЕНО"}
        second = positional[1]
        if second.annotation is None:
            return {"state": "unmeasured",
                    "reason": f"второй параметр `{second.arg}` двери `{door}` "
                              f"род не ОБЪЯВЛЯЕТ (аннотации нет), а по имени "
                              f"род не читается: НЕ ИЗМЕРЕНО"}
        shown = ast.unparse(second.annotation)
        kind = ARG_KIND_BY_ANNOTATION_2ND.get(shown)
        if kind is None:
            return {"state": "unmeasured",
                    "reason": f"род второго параметра двери `{door}` объявлен "
                              f"как `{shown}` — прибор такого рода не строит: "
                              f"НЕ ИЗМЕРЕНО"}
        return {"state": "declared", "kind": kind, "param": second.arg,
                "annotation": shown}
    return {"state": "unmeasured",
            "reason": f"двери `{door}` нет в разобранном модуле: НЕ ИЗМЕРЕНО"}


#: Параметр контекста → переменная окружения, из которой дверь берёт его САМА,
#: когда значение не передано. Словарь ОТДЕЛЬНЫЙ от словарей рода позиционных
#: параметров и сливать его с ними нельзя: там род читается из АННОТАЦИИ, здесь
#: — это ИМЕНОВАННЫЙ вход, у которого есть УМОЛЧАНИЕ ИЗ ОКРУЖЕНИЯ. Именно
#: умолчание и делает его предметом: оно отвечает о среде ЗОВУЩЕГО, а не о двери.
CONTEXT_ENV_BY_PARAM = {"autonomous": "SPA_AUTONOMOUS",
                        "verified": "SPA_SITE_PUSH_VERIFIED"}


#: Выражения, под которыми в разбираемом коде достижимо САМО окружение, и
#: зовы-читатели поимённо. Порознь их спрашивать нельзя: ``os.getenv`` есть
#: обёртка над ``os.environ.get``, то есть ОДНА дверь под ДВУМЯ именами —
#: дословно урок ``io.open ≡ builtins.open`` (ADR-1337). Здесь они не
#: СЧИТАЮТСЯ, а ПЕРЕЧИСЛЯЮТСЯ, и двойного счёта по построению нет: ответ есть
#: МНОЖЕСТВО имён переменных, а не число зовов.
ENVIRON_EXPRS = ("os.environ", "environ")
ENV_GETTERS = ("os.environ.get", "os.getenv", "environ.get", "getenv")


#: Предел ХОПОВ оси контекста: сколько уровней МЕСТНЫХ ``def`` того же модуля
#: дверь открывает, собирая своё чтение окружения. **ВХОД** (``--context-depth``
#: у читателя оси), и ВЫБОР ПЕЧАТАЕТСЯ — константой он был РОВНО до ADR-1351, и
#: стоял на нуле: разбиралось тело ОДНОЙ функции, поэтому дверь, читающая
#: контекст через местного помощника, выходила ``context_free`` МОЛЧА и в
#: ОПАСНУЮ сторону (её путь зависел бы от среды зовущего, а строка отчёта
#: утверждала бы обратное).
#:
#: **Умолчание — ИЗМЕРЕННОЕ НАСЫЩЕНИЕ, и насыщений у ответа ДВА** (замер
#: #1535 на охвате доставки, 20 дверей): местные ``def`` открываются
#: 0 → 119 → 195 → **263** и дальше НЕ растут (насыщение на ТРЁХ хопах), а
#: НАЗВАННАЯ ГРАНИЦА — 0 → 304 → 642 → 953 → **1100** (насыщение на ЧЕТЫРЁХ:
#: зов последнего открытого уровня за собой не раскрывается, поэтому на трёх
#: хопах граница недосчитана). Умолчание взято ПОЗДНЕЕ из двух: недосчитанная
#: граница делала бы ``context_free`` измеренным ЛУЧШЕ, чем он измерен, —
#: ошибка в ту самую сторону, против которой ось и написана.
CONTEXT_MAX_HOPS = 4


#: Предел хопов ЧЕРЕЗ ГРАНИЦУ МОДУЛЯ: сколько ВВОЗОВ подряд ось контекста
#: раскрывает, собирая чтение окружения. **ВХОД** (``--import-depth`` у
#: читателя оси), и ВЫБОР ПЕЧАТАЕТСЯ.
#:
#: Хоп :func:`context_reach` идёт ПО ИМЕНИ внутри ОДНОГО модуля, поэтому
#: помощник, ВВЕЗЁННЫЙ импортом, за собой не открывается: он попадает в
#: ``blocked`` и там назван. До ADR-1352 это был предел, объявленный вслух и
#: НИКОГДА не перемеренный, — то есть ``context_free`` означал «чтения нет
#: среди МЕСТНЫХ ``def``», а читался как «путь двери от среды не зависит».
#: Цена предела у этого охвата не теоретическая: каждая из одиннадцати дверей
#: доставки ввозит прибор-помощника ``spec_from_file_location`` ПРЯМО В ТЕЛЕ
#: (ADR-796 — «разбор ЕДИНСТВЕННОЙ дверью, ввезённой из дерева запущенного
#: CLI»), и прочитай такой помощник ``os.environ``, путь двери зависел бы от
#: среды ЦЕЛИКОМ, а ось отвечала бы ``context_free``.
#:
#: Умолчание — **ОДИН**, и это НАЗВАННЫЙ предел, а не насыщение: помощник,
#: ввезённый помощником, лежит уже за ДВУМЯ границами модуля, а графа зовов
#: дерева у прибора нет (долг G1303 п. 10, ШЕСТНАДЦАТЫЙ). Второй хоп закрыть
#: можно только им, и население за первым хопом остаётся НЕ ИЗМЕРЕННЫМ —
#: нулём это не считается.
IMPORT_MAX_HOPS = 1


def context_reach(tree: ast.AST, door: str, max_hops: int) -> dict:
    """МЕСТНЫЕ ``def``, которые дверь открывает за ``max_hops`` хопов → и ГРАНИЦА.

    Ось контекста спрашивает «меняется ли путь двери от среды зовущего», и до
    ADR-1351 спрашивала это у тела ОДНОЙ функции — то есть на НУЛЕ хопов.
    Дверь, у которой чтение вынесено в местного помощника
    (``def _ctx(): return os.environ.get("SPA_AUTONOMOUS")``), числилась
    ``context_free``: ответ был НИЖНЕЙ ГРАНИЦЕЙ под видом замера.

    **Следуется только зов ПО ИМЕНИ** (``ast.Name``). Зов МЕТОДА
    (``obj.f()``) к модульным ``def`` отношения не имеет вовсе, и искать его
    имя среди них значило бы отвечать о СОВСЕМ ДРУГОЙ двери — дословно замер
    ADR-1322 (совпадений имени метода с модульной функцией в дереве 40 051).

    **Граница НАЗЫВАЕТСЯ, а не глотается.** Зов, которого в модуле нет
    (ввезённый помощник, встроенная дверь языка, метод), попадает в
    ``blocked``: без него ``context_free`` читался бы как «переменных нет
    нигде», тогда как измерено «нет в пределах охвата». Объявить такую дверь
    ``unmeasured`` было бы краснотой на ВЕРНОМ состоянии у ВСЕГО охвата (урок
    ADR-1073, инв. #16) — поэтому граница ПЕЧАТАЕТСЯ, а вердикт остаётся
    замером с названным пределом.

    Ответ — ``{"funcs": [имена местных def в порядке обхода], "blocked":
    [имена не-местных зовов], "hops": max_hops}``. Рекурсия и взаимные зовы
    безопасны: имя, уже открытое, второй раз не открывается.
    """
    funcs = {n.name: n for n in ast.walk(tree)
             if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))}
    if door not in funcs:
        return {"funcs": [], "blocked": [], "hops": max_hops}
    opened, reached, blocked = {door}, [], set()
    frontier = [(door, 0)]
    while frontier:
        name, depth = frontier.pop(0)
        node = funcs.get(name)
        if node is None or depth >= max_hops:
            continue
        for call in ast.walk(node):
            if not isinstance(call, ast.Call):
                continue
            if not isinstance(call.func, ast.Name):
                blocked.add(ast.unparse(call.func))
                continue
            callee = call.func.id
            if callee not in funcs:
                blocked.add(callee)
                continue
            if callee in opened:
                continue
            opened.add(callee)
            reached.append(callee)
            frontier.append((callee, depth + 1))
    return {"funcs": reached, "blocked": sorted(blocked), "hops": max_hops}


def _module_str_consts(tree: ast.AST) -> dict:
    """Строковые константы МОДУЛЬНОГО уровня → ``{имя: значение}``.

    Путь ввезённого помощника почти никогда не набран литералом целиком: он
    собран из модульной константы (``base / BOARD_STATUS_CENSUS_REL``). Без
    этой двери такой путь остался бы НЕРАЗРЕШЁННЫМ, то есть ось объявляла бы
    «не измерено» там, где адрес назван ровно одним присваиванием выше.
    """
    out = {}
    for node in getattr(tree, "body", []):
        if (isinstance(node, ast.Assign) and len(node.targets) == 1
                and isinstance(node.targets[0], ast.Name)
                and isinstance(node.value, ast.Constant)
                and isinstance(node.value.value, str)):
            out[node.targets[0].id] = node.value.value
    return out


#: Форма ввоза, которую ось РАСКРЫВАЕТ. Она ОДНА намеренно: именно её
#: пересекают одиннадцать дверей доставки (ADR-796 — «разбор ЕДИНСТВЕННОЙ
#: дверью, ВВЕЗЁННОЙ из дерева запущенного CLI»), и адрес помощника у неё
#: назван аргументом, то есть РАЗРЕШИМ разбором.
OPENED_IMPORT_FORM = "spec_from_file_location"

#: Формы ввоза, которые ось НЕ раскрывает. До ADR-1353 они не судились ВОВСЕ:
#: дверь, ввёзшая помощника любой из них, получала `context_free` — «путь
#: двери от среды не зависит» — не потому, что измерено, а потому, что ось
#: этой формы НЕ ВИДЕЛА. Молчание тут идёт в ОПАСНУЮ сторону, и население
#: формы было НЕ ИЗМЕРЕНО (долг G1304 п. 10, ДЕВЯТНАДЦАТЫЙ).
IMPORT_BY_NAME_CALLS = ("importlib.import_module", "import_module", "__import__")

#: Ручку модуля можно взять, НЕ ВВОЗЯ его ни одной формой словаря выше, и до
#: ADR-1354 такой род ось НЕ СУДИЛА ВОВСЕ (долг G1305 п. 10, ДВАДЦАТЬ ПЕРВЫЙ).
#: Молчание тут идёт в ту же ОПАСНУЮ сторону: дверь, взявшая помощника так,
#: получала `context_free` не потому, что измерено, а потому, что ось этой
#: формы не видела.
#:
#: ⚠️ **ФАБРИКА ЗАГРУЗЧИКА САМА ПО СЕБЕ НАХОДКОЙ НЕ ЯВЛЯЕТСЯ** — она есть
#: ВТОРАЯ ПОЛОВИНА раскрываемой формы (`spec_from_file_location` → …
#: `module_from_spec(spec)`). Считай мера ЗОВЫ — и на живом охвате доставки
#: она доложила бы 22 находки там, где их НОЛЬ (замер #1539:
#: `module_from_spec` ровно столько же, сколько `spec_from_file_location`, —
#: 11 = 11 в `push_to_github.py`). Поэтому пара мерится СВЯЗЫВАНИЕМ (имя,
#: которому присвоен результат раскрываемой формы В ТОЙ ЖЕ ОБЛАСТИ), а не
#: счётом.
HANDLE_SUBSCRIPT = "sys.modules"
HANDLE_FACTORY_CALLS = ("module_from_spec", "load_module", "create_module")
HANDLE_EXEC_CALLS = ("exec",)


def _module_rel_in_tree(name: str, root) -> str | None:
    """Имя модуля → путь В ДЕРЕВЕ ``root``, либо ``None``.

    **Спрашивается ДЕРЕВО ЗАМЕРА, а не ``sys.path`` прибора.** Отвечал бы
    второй — ответ был бы о машине, на которой прибор запущен, а не о дереве,
    о котором задан вопрос; дословно тот же дефект, что «усечённый клон»
    (`.claude/rules/deployment.md`, поправка #1031).

    **Дверь ЧИТАЕТ ТОЛЬКО ``exists``** и ни одного каталога не перечисляет.
    Это не косметика: ось, о которой прибор докладывает, есть ЦЕНА ОБХОДА
    дерева, и заплати мера на собственной оси — она двигала бы то самое
    число, которое меряет.

    ``stdlib`` и сторонний пакет дают ``None`` ПО ПОСТРОЕНИЮ: их байтов в
    дереве нет, читать нечего, и «не раскрыт» про них есть ЗАМЕР, а не долг.
    """
    head = name.split(".")
    base = Path(root)
    for cand in (base.joinpath(*head).with_suffix(".py"),
                 base.joinpath(*head, "__init__.py")):
        try:
            if cand.exists():
                return cand.relative_to(base).as_posix()
        except (OSError, ValueError):                           # noqa: PERF203
            continue
    return None


def _note_form(form, name, where, root, unopened, unresolved, seen) -> None:
    """Имя, взятое НЕРАСКРЫВАЕМОЙ формой, → в тот род, который ИЗМЕРЕН.

    Дверь ОДНА на ОБА словаря (:func:`import_forms` — формы ВВОЗА,
    :func:`handle_forms` — формы БЕЗ ввоза). Разойдись они, одно и то же имя
    получало бы РАЗНЫЙ род в зависимости от того, какой формой его взяли, то
    есть читатель видел бы «ЗАМЕР» и «НЕ ИЗМЕРЕНО» об ОДНИХ И ТЕХ ЖЕ байтах.

    Родов два, и схлопывать их нельзя (инв. #17): имени нет в дереве замера —
    **ЗАМЕР** (байтов нет, читать нечего); имя РАЗРЕШАЕТСЯ в файл дерева —
    **НЕ ИЗМЕРЕНО** с названной причиной (байты могли бы читать окружение).

    ``seen`` гасит ПОВТОР той же тройки: `import importlib.util` стои́т в
    десяти дверях, и счёт строк докладывал бы о числе ДВЕРЕЙ под видом числа
    ИМЁН (тот же отсев, что в :func:`import_axis_tally`, только на входе).

    Корень здесь УЖЕ НАЗВАН: единственный зовущий (:func:`import_reach`)
    отказывает `asked=False` РАНЬШЕ, чем доходит сюда. Прежняя редакция
    страховала `root is None` ещё раз, и мутационный прогон #1537 (M05)
    доказал, что ветка НЕДОСТИЖИМА: подмена её на любой путь ВЫЖИЛА при
    24 зелёных пробах. Гейт, которого не убьёт ни одна мутация, СНИМАЮТ,
    а не оставляют «на всякий случай» (урок M15, #1521) — иначе читатель
    кода верит в третий исход, которого в этой двери нет.
    """
    if (form, name, where) in seen:
        return
    seen.add((form, name, where))
    rel = _module_rel_in_tree(name, root)
    if rel is None:
        unopened.append({"form": form, "name": name, "where": where})
    else:
        unresolved.append({"loader": where, "why": (
            f"ввоз `{name}` формы `{form}` в `{where}` РАЗРЕШАЕТСЯ в "
            f"`{rel}` дерева, но ось эту форму НЕ раскрывает "
            f"— НЕ ИЗМЕРЕНО")})


def import_forms(bodies, module_body, root) -> tuple:
    """Ввозы, которые ось НЕ раскрывает → ``(unopened, unresolved)``.

    Родов ДВА, и схлопывать их нельзя — они утверждают РАЗНОЕ:

    * ``unopened`` — имя НАЗВАНО и в дереве замера его НЕТ (stdlib, сторонний
      пакет). Это **ЗАМЕР**, а не долг: байтов нет, читать нечего, и прочитай
      мы их — ответ не изменился бы;
    * ``unresolved`` — имя РАЗРЕШАЕТСЯ в файл дерева, но ось его НЕ ОТКРЫВАЛА,
      либо имя ВЫЧИСЛЯЕТСЯ в рантайме. Это **НЕ ИЗМЕРЕНО** с названной
      причиной (инв. #17): байты помощника могли бы читать окружение, и
      ответить за них «чтений нет» значило бы выдать немоту за замер нуля.

    Сложи их в одно число — и починка «ввоз стал stdlib-ным» читалась бы как
    нерешённая, а настоящий долг утонул бы среди двадцати stdlib-ных строк
    (замер #1537: их РОВНО двадцать, и в дереве нет НИ ОДНОЙ).

    **Вычисляемое имя есть ТРЕТИЙ исход, а не пустое множество** —
    ``import_module(var)`` ввозит по-настоящему, но ЧТО именно, разбором не
    узнать. Тот же порядок, что у :func:`env_read_names`.

    Относительный ввоз (``from . import x``) разрешить без пакетного контекста
    нечем, и он тоже идёт третьим исходом, а не молча в ``unopened``.

    **``root`` ОБЯЗАТЕЛЕН.** Третий исход «корень не назван» принадлежит
    :func:`import_reach` и живёт там ОДИН: она отказывает ``asked=False``
    раньше, чем зовёт эту дверь. Второй такой страховки здесь НЕТ намеренно —
    она была, и мутация доказала её недостижимость (#1537, M05).
    """
    unopened, unresolved = [], []
    seen = set()

    def note(form, name, where):
        _note_form(form, name, where, root, unopened, unresolved, seen)

    for scope, nodes in [(b.name, ast.walk(b)) for b in bodies] + [
            ("<модуль>", iter(module_body))]:
        for node in nodes:
            if isinstance(node, ast.Import):
                for alias in node.names:
                    note("import", alias.name, scope)
            elif isinstance(node, ast.ImportFrom):
                if node.level:
                    unresolved.append({"loader": scope, "why": (
                        f"относительный ввоз уровня {node.level} в `{scope}` "
                        f"без пакетного контекста не разрешается "
                        f"— НЕ ИЗМЕРЕНО")})
                    continue
                base = node.module or ""
                note("from..import", base, scope)
                for alias in node.names:
                    if alias.name != "*":
                        note("from..import", f"{base}.{alias.name}", scope)
            elif (isinstance(node, ast.Call)
                    and ast.unparse(node.func) in IMPORT_BY_NAME_CALLS):
                form = ast.unparse(node.func)
                first = node.args[0] if node.args else None
                if isinstance(first, ast.Constant) and isinstance(first.value, str):
                    note(form, first.value, scope)
                else:
                    unresolved.append({"loader": scope, "why": (
                        f"имя ввоза в `{scope}` ВЫЧИСЛЯЕТСЯ "
                        f"({ast.unparse(node)}) — НЕ ИЗМЕРЕНО")})
    return unopened, unresolved


def _form_scopes(bodies, module_body) -> list:
    """``[(имя области, узлы)]`` — ТОТ ЖЕ набор, которым считается ``subject``.

    Спроси формы ДРУГИМ набором тел — и ответ был бы о ДРУГОЙ двери, то есть
    ровно тот дефект, ради которого ось вообще пишется.

    Модульная область берётся ПО УЗЛАМ, а не по верхним операторам: пара
    раскрываемой формы живёт в `push_to_github_batch.py` обычным присваиванием
    (`_root_push = _ilu.module_from_spec(_spec)`), и перечисли мы только
    `module_body`, узел-зов остался бы ВНУТРИ `Assign` — невидимым. Тела
    функций и классов из модульной области ИСКЛЮЧЕНЫ: их обход вернул бы сюда
    двери, которых в ``bodies`` нет, то есть расширил бы охват молча.
    """
    out = [(b.name, list(ast.walk(b))) for b in bodies]
    top = [n for n in module_body
           if not isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef,
                                 ast.ClassDef))]
    out.append(("<модуль>", [m for n in top for m in ast.walk(n)]))
    return out


def _opened_spec_bindings(nodes) -> set:
    """Имена, которым В ЭТОЙ ОБЛАСТИ присвоен результат раскрываемой формы.

    Это и есть мерка пары «``spec_from_file_location`` → ``module_from_spec``»
    по СВЯЗЫВАНИЮ. Областью она ограничена намеренно: совпади имя ``spec`` в
    двух разных телах — мерка по всему модулю зачла бы чужую пару за свою.
    """
    out = set()
    for a in nodes:
        if (isinstance(a, ast.Assign) and len(a.targets) == 1
                and isinstance(a.targets[0], ast.Name)
                and isinstance(a.value, ast.Call)
                and isinstance(a.value.func, ast.Attribute)
                and a.value.func.attr == OPENED_IMPORT_FORM):
            out.add(a.targets[0].id)
    return out


def handle_forms(bodies, module_body, root) -> tuple:
    """Ручка модуля, взятая БЕЗ ВВОЗА → ``(unopened, unresolved)``.

    :func:`import_forms` судит СЛОВАРЬ ВВОЗА (``import``, ``from..import``,
    ``importlib.import_module``, ``__import__``). Ручку модуля можно получить,
    не ввозя его ни одной из этих форм, и такой род до ADR-1354 не судился
    ВОВСЕ:

    * **чтение уже загруженного** — ``sys.modules["x"]`` / ``.get("x")``;
    * **фабрика загрузчика** — ``module_from_spec`` / ``load_module`` /
      ``create_module``, чей ``spec`` пришёл НЕ от раскрываемой формы;
    * **исполнение байтов в своё пространство имён** — ``exec``.

    Роды — ТЕ ЖЕ два, и дверь у них ОДНА (:func:`_note_form`): имени нет в
    дереве — ЗАМЕР; имя разрешается в файл дерева либо не выводится разбором —
    НЕ ИЗМЕРЕНО с причиной.

    **ПАРА С РАСКРЫВАЕМОЙ ФОРМОЙ МЕРИТСЯ СВЯЗЫВАНИЕМ, А НЕ СЧЁТОМ** — это
    несущая половина. ``spec = …spec_from_file_location(…)`` и
    ``mod = …module_from_spec(spec)`` суть ОДНА форма, записанная двумя
    строками (идиома ADR-796, которую двери доставки пересекают по
    построению). Считай мера зовы — и на живом охвате она доложила бы 22
    находки при НОЛЕ настоящих (замер #1539). Поэтому ``module_from_spec(x)``
    находкой НЕ является, когда ``x`` связан раскрываемой формой В ТОЙ ЖЕ
    ОБЛАСТИ, и ЯВЛЯЕТСЯ во всех прочих случаях.

    **Чего эта дверь НЕ судит, и это названо, а не забыто.**
    ``spec.loader.exec_module(mod)`` ручку НЕ БЕРЁТ — он наполняет уже взятую,
    и счёт его зовов удвоил бы ту же форму. ``importlib.reload(mod)``
    переисполняет байты ручки, которая уже получена одной из судимых форм, —
    второй вопрос о том же. ``eval`` вычисляет ВЫРАЖЕНИЕ и пространства имён
    помощника не наполняет; судить его значило бы красить на верном
    состоянии (урок ADR-1073). Население этих трёх форм **НЕ ИЗМЕРЕНО** и
    нулём не считается.
    """
    unopened, unresolved = [], []
    seen = set()
    for scope, nodes in _form_scopes(bodies, module_body):
        bound = _opened_spec_bindings(nodes)
        for node in nodes:
            if (isinstance(node, ast.Subscript)
                    and ast.unparse(node.value) == HANDLE_SUBSCRIPT):
                key = node.slice
                if isinstance(key, ast.Constant) and isinstance(key.value, str):
                    _note_form(HANDLE_SUBSCRIPT, key.value, scope, root,
                               unopened, unresolved, seen)
                else:
                    unresolved.append({"loader": scope, "why": (
                        f"ручка модуля в `{scope}` берётся из "
                        f"`{HANDLE_SUBSCRIPT}` по ВЫЧИСЛЯЕМОМУ ключу "
                        f"({ast.unparse(node)}) — ЧТО именно взято, разбором "
                        f"не узнать: НЕ ИЗМЕРЕНО")})
                continue
            if not isinstance(node, ast.Call):
                continue
            dotted = ast.unparse(node.func)
            tail = dotted.rsplit(".", 1)[-1]
            first = node.args[0] if node.args else None
            if dotted == f"{HANDLE_SUBSCRIPT}.get":
                if isinstance(first, ast.Constant) and isinstance(first.value, str):
                    _note_form(f"{HANDLE_SUBSCRIPT}.get", first.value, scope,
                               root, unopened, unresolved, seen)
                else:
                    unresolved.append({"loader": scope, "why": (
                        f"ручка модуля в `{scope}` берётся из "
                        f"`{HANDLE_SUBSCRIPT}.get` по ВЫЧИСЛЯЕМОМУ ключу "
                        f"({ast.unparse(node)}) — ЧТО именно взято, разбором "
                        f"не узнать: НЕ ИЗМЕРЕНО")})
            elif tail in HANDLE_FACTORY_CALLS:
                #: ВТОРАЯ ПОЛОВИНА раскрываемой формы — не находка. Мерка по
                #: СВЯЗЫВАНИЮ, а не по счёту зовов: см. докстринг.
                if isinstance(first, ast.Name) and first.id in bound:
                    continue
                unresolved.append({"loader": scope, "why": (
                    f"ручка модуля в `{scope}` собрана фабрикой загрузчика "
                    f"`{dotted}` ({ast.unparse(node)}), и её `spec` пришёл НЕ "
                    f"от `{OPENED_IMPORT_FORM}` этой области — ЧЕЙ это модуль, "
                    f"разбором не узнать: НЕ ИЗМЕРЕНО")})
            elif tail in HANDLE_EXEC_CALLS:
                unresolved.append({"loader": scope, "why": (
                    f"`{dotted}` в `{scope}` исполняет байты в пространство "
                    f"имён ({ast.unparse(node)}) — ЧТО именно туда попадёт, "
                    f"разбором не узнать: НЕ ИЗМЕРЕНО")})
    return unopened, unresolved


def _joined_rel(node: ast.AST, consts: dict) -> str | None:
    """``base / 'scripts' / X`` → ``'scripts/<значение X>'``, иначе ``None``.

    Самое ЛЕВОЕ слагаемое отбрасывается НАМЕРЕННО: это корень дерева
    (``base``), и подставлять его значило бы отвечать о дереве прибора вместо
    дерева замера. Сегмент, который не есть ни строковый литерал, ни модульная
    строковая константа, обрывает разбор ``None`` — то есть даёт ТРЕТИЙ исход,
    а не путь, собранный наполовину.
    """
    parts, cur = [], node
    while isinstance(cur, ast.BinOp) and isinstance(cur.op, ast.Div):
        right = cur.right
        if isinstance(right, ast.Constant) and isinstance(right.value, str):
            parts.insert(0, right.value)
        elif isinstance(right, ast.Name) and right.id in consts:
            parts.insert(0, consts[right.id])
        else:
            return None
        cur = cur.left
    return "/".join(parts) if parts else None


def import_reach(tree: ast.AST, door: str, root, max_hops: int | None = None,
                 import_hops: int | None = None) -> dict:
    """Модули, которые дверь ВВОЗИТ, и ЧТО она у них зовёт → и ГРАНИЦА.

    Ось контекста спрашивает «меняется ли путь двери от среды зовущего».
    :func:`context_reach` отвечает об этом в пределах ОДНОГО модуля: хоп идёт
    по имени, поэтому ввезённый помощник за собой не раскрывается. ADR-1352
    раскрывает ОДНУ границу модуля — ту, которую двери доставки пересекают
    по построению: разбор у них живёт в приборе, ВВЕЗЁННОМ из дерева
    запущенного CLI (ADR-796), и ввоз этот стои́т прямо в теле двери.

    **Осей ДВЕ, и схлопывать их нельзя — они ошибаются в РАЗНЫЕ стороны:**

    * ``subject`` — чтение в тех ``def`` помощника, чьё ИМЯ дверь зовёт
      атрибутом (``mod.verdict(...)``). Ошибается в сторону НАХОДКИ: совпади
      имя у двух помощников — спрошены будут оба;
    * ``weak`` — чтение ГДЕ УГОДНО в помощнике, то есть ВЕРХНЯЯ граница.
      Вердикт ею не движется НАМЕРЕННО: ``main()`` прибора читает окружение
      законно и дверью не зовётся, а покрасить на этом ВЕРНОЕ состояние
      значило бы повторить урок ADR-1073.

    Вилка печатается целиком; имена ``def`` помощника, которых дверь не зовёт,
    в ``subject`` не входят.

    **КОРЕНЬ — ВХОД, и его отсутствие есть ТРЕТИЙ исход** (инв. #17). Байты
    помощника лежат на диске, и без названного дерева прочитать их нечем;
    ответ «чтений нет» в такой момент был бы молчанием под видом замера.
    Поэтому ``root=None`` даёт ``asked=False`` с причиной, а не пустое
    множество.

    **ФОРМА ВВОЗА — тоже ось, и до ADR-1353 её не судил никто.** Раскрывается
    РОВНО одна форма (:data:`OPENED_IMPORT_FORM`); прочие — ``import X`` и
    ``from X import f`` в теле двери, ``importlib.import_module``,
    ``__import__`` — не судились ВОВСЕ, то есть дверь, ввёзшая помощника любой
    из них, получала ``context_free`` молча и в ОПАСНУЮ сторону. Теперь они
    НАЗЫВАЮТСЯ :func:`import_forms`, и родов два: имя не в дереве — ЗАМЕР,
    имя в дереве либо вычисляемое — НЕ ИЗМЕРЕНО с причиной.

    Ответ — ``{"asked": bool, "why": str, "hops": int, "carriers":
    [{"loader", "rel", "called", "subject", "weak"}], "unopened":
    [{"form", "name", "where"}], "unresolved": [{"loader", "why"}]}``.
    """
    if max_hops is None:
        max_hops = CONTEXT_MAX_HOPS
    if import_hops is None:
        import_hops = IMPORT_MAX_HOPS
    empty = {"asked": False, "hops": import_hops, "carriers": [],
             "unopened": [], "unresolved": []}
    if import_hops < 1:
        return {**empty, "why": (
            f"предел хопов через ввоз назван нулём ({import_hops}) — граница "
            f"модуля НЕ раскрывается: НЕ ИЗМЕРЕНО")}
    if root is None:
        return {**empty, "why": (
            "корень дерева НЕ НАЗВАН — байты ввезённого помощника лежат на "
            "диске, и прочитать их нечем: НЕ ИЗМЕРЕНО")}
    reach = context_reach(tree, door, max_hops)
    consts = _module_str_consts(tree)
    bodies = [n for n in ast.walk(tree)
              if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))
              and n.name in ({door} | set(reach["funcs"]))]
    #: Имена, которые дверь (и её местные помощники) зовут АТРИБУТОМ: ровно
    #: они и есть то, что может прийти из ввезённого модуля.
    called = {c.func.attr for body in bodies for c in ast.walk(body)
              if isinstance(c, ast.Call) and isinstance(c.func, ast.Attribute)}
    carriers, unresolved = [], []
    for body in bodies:
        #: Локальные привязки ``x = base / …`` того же тела: адрес помощника
        #: почти всегда живёт в них, а не в самом зове ввоза.
        local = {a.targets[0].id: a.value for a in ast.walk(body)
                 if isinstance(a, ast.Assign) and len(a.targets) == 1
                 and isinstance(a.targets[0], ast.Name)}
        for call in ast.walk(body):
            if not (isinstance(call, ast.Call)
                    and isinstance(call.func, ast.Attribute)
                    and call.func.attr == OPENED_IMPORT_FORM):
                continue
            expr = call.args[1] if len(call.args) > 1 else None
            if isinstance(expr, ast.Name) and expr.id in local:
                expr = local[expr.id]
            rel = _joined_rel(expr, consts) if expr is not None else None
            if rel is None:
                #: Причина называет выражение, которое РАЗБИРАЛОСЬ, то есть
                #: уже ПОСЛЕ подстановки локальной привязки. Напечатай здесь
                #: сам аргумент зова — и читатель увидел бы `path`, то есть
                #: имя переменной вместо адреса, который за ней стои́т: отказ
                #: назывался бы, а починить его было бы не по чему.
                unresolved.append({"loader": body.name, "why": (
                    f"адрес ввоза в `{body.name}` разбором не собран "
                    f"({ast.unparse(expr) if expr is not None else '—'})"
                    f" — НЕ ИЗМЕРЕНО")})
                continue
            path = Path(root) / rel
            try:
                helper = ast.parse(path.read_text(encoding="utf-8"))
            except Exception as exc:                            # noqa: BLE001
                unresolved.append({"loader": body.name, "why": (
                    f"помощник `{rel}` не прочитан "
                    f"({type(exc).__name__}: {exc}) — НЕ ИЗМЕРЕНО")})
                continue
            h_funcs = {n.name: n for n in ast.walk(helper)
                       if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))}
            subject, weak = {}, {}
            for name in sorted(called & set(h_funcs)):
                #: Внутри помощника чтение собирается ЕГО ЖЕ местным хопом:
                #: иначе ``verdict``, вынесший чтение в свой ``_ctx``, дал бы
                #: тот же молчаливый ноль, что снял ADR-1351 у двери.
                h_reach = context_reach(helper, name, max_hops)
                for carrier_name in [name] + list(h_reach["funcs"]):
                    got = env_read_names(h_funcs[carrier_name])
                    for var in got["names"]:
                        subject.setdefault(var, f"{rel}::{carrier_name}")
            for var in env_read_names(helper)["names"]:
                weak.setdefault(var, rel)
            carriers.append({"loader": body.name, "rel": rel,
                             "called": sorted(called & set(h_funcs)),
                             "subject": subject, "weak": weak})
    #: Формы, которые ось НЕ раскрывает, спрашиваются ЕДИНСТВЕННОЙ дверью и
    #: ТЕМ ЖЕ набором тел, которым считается `subject`: спроси их другим
    #: набором — и ответ был бы о ДРУГОЙ двери, то есть ровно тот дефект,
    #: ради которого ось вообще пишется.
    unopened, unopened_unresolved = import_forms(
        bodies, getattr(tree, "body", []), root)
    #: Ручка, взятая БЕЗ ввоза, — отдельный словарь и отдельная дверь
    #: (ADR-1354), но ТОТ ЖЕ набор тел и ТЕ ЖЕ два рода: вопрос у оси один —
    #: «открыт ли помощник», и разводить ответ по двум ведомостям значило бы
    #: заставить читателя складывать их самому.
    handle_unopened, handle_unresolved = handle_forms(
        bodies, getattr(tree, "body", []), root)
    return {"asked": True, "why": "", "hops": import_hops,
            "carriers": carriers, "unopened": unopened + handle_unopened,
            "unresolved": (unresolved + unopened_unresolved
                           + handle_unresolved)}


def import_axis_tally(axis: dict) -> dict:
    """Сводка оси ввоза → ``{asked, hops, helpers, subject, weak, unresolved}``.

    Дверь ОДНА НАМЕРЕННО: число открытых помощников есть ЧАСТЬ ответа «чтений
    нет» (открой ввоз ноль помощников — строка не утверждала бы ничего), и
    считай его читатель сам, их стало бы ДВА — ровно та форма, из-за которой
    пишется это правило.

    ``helpers`` — сколько помощников РАСКРЫТО; ``subject`` и ``weak`` — число
    прочитанных имён по каждой из двух осей (вторая есть ВЕРХНЯЯ граница);
    ``unopened`` — сколько РАЗНЫХ имён ввезено формой, которую ось не
    раскрывает, и которых в дереве НЕТ (ЗАМЕР, не долг); ``unresolved`` —
    сколько ввозов остались НЕ ИЗМЕРЕННЫМИ с причиной.

    ``unopened`` считается по ПАРЕ ``(форма, имя)``, а не по строкам: одно и
    то же ``import importlib.util`` стои́т в десяти дверях, и счёт строк
    докладывал бы о числе дверей под видом числа имён.
    """
    carriers = axis.get("carriers", []) or []
    unopened = axis.get("unopened", []) or []
    return {"asked": bool(axis.get("asked")),
            "why": axis.get("why", ""),
            "hops": axis.get("hops"),
            "helpers": len(carriers),
            "subject": len({k for c in carriers for k in c["subject"]}),
            "weak": len({k for c in carriers for k in c["weak"]}),
            "unopened": len({(u["form"], u["name"]) for u in unopened}),
            #: ИМЕНА едут вместе с числом, потому что объединить сводки
            #: НЕСКОЛЬКИХ дверей иначе нечем — см. :func:`import_axis_union`.
            "unopened_names": sorted({f'{u["form"]}::{u["name"]}'
                                      for u in unopened}),
            "unresolved": len(axis.get("unresolved", []) or [])}


def import_axis_union(tallies) -> dict:
    """РАЗНЫХ имён нераскрытой формы ПО НЕСКОЛЬКИМ дверям → одно число.

    **Модульный ввоз принадлежит МОДУЛЮ, а не двери:** те же пятнадцать имён
    видит КАЖДАЯ дверь набора. Сложи читатель их сводки — он напечатал бы
    **240** там, где РАЗНЫХ имён **23** (замер #1537 на живом охвате), то есть
    число ДВЕРЕЙ под видом числа ИМЁН. Это дословно тот же дефект, который
    :func:`import_axis_tally` уже отсеивает ВНУТРИ одной двери, только этажом
    выше — и найден он был мутационным прогоном собственной проводки.

    Дверь ОДНА намеренно: посчитай читатель объединение сам, мест,
    производящих это число, стало бы два (урок ADR-1073 о второй копии).

    ``asked`` — сколько дверей ось вообще СПРОСИЛА: ноль дверей дал бы
    ``unopened=0``, который читался бы замером нуля, а является вакуумом.
    """
    asked = [t for t in tallies if t.get("asked")]
    names = {n for t in asked for n in (t.get("unopened_names") or [])}
    return {"asked": len(asked), "doors": len(list(tallies)),
            "unopened": len(names)}


def env_read_names(node: ast.AST) -> dict:
    """Какие переменные окружения код ЧИТАЕТ САМ → имена и третий исход.

    **Спрашивается ПРОВЕНАНС чтения, а не УПОМИНАНИЕ имени.** Прежняя редакция
    собирала ВСЕ строковые константы тела двери и пересекала их с объявленным
    перечнем — то есть отвечала на вопрос «встречается ли слово», а не «читает
    ли дверь переменную». Ошибается такая мерка в ОБЕ стороны, и у каждой
    стороны своя цена:

    * дверь, у которой есть строковая константа, РАВНАЯ имени переменной
      (перечень обходов, который дверь ПЕЧАТАЕТ; текст отказа, состоящий из
      одного имени), и которая переменную никогда не читает, числилась
      ``declared`` ⇒ прибор отказывался мерить её без ``--door-autonomous``,
      то есть краснел на ВЕРНОМ состоянии (урок ADR-1073). ⚠️ Форма уже
      ПЕРЕМЕРЕНА: пересечение было по РАВЕНСТВУ, а не по вхождению, поэтому
      имя ВНУТРИ фразы («обход — `SPA_AUTONOMOUS=1`») прежнюю мерку НЕ
      двигало — населения у неё меньше, чем читается по слову «упоминание»,
      и сказать это обязано само правило (замер #1534);
    * дверь, читающая переменную ВНЕ объявленного перечня, числилась
      ``context_free`` — молча и в ОПАСНУЮ сторону: её цена зависела бы от
      среды ЗОВУЩЕГО, а строка отчёта утверждала бы обратное. Это ровно
      дефект ADR-1349, только найденный не у значения, а у СПИСКА ИМЁН.

    Читающих форм ЧЕТЫРЕ, и каждая есть отдельная дверь синтаксиса:
    ``os.environ.get("X")`` · ``os.getenv("X")`` · ``os.environ["X"]`` ·
    ``"X" in os.environ``. Пропусти любую — и ответ станет НИЖНЕЙ ГРАНИЦЕЙ под
    видом замера.

    **Имя, ВЫЧИСЛЯЕМОЕ в рантайме, есть третий исход** (инв. #17), а не пустое
    множество: ``os.environ.get(var)`` читает окружение по-настоящему, но
    КАКУЮ переменную — разбором не узнать. Вернуть здесь «ничего не читает»
    значило бы выдать «не измерено» за ЗАМЕР НУЛЯ, то есть повторить дефект
    ``pyflakes`` (`.claude/rules/deployment.md` § про pid).

    Ответ — ``{"names": [отсортированные имена], "computed": [выражения]}``.
    """
    names, computed = set(), []
    for n in ast.walk(node):
        if isinstance(n, ast.Call) and ast.unparse(n.func) in ENV_GETTERS:
            if not n.args:
                continue
            first = n.args[0]
            if isinstance(first, ast.Constant) and isinstance(first.value, str):
                names.add(first.value)
            else:
                computed.append(ast.unparse(n))
        elif (isinstance(n, ast.Subscript)
                and ast.unparse(n.value) in ENVIRON_EXPRS):
            if isinstance(n.slice, ast.Constant) and isinstance(n.slice.value, str):
                names.add(n.slice.value)
            else:
                computed.append(ast.unparse(n))
        elif isinstance(n, ast.Compare) and len(n.comparators) == 1 and any(
                isinstance(op, (ast.In, ast.NotIn)) for op in n.ops) and (
                ast.unparse(n.comparators[0]) in ENVIRON_EXPRS):
            if isinstance(n.left, ast.Constant) and isinstance(n.left.value, str):
                names.add(n.left.value)
            else:
                computed.append(ast.unparse(n))
    return {"names": sorted(names), "computed": sorted(set(computed))}


def declared_context_params(src: str, door: str,
                            max_hops: int | None = None,
                            root=None,
                            import_hops: int | None = None) -> dict:
    """Зависит ли дверь от КОНТЕКСТА, и объявляет ли его входом → ЧЕТЫРЕ исхода.

    Два вопроса РАЗНЫЕ, и ответ на второй не заменяет первый:

    * **ЧИТАЕТ ли дверь переменную контекста** (``env``) — то есть меняется
      ли её путь от среды зовущего. Отвечает ПРОВЕНАНС чтения
      (:func:`env_read_names`), а не совпадение слова в тексте;
    * **ОБЪЯВЛЯЕТ ли она её параметром** (``params``) — то есть можно ли
      контекст ПЕРЕДАТЬ, не трогая окружение процесса.

    Дверь, не читающая ни одной переменной, к контексту РАВНОДУШНА, и это
    ЗАМЕР, а не умолчание: её цена от среды не зависит ни при каком входе.
    Поэтому ответ ``context_free`` ничего не запрещает и ни одной прежней
    сцены не двигает — а именно он верен для девятнадцати дверей из двадцати
    (замер #1533, перемерено #1534 провенансом: те же 19).

    **Перечень ``CONTEXT_ENV_BY_PARAM`` ЗАМКНУТ, а ось — НЕТ.** Переменная,
    прочитанная дверью и в перечне ОТСУТСТВУЮЩАЯ, даёт ``unmeasured`` с
    названной причиной (``form`` = ``ungoverned_env``): передать её входом
    нечем, значит ответ зависел бы от среды ЗОВУЩЕГО. Население этой формы на
    ``origin/main`` ИЗМЕРЕНО и равно НУЛЮ (замер #1534: 20 дверей охвата, у 19
    чтений нет вовсе, у ``owner_gate_verdict`` обе прочитанные переменные
    объявлены) — это ЗАМЕР нуля, а не предположение, и ось закрывает РОСТ:
    двадцать первая дверь, добавив своё ``SPA_PUSH_ALLOW_…`` прямо в тело,
    перестанет выходить ``context_free`` молча.

    Вопрос задаётся ПО ОБЪЯВЛЕНИЮ, а не ловлей ``TypeError`` у настоящего
    зова: дверь внутри зовёт сторожа подпроцессом, и ``TypeError`` ОТТУДА
    доложился бы как «дверь контекста не принимает», то есть своя ошибка зова
    — под видом находки о двери (дефект ADR-897 п. 2, дословно урок #1532).

    **ГЛУБИНА ВОПРОСА — ВХОД, а не константа (ADR-1351).** До неё разбиралось
    тело ОДНОЙ функции, то есть НОЛЬ хопов, и дверь, читающая контекст через
    МЕСТНОГО помощника, числилась ``context_free`` молча. Теперь чтение
    собирается по двери И её местным ``def`` за ``max_hops`` хопов
    (:func:`context_reach`), умолчание — ``CONTEXT_MAX_HOPS``, и ВЫБОР
    ПЕЧАТАЕТСЯ. **Население формы ИЗМЕРЕНО и равно НУЛЮ**, и это замер, а не
    вакуум: на охвате доставки (20 дверей) хопы открывают **263** местных
    ``def`` у **16** дверей из 20 — и множество прочитанных имён не растёт НИ
    У ОДНОЙ двери ни на одной глубине (замер #1535). Вакуумом ответ был бы,
    открой хопы ноль помощников: тогда «роста нет» не утверждало бы ничего
    (урок «ветка третьего исхода может быть НЕДОСТИЖИМА»), — поэтому число
    открытых помощников есть ЧАСТЬ ответа, а не украшение.

    **НОСИТЕЛЬ имени НАЗЫВАЕТСЯ.** Переменную может читать не сама дверь, а
    её помощник; не назови носителя — и починку искали бы в теле двери, где
    чтения нет.

    **Граница охвата ПЕЧАТАЕТСЯ, а не глотается** (``blocked``): зов, которого
    в модуле нет, за собой не открывается, поэтому ``context_free`` есть
    «чтения нет В ПРЕДЕЛАХ ОХВАТА», а не «нет нигде». Объявить такую дверь
    ``unmeasured`` значило бы покрасить ВЕРНОЕ состояние у всего охвата —
    у каждой двери есть ввезённые помощники (урок ADR-1073, инв. #16).

    **ГРАНИЦА МОДУЛЯ РАСКРЫВАЕТСЯ НА ОДИН ХОП (ADR-1352).** Строка выше была
    верна про предел и НИКОГДА его не мерила: «у каждой двери есть ввезённые
    помощники» — это объявление, а не число. Теперь ввоз раскрывается
    :func:`import_reach`, и ответ несёт ОБЕ оси (``subject`` — зовомые ``def``
    помощника, ``weak`` — весь помощник, верхняя граница) плюс ``unresolved``.
    **Население формы ИЗМЕРЕНО и равно НУЛЮ**, и это замер, а не вакуум: на
    охвате доставки ввоз раскрывает ОДИННАДЦАТЬ помощников-приборов
    (``adr_number.py``, ``build_tracker_board.py``, ``_evidence_placeholder.py``
    и прочие ADR-796), и ни один из них не читает окружения ни по одной оси
    (замер #1536). Открой ввоз ноль помощников — «чтений нет» не утверждало бы
    ничего, поэтому их число есть ЧАСТЬ ответа.
    """
    if max_hops is None:
        max_hops = CONTEXT_MAX_HOPS
    tree = ast.parse(src)
    for node in ast.walk(tree):
        if not (isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
                and node.name == door):
            continue
        #: Параметры берутся у САМОЙ двери, а не у помощников: передать
        #: контекст входом можно ровно там, где он объявлен входом.
        declared = [p.arg for p in
                    (list(node.args.posonlyargs) + list(node.args.args)
                     + list(node.args.kwonlyargs))
                    if p.arg in CONTEXT_ENV_BY_PARAM]
        reach = context_reach(tree, door, max_hops)
        #: Чтение собирается по ДВЕРИ И её местным помощникам, а НОСИТЕЛЬ
        #: каждого имени запоминается: иначе отчёт назвал бы дверь читающей
        #: переменную, которую читает её помощник, и починку искали бы не там.
        by_name, carriers, computed = {}, {}, []
        bodies = [(door, node)] + [
            (name, n) for name in reach["funcs"]
            for n in ast.walk(tree)
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))
            and n.name == name]
        for carrier, body in bodies:
            got = env_read_names(body)
            for var in got["names"]:
                by_name.setdefault(var, carrier)
            for expr in got["computed"]:
                computed.append(expr)
                carriers.setdefault(expr, carrier)
        #: ГРАНИЦА МОДУЛЯ — отдельный хоп и отдельная дверь (ADR-1352).
        #: Чтение ввезённого помощника попадает в то же `by_name`, потому что
        #: вопрос у оси ОДИН: меняется ли путь двери от среды. Носитель при
        #: этом несёт АДРЕС ПОМОЩНИКА, а не имя местной функции, — иначе
        #: починку искали бы в модуле, где чтения нет ни одного.
        imports = import_reach(tree, door, root, max_hops, import_hops)
        for var, carrier in sorted(
                {k: v for c in imports["carriers"]
                 for k, v in c["subject"].items()}.items()):
            by_name.setdefault(var, carrier)
        boundary = {"hops": max_hops, "reached": reach["funcs"],
                    "blocked": reach["blocked"], "carriers": by_name,
                    "import_axis": imports}
        if computed:
            return {"state": "unmeasured", "form": "computed_env_name",
                    "params": declared, "env": [], **boundary,
                    "reason": (f"дверь `{door}` читает окружение по "
                               f"ВЫЧИСЛЯЕМОМУ имени "
                               f"({'; '.join(sorted(set(computed)))}; носитель "
                               f"`{carriers[sorted(set(computed))[0]]}`) — "
                               f"КАКАЯ переменная меняет её путь, разбором не "
                               f"узнать, а пустое множество выдало бы это за "
                               f"ЗАМЕР НУЛЯ: НЕ ИЗМЕРЕНО")}
        env = sorted(by_name)
        if not env:
            return {"state": "context_free", "env": [], "params": declared,
                    **boundary}
        ungoverned = [v for v in env if v not in set(CONTEXT_ENV_BY_PARAM.values())]
        if ungoverned:
            named = ", ".join(f"{v} (носитель `{by_name[v]}`)"
                              for v in ungoverned)
            return {"state": "unmeasured", "form": "ungoverned_env",
                    "env": env, "params": declared, "ungoverned": ungoverned,
                    **boundary,
                    "reason": (f"дверь `{door}` читает переменные окружения "
                               f"{named}, которых НЕТ в перечне "
                               f"`CONTEXT_ENV_BY_PARAM` — передать их входом "
                               f"нечем, и ответ зависел бы от среды ЗОВУЩЕГО "
                               f"(дефект ADR-1349): НЕ ИЗМЕРЕНО")}
        return {"state": "declared", "env": env, "params": declared, **boundary}
    return {"state": "unmeasured", "form": "door_absent", "hops": max_hops,
            "reason": f"двери `{door}` нет в разобранном модуле: НЕ ИЗМЕРЕНО"}


def context_arguments(src: str, door: str, context,
                      max_hops: int | None = None,
                      root=None,
                      import_hops: int | None = None) -> dict:
    """Именованные аргументы КОНТЕКСТА для зова двери → четыре исхода (инв. #17).

    ``context`` — ``None`` (вход НЕ НАЗВАН) либо отображение
    ``{имя параметра: bool}``.

    **Чего стои́т умолчание, и это ЗАМЕР, а не опасение** (#1533, те же байты,
    та же нагрузка, та же дверь ``owner_gate_verdict``): с ``SPA_AUTONOMOUS=1``
    в окружении — **1** порождение, без неё — **0**, и оба раза вердикт строки
    выходил ``clean`` без единой названной причины. То есть прибор отвечал о
    СРЕДЕ ЗОВУЩЕГО, а печатал это как свойство ДВЕРИ. Хуже «не измерено»:
    число ВЫГЛЯДИТ измеренным в обе стороны, и ни один сторож об этом не
    скажет. Это дословно девятая дверь семейства
    (`.claude/rules/deployment.md` § «ИНЪЕКЦИЯ ЧАСОВ КОНЧАЕТСЯ НА ГРАНИЦЕ
    ПОДПРОЦЕССА»), только вместо часов — автономность.

    Исходы:

    * ``context_free`` — дверь переменных контекста НЕ ЧИТАЕТ ⇒ пустые
      аргументы есть ЗАМЕР: её цена от среды не зависит;
    * ``named`` — вход НАЗВАН и дверь принимает его параметром ⇒ значения
      едут аргументами, окружение процесса НЕ ТРОГАЕТСЯ;
    * ``unmeasured`` (вход НЕ НАЗВАН при зависящей двери) — ответ зависел бы
      от среды зовущего, и выдать его за замер нельзя;
    * ``unmeasured`` (вход НАЗВАН, а дверь параметра НЕ ОБЪЯВЛЯЕТ) — передать
      его можно было бы только правкой ``os.environ`` самого прибора, а это
      сдвинуло бы ВЕСЬ замер, включая соседние двери.

    Подставлять ``False`` в первом из двух ``unmeasured`` ЗАПРЕЩЕНО: это и
    есть сегодняшнее молчание, только записанное явно.
    """
    declared = declared_context_params(src, door, max_hops, root,
                                      import_hops)
    if declared["state"] == "unmeasured":
        #: Сводка оси ввоза едет читателю и на ЧУЖОМ третьем исходе: без неё
        #: читатель напечатал бы «ось НЕ СПРОШЕНА, причина не названа» —
        #: собственную немоту под именем оси.
        return {**declared,
                "imports": import_axis_tally(declared.get("import_axis", {}))}
    if declared["state"] == "context_free":
        return {"state": "context_free", "kwargs": {}, "whence": "",
                "env": [], "params": declared["params"],
                "imports": import_axis_tally(declared.get("import_axis", {}))}
    env_shown = ", ".join(declared["env"])
    if context is None:
        return {"state": "unmeasured", "env": declared["env"],
                "imports": import_axis_tally(declared.get("import_axis", {})),
                "reason": (f"дверь `{door}` читает КОНТЕКСТ из окружения "
                           f"({env_shown}), а входом он НЕ НАЗВАН — ответ "
                           f"зависел бы от среды ЗОВУЩЕГО, и число выглядело "
                           f"бы измеренным в обе стороны: НЕ ИЗМЕРЕНО")}
    missing = sorted(k for k in context if k not in declared["params"])
    if missing:
        return {"state": "unmeasured", "env": declared["env"],
                "imports": import_axis_tally(declared.get("import_axis", {})),
                "reason": (f"контекст НАЗВАН ({', '.join(missing)}), а дверь "
                           f"`{door}` таких параметров НЕ ОБЪЯВЛЯЕТ — передать "
                           f"их можно было бы только правкой окружения самого "
                           f"прибора, а она сдвинула бы ВЕСЬ замер, включая "
                           f"соседние двери: НЕ ИЗМЕРЕНО")}
    kwargs = {k: context[k] for k in declared["params"] if k in context}
    whence = "ВХОД: " + ", ".join(f"{k}={v}" for k, v in sorted(kwargs.items()))
    return {"state": "named", "kwargs": kwargs, "whence": whence,
            "env": declared["env"], "params": declared["params"],
            "imports": import_axis_tally(declared.get("import_axis", {}))}


def extra_arguments(src: str, door: str, names: list, message) -> dict:
    """Аргументы СВЕРХ первого → ``named`` (их значения) либо третий исход.

    **Выдумать значение прибор НЕ ВПРАВЕ**, и это несущая половина: от текста
    `message` зависит ПУТЬ двери (`Change-Record:`), то есть подстановка мерила
    бы ДРУГУЮ нагрузку, чем уезжает. Поэтому значение — **ВХОД**
    (``--door-message``), а его отсутствие есть НАЗВАННЫЙ третий исход, а не
    подстановка и не молчание. Тот же порядок, что у охвата (ADR-1332/1346),
    у дерева (ADR-926) и у момента (ADR-897): прибору нужно значение, которое
    он не вправе сочинить ⇒ значение называет зовущий, а ВЫБОР ПЕЧАТАЕТСЯ.

    Исходы: ``named`` (``rest`` — кортеж значений) · ``unmeasured`` с
    НАЗВАННОЙ причиной.
    """
    if len(names) > 1:
        return {"state": "unmeasured",
                "reason": (f"дверь `{door}` требует {len(names)} обязательных "
                           f"аргумента(ов) сверх первого "
                           f"({', '.join(names)}) — прибор называет род РОВНО "
                           f"одного: НЕ ИЗМЕРЕНО")}
    kind = declared_extra_arg_kind(src, door)
    if kind["state"] != "declared":
        return kind
    #: Род в словаре второго параметра сегодня РОВНО один, поэтому ветки «род
    #: известен, но строить его прибор не умеет» здесь НЕТ: она была бы
    #: НЕДОСТИЖИМА, а недостижимые ветки СНИМАЮТ, а не оставляют «на всякий
    #: случай» (урок мутации M15, #1521). Придёт второй род — придёт и ветка,
    #: вместе со своей сценой.
    if message is None:
        return {"state": "unmeasured",
                "reason": (f"род второго параметра `{kind['param']}` двери "
                           f"`{door}` ОБЪЯВЛЕН (`{kind['annotation']}` ⇒ "
                           f"{kind['kind']}), а значение НЕ НАЗВАНО входом "
                           f"`--door-message`: выдумать сообщение прибор НЕ "
                           f"ВПРАВЕ — от его текста зависит путь двери, то "
                           f"есть мерилась бы ДРУГАЯ нагрузка: НЕ ИЗМЕРЕНО")}
    return {"state": "named", "rest": (message,), "kind": kind["kind"],
            "whence": f"`{kind['param']}` НАЗВАНО входом `--door-message`"}


def door_callers(src: str, door: str) -> list:
    """Функции модуля, ЗОВУЩИЕ дверь `door` (ОДИН хоп, по AST) → имена.

    Один хоп — НАЗВАННАЯ граница, а не ноль: зов через общего помощника
    прибору не виден (та же граница, что у сторожа претензии `injected-clock`).
    """
    out = []
    for node in ast.parse(src).body:
        if not isinstance(node, ast.FunctionDef) or node.name == door:
            continue
        for inner in ast.walk(node):
            if not isinstance(inner, ast.Call):
                continue
            fn = inner.func
            named = (isinstance(fn, ast.Name) and fn.id == door) or (
                isinstance(fn, ast.Attribute) and fn.attr == door)
            if named:
                out.append(node.name)
                break
    return sorted(out)


def unsatisfied_positionals(src: str, door: str) -> dict:
    """Позиционные параметры двери СВЕРХ первого, у которых НЕТ значения.

    Вопрос ОТДЕЛЬНЫЙ от :func:`declared_arg_kind` и задаётся ПОСЛЕ него:
    тот отвечает «какого РОДА нагрузка», этот — «а позвать её одним
    аргументом вообще можно». Сливать их в один значило бы отвечать о двух
    утверждениях одной причиной.

    Зачем он появился (замер #1531, восьмой долг заказа G1298). Прибор зовёт
    дверь РОВНО одним аргументом (`fn(built["arg"])`). Пока охват был
    ``enforce_delivery``, все тринадцать дверей имели ровно один обязательный
    позиционный параметр, и вопрос не стоял. Расширение охвата до шести
    гейтов живого пушера привело ДВЕ двери со ВТОРЫМ обязательным
    параметром — ``enforce_change_evidence(all_files, message)`` и
    ``owner_gate_verdict(all_files, message)``. Без этого вопроса прибор звал
    бы их одним аргументом, получал ``TypeError`` и печатал «дверь подняла
    TypeError … НЕ ИЗМЕРЕНО»: формально третий исход, но причина НАЗВАНА
    ЧУЖАЯ — собственная ошибка зова прибора доложена как находка о ДВЕРИ.
    Это дословно дефект ADR-897 п. 2 («рассогласование ВЕРСИЙ докладывалось
    как находка о ПРОВОДКЕ»), и ошибается он в ОПАСНУЮ сторону.

    Выдумать второй аргумент прибор НЕ ВПРАВЕ по той же причине, по которой
    он не строит слепок сам: ``message`` — сообщение коммита, и от его текста
    зависит, какой путь дверь пройдёт (`Change-Record:`), то есть подстановка
    мерила бы ДРУГУЮ нагрузку, чем уезжает.

    Исходы: ``measured`` (``names`` — имена параметров сверх первого, пустой
    список = звать можно) · ``unmeasured`` с НАЗВАННОЙ причиной.
    """
    for node in ast.parse(src).body:
        if not (isinstance(node, ast.FunctionDef) and node.name == door):
            continue
        positional = list(node.args.posonlyargs) + list(node.args.args)
        if not positional:
            return {"state": "unmeasured",
                    "reason": f"у двери `{door}` нет ни одного позиционного "
                              f"параметра — звать её НЕЧЕМ: НЕ ИЗМЕРЕНО"}
        #: Значения по умолчанию прилегают к ХВОСТУ позиционных параметров —
        #: обязательные суть голова списка. Считать «нет значения» по имени
        #: было бы той же догадкой, что род по имени двери.
        without_default = positional[:len(positional) - len(node.args.defaults)]
        return {"state": "measured",
                "names": [a.arg for a in without_default[1:]]}
    return {"state": "unmeasured",
            "reason": f"двери `{door}` нет в разобранном модуле: НЕ ИЗМЕРЕНО"}


def door_argument(mod, src: str, door: str, payload: list,
                  message=None) -> dict:
    """Аргумент, которым прибор зовёт дверь → три исхода (инв. #17).

    Своей копии ПОСТРОЕНИЯ слепка здесь НЕТ намеренно. Слепок строит сам
    модуль доставки — фильтром по расширению и ЕДИНСТВЕННОЙ дверью к байтам
    (`read_delivery_bytes`, ADR-774); повторить это в приборе значило бы
    судить ДРУГУЮ нагрузку, чем уезжает, то есть вернуть предмет ADR-774 на
    новом месте. Поэтому слепок ЗАХВАТЫВАЕТСЯ у зовущего: прибор подменяет
    внутреннюю дверь ПИСЦОМ, зовёт ВНЕШНЮЮ дверь, и берёт ровно тот объект,
    который внешняя дверь внутренней и передала.

    Писец НЕ ПЕРЕЖИВАЕТ сцену: возврат стои́т в ``finally`` (урок § «СОСЕД ПО
    ПРОЦЕССУ» — подмена, пережившая сцену, есть дефект, даже когда зелена).

    Исходы: ``built`` (аргумент есть; ``whence`` называет, откуда) ·
    ``unmeasured`` с НАЗВАННОЙ причиной.
    """
    kind = declared_arg_kind(src, door)
    if kind["state"] != "declared":
        return kind
    #: ВТОРОЙ вопрос: позвать дверь ОДНИМ аргументом вообще можно?
    #: Он стои́т ПОСЛЕ вопроса о роде намеренно — чтобы у ранее измеренного
    #: класса («род не ОБЪЯВЛЯЕТ») причина не переписывалась новой.
    #: ⚠️ Ветки «арность НЕ ИЗМЕРЕНА» здесь НЕТ, и это не недосмотр: род
    #: назван ⇒ дверь НАЙДЕНА и позиционный параметр у неё ЕСТЬ, то есть
    #: вопрос отвечает ВСЕГДА. Такую ветку не убила бы ни одна мутация, а
    #: недостижимые ветки СНИМАЮТ, а не оставляют «на всякий случай» (урок
    #: мутации M15, #1521). Обе немоты самого вопроса достижимы у ПРЯМОГО
    #: зова, и там они и проверены; сломайся инвариант — `KeyError` упадёт
    #: ГРОМКО, а не подставит «звать можно».
    arity = unsatisfied_positionals(src, door)
    rest, rest_whence = (), ""
    if arity["names"]:
        #: ТРЕТИЙ вопрос, и он стои́т ПОСЛЕ арности: та отвечает «сколько
        #: аргументов не хватает», этот — «какого они РОДА и назван ли их
        #: значение». До #1532 третьего вопроса не было вовсе, и обе причины
        #: печатались ОДНОЙ строкой «рода которых прибор НЕ ЗНАЕТ» — своя
        #: немота прибора под видом свойства двери (ADR-897 п. 2).
        extra = extra_arguments(src, door, arity["names"], message)
        if extra["state"] != "named":
            return extra
        rest, rest_whence = extra["rest"], extra["whence"]
    if kind["kind"] == ARG_PATH_LIST:
        whence = "набор путей прибора"
        return {"state": "built", "arg": payload, "rest": rest,
                "kind": ARG_PATH_LIST,
                "whence": f"{whence} + {rest_whence}" if rest_whence else whence}

    fn = getattr(mod, door, None)
    if fn is None:
        return {"state": "unmeasured",
                "reason": f"двери `{door}` нет в ввезённом модуле: НЕ ИЗМЕРЕНО"}
    callers = door_callers(src, door)
    if not callers:
        return {"state": "unmeasured",
                "reason": (f"слепок для `{door}` ЗАХВАТИТЬ не у кого — её не "
                           f"зовёт ни одна функция модуля (один хоп): "
                           f"НЕ ИЗМЕРЕНО")}
    seen, errors = {}, []

    def scribe(arg, *a, **k):
        #: Дверь НЕ исполняется: нужен АРГУМЕНТ, а не её работа. Внешняя
        #: дверь возврата внутренней не читает — замер #1523 на живом модуле.
        seen.setdefault("arg", arg)
        return None

    for outer in callers:
        outer_fn = getattr(mod, outer, None)
        if outer_fn is None:
            errors.append(f"{outer}: зовущего нет в ввезённом модуле")
            continue
        setattr(mod, door, scribe)
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                outer_fn(payload)
        except BaseException as exc:                                # noqa: BLE001
            errors.append(f"{outer}: {type(exc).__name__}: {str(exc)[:90]}")
        finally:
            setattr(mod, door, fn)
        if "arg" in seen:
            return {"state": "built", "arg": seen["arg"], "rest": rest,
                    "kind": ARG_BYTE_PIN,
                    "whence": f"ЗАХВАЧЕН у зовущего `{outer}`",
                    "path": f"{outer} → {door}"}
    why = "; ".join(errors) or "зовущий дверь не позвал"
    return {"state": "unmeasured",
            "reason": (f"слепок для `{door}` у зовущих ({', '.join(callers)}) "
                       f"НЕ ЗАХВАЧЕН — {why}: НЕ ИЗМЕРЕНО")}


def _git_subcommand(args) -> str:
    """Подкоманда `git` из argv, минуя флаги и `-C <путь>`."""
    items = [str(x) for x in list(args)[1:]]
    i = 0
    while i < len(items):
        if items[i] == "-C":
            i += 2
            continue
        if items[i].startswith("-"):
            i += 1
            continue
        return items[i]
    return "?"


def observe_spawn(args, stdin_payload) -> tuple:
    """Наблюдение об ОДНОМ порождении → ``(род, названные страницы)``.

    Родов ТРИ, и третий в первые два не схлопывается:

    * ``named`` — спрошена ИМЕНОВАННАЯ страница вершины (``<sha>:<путь>``);
    * ``enumeration`` — вершина обойдена ЦЕЛИКОМ одним зовом (``ls-tree -r``,
      ``archive`` по образцу) — цена со страницами НЕ РАСТЁТ;
    * ``not_page`` — зов про САМУ вершину, а не про страницу
      (``cat-file -e <sha>^{commit}`` спрашивает СУЩЕСТВОВАНИЕ коммита).

    Первая редакция мерки знала только «читает вершину / не читает» — и
    ПОКРАСНЕЛА НА СЕБЕ на первом же живом прогоне: ``cat-file -e`` про коммит
    она зачла чтением страницы (четыре двери вышли «перечислением», не прочитав
    ни одной), а pathspec ``*.py`` у ``git archive`` — НАЗВАННОЙ страницей, и
    пакетная по построению дверь провенанса попала в ПРЕДМЕТ. Обход тут был бы
    худшим ответом: он узаконил бы ложную находку внутри самой меры.

    Пути берутся И из argv, И из входного потока: пакетный читатель
    (``git cat-file --batch``, ADR-1333) подаёт запросы СТАНДАРТНЫМ ВВОДОМ, и
    мерка, смотрящая только argv, назвала бы его перечислением. Половина двери
    наблюдения — та же бомба, что половина инъекции.
    """
    items = [str(x) for x in list(args)]
    if not items or items[0] != "git":
        return "not_page", []
    sub = _git_subcommand(items)
    if sub not in TIP_READ_SUBCOMMANDS:
        return "not_page", []
    paths = []
    tokens = list(items)
    if stdin_payload:
        text = (stdin_payload.decode("utf-8", "replace")
                if isinstance(stdin_payload, (bytes, bytearray))
                else str(stdin_payload))
        tokens += text.splitlines()
    for tok in tokens:
        m = _REVPATH_RE.match(tok.strip())
        if m and _is_named_page(m.group(2)):
            paths.append(m.group(2))
    if "--" in items:
        for tok in items[items.index("--") + 1:]:
            if not tok.startswith("-") and _is_named_page(tok):
                paths.append(tok)
    if paths:
        return "named", paths
    if sub in TREE_WALK_SUBCOMMANDS:
        return "enumeration", []
    return "not_page", []


def verdict_for(named_spawns: int, walk_spawns: int, pages: int,
                state: str, why: str) -> tuple:
    """Род двери по наблюдению → ``(род, причина)``. ЕДИНСТВЕННАЯ дверь рода.

    Порядок осей существен. Страниц ≥ 2 — вопрос разрешим, и отвечают на него
    порождения ПРОТИВ страниц. Страниц ≤ 1 при обходе вершины целиком — это
    ``enumeration``: одна лишняя именованная страница рядом с одним обходом
    цену со страницами не растит. Страница РОВНО ОДНА и обхода нет — роды
    НЕРАЗЛИЧИМЫ по построению, и это ``unmeasured``, а не «пакетом».
    """
    if state != "ok":
        return "unmeasured", why
    if pages >= 2:
        if named_spawns >= pages:
            return "page_per_call", ""
        return "batched", ""
    if walk_spawns:
        return "enumeration", ""
    if pages == 1:
        return "unmeasured", ("прочтена РОВНО ОДНА страница — пакетный зов и зов "
                              "на страницу на ней НЕРАЗЛИЧИМЫ по построению")
    return "no_tip_read", ""


#: Приставка имени копии в сцене добора. Снимается ПОСЛЕ замера.
REPLICA_MARK = "otrc-replica"


def replica_scene(scene_root: Path, named_page: str, copies: int) -> tuple:
    """K копий НАЗВАННОЙ САМОЙ ДВЕРЬЮ страницы в сцене → ``(пути, причина)``.

    ЗАЧЕМ. На живом дереве предмет иных дверей существует в ЕДИНСТВЕННОМ
    экземпляре — карточка приказа владельца ОДНА (замер 21.12: из 1831 карточки
    трекера заголовок заказа несёт РОВНО одна). На одной странице пакетный зов
    и зов-на-страницу НЕРАЗЛИЧИМЫ, и это честное ``unmeasured``; различить их
    можно только нагрузкой, которой в дереве нет. Копии и есть такая нагрузка.

    Страницу НАЗЫВАЕТ САМА ДВЕРЬ (прибор берёт её из своего же наблюдения), а
    имя копии производится ИЗ НЕЁ — тот же каталог, то же расширение. Набранный
    перечень «что судит какая дверь» был бы ровно ошибкой ADR-1219: новая дверь
    выпала бы из добора молча.

    Копии НЕ ЛОЖАТСЯ в дерево доставки: прогон, правящий дерево, в нём не живёт
    (`.claude/rules/deployment.md` § «БАЙТЫ, КОТОРЫЕ НЕ ЯВЛЯЮТСЯ КОДОМ» п. 1).
    Сцена — ОТДЕЛЬНОЕ дерево, и её отсутствие есть НЕ ИЗМЕРЕНО с причиной, а не
    молчаливый возврат к своему дереву.
    """
    src = scene_root / named_page
    if not src.is_file():
        return [], (f"в сцене {scene_root} нет страницы {named_page}, которую "
                    f"назвала дверь — добор НЕ ИЗМЕРЕН")
    try:
        body = src.read_bytes()
    except OSError as exc:
        return [], f"страница сцены не прочитана ({exc}) — добор НЕ ИЗМЕРЕН"
    made = []
    for i in range(copies):
        dst = src.with_name(f"{src.stem}-{REPLICA_MARK}-{i}{src.suffix}")
        try:
            dst.write_bytes(body)
        except OSError as exc:
            for done in made:
                Path(done).unlink(missing_ok=True)
            return [], f"копия сцены не записана ({exc}) — добор НЕ ИЗМЕРЕН"
        made.append(str(dst))
    return made, ""


def collect_payload(root: Path, globs, cap: int) -> list:
    """Нагрузка из объявленных образцов → список абсолютных путей."""
    seen, out = set(), []
    for pattern in globs:
        hits = sorted(str(p) for p in root.glob(pattern) if p.is_file())
        for path in hits[:cap]:
            if path not in seen:
                seen.add(path)
                out.append(path)
    return out


def measure(root: Path, module_rel: str, payload: list,
            message=None) -> dict:
    """Позвать КАЖДУЮ дверь на нагрузке и посчитать порождения → отчёт."""
    module_path = root / module_rel
    try:
        src = module_path.read_text(encoding="utf-8")
    except OSError as exc:
        return {"outcome": "unmeasured",
                "why": f"модуль доставки не прочитан ({exc}) — НЕ ИЗМЕРЕНО"}
    foreign = foreign_spawn_doors(src)
    if foreign:
        return {"outcome": "unmeasured",
                "why": (f"у модуля доставки есть вторая дверь порождения "
                        f"({', '.join(sorted(foreign))}) сверх посчитанной "
                        f"`subprocess.{COUNTED_SPAWN_DOOR}` — счёт был бы НИЖНЕЙ "
                        f"ГРАНИЦЕЙ под видом счёта: НЕ ИЗМЕРЕНО")}
    names = declared_doors(src)
    if not names:
        return {"outcome": "unmeasured",
                "why": (f"в модуле доставки нет ни одной функции с приставкой "
                        f"`{DOOR_PREFIX}` — охват пуст, судить нечем: НЕ ИЗМЕРЕНО")}

    sys.path.insert(0, str(root))
    spec = importlib.util.spec_from_file_location("_otrc_delivery", module_path)
    mod = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(mod)
    except BaseException as exc:                                    # noqa: BLE001
        return {"outcome": "unmeasured",
                "why": (f"модуль доставки не ввезён ({type(exc).__name__}: "
                        f"{str(exc)[:160]}) — НЕ ИЗМЕРЕНО")}

    tally = {"named": 0, "walk": 0, "paths": set()}
    real_run = subprocess.run

    def counting_run(args, *a, **k):
        kind, paths = observe_spawn(args, k.get("input"))
        if kind == "named":
            tally["named"] += 1
            tally["paths"].update(paths)
        elif kind == "enumeration":
            tally["walk"] += 1
        return real_run(args, *a, **k)

    rows, buf = [], io.StringIO()
    try:
        mod.subprocess.run = counting_run
        with contextlib.redirect_stdout(buf):
            mod.pin_delivery_bytes(payload)
        for name in names:
            fn = getattr(mod, name, None)
            if fn is None:
                rows.append({"door": name, "kind": "unmeasured", "spawns": 0,
                             "walks": 0, "pages": 0,
                             "why": "двери нет в ввезённом модуле"})
                continue
            #: Аргумент ПРОИЗВОДЕН от ОБЪЯВЛЕННОГО рода первого параметра
            #: (ADR-1339), и строится ДО обнуления счёта: захват слепка
            #: зовёт ВНЕШНЮЮ дверь, и её чтения этой двери не принадлежат.
            built = door_argument(mod, src, name, payload, message)
            tally["named"], tally["walk"], tally["paths"] = 0, 0, set()
            if built["state"] != "built":
                state, why = "unbuilt", built["reason"]
            else:
                state, why = "ok", ""
                try:
                    with contextlib.redirect_stdout(buf):
                        fn(built["arg"], *built["rest"])
                except BaseException as exc:                        # noqa: BLE001
                    state = "raised"
                    why = (f"дверь подняла {type(exc).__name__}: "
                           f"{str(exc)[:140]} — НЕ ИЗМЕРЕНО")
            kind, reason = verdict_for(tally["named"], tally["walk"],
                                       len(tally["paths"]), state, why)
            rows.append({"door": name, "kind": kind, "spawns": tally["named"],
                         "walks": tally["walk"], "pages": len(tally["paths"]),
                         "why": reason, "examples": sorted(tally["paths"])[:3]})
    finally:
        mod.subprocess.run = real_run

    return {"outcome": "measured", "why": "", "rows": rows,
            "doors": len(names), "counted_door": f"subprocess.{COUNTED_SPAWN_DOOR}"}


def _child_rows(root: Path, module_rel: str, paths: list) -> tuple:
    """Замер в ОТДЕЛЬНОМ процессе → ``(строки|None, причина)``.

    Слепок байтов (ADR-774) ПЕРЕСЪЁМКЕ НЕ ПОДЛЕЖИТ, и это верно: второй пин
    стёр бы наблюдение, ради которого пин и берётся. Значит ВТОРАЯ нагрузка
    требует ВТОРОГО процесса — обойти инвариант подменой его флага значило бы
    чинить прибор ценой предмета, который прибор же охраняет.
    """
    import tempfile
    with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False,
                                     encoding="utf-8") as fh:
        fh.write("\n".join(paths))
        listing = fh.name
    try:
        proc = subprocess.run(
            [sys.executable, str(Path(__file__).resolve()),
             "--repo-root", str(root), "--delivery-module", module_rel,
             "--payload-file", listing, "--replicas", "0", "--json"],
            capture_output=True, text=True, timeout=1800)
    except Exception as exc:                                        # noqa: BLE001
        return None, f"дочерний замер не запустился ({type(exc).__name__}: {exc})"
    finally:
        Path(listing).unlink(missing_ok=True)
    try:
        data = json.loads(proc.stdout)
    except Exception:                                               # noqa: BLE001
        tail = (proc.stderr or "").strip().splitlines()
        return None, (f"дочерний замер не отдал JSON (код {proc.returncode}: "
                      f"{tail[-1][:160] if tail else 'без текста'})")
    if data.get("outcome") != "measured":
        return None, f"дочерний замер: {data.get('why', 'без причины')}"
    return data.get("rows") or [], ""


def top_up_by_replicas(root: Path, module_rel: str, rows: list,
                       scene_root, copies: int) -> dict:
    """Добор НЕРАЗЛИЧЁННЫХ дверей копиями их собственной страницы → отчёт.

    Предмет добора — РОВНО те двери, у которых живое дерево дало ОДНУ страницу:
    на ней роды неразличимы по построению. Остальные роды добор НЕ ТРОГАЕТ —
    иначе он перемеривал бы уже измеренное и мог бы ПЕРЕПИСАТЬ вердикт.
    """
    subject = [r for r in rows
               if r["kind"] == "unmeasured" and r["pages"] == 1]
    out = {"candidates": [r["door"] for r in subject], "rows": [],
           "scene_root": str(scene_root) if scene_root else None,
           "copies": copies, "why": ""}
    if not subject:
        out["why"] = "неразличённых по ОДНОЙ странице дверей нет — добирать нечего"
        return out
    if not scene_root:
        out["why"] = ("сцена не названа (`--scene-root`) — добор НЕ ИЗМЕРЕН; "
                      "класть копии в дерево доставки ЗАПРЕЩЕНО")
        return out
    scene = Path(scene_root).resolve()
    if scene == root:
        out["why"] = ("сцена СОВПАЛА с деревом доставки — добор НЕ ИЗМЕРЕН: "
                      "прогон, правящий дерево, в дереве доставки не живёт")
        return out
    if not (scene / module_rel).is_file():
        out["why"] = (f"в сцене {scene} нет модуля доставки {module_rel} — "
                      f"добор НЕ ИЗМЕРЕН")
        return out
    for row in subject:
        page = (row.get("examples") or [None])[0]
        if not page:
            out["rows"].append({"door": row["door"], "kind": "unmeasured",
                                "why": "дверь не назвала страницы — добор НЕ ИЗМЕРЕН"})
            continue
        made, why = replica_scene(scene, page, copies)
        if why:
            out["rows"].append({"door": row["door"], "kind": "unmeasured",
                                "why": why})
            continue
        try:
            child, why = _child_rows(scene, module_rel,
                                     [str(scene / page)] + made)
        finally:
            for path in made:
                Path(path).unlink(missing_ok=True)
        if child is None:
            out["rows"].append({"door": row["door"], "kind": "unmeasured",
                                "why": why})
            continue
        hit = next((r for r in child if r["door"] == row["door"]), None)
        if hit is None:
            out["rows"].append({"door": row["door"], "kind": "unmeasured",
                                "why": "дочерний замер не назвал эту дверь"})
            continue
        hit = dict(hit)
        hit["seed"] = page
        out["rows"].append(hit)
    return out


_LABEL = {
    "page_per_call": "🚨 СТРАНИЦА ЗА ЗОВ",
    "batched": "✅ ПАКЕТОМ        ",
    "enumeration": "◻️ ПЕРЕЧИСЛЕНИЕМ  ",
    "no_tip_read": "⬜ ВЕРШИНУ НЕ ЧИТАЕТ",
    "unmeasured": "❔ НЕ ИЗМЕРЕНО    ",
}


def exit_code_for(report: dict) -> int:
    """Вердикт прибора → код возврата. ЕДИНСТВЕННАЯ дверь кода.

    Три исхода различимы (инв. #17): **0** — ЗАМЕР НУЛЯ предмета при полностью
    разобранном охвате · **1** — предмет НАЗВАН · **2** — НЕ ИЗМЕРЕНО с
    названной причиной. Находки И неизмеренное вместе дают **1** и СКАЗАННУЮ
    нижнюю границу: выдать их за ноль значило бы потерять находку, а за два —
    потерять её же под видом сбоя.

    Добор копиями учитывается ЗДЕСЬ, а не рядом: дверь, разобранная добором,
    есть ПРЕДМЕТ, и печатать её находкой, а выходить нулём было бы двумя
    ответами на один вопрос.
    """
    if report.get("outcome") != "measured":
        return UNMEASURED_EXIT
    rows = list(report.get("rows") or [])
    rows += list((report.get("replica_axis") or {}).get("rows") or [])
    if any(r.get("kind") == "page_per_call" for r in rows):
        return FOUND_EXIT
    if any(r.get("kind") == "unmeasured" for r in rows):
        return UNMEASURED_EXIT
    return CLEAN_EXIT


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--repo-root", default=".")
    ap.add_argument("--delivery-module", default=DEFAULT_DELIVERY_MODULE)
    ap.add_argument("--payload", action="append", default=None,
                    help="образец нагрузки (повторяемый); умолчание ПЕЧАТАЕТСЯ")
    ap.add_argument("--pages", type=int, default=12,
                    help="потолок страниц НА ОБРАЗЕЦ; ПЕЧАТАЕТСЯ")
    ap.add_argument("--payload-file", default=None,
                    help="нагрузка СПИСКОМ путей (по одному в строке); "
                         "перекрывает образцы, ВЫБОР ПЕЧАТАЕТСЯ")
    ap.add_argument("--scene-root", default=None,
                    help="ОТДЕЛЬНОЕ дерево для добора копиями; без него "
                         "добор есть НЕ ИЗМЕРЕНО с причиной")
    ap.add_argument("--replicas", type=int, default=4,
                    help="сколько копий назвавшей себя страницы класть в "
                         "сцену добора; 0 — добора нет")
    ap.add_argument("--door-message", default=None,
                    help="СООБЩЕНИЕ коммита для дверей, требующих его вторым "
                         "обязательным аргументом; без него такая дверь есть "
                         "НЕ ИЗМЕРЕНО с причиной. ВЫБОР ПЕЧАТАЕТСЯ")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)

    root = Path(args.repo_root).resolve()
    if args.payload_file:
        globs = [f"список {args.payload_file}"]
        whence = "ВХОД-СПИСОК"
        payload = [ln for ln in Path(args.payload_file)
                   .read_text(encoding="utf-8").splitlines() if ln.strip()]
    else:
        globs = args.payload or list(DEFAULT_PAYLOAD)
        whence = "ВХОД" if args.payload else "умолчание"
        payload = collect_payload(root, globs, args.pages)

    report = {"repo_root": str(root), "delivery_module": args.delivery_module,
              "payload_globs": globs, "payload_whence": whence,
              "pages_cap": args.pages, "payload_files": len(payload),
              "door_message_whence": "ВХОД" if args.door_message is not None
              else "НЕ НАЗВАНО (двери со вторым обязательным аргументом — "
                   "НЕ ИЗМЕРЕНО с причиной)"}

    if not payload:
        report.update({"outcome": "unmeasured",
                       "why": (f"нагрузка пуста: ни один образец ({', '.join(globs)}) "
                               f"не дал файла в дереве {root} — НЕ ИЗМЕРЕНО")})
    elif len(payload) < 2:
        report.update({"outcome": "unmeasured",
                       "why": ("нагрузка несёт МЕНЬШЕ ДВУХ страниц — роды "
                               "«пакетом» и «страница за зов» на ней НЕРАЗЛИЧИМЫ "
                               "по построению: НЕ ИЗМЕРЕНО")})
    else:
        report.update(measure(root, args.delivery_module, payload,
                              args.door_message))
        if report.get("outcome") == "measured" and args.replicas > 0:
            report["replica_axis"] = top_up_by_replicas(
                root, args.delivery_module, report["rows"],
                args.scene_root, args.replicas)

    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2, default=list))
        return exit_code_for(report)

    print(f"охват: дерево {root} · модуль доставки {args.delivery_module} "
          f"(умолчание) · нагрузка {whence}: {', '.join(globs)} · потолок "
          f"{args.pages} страниц(ы) на образец ⇒ {len(payload)} файл(ов) · "
          f"сообщение двери: {report['door_message_whence']}")
    if report["outcome"] != "measured":
        print(f"❔ НЕ ИЗМЕРЕНО: {report['why']}")
        return UNMEASURED_EXIT

    rows = report["rows"]
    print(f"ЧТЕНИЕ ВЕРШИНЫ origin ДВЕРЬМИ ДОСТАВКИ — дверей по AST: "
          f"{report['doors']} · дверь счёта ОДНА: {report['counted_door']}")
    tally = {}
    for row in rows:
        tally[row["kind"]] = tally.get(row["kind"], 0) + 1
    print(f"  предмет (страница за зов): {tally.get('page_per_call', 0)} · "
          f"пакетом: {tally.get('batched', 0)} · перечислением: "
          f"{tally.get('enumeration', 0)} · вершину не читает: "
          f"{tally.get('no_tip_read', 0)} · НЕ ИЗМЕРЕНО: "
          f"{tally.get('unmeasured', 0)} (нулём не считается)")
    for row in sorted(rows, key=lambda r: (r["kind"] != "page_per_call", r["door"])):
        tail = f" — {row['why']}" if row["why"] else ""
        ex = (f" [{', '.join(row.get('examples') or [])}]"
              if row.get("examples") else "")
        print(f"  {_LABEL[row['kind']]}  {row['door']}: порождений на "
              f"именованную страницу {row['spawns']}, обходов вершины "
              f"{row.get('walks', 0)}, страниц {row['pages']}{ex}{tail}")
    extra_found = 0
    axis = report.get("replica_axis")
    if axis is not None:
        print(f"  ДОБОР КОПИЯМИ (страницу назвала САМА дверь) — сцена "
              f"{axis.get('scene_root') or 'НЕ НАЗВАНА'} · копий "
              f"{axis.get('copies')} · кандидатов "
              f"{len(axis.get('candidates') or [])}"
              + (f" · {axis['why']}" if axis.get("why") else ""))
        for row in axis.get("rows") or []:
            tail = f" — {row['why']}" if row.get("why") else ""
            seed = f" [семя {row['seed']}]" if row.get("seed") else ""
            print(f"    {_LABEL[row['kind']]}  {row['door']}: порождений на "
                  f"именованную страницу {row.get('spawns', 0)}, страниц "
                  f"{row.get('pages', 0)}{seed}{tail}")
            if row["kind"] == "page_per_call":
                extra_found += 1
    low = tally.get("page_per_call", 0) + extra_found
    high = low + tally.get("unmeasured", 0) + tally.get("no_tip_read", 0) - extra_found
    print(f"  ВИЛКА населения: {low} … {high} — неразличённое и «предмета в "
          f"наборе нет» суть ВЕРХНЯЯ граница, а не находка")
    print("— прибор только ЧИТАЕТ: ни карточек (инв. #14), ни risk-логики, "
          "ни data/, ни одного пуша —")
    return exit_code_for(report)


if __name__ == "__main__":
    sys.exit(main())

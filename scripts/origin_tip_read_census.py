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


def declared_context_params(src: str, door: str) -> dict:
    """Зависит ли дверь от КОНТЕКСТА, и объявляет ли его входом → два исхода.

    Два вопроса РАЗНЫЕ, и ответ на второй не заменяет первый:

    * **НАЗЫВАЕТ ли дверь переменную контекста** (``env``) — то есть меняется
      ли её путь от среды зовущего. Отвечает AST по телу двери;
    * **ОБЪЯВЛЯЕТ ли она её параметром** (``params``) — то есть можно ли
      контекст ПЕРЕДАТЬ, не трогая окружение процесса.

    Дверь, не называющая ни одной переменной, к контексту РАВНОДУШНА, и это
    ЗАМЕР, а не умолчание: её цена от среды не зависит ни при каком входе.
    Поэтому ответ ``context_free`` ничего не запрещает и ни одной прежней
    сцены не двигает — а именно он верен для девятнадцати дверей из двадцати
    (замер #1533).

    Вопрос задаётся ПО ОБЪЯВЛЕНИЮ, а не ловлей ``TypeError`` у настоящего
    зова: дверь внутри зовёт сторожа подпроцессом, и ``TypeError`` ОТТУДА
    доложился бы как «дверь контекста не принимает», то есть своя ошибка зова
    — под видом находки о двери (дефект ADR-897 п. 2, дословно урок #1532).
    """
    for node in ast.parse(src).body:
        if not (isinstance(node, ast.FunctionDef) and node.name == door):
            continue
        names = {n.value for n in ast.walk(node)
                 if isinstance(n, ast.Constant) and isinstance(n.value, str)}
        env = sorted(names & set(CONTEXT_ENV_BY_PARAM.values()))
        declared = [p.arg for p in
                    (list(node.args.posonlyargs) + list(node.args.args)
                     + list(node.args.kwonlyargs))
                    if p.arg in CONTEXT_ENV_BY_PARAM]
        if not env:
            return {"state": "context_free", "env": [], "params": declared}
        return {"state": "declared", "env": env, "params": declared}
    return {"state": "unmeasured",
            "reason": f"двери `{door}` нет в разобранном модуле: НЕ ИЗМЕРЕНО"}


def context_arguments(src: str, door: str, context) -> dict:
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

    * ``context_free`` — дверь переменных контекста НЕ НАЗЫВАЕТ ⇒ пустые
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
    declared = declared_context_params(src, door)
    if declared["state"] == "unmeasured":
        return declared
    if declared["state"] == "context_free":
        return {"state": "context_free", "kwargs": {}, "whence": "",
                "env": [], "params": declared["params"]}
    env_shown = ", ".join(declared["env"])
    if context is None:
        return {"state": "unmeasured", "env": declared["env"],
                "reason": (f"дверь `{door}` читает КОНТЕКСТ из окружения "
                           f"({env_shown}), а входом он НЕ НАЗВАН — ответ "
                           f"зависел бы от среды ЗОВУЩЕГО, и число выглядело "
                           f"бы измеренным в обе стороны: НЕ ИЗМЕРЕНО")}
    missing = sorted(k for k in context if k not in declared["params"])
    if missing:
        return {"state": "unmeasured", "env": declared["env"],
                "reason": (f"контекст НАЗВАН ({', '.join(missing)}), а дверь "
                           f"`{door}` таких параметров НЕ ОБЪЯВЛЯЕТ — передать "
                           f"их можно было бы только правкой окружения самого "
                           f"прибора, а она сдвинула бы ВЕСЬ замер, включая "
                           f"соседние двери: НЕ ИЗМЕРЕНО")}
    kwargs = {k: context[k] for k in declared["params"] if k in context}
    whence = "ВХОД: " + ", ".join(f"{k}={v}" for k, v in sorted(kwargs.items()))
    return {"state": "named", "kwargs": kwargs, "whence": whence,
            "env": declared["env"], "params": declared["params"]}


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

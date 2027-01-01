#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""АДРЕС ПРАВКИ И ЕЁ СУБЪЕКТ — РАЗНЫЕ ВОПРОСЫ ОБ ОДНОМ ДЕРЕВЕ.

ЗАЧЕМ. Ось ОБЛАСТИ ПРАВКИ (ADR-1372,
`hunk_region_provenance_census.hunk_verdict`) спрашивает у каждой правки дерева,
приходил ли преемник в ТОТ ЖЕ УЧАСТОК файла. Это верный ответ на СВОЙ вопрос, и
ADR-1372 сам назвал его предел вслух, а заказы G1323…G1327 повторили его ЧЕТЫРЕ
ЦИКЛА ПОДРЯД как «названную и не сделанную единицу»:

    ``covered`` НЕ значит «работа доставлена». Преемник мог прийти в тот же
    участок по СВОЕМУ делу. **Совпадение участка есть совпадение АДРЕСА, а не
    СМЫСЛА.**

Ни второй знаменатель (ADR-1373), ни четвёртый род (ADR-1374) этого не
улучшили ни на йоту — они назвали, о скольких парах и какого рода ось говорит.
Эта ось задаёт САМ вопрос о смысле, и единица у неё — **ИМЯ, ОБЪЯВЛЕННОЕ
ДЕРЕВОМ**.

ЧТО СПРАШИВАЕТ ЭТОТ ПРИБОР. У файла дерева и у того же пути НА ВЕРШИНЕ
разбирается AST, и у каждой стороны берётся множество ОБЪЯВЛЕННЫХ ИМЁН —
полные (точечные) имена `def` / `async def` / `class` плюс цели простых
присваиваний на уровне модуля и класса. Дальше спрашивается ровно одно:

    **есть ли у дерева имя, которого вершина не знает ВОВСЕ?**

Такое имя и есть СУБЪЕКТ, которого на базе нет: преемник переписал тот же
участок, но НЕ ЭТО. Совпадение адреса его не оправдывает, и ``covered`` соседней
оси в этом случае смягчал находку больше, чем имел право.

ПОЧЕМУ ИМЯ, А НЕ СТРОКА, И ЧЕМ ЭТО ОТЛИЧАЕТСЯ ОТ СОСЕДЕЙ — каждый сосед молчал
ВЕРНО:

=============================  ===========================================
ось                            почему мимо
=============================  ===========================================
``hunk_verdict`` (ADR-1372)    судит АДРЕС: диапазон строк вершины, который
                               правка трогает. Про то, ЧТО именно правка
                               объявляет, множество номеров строк не знает
                               ничего — и ADR-1372 говорит это сам
``provenance_verdict``         (ADR-1371) судит СТРОКУ и спрашивает ИСТОРИЮ
                               пути, а не вершину. Строка
                               ``def foo(a, b):``, переформулированная в
                               ``def foo(a, b, c=None):``, для множества
                               строк НОВАЯ, а ИМЯ у неё ТО ЖЕ
``difference_direction``       (ADR-1218) сверяет МНОЖЕСТВА СТРОК с
                               вершиной — та же слепота к переформулировке,
                               только с другой стороны
``continuation_verdict``       (ADR-1370) отвечает про ПУТЬ целиком
``origin_blob_history``        спрашивает БЛОБ ЦЕЛИКОМ
=============================  ===========================================

⚠️ **ОСЬ НЕ СМЯГЧАЕТ НАХОДКУ, А УСИЛИВАЕТ ЕЁ — и это НЕ симметрия.** Направление
выбрано по замеру, а не по вкусу:

* ``other_subject`` (у дерева есть имя, неизвестное вершине) — утверждение
  СИЛЬНОЕ: работы под этим именем на базе нет НИ ОДНОЙ, как бы ни совпали
  адреса. Имена НАЗВАНЫ поимённо, и смотреть надо ИХ.
* ``same_subject`` (вершина знает КАЖДОЕ имя дерева) — утверждение СЛАБОЕ и
  находку НЕ СНИМАЕТ: имя могло существовать на базе ЗАДОЛГО до объявления, а
  дерево правило лишь тело. Совпадение ИМЕНИ есть совпадение СУБЪЕКТА, а не
  РАБОТЫ — дословно та же оговорка, что у ``covered`` соседней оси, на шаг
  глубже.

Поэтому ось — ПРИОРИТЕТ, а не вердикт о работе, и раздел приказа по ней не
переключается. Меняет она ПЕРВОЕ ДЕЙСТВИЕ читателя: у ``other_subject``
названы САМИ ИМЕНА.

⚠️ **ВОПРОС ЗАДАЁТСЯ ТОЛЬКО ТОМУ, КТО ОБЪЯВИЛ СЕБЯ PYTHON** (``*.py``, урок
ADR-886/1200). У `*.md`, `*.json`, `*.yaml` разборщика имён нет вовсе, и
выдумывать его значило бы завести меру, отвечающую «я не умею» под видом
«чисто». Это РОД ``not_python`` — НАЗВАННАЯ ГРАНИЦА ОХВАТА, а не
неизмеримость: «я не спрашивал» и «я спросил и не смог» обязаны быть различимы
(инв. #17). **Население класса за пределами ``*.py`` НЕ ИЗМЕРЕНО**, и нулём это
не считается.

⚠️ **МОМЕНТ ОБЪЯВЛЕНИЯ ЭТОЙ ОСИ НЕ НУЖЕН, и это НАЗВАННЫЙ выбор, а не забытый
вход.** Три соседние оси датируют коммиты базы, потому что спрашивают «приходил
ли преемник ПОСЛЕ объявления». Здесь вопрос другой — «ЕСТЬ ли сегодня на вершине
это имя», — и у него нет стороны, которую момент мог бы сдвинуть: имя, пришедшее
на базу до объявления, даёт ``same_subject``, то есть САМЫЙ СЛАБЫЙ род, который
находку и так не снимает. Принять `announced_at` ради единообразия значило бы
объявить вход, который ни на один ответ не влияет.

ВЕРШИНА СПРАШИВАЕТСЯ У СЕРВЕРА (`git ls-remote`, урок ADR-1112 п. 4), дальше
читается НЕИЗМЕНЯЕМЫЙ sha; `git fetch` ЗАПРЕЩЁН — он сдвинул бы
`refs/remotes/origin/<ветка>` под соседними дверями того же прогона. Вершина и
способность клона отвечать об истории берутся ЕДИНСТВЕННЫМИ дверями шага 0a
(`origin_tip_sha` оси ОБЛАСТИ и `blob_history_source`): своей копии ни у той, ни
у другой здесь нет — разойдись они, две оси одного прогона отвечали бы разное об
одной вершине.

ЦЕНА. Дверь ответа — ОДИН `git show <вершина>:<путь>` на ПУТЬ (кэш) плюс
`ast.parse` каждой стороны. Ни `blame`, ни перечисление блобов не зовутся ни
разу: имя не требует истории. Замер 31.12 на вершине `e46704fb2`:
`scripts/check_undelivered_work.py` (5522 строк) — 0,09 с на обе стороны.

ОХВАТ — ВХОД, а не константа (урок ADR-1219): `--log` / `--data-dir` называют
журнал объявлений, `--repo-root` — дерево, у которого спрашивается вершина.
Умолчание ПЕЧАТАЕТСЯ.

КОДЫ ВОЗВРАТА: 0 — ЗАМЕР НУЛЯ (ни одного дерева с чужим субъектом) · 1 —
предмет НАЗВАН · 2 — НЕ ИЗМЕРЕНО с названной причиной.
"""

from __future__ import annotations

import argparse
import ast
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

#: Умолчание журнала объявлений. ВХОД его перекрывает, и выбор ПЕЧАТАЕТСЯ.
DEFAULT_LOG_REL = Path("data") / "session_changes.jsonl"

#: Рода ответа. Шесть, и «не знаю» среди них РОВНО ОДИН; остальные пять —
#: ИЗМЕРЕННЫЕ состояния, включая измеренный ноль (`no_subject`: дерево не
#: объявляет ни одного имени — это ответ, а не «нечем спросить») и НАЗВАННУЮ
#: ГРАНИЦУ охвата (`not_python`).
SUBJ_OTHER = "other_subject"      # у дерева есть имя, неизвестное вершине
SUBJ_SAME = "same_subject"        # вершина знает КАЖДОЕ имя дерева
SUBJ_NO_NAMES = "no_subject"      # дерево не объявляет имён вовсе (ЗАМЕР)
SUBJ_NO_GRAMMAR = "no_grammar"    # у языка пути грамматики имён НЕТ — ГРАНИЦА ОХВАТА
SUBJ_OUT_OF_SCOPE = "out_of_scope"  # путь АБСОЛЮТНЫЙ либо дерева нет
SUBJ_UNMEASURED = "unmeasured"    # ответа НЕТ, и причина НАЗВАНА

#: Рода, у которых ось находку шага 0a УСИЛИВАЕТ: у дерева есть имя, которого
#: вершина не знает ни одним объявлением. Это и есть перечень, ради которого
#: прибор зовут.
SUBJECT_FINDING_KINDS = (SUBJ_OTHER,)

#: Расширение, по которому путь ОБЪЯВЛЯЕТ себя Python. Разбирать по содержимому
#: («а вдруг это питон без расширения») ось не станет: это было бы угадывание
#: языка, а не его объявление (урок ADR-1200 п. 3).
PYTHON_SUFFIX = ".py"

#: Расширение, по которому путь ОБЪЯВЛЯЕТ себя разметкой (ADR-1376). До него ось
#: судила ТОЛЬКО `*.py`, а финдинг-набор шага 0a состоит из `*.md` каждый день:
#: замер #1564 дал `not_python` 4 из 4 по путям и 33 из 33 по парам, то есть о
#: собственном предмете ось не говорила НИЧЕГО.
MARKUP_SUFFIX = ".md"

#: Имена грамматик. Строки, а не функции: выбор грамматики ПЕЧАТАЕТСЯ читателю и
#: уезжает в `detail`, и ярлык «какой грамматикой спрошено» обязан быть
#: сравнимым между сторонами.
GRAMMAR_PYTHON = "python"
GRAMMAR_MARKUP = "markup"

#: ⚠️ ОБРАЗЦЫ ЖИВУТ СТРОКАМИ, А НЕ `re.compile`: сторож «прибор не ИСПОЛНЯЕТ
#: байты, которые судит» банит ИМЯ `compile`, и он прав по предмету — учить его
#: исключению ради удобства значило бы понизить сторожа. `re` кэширует образцы
#: сам, и их тут шесть.
#:
#: Заголовок разметки — её `def`: он ОТКРЫВАЕТ раздел, которым страница владеет.
#: Тело раздела внутрь НЕ раскрывается по той же причине, по какой питонья
#: грамматика не входит в тела функций: упоминание имени в прозе есть ССЫЛКА, а
#: не объявление, и считать его объявлением значило бы звать «чужим субъектом»
#: страницу, которая всего лишь сослалась на чужой номер.
MARKUP_HEADING = r"^#{1,6}\s+(.*)$"

#: Ограждённый блок заголовков НЕ содержит: строка `### …` внутри лога — это
#: байты улики, а не раздел страницы. Признак намеренно грубый (любой забор
#: переключает), и ошибается он в сторону МЕНЬШЕГО числа имён.
MARKUP_FENCE = r"^\s*(```|~~~)"

#: РЕЕСТРЫ, чьи номера страница объявляет заголовком. Единица — НОМЕР, а не
#: СТРОКА заголовка, и это несущая половина ADR-1376: текст заголовка тетради
#: несёт СТАТУС (`### Заказ G1325 — В АРХИВЕ`), поэтому грамматика «строка
#: заголовка» давала бы ЧУЖОЙ СУБЪЕКТ на КАЖДОЙ штатной ротации — мера,
#: ошибающаяся находкой всегда, учит себя игнорировать. Замер на живой ротации
#: (`1138bda7e` → `570c0a7b1`): грамматика ТЕКСТА — 2 «новых имени», из них одно
#: (`### Заказ G1327 — В АРХИВЕ`) есть ЧИСТАЯ смена статуса; грамматика НОМЕРА —
#: ровно 1, и это настоящий новый заказ `G1328`.
#:
#: Реестр назван ПРИСТАВКОЙ имени, потому что номера разных реестров совпадают:
#: `ADR-1325` и `Заказ G1325` — разные предметы, и склеить их значило бы
#: объявить субъект известным вершине там, где вершина знает ДРУГОЕ.
#: ⚠️ ПРИСТАВКА ПРИХОДИТ ИЗ САМОГО ЗАГОЛОВКА, А НЕ ИЗ ТАБЛИЦЫ. Сентинел НАЗВАН,
#: а не оставлен голым `None` по месту: читатель таблицы обязан видеть, что у
#: такой строки ПЕРВОЕ поле задаёт ПРАВИЛО ИМЕНОВАНИЯ, а не ярлык реестра.
#: Реестров чужих — десятки (замер #1567: 45 приставок на охвате), и
#: перечислить их строками значило бы завести меру, которая молчит о сорок
#: шестом и об этом не говорит.
PREFIX_FROM_HEADING = None

#: ⚠️ ФОРМА «НОМЕР ЧУЖОГО РЕЕСТРА» — заглавная приставка (возможно составная),
#: дефис, НЕ МЕНЬШЕ ДВУХ цифр: `AP-001`, `INT-01`, `RM-TRUTH-01`, `ADR-YL-008`,
#: `MP-384`, `KI-004`, `RFC-054`, `ERC-4626`. Форма ИЗМЕРЕНА переписью #1567
#: (ADR-1378) на охвате `**/*.md`: 4 285 заголовков опознаются ею, ложных
#: срабатываний **НОЛЬ** (все 304 приходящих разобраны поимённо).
#:
#: ⚠️ **ДВЕ ЦИФРЫ — НЕ ВКУС, А ОТСЕВ.** Одна цифра впустила бы `инв. B-5`,
#: `L0–L6` и диапазоны, то есть роли и шкалы вместо предметов. Отдельно
#: ОТВЕРГНУТ ЗАМЕРОМ второй кандидат, выглядевший вчетверо крупнее: решётка и
#: две цифры дают 287 заголовков, и номером чужого реестра не является НИ ОДИН
#: — это `инв. #14/#16/#17`, ссылка на РОЛЬ правила. Выучи ось такой форме, и
#: каждая страница, сославшаяся на инвариант, объявила бы себя одним субъектом
#: с каждой другой (дефект, против которого написан ADR-1376).
#:
#: ⚠️ Образец СОБСТВЕННЫХ номеров оси (`ADR-1376`) подходит под эту форму
#: ДОСЛОВНО и даёт ТО ЖЕ имя (`ADR:1376`): приставка берётся из заголовка, а
#: `shape` у строки пуст. Имена — МНОЖЕСТВО, поэтому совпадение схлопывается, и
#: проводка строго ДОБАВЛЯЕТ имена, не переписывая ни одного прежнего.
FOREIGN_REGISTRY_PATTERN = r"\b([A-Z][A-Z0-9]*(?:-[A-Z][A-Z0-9]*)*)-(\d{2,})\b"

MARKUP_REGISTRIES = (
    ("Заказ", r"(?i)\bзаказ\s+G(\d+)\b", "G"),
    ("Цикл", r"#(\d{3,5})\b", "#"),
    ("ADR", r"\bADR-(\d+)\b", ""),
    ("Сессия", r"\bcycle-(\d+)\b", "cycle-"),
    (PREFIX_FROM_HEADING, FOREIGN_REGISTRY_PATTERN, ""),
)

#: Сколько чужих имён называется поимённо в одной находке. Остальные — числом:
#: дерево с настоящей работой несёт их десятками, и строка на каждое превратила
#: бы находку в нечитаемую простыню (урок #367).
NAMES_NAMED = 5


def _git(cwd, *args: str):
    """Единственная дверь к git этого прибора — инъектируемая целиком.

    Возвращает (код, stdout, stderr). Исключение НЕ поднимается: «git не
    ответил» обязано дойти до читателя как НЕ ИЗМЕРЕНО, а не как падение.
    """
    try:
        proc = subprocess.run(["git", "-C", str(cwd), *args],
                              capture_output=True, text=True)
    except Exception as exc:                                        # noqa: BLE001
        return 128, "", f"{type(exc).__name__}: {exc}"
    return proc.returncode, proc.stdout, proc.stderr


def _import_step_0a():
    """Двери шага 0a — ИЗ ДЕРЕВА ЭТОГО ФАЙЛА, а не из того, что нашлось первым.

    `sys.path[0]` у скрипта — каталог `scripts/`, поэтому ввоз идёт по имени
    модуля оттуда же. Корень берётся от ``__file__``, а НЕ от `cwd`: иначе
    прибор, запущенный из чужого каталога, мерил бы чужим кодом — ровно класс
    ADR-796 («дерево, из которого читаются байты»).
    """
    here = str(Path(__file__).resolve().parent)
    if here not in sys.path:
        sys.path.insert(0, here)
    import check_undelivered_work as step0a                         # noqa: PLC0415
    return step0a


def _import_tip_door():
    """Вершина — ЕДИНСТВЕННОЙ дверью оси ОБЛАСТИ ПРАВКИ (ADR-1372).

    Правило «у кого спрашивать вершину и что считать её именем» принадлежит
    соседней оси, и своей копии тут нет НАМЕРЕННО: разойдись она — две оси
    одного прогона отвечали бы разное об одной вершине. Ввоз ЛЕНИВЫЙ, его
    отказ — ТРЕТИЙ исход с названной причиной, а не падение прибора.
    """
    here = str(Path(__file__).resolve().parent)
    if here not in sys.path:
        sys.path.insert(0, here)
    from hunk_region_provenance_census import origin_tip_sha        # noqa: PLC0415
    return origin_tip_sha


def declared_names(source, *, where="<дерево>"):
    """(множество ОБЪЯВЛЕННЫХ ИМЁН, причина). Причина непуста ⇒ НЕ РАЗОБРАНО.

    Имя — полное (точечное) имя объявления: ``foo``, ``Klass``,
    ``Klass.method``, ``Klass.CONST``. Считаются `def` / `async def` / `class`
    и цели ПРОСТЫХ присваиваний (``Name`` слева) на уровне модуля и класса.

    Тела функций внутрь НЕ раскрываются НАМЕРЕННО: локальная переменная не
    является объявлением модуля, и включить её значило бы объявить «чужим
    субъектом» любую переименованную временную переменную — то есть вернуть
    слепоту оси СТРОКИ с другой стороны.

    Разбор идёт ``ast.parse``, а НЕ исполнением: исполнять байты дерева, чтобы
    узнать, что они про себя говорят, значит поверить им на слово (урок
    ADR-1073 п. 4).
    """
    try:
        tree = ast.parse(source)
    except (SyntaxError, ValueError) as exc:
        return frozenset(), (f"ИМЕНА НЕ РАЗОБРАНЫ у {where}: "
                             f"{type(exc).__name__}: {exc}")
    except RecursionError as exc:                                   # noqa: BLE001
        return frozenset(), (f"ИМЕНА НЕ РАЗОБРАНЫ у {where}: "
                             f"{type(exc).__name__}: {exc}")
    names = set()

    def walk(node, prefix):
        for child in ast.iter_child_nodes(node):
            if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef,
                                  ast.ClassDef)):
                qual = f"{prefix}{child.name}"
                names.add(qual)
                if isinstance(child, ast.ClassDef):
                    walk(child, f"{qual}.")
                continue
            if isinstance(child, ast.Assign):
                for target in child.targets:
                    if isinstance(target, ast.Name):
                        names.add(f"{prefix}{target.id}")
                continue
            if isinstance(child, ast.AnnAssign):
                if isinstance(child.target, ast.Name):
                    names.add(f"{prefix}{child.target.id}")
                continue
            if isinstance(child, (ast.If, ast.Try, ast.ExceptHandler)):
                # Объявление под `if TYPE_CHECKING:` или в `try/except
                # ImportError` — полноправное объявление модуля; не войти сюда
                # значило бы звать «чужим субъектом» имя, которое на базе ЕСТЬ.
                walk(child, prefix)

    walk(tree, "")
    return frozenset(names), None


def declared_markup_names(source, *, where="<дерево>"):
    """(имена, заголовков БЕЗ имени, причина). Причина непуста ⇒ НЕ РАЗОБРАНО.

    Грамматика имён для РАЗМЕТКИ (ADR-1376). Имя — **НОМЕР РЕЕСТРА**, названный
    заголовком: ``Заказ:G1328``, ``Цикл:#1565``, ``ADR:1376``,
    ``Сессия:cycle-70036``. Реестр входит в имя приставкой: номера разных
    реестров совпадают, и склеить их значило бы объявить субъект известным
    вершине там, где вершина знает ДРУГОЕ.

    **Единица — НОМЕР, а не СТРОКА заголовка, и это несущая половина.** Текст
    заголовка тетради несёт СТАТУС (``### Заказ G1325 — В АРХИВЕ``), поэтому
    грамматика «строка заголовка» объявляла бы ЧУЖОЙ СУБЪЕКТ на КАЖДОЙ штатной
    ротации. Положительный контроль ровно на этом и стои́т: ротация, сменившая
    ТОЛЬКО статус, обязана дать ``same_subject``.

    **Второе возвращаемое — ИЗМЕРЕННАЯ ГРАНИЦА грамматики**, а не остаток к
    выбрасыванию: заголовок, которому грамматика имени не дала, НЕ попадает в
    имена и НЕ пропадает молча. Замер 31.12 по 3682 страницам дерева: заголовков
    37 842, имя опознано у 7 106 (18 %), не опознано у 30 736; страниц хотя бы с
    одним именем — 2 145. Склеить этот счёт с ``no_subject`` значило бы выдать
    границу охвата за замер (инв. #17, урок ADR-1374).
    """
    if not isinstance(source, str):
        return frozenset(), 0, (f"ИМЕНА НЕ РАЗОБРАНЫ у {where}: байты разметки "
                                f"пришли не строкой ({type(source).__name__})")
    names, unnamed, fenced = set(), 0, False
    for line in source.splitlines():
        if re.match(MARKUP_FENCE, line):
            fenced = not fenced
            continue
        if fenced:
            continue
        head = re.match(MARKUP_HEADING, line)
        if not head:
            continue
        text = head.group(1)
        named = False
        for registry, rx, shape in MARKUP_REGISTRIES:
            for found in re.findall(rx, text):
                # ⚠️ ФОРМА ВОЗВРАТА `re.findall` ЗАВИСИТ ОТ ЧИСЛА ГРУПП
                # ОБРАЗЦА: одна группа — строка, две — ПАРА. Разойдись ярлык
                # строки таблицы с её образцом, и имя вышло бы вида
                # `Реестр:('AP', '001')` — молча и похоже на имя. Поэтому
                # несогласие таблицы с образцом есть ТРЕТИЙ ИСХОД (НЕ
                # РАЗОБРАНО с названной причиной), а не угаданное имя.
                if registry is PREFIX_FROM_HEADING:
                    if not (isinstance(found, tuple) and len(found) == 2):
                        return frozenset(), 0, (
                            f"ИМЕНА НЕ РАЗОБРАНЫ у {where}: строка таблицы "
                            f"реестров объявила приставку ИЗ ЗАГОЛОВКА, а "
                            f"образец отдал {type(found).__name__} вместо "
                            f"пары (приставка, номер)")
                    prefix, number = found
                else:
                    if not isinstance(found, str):
                        return frozenset(), 0, (
                            f"ИМЕНА НЕ РАЗОБРАНЫ у {where}: реестр "
                            f"{registry!r} объявил ЯРЛЫК, а его образец отдал "
                            f"{len(found)} групп(ы) вместо одной")
                    prefix, number = registry, found
                names.add(f"{prefix}:{shape}{number}")
                named = True
        if not named:
            unnamed += 1
    return frozenset(names), unnamed, None


def grammar_for(path_text):
    """ЕДИНСТВЕННАЯ дверь выбора грамматики: имя грамматики либо ``None``.

    ``None`` — НАЗВАННАЯ ГРАНИЦА ОХВАТА (:data:`SUBJ_NO_GRAMMAR`), а не
    неизмеримость: у языка, чьей грамматики имён у оси нет, разборщика нет
    ВОВСЕ, и выдумывать его ось не станет. Язык спрашивается у ОБЪЯВЛЕНИЯ
    (суффикс пути), а не у содержимого: угадывать язык по байтам значило бы
    вернуть класс ADR-1200 п. 3.

    Дверь ОДНА на обе стороны сравнения НАМЕРЕННО: спроси стороны разными
    грамматиками — и «вершина не знает имени» означало бы лишь то, что имена
    добывали разными правилами.
    """
    text = str(path_text)
    if text.endswith(PYTHON_SUFFIX):
        return GRAMMAR_PYTHON
    if text.endswith(MARKUP_SUFFIX):
        return GRAMMAR_MARKUP
    return None


def names_by_grammar(grammar, source, *, where):
    """(имена, подробности грамматики, причина) — ОДНА дверь на обе стороны.

    Своей копии выбора у сторон нет ни одной: разойдись они — ось сравнивала бы
    имена, добытые разными правилами, и звала бы это находкой о вершине.
    """
    if grammar == GRAMMAR_PYTHON:
        names, why = declared_names(source, where=where)
        return names, {}, why
    if grammar == GRAMMAR_MARKUP:
        names, unnamed, why = declared_markup_names(source, where=where)
        return names, {"unnamed_headings": unnamed}, why
    return frozenset(), {}, (f"ИМЕНА НЕ РАЗОБРАНЫ у {where}: грамматика "
                             f"{grammar!r} этой двери неизвестна — род "
                             f"{SUBJ_NO_GRAMMAR!r} обязан был быть вынесен "
                             f"РАНЬШЕ, и молчание здесь выдало бы границу "
                             f"охвата за ответ")


def subject_verdict(tree, rel, repo, base_sha, *, git=_git, tip_cache=None):
    """ЗНАЕТ ЛИ ВЕРШИНА СУБЪЕКТ ПРАВКИ: (род, причина, подробности).

    Единственная дверь этого вопроса. Своей копии у шага 0a нет — разойдись
    она с прибором, они отвечали бы разное об одном дереве.

    Шесть исходов, и они РАЗЛИЧИМЫ (инв. #17):

    * ``SUBJ_OUT_OF_SCOPE`` — путь АБСОЛЮТНЫЙ: он называет чужое дерево.
    * ``SUBJ_NO_GRAMMAR`` — у языка пути грамматики имён у оси НЕТ.
      **ГРАНИЦА ОХВАТА**, а не неизмеримость: разборщика нет вовсе. С ADR-1376
      объявленных грамматик ДВЕ (`*.py` и `*.md`), и `*.md` из этого рода
      ВЫШЕЛ — он и составлял весь финдинг-набор шага 0a.
    * ``SUBJ_UNMEASURED`` — база не названа sha · байты дерева не прочитаны ·
      `git show` отказал · ИМЕНА НЕ РАЗОБРАНЫ (синтаксис любой стороны).
    * ``SUBJ_NO_NAMES`` — дерево не объявляет ни одного имени. **ЗАМЕР**, а не
      «ось не спросили».
    * ``SUBJ_SAME`` — вершина знает КАЖДОЕ имя дерева. Род находку НЕ СНИМАЕТ
      (см. шапку): совпадение имени есть совпадение СУБЪЕКТА, а не РАБОТЫ.
    * ``SUBJ_OTHER`` — у дерева есть имя, неизвестное вершине ни одним
      объявлением. Находку УСИЛИВАЕТ, и сами имена НАЗВАНЫ.
    """
    text = str(rel)
    if text.startswith("/"):
        return SUBJ_OUT_OF_SCOPE, ("путь АБСОЛЮТНЫЙ — он называет дерево, а не "
                                   "путь внутри репозитория: имён этой осью о "
                                   "нём не спрашивают"), {}
    grammar = grammar_for(text)
    if grammar is None:
        return SUBJ_NO_GRAMMAR, (f"ГРАНИЦА ОХВАТА: у языка этого пути грамматики "
                                 f"имён у оси НЕТ (объявленные ею — "
                                 f"`{PYTHON_SUFFIX}`, `{MARKUP_SUFFIX}`) — "
                                 f"разборщика объявленных имён нет вовсе, и "
                                 f"выдумывать его ось не станет; «не "
                                 f"спрашивал» нулём не считается"), {}
    if not base_sha:
        return SUBJ_UNMEASURED, ("СУБЪЕКТ НЕ ИЗМЕРЕН: базовая вершина не "
                                 "названа sha — читать содержимое по ИМЕНИ "
                                 "ссылки эта дверь не станет (ADR-362)"), {}
    try:
        tree_text = (Path(tree) / text).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        return SUBJ_UNMEASURED, (f"СУБЪЕКТ НЕ ИЗМЕРЕН: файл дерева не прочитан "
                                 f"({type(exc).__name__}: {exc})"), {}
    mine, mine_extra, why_mine = names_by_grammar(grammar, tree_text,
                                                  where="дерева")
    if why_mine:
        return SUBJ_UNMEASURED, f"СУБЪЕКТ НЕ ИЗМЕРЕН: {why_mine}", {}
    if not mine:
        # ⚠️ ЗАМЕР, а не граница охвата — но ЦЕНА ГРАММАТИКИ едет рядом СВОИМ
        # числом: у разметки «имён нет» почти всегда значит «заголовки есть, и
        # ни одному грамматика имени не дала». Склей их — и измеренная граница
        # читалась бы как свойство страницы (урок ADR-1374).
        return SUBJ_NO_NAMES, (
            f"ЗАМЕР: дерево не объявляет НИ ОДНОГО имени грамматикой "
            f"`{grammar}` — субъекта, о котором можно спросить вершину, у этой "
            f"правки нет"
            + (f"; заголовков, которым грамматика имени НЕ ДАЛА: "
               f"{mine_extra['unnamed_headings']} — это ИЗМЕРЕННАЯ ГРАНИЦА "
               f"грамматики, а не свойство страницы"
               if mine_extra.get("unnamed_headings") else "")
        ), {"mine": 0, "absent": 0, "grammar": grammar, **mine_extra}
    # СУЩЕСТВОВАНИЕ пути у вершины спрашивается КОДОМ ВОЗВРАТА `cat-file -e`, а
    # не выводом `git show` (урок ADR-1112 п. 4 / ADR-1220 п. 6): «пути у
    # вершины НЕТ» — ЗАМЕР, и склеить его с «git отказал» значило бы выдать
    # измеренное состояние за неизмеримость.
    cache_key = (str(repo), str(base_sha), text)
    cached = tip_cache.get(cache_key) if tip_cache is not None else None
    if cached is None:
        rc_exists, _, _ = git(repo, "cat-file", "-e", f"{base_sha}:{text}")
        if rc_exists != 0:
            cached = (None, None, f"ЗАМЕР: пути нет у вершины "
                                  f"{str(base_sha)[:9]} вовсе", {})
        else:
            rc, base_text, err = git(repo, "show", f"{base_sha}:{text}")
            if rc != 0:
                cached = (None, (f"СУБЪЕКТ НЕ ИЗМЕРЕН: путь у вершины ЕСТЬ, но "
                                 f"`git show {str(base_sha)[:9]}:{text}` rc={rc} "
                                 f"{err.strip()[:120]!r}"), None, {})
            else:
                theirs, tip_extra, why_theirs = names_by_grammar(
                    grammar, base_text, where="вершины")
                if why_theirs:
                    cached = (None, f"СУБЪЕКТ НЕ ИЗМЕРЕН: {why_theirs}", None,
                              {})
                else:
                    cached = (theirs, None, None, tip_extra)
        if tip_cache is not None:
            tip_cache[cache_key] = cached
    theirs, why_tip, absent_path, tip_extra = cached
    if why_tip:
        return SUBJ_UNMEASURED, why_tip, {"mine": len(mine),
                                          "grammar": grammar}
    if theirs is None:
        # Пути у вершины нет вовсе: вершина не знает НИ ОДНОГО имени дерева, и
        # это самый сильный вид находки — субъект отсутствует целиком.
        absent = sorted(mine)
        return SUBJ_OTHER, (
            f"{absent_path} — вершина не знает НИ ОДНОГО из {len(mine)} имён "
            f"дерева ({', '.join(absent[:NAMES_NAMED])}"
            f"{f' … и ещё {len(absent) - NAMES_NAMED}' if len(absent) > NAMES_NAMED else ''}"
            f"); субъект правки отсутствует на базе ЦЕЛИКОМ"), {
                "mine": len(mine), "absent": len(absent), "at_tip": False,
                "absent_sample": absent[:NAMES_NAMED], "grammar": grammar,
                **mine_extra}
    absent = sorted(mine - theirs)
    detail = {"mine": len(mine), "theirs": len(theirs), "absent": len(absent),
              "at_tip": True, "absent_sample": absent[:NAMES_NAMED],
              "grammar": grammar, **mine_extra,
              **({"unnamed_headings_at_tip": tip_extra["unnamed_headings"]}
                 if "unnamed_headings" in tip_extra else {})}
    if absent:
        more = (f" … и ещё {len(absent) - NAMES_NAMED}"
                if len(absent) > NAMES_NAMED else "")
        return SUBJ_OTHER, (
            f"{len(absent)} из {len(mine)} имён, объявленных деревом, вершина "
            f"{str(base_sha)[:9]} не знает ВОВСЕ ({', '.join(absent[:NAMES_NAMED])}"
            f"{more}) — преемник мог прийти в ТОТ ЖЕ участок, но НЕ ЭТО: "
            f"совпадение адреса чужого субъекта не оправдывает, смотреть надо "
            f"ИМЕНА"), detail
    return SUBJ_SAME, (
        f"вершина {str(base_sha)[:9]} знает КАЖДОЕ из {len(mine)} имён, "
        f"объявленных деревом (своих у неё {len(theirs)}) — субъект правки на "
        f"базе ЕСТЬ; «доставлена ли РАБОТА» ось не решает: имя могло "
        f"существовать задолго до объявления, а дерево правило лишь тело"), detail


def read_declarations(log_path):
    """(записи, число битых строк, причина). Причина непуста ⇒ НЕ ИЗМЕРЕНО."""
    path = Path(log_path)
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError as exc:
        return [], 0, (f"журнал объявлений НЕ ПРОЧИТАН: {path} "
                       f"({type(exc).__name__}: {exc})")
    rows, bad = [], 0
    for line in text.splitlines():
        if not line.strip():
            continue
        try:
            obj = json.loads(line)
        except ValueError:
            bad += 1
            continue
        if isinstance(obj, dict):
            rows.append(obj)
        else:
            bad += 1
    return rows, bad, None


def census(entries, repo, base_sha, *, step0a, root, git=_git):
    """Перепись по журналу объявлений: род у каждой пары «дерево + путь».

    Предмет этой оси — ПАРА, а не путь: один путь объявляют десятки деревьев, и
    имена, объявленные каждым, СВОИ. Кэш хранит имена ВЕРШИНЫ (они не зависят
    ни от дерева, ни от момента объявления), а не род.

    **ДЕРЕВО и ПУТЬ спрашиваются ЕДИНСТВЕННЫМИ дверями шага 0a** —
    ``resolve_rel`` и ``declaring_tree``, в ТОМ ЖЕ ПОРЯДКЕ, что у соседних осей.
    Своей копии разбора тут нет ни одной строки: журнал хранит АБСОЛЮТНЫЙ путь,
    отдельного поля «дерево» у записи нет, и выводить корень отрезанием
    префикса значило бы завести второе правило того же тождества (урок ADR-1329
    п. 4). Отказ любой из двух дверей — ``SUBJ_OUT_OF_SCOPE`` с НАЗВАННОЙ
    причиной, а не молчаливый пропуск.
    """
    report = {"base_sha": str(base_sha) if base_sha else None,
              "repo": str(repo), "pairs": [], "findings": [], "unmeasured": [],
              "tally": {k: 0 for k in (SUBJ_OTHER, SUBJ_SAME, SUBJ_NO_NAMES,
                                       SUBJ_NO_GRAMMAR, SUBJ_OUT_OF_SCOPE,
                                       SUBJ_UNMEASURED)}}
    tip_cache: dict = {}
    seen = set()
    for entry in entries:
        files = entry.get("files") or []
        if not isinstance(files, (list, tuple)):
            continue
        for declared in files:
            text = str(declared)
            # ⚠️ ПОРЯДОК — часть меры, дословно как у ADR-1371/1372:
            # `resolve_rel` спрашивается ПЕРВЫМ, и при его отказе второй двери
            # вопрос НЕ задаётся вовсе. Журнал несёт записи, где оболочка не
            # расщепила список, и `declaring_tree` на такой строке поднимает
            # `OSError: File name too long`, роняя весь прогон.
            try:
                rel, rel_why = step0a.resolve_rel(text, root)
                tree, tree_why = (step0a.declaring_tree(text, root)
                                  if rel is not None else (None, None))
            except Exception as exc:                                # noqa: BLE001
                report["tally"][SUBJ_OUT_OF_SCOPE] += 1
                report["pairs"].append({
                    "tree": None, "path": text[:200], "kind": SUBJ_OUT_OF_SCOPE,
                    "why": (f"двери шага 0a не разобрали объявленную строку "
                            f"({type(exc).__name__}: {str(exc)[:120]})"),
                    "detail": {}})
                continue
            if rel is None or tree is None:
                report["tally"][SUBJ_OUT_OF_SCOPE] += 1
                report["pairs"].append({
                    "tree": tree, "path": text[:200],
                    "kind": SUBJ_OUT_OF_SCOPE, "why": rel_why or tree_why,
                    "detail": {}})
                continue
            if (tree, rel) in seen:
                continue
            seen.add((tree, rel))
            kind, why, detail = subject_verdict(tree, rel, repo, base_sha,
                                                git=git, tip_cache=tip_cache)
            report["tally"][kind] = report["tally"].get(kind, 0) + 1
            row = {"tree": tree, "path": rel, "session": entry.get("session"),
                   "ts": entry.get("ts"), "kind": kind, "why": why,
                   "detail": detail}
            report["pairs"].append(row)
            if kind in SUBJECT_FINDING_KINDS:
                report["findings"].append(row)
            elif kind == SUBJ_UNMEASURED:
                report["unmeasured"].append(row)
    report["pairs_total"] = len(seen)
    return report


def _render(report, whence):
    """Строки отчёта. Выбор охвата ПЕЧАТАЕТСЯ (урок ADR-1219)."""
    tally = report.get("tally") or {}
    judged = report.get("pairs_total", 0)
    out = [f"вершина: {str(report.get('base_sha'))[:9]} · клон {report.get('repo')}",
           f"пар «дерево × путь», о которых СПРОШЕНО: {judged}"]
    out.append("  ЧУЖОЙ СУБЪЕКТ {other} · субъект на базе ЕСТЬ {same} · имён не "
               "объявляет {nn} · БЕЗ ГРАММАТИКИ (граница охвата) {np} · НЕ ИЗМЕРЕНО "
               "{un}".format(
                   other=tally.get(SUBJ_OTHER, 0), same=tally.get(SUBJ_SAME, 0),
                   nn=tally.get(SUBJ_NO_NAMES, 0),
                   np=tally.get(SUBJ_NO_GRAMMAR, 0),
                   un=tally.get(SUBJ_UNMEASURED, 0)))
    # ⚠️ ВНЕ ОХВАТА СЧИТАЕТСЯ В СТРОКАХ, А НЕ В ПАРАХ, и смешать их нельзя: у
    # строки, которую двери шага 0a не разобрали, ПАРЫ НЕТ ВОВСЕ — её нечем
    # обессмыслить и нечем сложить со знаменателем. Печатать её внутри того же
    # перечня значило бы выдать сумму, которая знаменателю противоречит (замер
    # #1564: 129 строк вне охвата при 102 спрошенных парах) — ровно дефект
    # знаменателя, против которого написаны ADR-1373/1374.
    out.append(f"  вне охвата СТРОК объявления: "
               f"{tally.get(SUBJ_OUT_OF_SCOPE, 0)} — это СТРОКИ, а не пары: у "
               f"неразобранной строки пары нет, и в знаменатель выше она не "
               f"входит")
    findings = report.get("findings") or []
    for pair in findings[:NAMES_NAMED * 4]:
        out.append(f"  🚨 {pair['tree']} :: {pair['path']}")
        out.append(f"       {pair['why']}")
    if len(findings) > NAMES_NAMED * 4:
        out.append(f"  … и ещё {len(findings) - NAMES_NAMED * 4} пар(а/ы) с "
                   f"чужим субъектом")
    if not findings:
        out.append("  ✅ ЗАМЕР НУЛЯ: ни одно дерево не объявляет имени, "
                   "неизвестного вершине")
    return out


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        description="Ось СУБЪЕКТА ПРАВКИ у шага 0a: знает ли вершина имена, "
                    "объявленные деревом (ADR-1375)")
    parser.add_argument("--repo-root", default=str(ROOT),
                        help="дерево, у которого спрашивается вершина "
                             "(умолчание ПЕЧАТАЕТСЯ)")
    parser.add_argument("--log", default=None,
                        help="журнал объявлений (умолчание — <--data-dir>/"
                             "session_changes.jsonl)")
    parser.add_argument("--data-dir", default=None,
                        help="каталог данных, если журнал не назван прямо")
    parser.add_argument("--branch", default="main")
    parser.add_argument("--last", type=int, default=None,
                        help="судить только последние N объявлений журнала; "
                             "ОХВАТ ПЕЧАТАЕТСЯ, и срез НЕ выдаётся за целое")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    root = Path(args.repo_root).resolve() if args.repo_root else ROOT
    if args.log:
        log_path, whence = Path(args.log), "НАЗВАН входом --log"
    elif args.data_dir:
        log_path = Path(args.data_dir) / "session_changes.jsonl"
        whence = "НАЗВАН входом --data-dir"
    else:
        log_path = root / DEFAULT_LOG_REL
        whence = "УМОЛЧАНИЕ (вход --log/--data-dir не назван)"
    whence = f"{log_path} ({whence})"
    # ⚠️ ВЫБОР ОХВАТА ПЕЧАТАЕТСЯ ПЕРВЫМ и во ВСЕХ ветках, включая отказы (урок
    # ADR-1219 / поправка #1031): молча отказать, не назвав, О ЧЁМ был вопрос,
    # хуже ошибки — читатель не узнает, какой журнал прибор не прочитал. Проба
    # `test_default_coverage_is_printed` нашла это на самой ранней ветке.
    #
    # В stderr, а НЕ в stdout: при `--json` строка прозы сделала бы вывод
    # неразбираемым, и машинный читатель получил бы «не измерено» от СВОЕГО
    # разборщика вместо ответа прибора. Для него тот же выбор едет КЛЮЧОМ
    # `coverage_choice` — дверь одна, представлений два.
    print(f"охват: {whence}", file=sys.stderr)

    try:
        step0a = _import_step_0a()
    except Exception as exc:                                        # noqa: BLE001
        print(f"❌ НЕ ИЗМЕРЕНО: двери шага 0a не ввезены "
              f"({type(exc).__name__}: {exc})")
        return 2
    try:
        tip_door = _import_tip_door()
    except Exception as exc:                                        # noqa: BLE001
        print(f"❌ НЕ ИЗМЕРЕНО: дверь вершины (ось ОБЛАСТИ ПРАВКИ) не ввезена "
              f"({type(exc).__name__}: {exc})")
        return 2

    base_sha, why_tip = tip_door(str(root), args.branch)
    if not base_sha:
        print(f"❌ НЕ ИЗМЕРЕНО: вершина не получена у сервера — {why_tip}")
        return 2
    hist = step0a.blob_history_source(str(root), base_sha)
    if hist.get("state") != "measured" or not hist.get("repo"):
        print(f"❌ НЕ ИЗМЕРЕНО: клон, способный ответить об истории пути, не "
              f"назван — {hist.get('reason') or 'ось не задана'}")
        return 2
    repo = hist["repo"]

    entries, bad, why_log = read_declarations(log_path)
    if why_log:
        print(f"❌ НЕ ИЗМЕРЕНО: {why_log}")
        return 2

    if args.last is not None:
        entries = entries[-args.last:]
        whence += f" · СРЕЗ последних {args.last} объявлени(я/й)"
        print(f"охват: {whence}", file=sys.stderr)
    report = census(entries, repo, base_sha, step0a=step0a, root=str(root),
                    git=_git)
    report["log"] = str(log_path)
    report["log_broken_lines"] = bad
    report["coverage_choice"] = whence
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        for line in _render(report, whence):
            print(line)
        if bad:
            print(f"  ⚠️ битых строк журнала: {bad} — нулём это не считается")
    #: Перечень старше «не измерено»: он ИЗМЕРЕННЫЙ факт, и спрятать его за
    #: кодом «не измерено» значило бы потерять его у читателя `$?`. Код 1 здесь
    #: НЕ значит «дефект»: он значит «есть дерево, объявляющее имя, которого
    #: вершина не знает» — ровно тот перечень, ради которого прибор и зовут.
    if report.get("findings"):
        return 1
    if report.get("pairs_total", 0) == 0:
        print("❌ НЕ ИЗМЕРЕНО: журнал не назвал НИ ОДНОЙ пары «дерево × путь»")
        return 2
    if report["tally"].get(SUBJ_UNMEASURED, 0):
        return 2
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())

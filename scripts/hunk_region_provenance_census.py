#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ОБЛАСТЬ ПРАВКИ И СТРОКА — РАЗНЫЕ ЕДИНИЦЫ ОДНОГО ВОПРОСА.

ЗАЧЕМ. Ось ПРОВЕНАНСА СТРОКИ (ADR-1371,
`own_line_provenance_census.provenance_verdict`) спрашивает у каждой «своей»
строки дерева, встречалась ли она в истории пути. Это верный ответ на СВОЙ
вопрос, и ADR-1371 сам назвал его предел вслух: **единица «строка» мала для
одной ошибки и велика для другой, и ОБЕ ошибки ИЗМЕРЕНЫ.**

* ``rewritten`` НЕ значит «работа доставлена». Множество строк слепо к ПОРЯДКУ
  и КРАТНОСТИ (класс ADR-1222): работа, состоящая из ПЕРЕСТАНОВКИ уже
  существовавших строк — перенос функции, смена порядка проверок, — целиком
  уходит в ``rewritten``, хотя базе её никто не доставлял.
* ``novel`` НЕ значит «работа потеряна». Строку, которую ПРЕЕМНИК
  ПЕРЕФОРМУЛИРОВАЛ, ось тоже зовёт новой. Замер #1558, подтверждён вручную:
  `/private/tmp/c1553after` несёт ``poisoned: bool = False) -> tuple:``, у
  вершины стои́т ``poisoned: bool = False, limit=None,`` — понятие на базе ЕСТЬ,
  а СТРОКИ такой не было ни разу.

**СЛЕДУЮЩАЯ ЕДИНИЦА БЫЛА НАЗВАНА И НЕ СДЕЛАНА ДВА ЦИКЛА ПОДРЯД** (ADR-1371,
заказ G1323 п. 1.1): не строка, а **ОБЛАСТЬ ПРАВКИ** — тронул ли преемник ТОТ
ЖЕ УЧАСТОК файла. Эта ось её и задаёт.

ЧТО СПРАШИВАЕТ ЭТОТ ПРИБОР. Правка дерева относительно ВЕРШИНЫ раскладывается
на ОБЛАСТИ (`difflib.SequenceMatcher`), у каждой области есть ЯКОРЬ НА БАЗЕ —
диапазон строк вершины, который эта правка трогает. Дальше у КАЖДОГО якоря
спрашивается: **есть ли в нём хоть одна строка, рождённая коммитом базы ПОЗЖЕ
объявления**, то есть приходил ли преемник в этот самый участок. Дверь ответа —
`git blame --porcelain <вершина> -- <путь>`: она про КАЖДУЮ строку вершины
говорит, какой коммит её произвёл и когда.

Обе ошибки оси строк закрываются сразу и в РАЗНЫЕ стороны:

===========================  ==========================  =====================
случай                       ось СТРОКИ (ADR-1371)       ось ОБЛАСТИ (эта)
===========================  ==========================  =====================
перенос функции внутри       ``rewritten`` — каждая      области и у источника,
файла, преемник не приходил  строка базе знакома, то     и у приёмника; базе их
                             есть находка ослаблена      никто не трогал ⇒
                                                         ``untouched`` — находка
                                                         во весь рост
преемник ПЕРЕФОРМУЛИРОВАЛ    ``novel`` — такой СТРОКИ    якорь правки — те самые
тот же участок               база не видела, находка     строки, которые
                             звучит сильнее, чем есть    преемник и переписал ⇒
                                                         ``covered``
===========================  ==========================  =====================

⚠️ **ЧЕГО ЭТА ОСЬ НЕ ДОКАЗЫВАЕТ, И ПОЭТОМУ НАХОДКУ ОНА НЕ СНИМАЕТ.** Тот же
выбор и по той же причине, что у ADR-1370 и ADR-1371, и он НЕ косметический:

* ``covered`` НЕ значит «работа доставлена». Преемник мог прийти в тот же
  участок по СВОЕМУ делу — поправить соседнюю строку, переформатировать абзац.
  Совпадение участка есть совпадение АДРЕСА, а не СМЫСЛА.
* ``untouched`` НЕ значит «работа потеряна». Нетронутым участком бывает и
  правка пробелов в хвосте файла.

Поэтому оба рода — ПРИОРИТЕТ, а не вердикт о работе. Ось меняет ПЕРВОЕ ДЕЙСТВИЕ
читателя: у ``untouched`` названы САМИ УЧАСТКИ, и смотреть надо их, а не файл
целиком.

⚠️ **РОД ОБЛАСТИ НАЗЫВАЕТСЯ ОТДЕЛЬНЫМ ЧИСЛОМ, и это не косметика.** Замер 31.12
на живой паре: у `/private/tmp/c1552d` по `scripts/tree_index_cost_census.py`
нетронутых областей **17 из 51**, и почти все они рода ``delete`` — то есть
дерево ЛИШЕНО строк, которые на базе есть. Это подпись ОТСТАВШЕЙ КОПИИ, а не
потерянной работы, и подъём такого файла целиком СТЁР БЫ с базы чужие строки.
Своего вердикта об этом ось не выносит: род ``behind`` шага 0a отвечает на тот
вопрос сам (`genus_of`), а дублировать чужую меру значило бы завести второе
правило того же тождества (урок ADR-1329 п. 4). Поэтому числа печатаются ПО
РОДАМ (ВСТАВКА · ЗАМЕНА · ИЗЪЯТИЕ), и читатель различает «работы нет на базе»
от «копия отстала» одним взглядом, без второго прибора.

ПОЧЕМУ СОСЕДНИЕ ОСИ ЭТОГО НЕ СКАЗАЛИ — и каждая молчала ВЕРНО:

=============================  ===========================================
ось                            почему мимо
=============================  ===========================================
``difference_direction``       считает МНОЖЕСТВА строк у ВЕРШИНЫ: об
(ADR-1218)                     участке файла множество не знает ничего
``continuation_verdict``       (ADR-1370) отвечает про ПУТЬ — «тронула ли
                               база его ПОСЛЕ объявления», — и сама
                               говорит, что преемник мог править СОСЕДНЮЮ
                               функцию того же файла. Ровно этот вопрос
                               («тот же ли это УЧАСТОК») она и оставляет
``provenance_verdict``         (ADR-1371) судит СТРОКУ, а не участок; обе
                               её ошибки измерены и названы в шапке
``origin_blob_history``        спрашивает БЛОБ ЦЕЛИКОМ: «старая ревизия
                               плюс своя правка» ей невидима по построению
=============================  ===========================================

ЯКОРЬ ЧИСТОЙ ВСТАВКИ — СОСЕДНИЕ СТРОКИ БАЗЫ, и это НАЗВАННЫЙ выбор. У правки,
которая только ДОБАВЛЯЕТ строки, на базе нет ни одной своей строки: диапазон
якоря пуст. Считать такую правку «нетронутой» по пустому диапазону значило бы
судить пустоту и отвечать ``untouched`` на ЛЮБУЮ вставку, в том числе в участок,
который преемник переписал только что. Поэтому точка вставки якорится ОДНОЙ
строкой базы по каждую сторону (``INSERT_ANCHOR``): это наименьший участок, о
котором `blame` вообще способен ответить.

ВЕРШИНА СПРАШИВАЕТСЯ У СЕРВЕРА (`git ls-remote`, урок ADR-1112 п. 4), дальше
читается НЕИЗМЕНЯЕМЫЙ sha; `git fetch` ЗАПРЕЩЁН — он сдвинул бы
`refs/remotes/origin/<ветка>` под соседними дверями того же прогона.
СПОСОБНОСТЬ клона отвечать об истории спрашивается ЕДИНСТВЕННОЙ дверью шага 0a
(`blob_history_source`), момент объявления разбирается ЕДИНСТВЕННОЙ дверью оси
ПРОДОЛЖЕНИЯ (`successor_continuation_census._parse_iso`): своей копии ни у той,
ни у другой здесь нет — разойдись они, две оси одного прогона отвечали бы разное
об одном моменте.

ЦЕНА ИЗМЕРЕНА, а не обещана. Дверь ответа зовётся ОДИН раз на ПУТЬ (кэш), а не
на область и не на дерево: `blame` не зависит ни от дерева, ни от момента
объявления. Замер 31.12 на вершине `2545dd508`: `docs/STATE.md` — 1,72 с ·
`docs/decisions/INDEX.md` — 2,90 с · карточка приказа — 6,76 с ·
`scripts/tree_index_cost_census.py` — 0,23 с. Это ДЕШЕВЛЕ оси строк, которая на
тех же путях стои́т 9,95 / 11,64 / 30,94 / 0,22 с, — и по той же причине: `blame`
читает историю ОДНИМ процессом, а не пачками блобов.

ОХВАТ — ВХОД, а не константа (урок ADR-1219): `--log` / `--data-dir` называют
журнал объявлений, `--repo-root` — дерево, у которого спрашивается история.
Умолчание ПЕЧАТАЕТСЯ.

КОДЫ ВОЗВРАТА: 0 — ЗАМЕР НУЛЯ (ни одной нетронутой области) · 1 — предмет
НАЗВАН (есть дерево с участком, куда преемник не приходил) · 2 — НЕ ИЗМЕРЕНО с
названной причиной.
"""

from __future__ import annotations

import argparse
import difflib
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

#: Умолчание журнала объявлений. ВХОД его перекрывает, и выбор ПЕЧАТАЕТСЯ.
DEFAULT_LOG_REL = Path("data") / "session_changes.jsonl"

#: Рода ответа. Пять, и «не знаю» среди них РОВНО ОДИН; остальные четыре —
#: ИЗМЕРЕННЫЕ состояния, включая измеренный ноль (`none`: дерево совпадает с
#: вершиной, областей правки НЕТ — это ответ, а не «нечем спросить»).
HUNK_COVERED = "covered"          # в КАЖДУЮ область преемник приходил
HUNK_UNTOUCHED = "untouched"      # есть область, куда преемник не приходил
HUNK_NONE = "none"                # областей правки нет вовсе (ЗАМЕР)
HUNK_OUT_OF_SCOPE = "out_of_scope"  # путь АБСОЛЮТНЫЙ либо дерева нет
HUNK_UNMEASURED = "unmeasured"    # ответа НЕТ, и причина НАЗВАНА

#: Рода, у которых ось находку шага 0a НЕ СМЯГЧАЕТ: в дереве есть участок, в
#: который преемник после объявления не приходил ни разу. Это и есть перечень,
#: ради которого прибор зовут.
UNSOFTENED_KINDS = (HUNK_UNTOUCHED,)

#: Сколько нетронутых областей называется поимённо в одной находке. Остальные —
#: числом: дерево с настоящей работой несёт их десятками, и строка на каждую
#: превратила бы находку в нечитаемую простыню (урок #367).
REGIONS_NAMED = 5

#: Насколько широко якорится ТОЧКА ВСТАВКИ — по строке базы с каждой стороны.
#: Единица, а не ноль: см. шапку, «ЯКОРЬ ЧИСТОЙ ВСТАВКИ». Единица, а не больше:
#: якорь шире начал бы отвечать «covered» о соседнем участке.
INSERT_ANCHOR = 1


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


def _import_announcement_clock():
    """Разбор момента объявления — ЕДИНСТВЕННОЙ дверью оси ПРОДОЛЖЕНИЯ.

    Правило «что считается моментом объявления и как сравнивается с датой
    коммита» принадлежит ADR-1370, и своей копии тут нет НАМЕРЕННО: разойдись
    она — две оси одного прогона отвечали бы разное об одном моменте, а
    читатель приказа не узнал бы, какая права. Ввоз ЛЕНИВЫЙ, его отказ — ТРЕТИЙ
    исход с названной причиной, а не падение прибора.
    """
    here = str(Path(__file__).resolve().parent)
    if here not in sys.path:
        sys.path.insert(0, here)
    from successor_continuation_census import _parse_iso            # noqa: PLC0415
    return _parse_iso


def origin_tip_sha(root, branch="main", git=_git):
    """Вершина ветки — У СЕРВЕРА, а не у локальной ссылки (урок ADR-1112 п. 4).

    Возвращает (sha или None, причина). `git fetch` не зовётся ни разу.
    """
    rc, out, err = git(root, "ls-remote", "origin", f"refs/heads/{branch}")
    if rc != 0:
        return None, (f"вершина НЕ ИЗМЕРЕНА: `git ls-remote origin "
                      f"refs/heads/{branch}` rc={rc} {err.strip()[:120]!r}")
    for line in out.splitlines():
        parts = line.split()
        if len(parts) == 2 and parts[1] == f"refs/heads/{branch}":
            return parts[0], None
    return None, (f"вершина НЕ ИЗМЕРЕНА: сервер не назвал refs/heads/{branch} "
                  f"(вывод {out.strip()[:120]!r})")


def blame_times(repo, base_sha, rel, git=_git):
    """Для КАЖДОЙ строки вершины — когда её произвёл коммит базы.

    Возвращает ``(карта, причина)``: карта — ``{номер строки (1-based):
    (sha, epoch)}``, причина непуста ⇒ НЕ ИЗМЕРЕНО.

    Разбирается ПОРЧЕЛАНОВЫЙ вывод `git blame --porcelain`, а не человечий: в
    человечьем дата зависит от настроек даты КЛОНА, а `committer-time` там —
    секунды эпохи, то есть число, у которого нет ни локали, ни часового пояса
    хоста (дословно урок § «ЛИЧНОСТЬ ПРОЦЕССА» про `ps`: спрашивать надо
    машинный ответ, а не текстовый формат).

    **МЕТАДАННЫЕ КОММИТА ПЕЧАТАЮТСЯ ОДИН РАЗ НА КОММИТ, а не на группу строк**,
    и это несущая деталь формата: вторая группа того же коммита несёт только
    строку-заголовок. Поэтому время копится в словаре по sha, а не читается
    рядом с каждой группой; забудь это — и у всех строк, кроме первой группы,
    время оказалось бы неизвестным, то есть «не измерено» там, где измерено.

    Строка вершины, у которой время так и не нашлось, в карту НЕ попадает:
    отсутствие ключа и есть третий исход для НЕЁ ОДНОЙ, и вызывающий обязан
    различать «строки в карте нет» от «строка не тронута преемником».
    """
    rc, out, err = git(repo, "blame", "--porcelain", str(base_sha), "--",
                       str(rel))
    if rc != 0:
        return None, (f"ОБЛАСТИ НЕ ИЗМЕРЕНЫ: `git blame --porcelain "
                      f"{str(base_sha)[:9]} -- {rel}` rc={rc} "
                      f"{err.strip()[:120]!r}")
    times: dict = {}
    lines: dict = {}
    sha = None
    final = None
    for raw in out.splitlines():
        if raw.startswith("\t"):
            # Содержимое строки. Её номер уже объявлен заголовком выше, и
            # здесь нас интересует только то, что группа продолжается.
            if sha is not None and final is not None:
                lines[final] = (sha, times.get(sha))
                final += 1
            continue
        if raw.startswith("committer-time "):
            if sha is not None:
                try:
                    times[sha] = int(raw.split(None, 1)[1].strip())
                except (ValueError, IndexError):
                    # Время не разобрано — строки этого коммита останутся без
                    # времени, и это НЕ ноль: ключ в карту попадёт со
                    # значением None, а судящая функция назовёт его НЕ
                    # ИЗМЕРЕННЫМ.
                    times[sha] = None
            continue
        parts = raw.split()
        if len(parts) >= 3 and len(parts[0]) == 40 and parts[1].isdigit() \
                and parts[2].isdigit():
            sha, final = parts[0], int(parts[2])
    if not lines:
        return None, (f"ОБЛАСТИ НЕ ИЗМЕРЕНЫ: `git blame` ответил кодом 0, но ни "
                      f"одной строки вершины не назвал (вывод "
                      f"{out.strip()[:120]!r}) — пустой ответ выдавать за "
                      f"«преемник не приходил» нельзя")
    # ⚠️ ВТОРОГО ПРОХОДА «дозаполнить время у недатированных строк» здесь НЕТ, и
    # это СНЯТЫЙ ИЗБЫТОЧНЫЙ ГЕЙТ, а не забытая ветка. Блок метаданных стои́т в
    # формате ПЕРЕД первой содержательной строкой своего коммита, поэтому
    # `times[sha]` заполнен к моменту любой записи в `lines`, и проход не менял
    # бы НИ ОДНОГО значения. Избыточность ИЗМЕРЕНА мутацией M01 первого прогона
    # #1559: подмена первого присваивания на `(sha, None)` ВЫЖИЛА — второй
    # проход её чинил, то есть два места отвечали об одном, и снятие любого не
    # ловилось ничем (урок ADR-725). Выжившего записывают, а не выдумывают ему
    # сцену; здесь выжил ДУБЛЬ, и убран он.
    return lines, None


def edit_regions(base_text, tree_text, anchor=INSERT_ANCHOR):
    """Области правки дерева относительно вершины — ЯКОРЯМИ НА БАЗЕ.

    Возвращает перечень ``(первая, последняя, род)`` — диапазон строк ВЕРШИНЫ
    (1-based, обе границы включительно), который эта правка трогает, и род
    правки (``replace`` · ``delete`` · ``insert``).

    Сравниваются строки КАК ЕСТЬ, без выбрасывания пустых: ось строк (ADR-1371)
    пустые отбрасывает намеренно — множеству они не нужны, — а у ОБЛАСТИ пустая
    строка есть полноправный адрес, и выбросить её значило бы сдвинуть все
    якоря ниже по файлу.

    Чистая вставка (``i1 == i2``) якорится СОСЕДНИМИ строками базы: своей строки
    в базе у неё нет вовсе, и пустой диапазон отвечал бы ``untouched`` на любую
    вставку (см. шапку, «ЯКОРЬ ЧИСТОЙ ВСТАВКИ»).
    """
    base_lines = base_text.splitlines()
    tree_lines = tree_text.splitlines()
    out = []
    span = max(0, int(anchor))
    for tag, i1, i2, _j1, _j2 in difflib.SequenceMatcher(
            None, base_lines, tree_lines, autojunk=False).get_opcodes():
        if tag == "equal":
            continue
        if i1 == i2:
            lo = max(0, i1 - span)
            hi = min(len(base_lines), i2 + span)
            if lo >= hi:
                # Базе нечего предъявить: файл у вершины ПУСТ. Область
                # остаётся названной с нулевым якорем — судящая функция
                # объявит её нетронутой с НАЗВАННОЙ причиной, а не промолчит.
                out.append((0, 0, "insert"))
                continue
            out.append((lo + 1, hi, "insert"))
            continue
        out.append((i1 + 1, i2, "delete" if tag == "delete" else "replace"))
    return out


def region_touched(region, blame, when):
    """Приходил ли преемник в ЭТУ область: (True/False/None, причина).

    ``None`` — третий исход: ни одной строки области не удалось датировать.
    Нулём это не считается и «не приходил» этим не является.
    """
    first, last, _kind = region
    if first <= 0 or last <= 0:
        return False, ("якоря на базе НЕТ — у вершины файл пуст, и приходить "
                       "преемнику было некуда")
    dated = 0
    for num in range(first, last + 1):
        entry = blame.get(num)
        if entry is None or entry[1] is None:
            continue
        dated += 1
        if entry[1] > when:
            return True, f"строку {num} произвёл {entry[0][:9]} ПОСЛЕ объявления"
    if dated == 0:
        return None, (f"строки {first}–{last} вершины НЕ ДАТИРОВАНЫ — `git "
                      f"blame` не назвал для них времени коммита")
    return False, (f"ни одна из {dated} датированн(ой/ых) строк(и) {first}–"
                   f"{last} не моложе объявления")


def _regions_for_pair(tree, rel, repo, base_sha, *, git=_git):
    """Области пары «дерево + путь» ЛИБО терминальный ответ о ней.

    Возвращает ``(род, причина, подробности)`` для терминального состояния и
    ``(None, None, перечень областей)``, когда судить ещё есть что. Вынесено
    отдельной дверью ровно затем, чтобы результат можно было КЭШИРОВАТЬ парой:
    всё, что здесь измеряется, от момента объявления НЕ зависит (см. комментарий
    у кэша в :func:`hunk_verdict`).
    """
    try:
        tree_text = (Path(tree) / rel).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        return HUNK_UNMEASURED, (f"ОБЛАСТИ НЕ ИЗМЕРЕНЫ: файл дерева не прочитан "
                                 f"({type(exc).__name__}: {exc})"), {}
    # СУЩЕСТВОВАНИЕ пути у вершины спрашивается КОДОМ ВОЗВРАТА `cat-file -e`, а
    # не выводом `git show` (урок ADR-1112 п. 4 / ADR-1220 п. 6): «пути у
    # вершины НЕТ» — ЗАМЕР, и склеить его с «git отказал» значило бы выдать
    # измеренное состояние за неизмеримость.
    rc_exists, _, _ = git(repo, "cat-file", "-e", f"{base_sha}:{rel}")
    if rc_exists != 0:
        return HUNK_UNTOUCHED, (f"ЗАМЕР: пути нет у вершины {str(base_sha)[:9]} "
                                f"вовсе — областей базы, в которые преемник мог "
                                f"бы прийти, не существует ни одной; поднимать "
                                f"есть ЧТО, и это весь файл"), {
            "regions": 1, "untouched": 1, "covered": 0, "at_tip": False}
    rc, base_text, err = git(repo, "show", f"{base_sha}:{rel}")
    if rc != 0:
        return HUNK_UNMEASURED, (f"ОБЛАСТИ НЕ ИЗМЕРЕНЫ: путь у вершины ЕСТЬ, но "
                                 f"`git show {str(base_sha)[:9]}:{rel}` rc={rc} "
                                 f"{err.strip()[:120]!r}"), {}
    regions = edit_regions(base_text, tree_text)
    if not regions:
        return HUNK_NONE, (f"ЗАМЕР: дерево совпадает с вершиной "
                           f"{str(base_sha)[:9]} построчно — областей правки "
                           f"нет, судить нечего"), {
            "regions": 0, "untouched": 0, "covered": 0, "at_tip": True}
    return None, None, regions


def hunk_verdict(tree, rel, repo, base_sha, announced_at, *, git=_git,
                 blame_cache=None, regions_cache=None, clock=None):
    """ПРИХОДИЛ ЛИ ПРЕЕМНИК В ТЕ ЖЕ ОБЛАСТИ: (род, причина, подробности).

    Единственная дверь этого вопроса. Своей копии у шага 0a нет — разойдись
    она с прибором, они отвечали бы разное об одном дереве.

    Пять исходов, и они РАЗЛИЧИМЫ (инв. #17):

    * ``HUNK_OUT_OF_SCOPE`` — путь АБСОЛЮТНЫЙ: он называет чужое дерево.
    * ``HUNK_UNMEASURED`` — момент объявления не разобран · база не названа sha
      · байты дерева не прочитаны · `git blame` не ответил · область не
      датирована ни одной строкой (claim не доказан).
    * ``HUNK_NONE`` — областей правки НЕТ: дерево совпадает с вершиной по
      строкам. **ЗАМЕР**, а не «ось не спросили».
    * ``HUNK_COVERED`` — в КАЖДУЮ область преемник приходил после объявления.
      Род находку НЕ СНИМАЕТ (см. шапку), но меняет первое действие.
    * ``HUNK_UNTOUCHED`` — есть область, куда преемник не приходил ни разу.
      Находку УСИЛИВАЕТ, и сами области НАЗВАНЫ.
    """
    text = str(rel)
    if text.startswith("/"):
        return HUNK_OUT_OF_SCOPE, ("путь АБСОЛЮТНЫЙ — он называет дерево, а не "
                                   "путь внутри репозитория: областей базы "
                                   "этой осью о нём не спрашивают"), {}
    if not base_sha:
        return HUNK_UNMEASURED, ("ОБЛАСТИ НЕ ИЗМЕРЕНЫ: базовая вершина не "
                                 "названа sha — читать историю по ИМЕНИ ссылки "
                                 "эта дверь не станет (ADR-362)"), {}
    if clock is None:
        try:
            clock = _import_announcement_clock()
        except Exception as exc:                                    # noqa: BLE001
            return HUNK_UNMEASURED, (f"ОБЛАСТИ НЕ ИЗМЕРЕНЫ: дверь разбора "
                                     f"момента объявления не ввезена "
                                     f"({type(exc).__name__}: {exc}) — своей "
                                     f"копии этого правила ось не держит"), {}
    stamp = clock(announced_at)
    if stamp is None:
        return HUNK_UNMEASURED, (f"ОБЛАСТИ НЕ ИЗМЕРЕНЫ: момент объявления не "
                                 f"разобран ({announced_at!r})"), {}
    when = stamp.timestamp()
    # ⚠️ ОБЛАСТИ кэшируются ПАРОЙ «дерево + путь», а РОД — НИКОГДА. Области
    # зависят от (дерево, путь, вершина) и НЕ зависят от момента объявления; род
    # зависит ещё и от момента, и подставить его из чужой записи значило бы
    # ответить о ЧУЖОМ моменте (дословно дисциплина кэша ADR-1370). Цена этого
    # разделения ИЗМЕРЕНА: один и тот же путь объявляют десятки сессий, и без
    # кэша пары шаг 0a пересчитывал бы `git show` плюс разбор областей на КАЖДОЕ
    # объявление — замер 31.12 на живом прогоне: 127 пар «сессия × путь» при
    # шести путях находок.
    pair_key = (str(tree), text)
    cached = regions_cache.get(pair_key) if regions_cache is not None else None
    if cached is None:
        cached = _regions_for_pair(tree, text, repo, base_sha, git=git)
        if regions_cache is not None:
            regions_cache[pair_key] = cached
    terminal_kind, terminal_why, regions_or_detail = cached
    if terminal_kind is not None:
        # У пары измерен ТЕРМИНАЛЬНЫЙ ответ, не зависящий от момента объявления
        # (байты дерева не прочитаны · пути у вершины нет · `git show` отказал ·
        # областей правки нет вовсе). Он остаётся верным для любого момента, и
        # повторять его замер незачем.
        return terminal_kind, terminal_why, dict(regions_or_detail)
    regions = regions_or_detail
    if blame_cache is not None and text in blame_cache:
        blame, why = blame_cache[text]
    else:
        blame, why = blame_times(repo, base_sha, text, git=git)
        if blame_cache is not None:
            blame_cache[text] = (blame, why)
    if why:
        return HUNK_UNMEASURED, why, {"regions": len(regions)}
    covered, untouched, undated = [], [], []
    for region in regions:
        verdict, reason = region_touched(region, blame, when)
        row = {"first": region[0], "last": region[1], "kind": region[2],
               "why": reason}
        if verdict is None:
            undated.append(row)
        elif verdict:
            covered.append(row)
        else:
            untouched.append(row)
    by_kind = {k: sum(1 for r in untouched if r["kind"] == k)
               for k in ("insert", "replace", "delete")}
    detail = {"regions": len(regions), "covered": len(covered),
              "untouched": len(untouched), "undated": len(undated),
              "at_tip": True, "untouched_by_kind": by_kind,
              "untouched_sample": [f"{r['kind']} {r['first']}–{r['last']}"
                                   for r in untouched[:REGIONS_NAMED]]}
    if untouched:
        named = ", ".join(detail["untouched_sample"])
        more = (f" … и ещё {len(untouched) - REGIONS_NAMED}"
                if len(untouched) > REGIONS_NAMED else "")
        undated_tail = (f"; НЕ ДАТИРОВАНО областей {len(undated)} — нулём это не "
                        f"считается" if undated else "")
        return HUNK_UNTOUCHED, (
            f"{len(untouched)} из {len(regions)} област(и/ей) правки преемник "
            f"НЕ ТРОГАЛ после объявления (ВСТАВКА {by_kind['insert']} · ЗАМЕНА "
            f"{by_kind['replace']} · ИЗЪЯТИЕ {by_kind['delete']}; строки вершины "
            f"{named}{more}) — смотреть надо ИХ, а не файл целиком; «потеряна ли "
            f"РАБОТА» ось не решает: ИЗЪЯТИЕ есть признак ОТСТАВШЕЙ копии (род "
            f"`behind` шага 0a отвечает об этом сам), а нетронутой областью "
            f"бывает и правка пробелов{undated_tail}"), detail
    if undated:
        return HUNK_UNMEASURED, (
            f"ОБЛАСТИ НЕ ИЗМЕРЕНЫ: из {len(regions)} област(и/ей) правки "
            f"{len(undated)} не датирован(а/ы) ни одной строкой вершины — "
            f"«преемник приходил во все» этим замером НЕ ДОКАЗАНО "
            f"({undated[0]['why']})"), detail
    return HUNK_COVERED, (
        f"во ВСЕ {len(regions)} област(ь/и/ей) правки преемник приходил ПОСЛЕ "
        f"объявления — та же работа на базе уже переписана чужой рукой, и "
        f"подъём целиком её бы ОТКАТИЛ; «доставлена ли РАБОТА» ось не решает: "
        f"совпадение участка есть совпадение АДРЕСА, а не смысла "
        f"({covered[0]['why']})"), detail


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


def census(entries, repo, base_sha, *, step0a, root, git=_git, clock=None):
    """Перепись по журналу объявлений: род у каждой пары «дерево + путь».

    Предмет этой оси — ПАРА, а не путь: один путь объявляют десятки деревьев, и
    области правки у каждого СВОИ. Кэш хранит ответ `blame` о ПУТИ (он не
    зависит ни от дерева, ни от момента объявления), а не род.

    **ДЕРЕВО и ПУТЬ спрашиваются ЕДИНСТВЕННЫМИ дверями шага 0a** —
    ``declaring_tree`` и ``resolve_rel``. Своей копии разбора тут нет ни одной
    строки по той же причине, что у ADR-1371: журнал хранит АБСОЛЮТНЫЙ путь,
    отдельного поля «дерево» у записи нет, и выводить корень отрезанием
    префикса значило бы завести второе правило того же тождества (урок ADR-1329
    п. 4). Отказ любой из двух дверей — ``HUNK_OUT_OF_SCOPE`` с НАЗВАННОЙ
    причиной, а не молчаливый пропуск.
    """
    counts = {k: 0 for k in (HUNK_COVERED, HUNK_UNTOUCHED, HUNK_NONE,
                             HUNK_OUT_OF_SCOPE, HUNK_UNMEASURED)}
    unsoftened, unmeasured, covered, out_of_scope = [], [], [], []
    blame_cache: dict = {}
    seen_pairs = set()
    for entry in entries:
        files = entry.get("files") or []
        if not isinstance(files, (list, tuple)):
            continue
        for declared in files:
            text = str(declared)
            # ⚠️ ПОРЯДОК — часть меры, дословно как у ADR-1371: `resolve_rel`
            # спрашивается ПЕРВЫМ, и при его отказе второй двери вопрос НЕ
            # задаётся вовсе. Журнал несёт записи, где оболочка не расщепила
            # список, и `declaring_tree` на такой строке поднимает
            # `OSError: File name too long`, роняя весь прогон. Обёртка ловит
            # ЛЮБОЕ исключение обеих дверей по той же причине: отказ ОС —
            # третий исход с названной причиной, а не смерть прибора.
            try:
                rel, rel_why = step0a.resolve_rel(text, root)
                tree, tree_why = (step0a.declaring_tree(text, root)
                                  if rel is not None else (None, None))
            except Exception as exc:                                # noqa: BLE001
                counts[HUNK_OUT_OF_SCOPE] += 1
                out_of_scope.append({
                    "declared": text[:200],
                    "why": (f"двери шага 0a не разобрали объявленную строку "
                            f"({type(exc).__name__}: {str(exc)[:120]})")})
                continue
            if rel is None or tree is None:
                counts[HUNK_OUT_OF_SCOPE] += 1
                out_of_scope.append({"declared": text[:200],
                                     "why": rel_why or tree_why})
                continue
            if (tree, rel) in seen_pairs:
                continue
            seen_pairs.add((tree, rel))
            kind, why, detail = hunk_verdict(
                tree, rel, repo, base_sha, entry.get("ts"), git=git,
                blame_cache=blame_cache, clock=clock)
            counts[kind] = counts.get(kind, 0) + 1
            row = {"tree": tree, "path": rel, "session": entry.get("session"),
                   "ts": entry.get("ts"), "kind": kind, "why": why,
                   "detail": detail}
            if kind in UNSOFTENED_KINDS:
                unsoftened.append(row)
            elif kind == HUNK_UNMEASURED:
                unmeasured.append(row)
            elif kind == HUNK_COVERED:
                covered.append(row)
    return {"counts": counts, "unsoftened": unsoftened,
            "unmeasured": unmeasured, "covered": covered,
            "out_of_scope": out_of_scope, "pairs": len(seen_pairs),
            "base_sha": str(base_sha) if base_sha else None}


def _render(report, whence, source_why=None):
    out = [f"охват: {whence}"]
    if report.get("base_sha"):
        out.append(f"база: {report['base_sha'][:9]} (вершина СПРОШЕНА У СЕРВЕРА, "
                   f"`git fetch` не зван)")
    if source_why:
        out.append(f"клон истории: {source_why}")
    counts = report["counts"]
    total = sum(counts.values())
    scope = total - counts.get(HUNK_OUT_OF_SCOPE, 0)
    out.append(f"пар «дерево + путь»: {total} · вне охвата (дерево либо путь не "
               f"разрешились дверями шага 0a): {counts.get(HUNK_OUT_OF_SCOPE, 0)}"
               f" · поверхность: {scope}")

    def share(n):
        return f"{n / scope:.1%}" if scope else "—"

    out.append(f"  областей правки НЕТ вовсе: {counts.get(HUNK_NONE, 0)} "
               f"({share(counts.get(HUNK_NONE, 0))}) — ЗАМЕР, судить нечего")
    out.append(f"  ПРЕЕМНИК ПРИХОДИЛ ВО ВСЕ области: "
               f"{counts.get(HUNK_COVERED, 0)} "
               f"({share(counts.get(HUNK_COVERED, 0))}) — находку НЕ снимает, "
               f"меняет ПЕРВОЕ ДЕЙСТВИЕ: смотреть diff, а не поднимать файл")
    out.append(f"  ось НЕ СМЯГЧАЕТ — ОБЛАСТЬ БЕЗ ПРЕЕМНИКА: "
               f"{counts.get(HUNK_UNTOUCHED, 0)} "
               f"({share(counts.get(HUNK_UNTOUCHED, 0))}) — в этот участок "
               f"после объявления не приходил никто; «потеряна ли РАБОТА» ось "
               f"не решает (нетронутой бывает и правка пробелов)")
    out.append(f"  НЕ ИЗМЕРЕНО: {counts.get(HUNK_UNMEASURED, 0)} "
               f"({share(counts.get(HUNK_UNMEASURED, 0))}) — нулём не считается")
    for row in report["unsoftened"][:20]:
        out.append(f"    [{row['kind']}] {row['tree']} :: {row['path']} · "
                   f"{row['session']}")
        out.append(f"       {row['why']}")
    if len(report["unsoftened"]) > 20:
        out.append(f"    … и ещё {len(report['unsoftened']) - 20} пар(ы), "
                   f"которых ось НЕ СМЯГЧАЕТ (`--json`, ключ `unsoftened`)")
    for row in report["unmeasured"][:5]:
        out.append(f"    [НЕ ИЗМЕРЕНО] {row['tree']} :: {row['path']}: "
                   f"{row['why']}")
    if len(report["unmeasured"]) > 5:
        out.append(f"    … и ещё {len(report['unmeasured']) - 5} «не измерено» "
                   f"(`--json`, ключ `unmeasured`)")
    out.append("— прибор только ЧИТАЕТ: ни деревьев, ни карточек, ни data/, ни "
               "risk-логики он не трогает; `git fetch` не зван ни разу —")
    return "\n".join(out)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        description="ОБЛАСТЬ ПРАВКИ против СТРОКИ — ось, которой у шага 0a не "
                    "было: приходил ли преемник в ТОТ ЖЕ участок файла")
    ap.add_argument("--log", default=None,
                    help="журнал объявлений; охват — ВХОД, не константа")
    ap.add_argument("--data-dir", default=None,
                    help="каталог data/, откуда брать журнал по умолчанию")
    ap.add_argument("--repo-root", default=None,
                    help="дерево, у которого спрашивается история; по умолчанию "
                         "дерево ЗАПУЩЕННОГО прибора (ВЫБОР ПЕЧАТАЕТСЯ)")
    ap.add_argument("--branch", default="main")
    ap.add_argument("--last", type=int, default=None,
                    help="судить только последние N объявлений")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)

    root = Path(args.repo_root) if args.repo_root else ROOT
    if args.log:
        log_path, whence = Path(args.log), f"журнал назван входом --log: {args.log}"
    elif args.data_dir:
        log_path = Path(args.data_dir) / "session_changes.jsonl"
        whence = f"журнал из --data-dir: {log_path}"
    else:
        log_path = root / DEFAULT_LOG_REL
        whence = f"УМОЛЧАНИЕ: журнал дерева прибора {log_path}"

    entries, bad, why = read_declarations(log_path)
    if why:
        print(f"охват: {whence}")
        print(f"НЕ ИЗМЕРЕНО: {why}")
        return 2
    if args.last is not None:
        entries = entries[-args.last:]
    if bad:
        whence += f" (битых строк {bad} — они НЕ судятся и нулём не считаются)"

    base_sha, tip_why = origin_tip_sha(root, args.branch)
    if tip_why:
        print(f"охват: {whence}")
        print(f"НЕ ИЗМЕРЕНО: {tip_why}")
        return 2

    try:
        step0a = _import_step_0a()
    except Exception as exc:                                        # noqa: BLE001
        print(f"охват: {whence}")
        print(f"НЕ ИЗМЕРЕНО: двери шага 0a не ввезены "
              f"({type(exc).__name__}: {exc}) — своей копии ни у выбора клона, "
              f"ни у разбора объявления этот прибор не держит")
        return 2
    source = step0a.blob_history_source(str(root), base_sha)
    if source.get("state") != "measured":
        print(f"охват: {whence}")
        print(f"НЕ ИЗМЕРЕНО: {source.get('reason')}")
        return 2
    repo = source["repo"]
    source_why = f"ОТВЕЧАЕТ {repo} (полный клон, база в нём есть)"

    report = census(entries, repo, base_sha, step0a=step0a, root=str(root))
    report["log"] = str(log_path)
    report["repo"] = repo
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print(_render(report, whence, source_why))

    #: Перечень старше «не измерено»: он ИЗМЕРЕННЫЙ факт, и спрятать его за
    #: кодом «не измерено» значило бы потерять его у читателя `$?`. Код 1 здесь
    #: НЕ значит «дефект»: он значит «есть дерево с областью, куда преемник не
    #: приходил» — ровно тот перечень, ради которого прибор и зовут.
    if report["unsoftened"]:
        return 1
    if report["counts"].get(HUNK_UNMEASURED):
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

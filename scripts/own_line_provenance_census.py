#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""СВОЯ СТРОКА И ПЕРЕПИСАННАЯ СТРОКА — РАЗНЫЕ УТВЕРЖДЕНИЯ.

ЗАЧЕМ. Ось «своё несёт» шага 0a (`check_undelivered_work.difference_direction`)
отвечает на вопрос «есть ли в дереве текст, которого база не видела» РАЗНОСТЬЮ
МНОЖЕСТВ непустых строк: ``own = tree_lines - base_lines`` у ВЕРШИНЫ базы. Это
верный ответ на СВОЙ вопрос и неверный на нужный: в ``own`` попадает строка,
которую база **видела и ПЕРЕПИСАЛА**. Для читателя разница несущая — у
переписанной строки подъём есть РЕГРЕССИЯ, а не восстановление.

АВАРИЯ, ради которой прибор написан (карточка
`inbox-shag-0a-zovet-svoimi-stroki-kotorye-orig`, замеры циклов #1556/#1557).
Шаг 0a пятый цикл подряд открывал цикл приказом «ПОДНЯТЬ N путей мёртвых
сессий», и находкой оказывалась СТУХШАЯ КОПИЯ: дерево `/private/tmp/c1552d`
объявлено несущим «23 свои строки» у `scripts/tree_index_cost_census.py`, и
все 23 — ДОПЕРЕПИСОЧНЫЕ редакции тех же выражений, вытесненные правками
ADR-1367/1368, при недостаче **599** строк базы. Подъём такого файла стёр бы с
`main` работу четырёх циклов.

ПОЧЕМУ СОСЕДНИЕ ОСИ ЭТОГО НЕ СКАЗАЛИ — и каждая молчала ВЕРНО:

=============================  ===========================================
ось                            почему мимо
=============================  ===========================================
``origin_blob_history``        спрашивает БЛОБ ЦЕЛИКОМ: «старая ревизия
                               ПЛЮС своя правка» ей невидима по построению —
                               хеша такого содержимого в истории нет
``difference_direction``       считает МНОЖЕСТВА строк у ВЕРШИНЫ: о том,
                               что база эту строку когда-то несла, вершина
                               не знает ничего
``continuation_verdict``       (ADR-1370) отвечает «тронула ли база путь
                               ПОСЛЕ объявления» — про ПУТЬ, а не про
                               СТРОКУ, и сама говорит, что находку не снимает
``base_card_state``            карточка объявления — СТОЯЧИЙ приказ
                               владельца, терминальной не станет никогда
=============================  ===========================================

**СПОСОБ, ПРЕДЛОЖЕННЫЙ КАРТОЧКОЙ, ОПРОВЕРГНУТ ЗАМЕРОМ #1557 — и потому здесь
его нет.** Карточка (п. 2) предлагала спросить у ГРАФА: «содержит ли
`origin/main` вершину дерева» (`git merge-base --is-ancestor`). Замер по 40
живым регистрациям `git worktree list`: вершина ЕСТЬ предок `origin/main` у
**39**, не предок у **1**. Иначе и быть не могло — дерево создаётся ОТ вершины
origin, а пуш идёт прямо в origin через API. Мера, отвечающая «да» в 39
случаях из 40, класс НЕ РАЗЛИЧАЕТ, а вынос находки по ней был бы fail-OPEN:
из перечня «ПОДНЯТЬ» ушли бы 39 деревьев из 40 ВМЕСТЕ с теми, чья работа
действительно потеряна.

ЧТО СПРАШИВАЕТ ЭТОТ ПРИБОР. Про КАЖДУЮ «свою» строку дерева — **встречалась ли
она в ИСТОРИИ ЭТОГО ПУТИ на базе**, а не присутствует ли она у ВЕРШИНЫ. Это и
есть происхождение строки: встречалась ⇒ строка ПЕРЕПИСАНА (база её видела и
сменила), не встречалась ни разу ⇒ строка НОВАЯ, и такого текста базе взять
неоткуда.

**МОНОТОННОСТЬ ОШИБКИ — несущая половина этой меры.** Непрочитанный блоб может
только УКОРОТИТЬ объединение исторических строк, то есть сделать строку
«новой», а находку — СИЛЬНЕЕ. Поэтому вердикт ``rewritten`` («новых строк
НОЛЬ») остаётся ДОКАЗАННЫМ и при непрочитанных блобах: прочитанного
подмножества УЖЕ хватило. А вердикт ``novel`` при непрочитанных блобах
доказанным НЕ является и выдаётся как ``unmeasured`` с названной причиной —
иначе «не измерено» стало бы неотличимо от «измерено» (инв. #17).

⚠️ **ЧЕГО ЭТА ОСЬ НЕ ДОКАЗЫВАЕТ, И ПОЭТОМУ НАХОДКУ ОНА НЕ СНИМАЕТ — ошибается
она в ОБЕ стороны, и ОБЕ ИЗМЕРЕНЫ.** Единица «строка» мала для одной ошибки и
велика для другой:

* ``rewritten`` НЕ значит «работа доставлена». Множество строк СЛЕПО К ПОРЯДКУ
  и к КРАТНОСТИ (тот же класс, что у ADR-1222): работа, состоящая из
  ПЕРЕСТАНОВКИ уже существовавших строк — перенос функции, смена порядка
  проверок, — целиком уйдёт в ``rewritten``. Снять находку по этому роду было
  бы ровно тем fail-OPEN, который опровергнут у графового способа.
* ``novel`` НЕ значит «работа потеряна». Строку, которую ПРЕЕМНИК
  ПЕРЕФОРМУЛИРОВАЛ, ось тоже зовёт новой. Замер #1558, подтверждён вручную:
  `/private/tmp/c1553after` несёт `poisoned: bool = False) -> tuple:`, у
  вершины стои́т `poisoned: bool = False, limit=None,` — понятие на базе ЕСТЬ,
  а СТРОКИ такой не было ни разу.

Поэтому оба рода — ПРИОРИТЕТ, а не вердикт о работе: находка остаётся находкой,
числа НАЗВАНЫ, и первое действие читателя меняется с «поднять файл» на «смотреть
diff, зная, сколько своих строк база уже видела». **Следующая единица НАЗВАНА и
НЕ СДЕЛАНА: не строка, а ОБЛАСТЬ правки (hunk) — тронул ли преемник тот же
участок файла.** Она закрывает обе ошибки сразу и стои́т обхода diff'ов, а не
объединения строк.

ОХВАТ — ВХОД, а не константа (урок ADR-1219): `--log` / `--data-dir` называют
журнал объявлений, `--repo-root` — дерево, у которого спрашивается история.
Умолчание ПЕЧАТАЕТСЯ.

ВЕРШИНА СПРАШИВАЕТСЯ У СЕРВЕРА (`git ls-remote`, урок ADR-1112 п. 4), дальше
читается НЕИЗМЕНЯЕМЫЙ sha; `git fetch` ЗАПРЕЩЁН — он сдвинул бы
`refs/remotes/origin/<ветка>` под соседними дверями того же прогона.
СПОСОБНОСТЬ клона отвечать об истории и САМА история спрашиваются
ЕДИНСТВЕННЫМИ дверями шага 0a (`blob_history_source`, `origin_blob_history`):
своей копии ни у той, ни у другой здесь нет — разойдись они, прибор и шаг 0a
отвечали бы разное об одном пути.

СОДЕРЖИМОЕ ИСТОРИЧЕСКИХ БЛОБОВ читается ПАКЕТНЫМИ зовами `git cat-file --batch`
(по :data:`HISTORY_BATCH` блобов), а не зовом на блоб: у пути истории бывают
сотни версий, и N процессов на один вопрос — ровно та цена, из-за которой
ADR-1332 вывела `docs/decisions/*.md` из умолчания гейта. Дробление на пачки
нужно не ради памяти, а ради РАННЕЙ ОСТАНОВКИ: как только объединение покрыло
«свои» строки, остаток не читается вовсе (цена ИЗМЕРЕНА — у карточки приказа
1008 версий стоя́т 30,94 с).

КОДЫ ВОЗВРАТА: 0 — ЗАМЕР НУЛЯ (ни одного дерева с НОВЫМИ строками) · 1 —
предмет НАЗВАН (есть дерево с новыми строками) · 2 — НЕ ИЗМЕРЕНО с названной
причиной.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

#: Умолчание журнала объявлений. ВХОД его перекрывает, и выбор ПЕЧАТАЕТСЯ.
DEFAULT_LOG_REL = Path("data") / "session_changes.jsonl"

#: Рода ответа. Пять, и «не знаю» среди них РОВНО ОДИН; остальные четыре —
#: ИЗМЕРЕННЫЕ состояния, включая измеренный ноль (`no_own`: своих строк нет
#: вовсе — это ответ, а не «нечем спросить»).
PROV_REWRITTEN = "rewritten"      # все свои строки база КОГДА-ТО несла
PROV_NOVEL = "novel"              # есть строка, которой в истории пути НЕ БЫЛО
PROV_NO_OWN = "no_own"            # своих строк нет — осью не судится
PROV_OUT_OF_SCOPE = "out_of_scope"  # путь АБСОЛЮТНЫЙ либо дерева нет
PROV_UNMEASURED = "unmeasured"    # ответа НЕТ, и причина НАЗВАНА

#: Рода, у которых ось находку шага 0a НЕ СМЯГЧАЕТ: в дереве есть строка,
#: которой база не видела НИ РАЗУ. Это и есть перечень, ради которого прибор
#: зовут — такой путь поднимать ЕСТЬ ЧТО.
UNSOFTENED_KINDS = (PROV_NOVEL,)

#: Сколько новых строк называется поимённо в одной находке. Остальные — числом:
#: дерево с настоящей работой несёт их сотнями, и строка на каждую превратила бы
#: находку в нечитаемую простыню (урок #367).
NOVEL_LINES_NAMED = 5

#: Длина, до которой урезается НАЗВАННАЯ строка. Строка исходника бывает длиной
#: в абзац, и печатать её целиком значило бы повторить дефект веса карточки.
NOVEL_LINE_CLIP = 120


def _git(cwd, *args: str, stdin: str | None = None, binary: bool = False):
    """Единственная дверь к git этого прибора — инъектируемая целиком.

    Возвращает (код, stdout, stderr). Исключение НЕ поднимается: «git не
    ответил» обязано дойти до читателя как НЕ ИЗМЕРЕНО, а не как падение.

    ``stdin`` нужен ОДНОМУ зову — `cat-file --batch`, который принимает список
    блобов потоком. Отдельной двери у него нет НАМЕРЕННО: две двери к git в
    одном приборе разошлись бы в обработке кода возврата.

    ``binary`` — тот же зов, но stdout НЕ декодируется. Нужен он ровно там же:
    заголовок `cat-file --batch` объявляет размер тела в **БАЙТАХ**, и резать по
    нему декодированную строку — ошибка, которая на кириллице уводит разбор уже
    со второго блоба (замер #1558: прочитан 1 блоб из 25, а 24 объявлены
    непрочитанными). stderr остаётся текстом: его читает только человек.
    """
    try:
        proc = subprocess.run(
            ["git", "-C", str(cwd), *args], capture_output=True,
            text=not binary,
            input=(stdin.encode("utf-8") if (binary and stdin is not None)
                   else stdin))
    except Exception as exc:                                        # noqa: BLE001
        return 128, (b"" if binary else ""), f"{type(exc).__name__}: {exc}"
    err = proc.stderr
    if binary and isinstance(err, bytes):
        err = err.decode("utf-8", "replace")
    return proc.returncode, proc.stdout, err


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


#: Сколько блобов читается ОДНИМ пакетным зовом. Дробление нужно не ради
#: памяти, а ради РАННЕЙ ОСТАНОВКИ (``needed`` ниже): цена ИЗМЕРЕНА — у
#: `docs/STATE.md` 1563 версии читаются 9,95 с, у карточки приказа 1008 версий —
#: **30,94 с**, и в шаге 0a таких путей десятки. Пачка крупнее экономит процессы,
#: мельче — чаще даёт шанс остановиться; 64 выбрано как середина и НАЗВАНО, а не
#: подобрано.
HISTORY_BATCH = 64


def historical_lines(repo, blobs, git=_git, needed=None, batch=HISTORY_BATCH):
    """Объединение непустых строк названных блобов: (строки, непрочитано).

    Читается ПАКЕТНЫМИ зовами `git cat-file --batch` (по :data:`HISTORY_BATCH`
    блобов на зов), а не зовом на блоб: у пути истории бывают сотни версий, и
    процесс на каждую — та самая цена, из-за которой ADR-1332 вывела
    `docs/decisions/*.md` из умолчания гейта.

    ``needed`` — набор строк, ради которых историю и спрашивают. Как только
    объединение их ПОКРЫЛО, чтение ОСТАНАВЛИВАЕТСЯ, а непрочитанный остаток
    честно считается непрочитанным. Это не оптимизация «на глаз», а прямое
    следствие монотонности (шапка модуля): вердикт «новых строк НОЛЬ» доказан
    прочитанным подмножеством, и дочитывать остаток незачем. Замер #1558 на
    живом шаге 0a: без ранней остановки первый же прогон шёл **свыше 9 минут**
    против 95 с до оси.

    ``непрочитано`` — сколько блобов из названных не дошло до объединения
    (ранняя остановка · git отказал · блоб неизвестен · байты не декодируются).
    Нулём это не считается: читатель обязан знать, что объединение НЕПОЛНО,
    даже когда вердикт от этого не меняется.

    Порядок чтения — ПО ВОЗРАСТАНИЮ sha, то есть ПРОИЗВОЛЬНЫЙ, и это сказано
    вслух: истории дверь `origin_blob_history` отдаёт МНОЖЕСТВО, хронологии в
    нём нет. Сортировка нужна лишь затем, чтобы прогон был воспроизводим.
    """
    # ⚠️ Раннего возврата «перечень пуст» здесь НЕТ, и это СНЯТЫЙ ИЗБЫТОЧНЫЙ
    # ГЕЙТ, а не забытая ветка: после дробления на пачки пустой перечень даёт
    # пустой `range`, то есть НИ ОДНОГО зова git и ту же пару `(set(), 0)`.
    # Равенство ИЗМЕРЕНО мутацией M05 прогона #1558 — она ВЫЖИЛА, и выжившего
    # эквивалентного мутанта записывают, а не выдумывают ему сцену.
    want = sorted(str(b).strip() for b in (blobs or ()) if str(b).strip())
    lines: set[str] = set()
    unread, done = 0, 0
    for start in range(0, len(want), max(1, int(batch))):
        if needed is not None and not (needed - lines):
            break                       # покрытие доказано — остаток не нужен
        chunk = want[start:start + max(1, int(batch))]
        done += len(chunk)
        try:
            rc, out, _ = git(repo, "cat-file", "--batch",
                             stdin="\n".join(chunk) + "\n", binary=True)
        except TypeError:
            # Дверь не умеет задать этот вопрос (подставной `git` объявлен как
            # `(cwd, *args)`). Это НЕ «истории нет» и НЕ падение прибора:
            # контракт двери един на оба модуля, а его нарушение есть
            # НЕ ИЗМЕРЕНО с причиной.
            unread += len(chunk)
            continue
        if rc != 0:
            # Ни одна версия пачки не прочитана. Это НЕ «истории нет»:
            # объединение неполно по неизмеримости, и вызывающий обязан
            # различить два случая по второму элементу пары.
            unread += len(chunk)
            continue
        if not isinstance(out, bytes):
            # Инъектированная дверь отдала текст там, где размер объявлен в
            # БАЙТАХ. Резать текст по байтовому размеру нельзя (та самая ошибка
            # #1558), и выдумывать кодировку — тоже: это НЕ ИЗМЕРЕНО целиком.
            unread += len(chunk)
            continue
        pos = 0
        for _ in chunk:
            nl = out.find(b"\n", pos)
            if nl < 0:
                unread += 1
                break
            header = out[pos:nl]
            pos = nl + 1
            parts = header.split()
            # `cat-file --batch` на неизвестный объект печатает «<имя> missing» —
            # у такой строки нет ни типа, ни размера, и тела за ней не следует.
            if len(parts) < 3 or not parts[2].isdigit():
                unread += 1
                continue
            size = int(parts[2])
            body = out[pos:pos + size]
            pos += size + 1                               # тело + перевод строки
            try:
                text = body.decode("utf-8")
            except UnicodeDecodeError:
                unread += 1
                continue
            for ln in text.splitlines():
                if ln.strip():
                    lines.add(ln)
    return lines, unread + (len(want) - done)


def own_lines(tree_text, base_text):
    """«Свои» строки — ТОЙ ЖЕ разностью множеств, что у шага 0a.

    Своей копии правила тут нет намеренно: предмет этой оси — ровно тот набор,
    который шаг 0a зовёт «своим», и считать его иначе значило бы судить ДРУГОЕ
    множество, а потом говорить о находке шага 0a.
    """
    tree_set = {ln for ln in tree_text.splitlines() if ln.strip()}
    base_set = {ln for ln in base_text.splitlines() if ln.strip()}
    return tree_set - base_set


def provenance_verdict(tree, rel, repo, base_sha, *, git=_git, history=None,
                       hist_cache=None):
    """ПРОИСХОЖДЕНИЕ «своих» строк дерева: (род, причина, подробности).

    Единственная дверь этого вопроса. Своей копии у шага 0a нет — разойдись
    она с прибором, они отвечали бы разное об одном дереве.

    ``history`` — ввезённая :func:`check_undelivered_work.origin_blob_history`
    (перечень версий пути). Не передана ⇒ ``PROV_UNMEASURED``: своего обхода
    истории у этой двери нет ни одной строки.

    Пять исходов, и они РАЗЛИЧИМЫ (инв. #17):

    * ``PROV_OUT_OF_SCOPE`` — путь АБСОЛЮТНЫЙ: он называет чужое дерево.
    * ``PROV_UNMEASURED`` — байты не прочитаны · база не названа sha · история
      не ввезена либо клон отвечать не способен · объединение НЕПОЛНО, а новые
      строки нашлись (claim не доказан).
    * ``PROV_NO_OWN`` — своих строк НОЛЬ. **ЗАМЕР**: судить осью нечего, и это
      не то же самое, что «ось не спросили».
    * ``PROV_REWRITTEN`` — своих строк N, новых НОЛЬ: база видела КАЖДУЮ. Род
      находку НЕ СНИМАЕТ (см. шапку), но меняет первое действие читателя.
    * ``PROV_NOVEL`` — есть строка, которой в истории пути не было НИ РАЗУ.
      Находку УСИЛИВАЕТ: такого текста базе взять неоткуда.
    """
    text = str(rel)
    if text.startswith("/"):
        return PROV_OUT_OF_SCOPE, ("путь АБСОЛЮТНЫЙ — он называет дерево, а не "
                                   "путь внутри репозитория: историю базы этой "
                                   "осью о нём не спрашивают"), {}
    if not base_sha:
        return PROV_UNMEASURED, ("ПРОВЕНАНС НЕ ИЗМЕРЕН: базовая вершина не "
                                 "названа sha — читать историю по ИМЕНИ ссылки "
                                 "эта дверь не станет (ADR-362)"), {}
    if history is None:
        return PROV_UNMEASURED, ("ПРОВЕНАНС НЕ ИЗМЕРЕН: дверь истории пути не "
                                 "ввезена — своего обхода истории у этой оси "
                                 "нет ни одной строки"), {}
    try:
        tree_text = (Path(tree) / text).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        return PROV_UNMEASURED, (f"ПРОВЕНАНС НЕ ИЗМЕРЕН: файл дерева не прочитан "
                                 f"({type(exc).__name__}: {exc})"), {}
    # СУЩЕСТВОВАНИЕ пути у вершины спрашивается КОДОМ ВОЗВРАТА `cat-file -e`, а
    # не выводом `git show` (урок ADR-1112 п. 4 / ADR-1220 п. 6): «пути у
    # вершины НЕТ» — ЗАМЕР, и склеить его с «git отказал» значило бы выдать
    # измеренное состояние за неизмеримость. Замер #1558: 2 из 53 пар
    # поверхности попали в «не измерено» ровно этой склейкой, будучи НОВЫМИ
    # путями, у которых своим является КАЖДАЯ строка.
    rc_exists, _, _ = git(repo, "cat-file", "-e", f"{base_sha}:{text}")
    if rc_exists != 0:
        base_text, at_tip = "", False
    else:
        at_tip = True
        rc, base_text, err = git(repo, "show", f"{base_sha}:{text}")
        if rc != 0:
            return PROV_UNMEASURED, (f"ПРОВЕНАНС НЕ ИЗМЕРЕН: путь у вершины "
                                     f"ЕСТЬ, но `git show "
                                     f"{str(base_sha)[:9]}:{text}` rc={rc} "
                                     f"{err.strip()[:120]!r}"), {}
    own = own_lines(tree_text, base_text)
    if not own:
        return PROV_NO_OWN, (f"ЗАМЕР: своих строк сверх {str(base_sha)[:9]} "
                             f"НОЛЬ — провенанс судить нечего"), {
            "own": 0, "at_tip": at_tip}
    # ⚠️ ЧАСТИЧНОЕ объединение НЕ ВПРАВЕ отвечать о ЧУЖИХ своих строках. Ранняя
    # остановка (`needed=own`) оставляет часть истории непрочитанной, и строка,
    # которой в этом огрызке нет, могла лежать в остатке. Переиспользуется
    # кэш, только если он ПОЛНЫЙ (`unread == 0`) либо уже ПОКРЫВАЕТ набор этого
    # дерева; иначе история спрашивается заново — под НОВЫЙ `needed`. Без этого
    # правила ускорение рождало бы ЛОЖНЫЕ `novel` у второго дерева того же пути.
    cached = hist_cache.get(text) if hist_cache is not None else None
    if cached is not None and cached[0] is not None and (
            cached[1] == 0 or not (own - cached[0])):
        blobs, unread = cached
    else:
        blobs = history(text)
        if blobs is None:
            unread = None
        else:
            seen, unread = historical_lines(repo, blobs, git=git, needed=own)
            blobs = seen
        if hist_cache is not None:
            # Условия «не затирать ПОЛНОЕ объединение частичным» здесь НЕТ, и
            # это СНЯТЫЙ ИЗБЫТОЧНЫЙ ГЕЙТ: полный кэш (`unread == 0`) всегда
            # уходит в ветку переиспользования выше, значит до записи дело не
            # доходит НИ ОДНИМ путём. Недостижимость ИЗМЕРЕНА мутацией M39
            # прогона #1558 — она ВЫЖИЛА.
            hist_cache[text] = (blobs, unread)
    if blobs is None:
        return PROV_UNMEASURED, (f"ПРОВЕНАНС НЕ ИЗМЕРЕН: история пути {text} не "
                                 f"прочитана — клон ответить об этой базе не "
                                 f"способен либо git отказал"), {"own": len(own)}
    novel = sorted(own - blobs)
    detail = {"own": len(own), "novel": len(novel), "unread_blobs": unread,
              "historical_lines": len(blobs), "at_tip": at_tip,
              "novel_sample": [ln.strip()[:NOVEL_LINE_CLIP]
                               for ln in novel[:NOVEL_LINES_NAMED]]}
    if not novel:
        # ДОКАЗАНО и при непрочитанных блобах: объединение может только расти,
        # а прочитанного подмножества УЖЕ хватило на все свои строки.
        tail = (f" (блобов НЕ ПРОЧИТАНО {unread} — вердикт от этого не меняется: "
                f"объединение может только РАСТИ, а его уже хватило)"
                if unread else "")
        return PROV_REWRITTEN, (f"все {len(own)} сво(я/и/их) строк(а/и) дерева "
                                f"база КОГДА-ТО несла — это ПЕРЕПИСАННЫЙ текст, "
                                f"а не новый; подъём файла целиком был бы "
                                f"РЕГРЕССИЕЙ{tail}"), detail
    if unread:
        return PROV_UNMEASURED, (f"ПРОВЕНАНС НЕ ИЗМЕРЕН: новыми выглядят "
                                 f"{len(novel)} из {len(own)} своих строк, но "
                                 f"{unread} блоб(ов) истории НЕ ПРОЧИТАНО — "
                                 f"объединение НЕПОЛНО, и «новая» этим замером "
                                 f"не доказана"), detail
    named = "; ".join(repr(ln) for ln in detail["novel_sample"])
    more = (f" … и ещё {len(novel) - NOVEL_LINES_NAMED}"
            if len(novel) > NOVEL_LINES_NAMED else "")
    return PROV_NOVEL, (f"{len(novel)} из {len(own)} своих строк база НЕ ВИДЕЛА "
                        f"НИ РАЗУ за всю историю пути ({len(blobs)} строк в "
                        f"объединении {text}) — этого ТЕКСТА ей взять неоткуда; "
                        f"«потеряна ли РАБОТА» ось не решает: строку, которую "
                        f"преемник ПЕРЕФОРМУЛИРОВАЛ, она тоже зовёт новой: "
                        f"{named}{more}"), detail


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


def census(entries, repo, base_sha, *, history, step0a, root, git=_git):
    """Перепись по журналу объявлений: род у каждой пары «дерево + путь».

    Предмет этой оси — ПАРА, а не путь: один путь объявляют десятки деревьев, и
    своё у каждого СВОЁ. Кэш хранит объединение исторических строк ПУТИ (ответ
    git), а не род: род зависит ещё и от содержимого дерева.

    **ДЕРЕВО и ПУТЬ спрашиваются ЕДИНСТВЕННЫМИ дверями шага 0a** —
    ``declaring_tree`` и ``resolve_rel``. Своей копии разбора тут нет ни одной
    строки: журнал хранит АБСОЛЮТНЫЙ путь, отдельного поля «дерево» у записи не
    существует, и выводить корень отрезанием префикса значило бы завести второе
    правило того же тождества (урок ADR-1329 п. 4). Отказ любой из двух дверей —
    ``PROV_OUT_OF_SCOPE`` с НАЗВАННОЙ причиной, а не молчаливый пропуск.
    """
    counts = {k: 0 for k in (PROV_REWRITTEN, PROV_NOVEL, PROV_NO_OWN,
                             PROV_OUT_OF_SCOPE, PROV_UNMEASURED)}
    unsoftened, unmeasured, rewritten, out_of_scope = [], [], [], []
    hist_cache: dict = {}
    seen_pairs = set()
    for entry in entries:
        files = entry.get("files") or []
        if not isinstance(files, (list, tuple)):
            continue
        for declared in files:
            text = str(declared)
            # ⚠️ ПОРЯДОК — часть меры: `resolve_rel` спрашивается ПЕРВЫМ, и при
            # его отказе второй двери вопрос НЕ задаётся вовсе. Журнал несёт
            # записи, где оболочка не расщепила список, и «путь» в них — ДВА
            # десятка путей, склеенных пробелами; `declaring_tree` на такой
            # строке ПОДНИМАЕТ `OSError: File name too long` и роняет весь
            # прогон. Замер #1558: полная перепись умерла на `c1092` после
            # 20 минут работы — «не измерено» превратилось в падение, ровно то,
            # что инв. #17 запрещает. Обёртка ловит ЛЮБОЕ исключение обеих
            # дверей по той же причине: отказ ОС — третий исход с названной
            # причиной, а не смерть прибора.
            try:
                rel, rel_why = step0a.resolve_rel(text, root)
                tree, tree_why = (step0a.declaring_tree(text, root)
                                  if rel is not None else (None, None))
            except Exception as exc:                                # noqa: BLE001
                counts[PROV_OUT_OF_SCOPE] += 1
                out_of_scope.append({
                    "declared": text[:200],
                    "why": (f"двери шага 0a не разобрали объявленную строку "
                            f"({type(exc).__name__}: {str(exc)[:120]})")})
                continue
            if rel is None or tree is None:
                counts[PROV_OUT_OF_SCOPE] += 1
                out_of_scope.append({"declared": text[:200],
                                     "why": rel_why or tree_why})
                continue
            if (tree, rel) in seen_pairs:
                continue
            seen_pairs.add((tree, rel))
            kind, why, detail = provenance_verdict(
                tree, rel, repo, base_sha, git=git, history=history,
                hist_cache=hist_cache)
            counts[kind] = counts.get(kind, 0) + 1
            row = {"tree": tree, "path": rel, "session": entry.get("session"),
                   "ts": entry.get("ts"), "kind": kind, "why": why,
                   "detail": detail}
            if kind in UNSOFTENED_KINDS:
                unsoftened.append(row)
            elif kind == PROV_UNMEASURED:
                unmeasured.append(row)
            elif kind == PROV_REWRITTEN:
                rewritten.append(row)
    return {"counts": counts, "unsoftened": unsoftened,
            "unmeasured": unmeasured, "rewritten": rewritten,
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
    scope = total - counts.get(PROV_OUT_OF_SCOPE, 0)
    out.append(f"пар «дерево + путь»: {total} · вне охвата (дерево либо путь не "
               f"разрешились дверями шага 0a): {counts.get(PROV_OUT_OF_SCOPE, 0)} "
               f"· поверхность: {scope}")

    def share(n):
        return f"{n / scope:.1%}" if scope else "—"

    out.append(f"  своих строк НЕТ вовсе: {counts.get(PROV_NO_OWN, 0)} "
               f"({share(counts.get(PROV_NO_OWN, 0))}) — ЗАМЕР, судить нечего")
    out.append(f"  ПЕРЕПИСАНО (базе каждая своя строка знакома): "
               f"{counts.get(PROV_REWRITTEN, 0)} "
               f"({share(counts.get(PROV_REWRITTEN, 0))}) — находку НЕ снимает, "
               f"меняет ПЕРВОЕ ДЕЙСТВИЕ: смотреть diff, а не поднимать файл")
    out.append(f"  ось НЕ СМЯГЧАЕТ — НОВЫЕ СТРОКИ: {counts.get(PROV_NOVEL, 0)} "
               f"({share(counts.get(PROV_NOVEL, 0))}) — этого ТЕКСТА база не "
               f"видела; «потеряна ли РАБОТА» ось не решает (переформулировка "
               f"преемником читается так же)")
    out.append(f"  НЕ ИЗМЕРЕНО: {counts.get(PROV_UNMEASURED, 0)} "
               f"({share(counts.get(PROV_UNMEASURED, 0))}) — нулём не считается")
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
        description="НОВАЯ строка дерева против ПЕРЕПИСАННОЙ — ось провенанса, "
                    "которой у шага 0a не было")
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
              f"({type(exc).__name__}: {exc}) — своей копии ни у истории пути, "
              f"ни у выбора клона этот прибор не держит")
        return 2
    source = step0a.blob_history_source(str(root), base_sha)
    if source.get("state") != "measured":
        print(f"охват: {whence}")
        print(f"НЕ ИЗМЕРЕНО: {source.get('reason')}")
        return 2
    repo = source["repo"]
    source_why = f"ОТВЕЧАЕТ {repo} (полный клон, база в нём есть)"

    def history(rel):
        return step0a.origin_blob_history(repo, base_sha, rel, source=source)

    report = census(entries, repo, base_sha, history=history, step0a=step0a,
                    root=str(root))
    report["log"] = str(log_path)
    report["repo"] = repo
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print(_render(report, whence, source_why))

    #: Перечень старше «не измерено»: он ИЗМЕРЕННЫЙ факт, и спрятать его за
    #: кодом «не измерено» значило бы потерять его у читателя `$?`. Код 1 здесь
    #: НЕ значит «дефект»: он значит «есть дерево с НОВЫМИ строками» — ровно тот
    #: перечень, ради которого прибор и зовут.
    if report["unsoftened"]:
        return 1
    if report["counts"].get(PROV_UNMEASURED):
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

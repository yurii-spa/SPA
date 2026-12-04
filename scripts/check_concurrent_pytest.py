#!/usr/bin/env python3
"""scripts/check_concurrent_pytest.py — automates a manual pre-run ritual.

**Two different hazards, documented separately in the journal, conflated in
practice.**

1. **Same working tree, multiple pytest processes** — confirmed DATA
   CORRUPTION (cycle #352, 23.08): three runs in one tree wrote over each
   other's ``data/``. Any acceptance number from such a run is worthless.
   ``pkill -f "<tree-path>"`` does NOT catch these — the tree path lives in
   the process's ``cwd``, not its command line (``python3 -m pytest
   spa_core/tests/ …`` never mentions the tree). Identify by ``lsof -d cwd``.

   **«Сколько прогонов в дереве» — вопрос ДВУХ осей, и опознание идёт по
   ТОКЕНАМ argv** (`classify_command`, ADR-1186). Подстрока `"pytest" in
   command` опознанием НЕ является: argv обёртки оркестратора несёт весь
   промпт протокола, который ЦИТИРУЕТ предписанную команду прогона, и 04.12
   проверка объявила столкновением СОБСТВЕННУЮ обёртку цикла при НУЛЕ
   настоящих прогонов. Исходов опознания три (`PYTEST_RUN` / `WORD_ONLY` /
   `UNRECOGNISED`), и второй печатается своей секцией, а не отсеивается молча.
   Столкновение считается по ЧИСЛУ прогонов в дереве: **≥2 — находка всегда**
   (они портят `data/` друг другу, и своё родство этого не меняет), ровно
   один и он СВОЙ — чисто, ровно один и он ЧУЖОЙ — находка.

2. **A run whose requester is dead** — the session that ordered the run died,
   its ``pytest`` did not: the process reparents to ``init`` (``ppid == 1``)
   and keeps burning a core for hours on a result **nobody will ever read**.
   Measured six times in the 24h of 27–28.08 (cycles #398, #401 ×2, #408,
   #415 ×2, #417); the #417 one had spent 64 minutes of CPU. They starve the
   living: cycle #406 could not finish its own acceptance run because two
   such corpses held the machine.

   ``ppid == 1`` **alone does not mean orphaned** — that is the trap this
   check has to avoid, because every backgrounded run (``nohup … &``) also
   reparents to ``init`` the moment its shell exits, and those runs are very
   much awaited. The requester is therefore measured, not guessed: the tree
   the process sits in is looked up in the announce log
   (``data/session_changes.jsonl``) and the announcing session's durable
   process is probed with the same code step 0a uses. Dead ⇒ ORPHAN. Alive ⇒
   ATTENDED. No announcement, or no durable process declared ⇒ **UNMEASURED**,
   which is not "orphan" — an unnamed requester is not a dead one, and this
   check will not send anyone to kill a process on a guess.

   **Known limit, named rather than papered over:** the tree→session link is
   only readable when the session announced ABSOLUTE paths
   (``/tmp/spa_c416/spa_core/x.py``). ``worktree_of`` refuses to infer a root
   from a relative path — guessing there would be a measurement in name only.
   A session that announced relative paths therefore gets UNMEASURED, not
   ORPHAN. Measured live on the real log at the moment of writing: the corpse
   of cycle #416 (``pid 27998``, ``/tmp/spa_c416``, 64 min of CPU) is named
   ORPHAN with its dead requester ``cycle-14573``; two other dead trees come
   back UNMEASURED because nobody announced them in absolute form.

3. **Different working trees, concurrent full runs** — NOT always harmful.
   Measured BOTH ways: cycle #347 ran two full suites (own tree + a pinned
   control) at once and both finished in ~22 min, same as running one alone.
   Cycle #377 ran two full suites at once and both starved to ~7 tests per
   10 minutes at the 93% mark. The difference is not understood; a hard lock
   here would sometimes throw away real parallelism for no reason, so this
   stays advisory.

This script is a READ-ONLY pre-flight check: it never kills a process, never
blocks a run, and never writes anything. It answers "what pytest processes
are running right now, and do any of them share MY cwd" so a human (or an
autonomous session) can decide before trusting a run's result.

CLI::
    python3 scripts/check_concurrent_pytest.py            # check own cwd
    python3 scripts/check_concurrent_pytest.py --json
    python3 scripts/check_concurrent_pytest.py --cwd /path/to/tree

Exit codes: 0 = clear (no same-cwd collision, no confirmed orphan); 1 =
same-cwd collision found (hazard #1 — treat any prior/concurrent run in this
tree as untrustworthy); 2 = could not enumerate processes (fail-CLOSED: treat
as "unmeasured", not "clear"); 3 = no collision, but at least one CONFIRMED
orphaned run is burning a core (hazard #2). Collision outranks orphan: 1 is
about the trustworthiness of YOUR number, 3 only about the machine.

Why an orphan gets its own code instead of a printed line: exit 0 means
"clear", and a machine-starving corpse is not clear. A finding that only ever
appears in prose is a finding whose reader is optional — which is how this
class survived six recurrences in a day.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import os
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path


#: Три исхода вопроса «этот прогон ещё кому-то нужен?». Второй и третий
#: разделены намеренно: «заказчик мёртв» и «заказчика не назвали» — не одно и
#: то же, и на догадке никого убивать нельзя.
ORPHAN = "orphan"
ATTENDED = "attended"
UNMEASURED = "unmeasured"

#: Родитель осиротевшего процесса на macOS — launchd. Признак НЕОБХОДИМЫЙ и
#: заведомо НЕ достаточный: любой `nohup … &` получает ppid=1, как только его
#: оболочка завершилась, и такие прогоны ждут.
INIT_PPID = 1

#: Три исхода вопроса «а это вообще прогон pytest?». Третий существует потому,
#: что «argv не разобрался» и «это не pytest» — РАЗНЫЕ утверждения (инв. #17), и
#: подставить первое вторым значило бы ответить «чисто» там, где не измерено
#: ничего.
PYTEST_RUN = "pytest_run"
WORD_ONLY = "word_only"
UNRECOGNISED = "unrecognised"

#: Флаги интерпретатора, берущие значение ОТДЕЛЬНЫМ токеном. Без них
#: `python3 -X faulthandler -m pytest` читался бы как «запускает скрипт
#: faulthandler» — то есть настоящий прогон терялся бы, а это fail-OPEN.
_PY_VALUE_FLAGS = frozenset({"-W", "-X", "--check-hash-based-pycs"})

#: Имена, под которыми pytest сам является argv[0].
_PYTEST_ARGV0 = frozenset({"pytest", "py.test"})


def classify_command(command: str) -> tuple[str, str]:
    """«Это процесс pytest?» — по ТОКЕНАМ argv, а не по подстроке всей строки.

    Предмет (замер 2026-12-04, цикл #1339, живой хост). Опознание стояло на
    `if "pytest" not in command`, и argv обёртки оркестратора
    (`claude_run_with_timeout.py … -- claude -p <ВЕСЬ ПРОМПТ ПРОТОКОЛА>`) несёт
    слово `pytest` в ТЕКСТЕ промпта — на символе 3780 из 10996. Настоящих
    прогонов на машине не было НИ ОДНОГО (`pgrep -f '-m pytest'` → 0), а сторож
    печатал «🛑 СТОЛКНОВЕНИЕ: ещё 2 pytest в ТОМ ЖЕ дереве», предлагал
    `kill -TERM` на СОБСТВЕННУЮ обёртку цикла и велел не верить числу приёмки.
    Это тот же класс, что § «ЛИЧНОСТЬ ПРОЦЕССА» и § ОКНО МУТАЦИОННОГО ПРИБОРА
    п. 6 в `.claude/rules/deployment.md`: вопрос задан ТЕКСТОВОМУ ФОРМАТУ, а не
    миру, — только здесь он ошибается не в «мёртв», а в «есть прогон».

    Карточка `inbox-storozh-parallelnyh-progonov-krichit-sto` назвала эту
    причину второй из двух ещё 30.08; замер 04.12 нашёл случай ХУЖЕ записанного
    в ней: там слово лежало в argv оболочки, КОТОРАЯ прогон запускала, здесь —
    в прозе, и прогона нет вовсе.

    Оболочка (`/bin/zsh -c '… python3 -m pytest …'`) процессом pytest НЕ
    является и получает `WORD_ONLY`: её дочерний настоящий pytest стоит в `ps`
    отдельной строкой и опознаётся сам.
    """
    tokens = command.split()
    if not tokens:
        return UNRECOGNISED, "командная строка пуста — опознать нечем"

    i = 0
    if os.path.basename(tokens[0]) == "env":
        # `env VAR=value python3 -m pytest …` — перепрыгнуть присваивания.
        i = 1
        while i < len(tokens) and ("=" in tokens[i] or tokens[i].startswith("-")):
            i += 1
        if i >= len(tokens):
            return UNRECOGNISED, "`env` без команды — опознать нечем"

    head = os.path.basename(tokens[i])
    if head in _PYTEST_ARGV0:
        return PYTEST_RUN, f"argv[0] = `{head}`"
    if not head.startswith("python"):
        return WORD_ONLY, (f"argv[0] = `{head}` — ни `pytest`, ни интерпретатор "
                           f"Python: слово лежит в АРГУМЕНТЕ, а не в имени "
                           f"исполняемого")

    j = i + 1
    while j < len(tokens):
        tok = tokens[j]
        if tok == "-m":
            nxt = tokens[j + 1] if j + 1 < len(tokens) else None
            if nxt == "pytest":
                return PYTEST_RUN, "`-m pytest` в списке флагов интерпретатора"
            return WORD_ONLY, (f"интерпретатор запускает модуль `{nxt or '—'}`, "
                               f"а не `pytest`")
        if tok.startswith("-m") and len(tok) > 2:
            mod = tok[2:]
            if mod == "pytest":
                return PYTEST_RUN, "`-mpytest` (слитная форма) в флагах интерпретатора"
            return WORD_ONLY, f"интерпретатор запускает модуль `{mod}`, а не `pytest`"
        if tok == "-c":
            return WORD_ONLY, ("интерпретатор исполняет `-c «строку»` — модуль "
                               "`pytest` не запускается")
        if tok in _PY_VALUE_FLAGS:
            j += 2
            continue
        if tok.startswith("-"):
            j += 1
            continue
        return WORD_ONLY, (f"первый неопциональный токен — `{os.path.basename(tok)}`: "
                           f"интерпретатор запускает СКРИПТ, а не модуль `pytest`")
    return WORD_ONLY, ("у интерпретатора нет ни `-m pytest`, ни скрипта — "
                       "прогоном pytest не является")


def process_ppid_map() -> dict[int, int] | None:
    """pid → ppid для ВСЕХ процессов. ``None`` = не измерено.

    Отдельным зовом, а не внутри `list_pytest_processes`: родство считается по
    ПОЛНОМУ дереву процессов, а тот зов отдаёт только кандидатов.
    """
    raw = _run(["ps", "-ax", "-o", "pid=,ppid="])
    if raw is None:
        return None
    out: dict[int, int] = {}
    for line in raw.splitlines():
        parts = line.split()
        if len(parts) < 2:
            continue
        try:
            out[int(parts[0])] = int(parts[1])
        except ValueError:
            continue
    return out or None


def process_family(pid_to_ppid: dict[int, int] | None,
                   self_pid: int) -> tuple[set[int], str | None]:
    """Своё дерево процессов: предки и потомки ``self_pid`` (вместе с ним).

    Зачем: обёртка и её дочерний pytest — ОДИН прогон, а не два (замер цикла
    #426: `78862` родной сын `78860`). Исключался же РОВНО свой pid, поэтому
    любой штатный фоновый прогон опознавался как «ещё 2 pytest в том же дереве».

    СОСЕДИ в родство НЕ входят намеренно: прогон, запущенный моим же родителем
    отдельной ветвью, — чужой прогон, и ошибаться здесь надо в сторону находки.

    ``None`` вместо карты — тоже измерение: родство сводится к одному своему
    pid, и причина НАЗЫВАЕТСЯ (инв. #17), а не выдаётся за «родни нет».
    """
    if pid_to_ppid is None:
        return {self_pid}, ("карта pid→ppid не прочитана — родство НЕ ИЗМЕРЕНО, "
                            "своим считается только собственный pid")
    family = {self_pid}
    note = None

    cur = self_pid
    seen = {cur}
    while True:
        parent = pid_to_ppid.get(cur)
        if parent is None:
            if cur not in (INIT_PPID, 0):
                note = (f"цепь предков обрывается на pid{cur}: его родителя `ps` "
                        f"не назвал — родство НЕПОЛНОЕ")
            break
        if parent <= 0 or parent in seen:
            break
        family.add(parent)
        seen.add(parent)
        cur = parent

    children: dict[int, list[int]] = {}
    for pid, ppid in pid_to_ppid.items():
        children.setdefault(ppid, []).append(pid)
    stack = [self_pid]
    while stack:
        pid = stack.pop()
        for kid in children.get(pid, ()):
            if kid not in family:
                family.add(kid)
                stack.append(kid)
    return family, note


_SIBLING = Path(__file__).resolve().parent / "check_undelivered_work.py"
_SIBLING_MOD = ...


def _owner_probe():
    """Сосед `check_undelivered_work` или None — загружается один раз.

    Он владеет разбором `ps`/`lstart`, чтением журнала объявлений и ответом на
    «жив ли долгоживущий процесс сессии». Своя копия этих ответов была бы тем
    самым близнецом, которого проект уже ловил: одну копию чинят, вторая лежит.
    None (файла нет / импорт сломан) — тоже измерение: вердикт станет
    UNMEASURED, а не «сирот нет»."""
    global _SIBLING_MOD
    if _SIBLING_MOD is ...:
        try:
            spec = importlib.util.spec_from_file_location("_ccp_owner", _SIBLING)
            if spec is None or spec.loader is None:
                _SIBLING_MOD = None
            else:
                mod = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(mod)
                _SIBLING_MOD = mod
        except (OSError, ImportError, SyntaxError, AttributeError, ValueError, TypeError):
            _SIBLING_MOD = None
    return _SIBLING_MOD


@dataclass
class PytestProc:
    pid: int
    lstart: str
    command: str
    cwd: str | None = None
    ppid: int | None = None
    orphan: str | None = None       # ORPHAN / ATTENDED / UNMEASURED
    orphan_why: str | None = None
    verdict: str | None = None      # READABLE / UNREADABLE / UNMEASURED
    verdict_why: str | None = None
    identity: str | None = None     # PYTEST_RUN / WORD_ONLY / UNRECOGNISED
    identity_why: str | None = None
    own: bool | None = None         # в СВОЁМ дереве процессов (None = не спрашивали)


def _run(cmd: list[str]) -> str | None:
    try:
        out = subprocess.run(cmd, capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.SubprocessError):
        return None
    if out.returncode != 0:
        return None
    return out.stdout


def scan_candidates(*, self_pid: int | None = None,
                    ps_output: str | None = None) -> list[PytestProc] | None:
    """ВСЕ процессы, чей argv несёт слово `pytest`, с ОПОЗНАНИЕМ у каждого.

    Один обход `ps` на оба вопроса — «какие прогоны идут» и «у кого слово есть,
    а прогона нет». ``None`` = не измерено.

    `ps_output` — ТАБЛИЦА ПРОЦЕССОВ ВХОДОМ, а не окружением. Та же дисциплина,
    что `now=` у судящих о свежести и `pid_alive=` у судящих о держателе
    (`.claude/rules/deployment.md`): сцена, которая судит о прогонах, обязана
    их ОБЪЯВЛЯТЬ, иначе вердикт зависит от того, что сегодня запущено на хосте.
    Умолчание ``None`` ⇒ спрашивается живой `ps` (боевой путь).
    """
    # `-ww`: предмет ADR-1032. GNU-`ps` без терминала режет строку по 80 колонок, а
    # здесь перед командой стоя́т ещё три колонки (≈37 знаков) — слово `pytest` у
    # настоящих прогонов этой машины стоит на колонках 596…8527 и обрезанием теряется
    # ЦЕЛИКОМ. Замер: вердикт двери (28279,) на полной строке против () на обрезанной,
    # то есть сторож параллельных прогонов СЛЕПНЕТ, и это fail-OPEN.
    raw = ps_output if ps_output is not None else _run(
        ["ps", "-ww", "-ax", "-o", "pid=,ppid=,lstart=,command="])
    if raw is None:
        return None
    procs = []
    for line in raw.splitlines():
        line = line.strip()
        if not line:
            continue
        parts = line.split(None, 2)
        if len(parts) < 3:
            continue
        try:
            pid = int(parts[0])
            ppid = int(parts[1])
        except ValueError:
            continue
        rest = parts[2]
        # lstart is a fixed-width ctime-style string (e.g. "Thu Aug 28 10:00:00 2026")
        # followed by the command — split on that convention: 5 tokens of lstart.
        rest_tokens = rest.split(None, 5)
        if len(rest_tokens) < 6:
            continue
        lstart = " ".join(rest_tokens[:5])
        command = rest_tokens[5]
        if "pytest" not in command:
            continue
        if self_pid is not None and pid == self_pid:
            continue
        if "check_concurrent_pytest" in command:
            continue  # never report ourselves or a sibling invocation of this tool
        # Подстрока выше — только ДЕШЁВЫЙ отсев кандидатов; опознание делает
        # дверь по токенам. До цикла #1339 подстрока БЫЛА опознанием, и этим
        # сторож объявлял столкновением собственную обёртку цикла.
        identity, identity_why = classify_command(command)
        procs.append(PytestProc(pid=pid, ppid=ppid, lstart=lstart, command=command,
                                identity=identity, identity_why=identity_why))
    return procs


def list_pytest_processes(*, self_pid: int | None = None,
                          keep: tuple[str, ...] = (PYTEST_RUN,),
                          ps_output: str | None = None,
                          ) -> list[PytestProc] | None:
    """Прогоны pytest, идущие на машине. ``None`` = не измерено.

    `keep` — какие исходы двери опознания оставить. Умолчание отдаёт только
    НАСТОЯЩИЕ прогоны.
    """
    procs = scan_candidates(self_pid=self_pid, ps_output=ps_output)
    if procs is None:
        return None
    return [p for p in procs if p.identity in keep]


def resolve_cwd(pid: int) -> str | None:
    """Resolve a process's working directory via lsof (cmdline path is unreliable —
    see pkill-by-path-misses-pytest: the tree path lives in cwd, not argv)."""
    raw = _run(["lsof", "-a", "-p", str(pid), "-d", "cwd", "-Fn"])
    if raw is None:
        return None
    for line in raw.splitlines():
        if line.startswith("n"):
            return line[1:]
    return None


#: Вердикт прогона ДОСТИЖИМ ли читателю. Ось отдельная от «кому он нужен».
READABLE = "READABLE"
UNREADABLE = "UNREADABLE"

#: Типы дескриптора, по которым достижимость вердикта отсюда НЕ решается.
#: Терминал и труба читаются процессом, которого мы не видим; объявить их
#: «прочитаемыми» значило бы выдать незнание за ответ, а «непрочитаемыми» —
#: послать сессию убивать живой прогон. Третий исход, а не догадка.
_OPAQUE_FD_TYPES = frozenset({"CHR", "PIPE", "FIFO", "unix", "IPv4", "IPv6", "SOCK"})


#: Поля, которые разбор ЧИТАЕТ, — и они же те, которые argv ЗАПРАШИВАЕТ.
#: Одна строка на оба употребления: порознь они расходились МОЛЧА, и дважды
#: (см. докстроку ниже). `f` стои́т ПЕРВЫМ, потому что по нему разбор НАЧИНАЕТ
#: запись: без него записей не будет ни одной, сколько бы строк lsof ни напечатал.
LSOF_FIELDS = "fntia"

#: Метки, по которым разбор ветвится. Сверяется с `LSOF_FIELDS` тестом: метка,
#: которую читают и не просят, — ровно тот дефект, что лечит ADR-896.
LSOF_PARSED_TAGS = ("f", "a", "t", "n", "i")


def _open_files(pid: int) -> list[dict] | None:
    """Все дескрипторы процесса как список записей lsof, либо None — не прочитано.

    **Поле доступа запрашивается ОТДЕЛЬНОЙ буквой `a`, и это не украшение.**
    Первая редакция звала `lsof -Ftni` и читала режим из номера дескриптора —
    а `-F` без `a` режим не печатает ВООБЩЕ (`f1`, не `f1u`). Режим выходил
    пустым у каждой записи, поэтому ни `READABLE`, ни `UNREADABLE` не могли
    возникнуть НИ ПРИ КАКИХ дескрипторах: вся ось молча вырождалась в «не
    измерено». Тесты этого не видели, потому что подсовывали готовые записи
    (`probe=`), то есть проверяли рассуждение, а не разбор. Нашлось живым
    замером на pytest, пишущем в FIFO. Отсюда же и требование ниже: у разбора
    обязан быть тест БЕЗ подмены, на настоящем `lsof` и настоящем процессе.

    **ВТОРОЙ РАЗ тот же класс, и на этот раз буквы `f` (ADR-896, заказ G891
    п. 2).** Argv был `-Ftnia` — то есть просил `t, n, i, a` и НЕ просил `f`, —
    а разбор НАЧИНАЕТ запись ровно по метке `f`. На macOS lsof печатает `f`
    независимо от списка (замер 02.11: вывод `-Ftnia` и `-Ffntia` совпадает
    ПОБАЙТНО, 24 строки, метки `a f i n p t`), поэтому локально всё работало и
    три теста настоящего `lsof` были зелены. На Linux lsof печатает ТОЛЬКО
    запрошенное, и улика из прогона 41388193352 (шард 11, ubuntu-latest) это
    назвала дословно:

        улика сырого lsof (ВТОРОЕ наблюдение): lsof -a -p 2402 -d 0-255 -Ftnia
        код возврата 0 · строк 65 · метки полей ['a', 'i', 'n', 'p', 't']
        первые строки: ['p2402', 'ar', 'tCHR', 'i5', 'n/dev/null', 'au']
        разбор ПЕРВОГО наблюдения: 0 записей, роды: ни одной

    `f` среди меток НЕТ, инструмент при этом жив и выходит нулём. Значит
    `verdict_readable` отвечал `unmeasured` ВСЕГДА на том самом хосте, где идёт
    CI, — ось была СЛЕПА там, где её и спрашивают (ADR-895 назвал последствие,
    не причину). Поэтому список полей теперь ОДИН объект (`LSOF_FIELDS`), и
    тест сверяет его с метками, по которым разбор ветвится: «читаем и не
    просим» перестало быть выразимым молча.
    """
    raw = _run(["lsof", "-a", "-p", str(pid), "-d", "0-255", "-F" + LSOF_FIELDS])
    if raw is None:
        return None
    out: list[dict] = []
    cur: dict | None = None
    for line in raw.splitlines():
        tag, value = line[:1], line[1:]
        if tag == "f":
            if cur is not None:
                out.append(cur)
            cur = {"fd": value.strip(), "mode": "", "type": None,
                   "path": None, "inode": None}
        elif cur is None:
            continue
        elif tag == "a":
            cur["mode"] = value.strip()
        elif tag == "t":
            cur["type"] = value
        elif tag == "n":
            cur["path"] = value
        elif tag == "i":
            try:
                cur["inode"] = int(value)
            except ValueError:
                cur["inode"] = None
    if cur is not None:
        out.append(cur)
    return out


def _alive_on_disk(rec: dict) -> bool:
    """Файл дескриптора всё ещё достижим ПО СВОЕМУ ПУТИ (а не только по имени)."""
    if rec.get("type") != "REG" or not rec.get("path"):
        return False
    try:
        st = os.stat(rec["path"])
    except OSError:
        return False
    # Сверка по ИМЕНИ была бы тем же дефектом, против которого написана проверка:
    # путь может пережить файл, если по нему создали новый.
    return rec.get("inode") is None or st.st_ino == rec["inode"]


def verdict_readable(pid: int, *, probe=None) -> tuple[str, str]:
    """(READABLE|UNREADABLE|UNMEASURED, чем измерено) для ОДНОГО процесса.

    **Вопрос другой, чем у** :func:`classify_orphan`, **и смешивать их нельзя.**
    Тот отвечает «нужен ли прогон кому-нибудь», этот — «достанется ли его ответ
    хоть кому-то».

    **Почему нельзя смотреть на дескриптор 1 (замер цикла #587).** В этом
    репозитории с ADR-360 живёт приём «`lsof -d 1` дал путь, `ls` — `No such
    file` ⇒ вердикт не прочитает никто». Приём НЕВЕРЕН, и неверен он ровно для
    pytest: при умолчательном `--capture=fd` pytest кладёт на дескриптор 1 свой
    буфер захвата — временный файл, отвязанный СРАЗУ после создания, — а
    настоящий stdout сохраняет дублем на другом дескрипторе. Контрольный опыт
    13.09: прогон, запущенный `> /tmp/probe_named.log`, показывает на fd 1
    отвязанный `…/T/tmpcr9inwe6`, а на fd 5 и 7 — живой `/tmp/probe_named.log`.
    То есть признак «fd 1 отвязан» истинен у ЛЮБОГО захватывающего pytest и о
    судьбе вердикта не говорит ничего. Замер по нему — верный ответ на свой
    вопрос, прочитанный как ответ на нужный.

    **Что меряется вместо этого.** Есть ли у процесса ХОТЬ ОДИН обычный файл,
    открытый на запись и достижимый по своему пути, помимо буферов захвата
    (их опознаём по общему inode с fd 1 и fd 2). Есть ⇒ ``READABLE``: писать
    вердикту есть куда, и после смерти сессии он останется на диске. Обычные
    файлы есть, но ВСЕ отвязаны ⇒ ``UNREADABLE``. Ни одного обычного файла
    (терминал, труба) ⇒ ``UNMEASURED`` с названной причиной.

    **Граница утверждения, названная вслух:** ``READABLE`` доказывает, что у
    прогона есть долговечная цель записи, но НЕ доказывает, что найденный файл
    и есть его stdout — снаружи процесса это не решается. Нужна уверенность —
    запускать прогон в ИМЕНОВАННЫЙ файл и знать его путь заранее.
    """
    recs = (probe or _open_files)(pid)
    if recs is None:
        return UNMEASURED, ("дескрипторы не прочитаны (lsof недоступен) — достижимость "
                            "вердикта не измерена")
    by_fd = {r["fd"]: r for r in recs}
    capture_inodes = {by_fd[f]["inode"] for f in ("1", "2")
                      if f in by_fd and by_fd[f].get("inode") is not None}

    regs = [r for r in recs if r.get("type") == "REG"]
    if not regs:
        kinds = sorted({r.get("type") or "?" for r in recs}) or ["?"]
        return UNMEASURED, (f"обычных файлов среди дескрипторов нет (только {', '.join(kinds)}) — "
                            f"читателя терминала или трубы отсюда не видно: это НЕ «прочитают» "
                            f"и НЕ «не прочитают»")

    durable = [r for r in regs
               if r["mode"] in ("w", "u", "W")
               and r.get("inode") not in capture_inodes
               and _alive_on_disk(r)]
    if durable:
        names = ", ".join(sorted({r["path"] for r in durable})[:3])
        return READABLE, (f"вердикту есть куда лечь: живой файл на запись — {names}. "
                          f"(Это НЕ доказывает, что он и есть stdout: снаружи процесса это "
                          f"не решается; дескриптор 1 у захватывающего pytest — его буфер)")

    unlinked = [r["path"] for r in regs if r.get("mode") in ("w", "u", "W")
                and not _alive_on_disk(r)]
    if unlinked:
        return UNREADABLE, (f"все обычные файлы на запись ОТВЯЗАНЫ ({len(unlinked)} шт., напр. "
                            f"{unlinked[0]}) — писать вердикту некуда, его не прочитает никто")
    return UNMEASURED, ("обычные файлы есть, но ни один не открыт на запись — куда ляжет "
                        "вердикт, отсюда не видно")


def _announce_log(owner):
    """Журнал объявлений ГЛАВНОГО рабочего дерева, либо None.

    Найдено живым прогоном (цикл #417), а не рассуждением: проверка идёт из
    одноразового worktree, `data/` в git не лежит, и путь «рядом с этим файлом»
    указывает на несуществующий файл. Тогда КАЖДЫЙ процесс получал вердикт
    «журнал не прочитан» — формально честный третий исход, практически
    бесполезный: сирота и живой прогон становились неотличимы.

    Резолв — тот же, что у `log_session_change` (`shared_log`): один ответ на
    вопрос «где общее состояние». Не разрешилось ⇒ None ⇒ UNMEASURED."""
    if owner is None:
        return None
    try:
        path, _err = owner.shared_log()
    except (OSError, AttributeError, ValueError, TypeError):
        return None
    return path


def classify_orphan(proc: PytestProc, *, owner=..., entries=None) -> tuple[str, str]:
    """(ORPHAN|ATTENDED|UNMEASURED, чем измерено) для ОДНОГО процесса.

    Порядок вопросов — от самого дешёвого отказа к самому дорогому измерению, и
    ни один шаг не имеет права ответить ORPHAN по умолчанию:

    1. ``ppid != 1`` ⇒ ATTENDED. Родитель жив — процесс кто-то держит.
    2. ``cwd`` не разрешён ⇒ UNMEASURED. Без дерева нет и заказчика.
    3. Дерево не объявлено в журнале ⇒ UNMEASURED. Отсутствие объявления —
       это про журнал, а не про жизнь сессии.
    4. Объявление есть: спрашиваем СОСЕДА (`durable_process_gone`), который
       отвечает True только на ИЗМЕРЕННОЕ исчезновение объявленного
       долгоживущего процесса. Его «не знаю» приходит сюда как UNMEASURED, а
       не как смерть."""
    if owner is ...:
        owner = _owner_probe()
    if proc.ppid is not None and proc.ppid != INIT_PPID:
        return ATTENDED, f"родитель жив (ppid={proc.ppid}) — процесс кто-то держит"
    if proc.ppid is None:
        return UNMEASURED, "ppid не прочитан"
    if not proc.cwd:
        return UNMEASURED, "дерево процесса не разрешено (lsof недоступен) — заказчика не найти"
    if owner is None:
        return UNMEASURED, "сосед check_undelivered_work не загрузился — живость сессии нечем мерить"

    tree = owner.tree_of_path(os.path.join(proc.cwd, "spa_core"))
    if not tree:
        tree = os.path.realpath(proc.cwd)
    if entries is None:
        log = _announce_log(owner)
        if log is None:
            return UNMEASURED, "журнал объявлений не найден (главное дерево не разрешено)"
        try:
            entries, _bad = owner.read_entries(log, None)
        except (OSError, ValueError, TypeError):
            return UNMEASURED, f"журнал объявлений не прочитан ({log})"

    mine = [e for e in (entries or ()) if owner.worktree_of(e) == tree]
    if not mine:
        return UNMEASURED, (f"дерево {tree} не объявлено в журнале — заказчик НЕ НАЗВАН; "
                            f"это не «мёртв», а «не измерено»")

    # НЕ «последняя запись», а последняя, НАЗВАВШАЯ долгоживущий процесс.
    # Найдено живым прогоном (#417): поверх собственного объявления с
    # `session_pid` сессия пишет короткие служебные записи (захват карточки), у
    # которых долгоживущего процесса нет по построению — `session` там pid
    # ОДНОКРАТНОЙ CLI-команды. Взяв просто последнюю, проверка теряла
    # единственное измеримое свидетельство и на живом прогоне отвечала «не
    # измерено». Ответ был честным и бесполезным: сирота и живой прогон
    # становились неотличимы, то есть проверка молчала ровно там, где нужна.
    latest = next((e for e in reversed(mine) if e.get("session_pid")), mine[-1])
    if owner.durable_process_gone(latest):
        return ORPHAN, (f"дерево {tree} объявила сессия `{latest.get('session')}`, её "
                        f"долгоживущий процесс pid{latest.get('session_pid')} ИЗМЕРЕННО "
                        f"завершился — результат этого прогона не прочитает никто")
    if latest.get("session_pid"):
        return ATTENDED, (f"дерево {tree} объявила сессия `{latest.get('session')}`, её "
                          f"процесс pid{latest.get('session_pid')} жив — прогона ЖДУТ")
    return UNMEASURED, (f"дерево {tree} объявлено сессией `{latest.get('session')}`, но "
                        f"долгоживущего процесса она не назвала — живость не измерима")


def scan_word_only(*, self_pid: int | None = None,
                   ps_output: str | None = None) -> list[PytestProc]:
    """Кандидаты, у которых СЛОВО `pytest` есть, а прогона нет.

    СВОЁ имя и СВОЙ обход, а не второй зов `list_pytest_processes` с другим
    `keep`: тот зов сцены подменяют, и второй вопрос, заданный через
    подменённую дверь, получил бы ответ о первом (а сцена с узкой подписью
    просто падала бы — замерено на трёх сценах `TestVerdictAxis…`). Одно
    имя — один объект, как `ADAPTER_REGISTRY`/`POLLED_ADAPTERS` в
    `.claude/rules/adapters.md`.
    """
    procs = scan_candidates(self_pid=self_pid, ps_output=ps_output)
    return [p for p in (procs or []) if p.identity in (WORD_ONLY, UNRECOGNISED)]


def check(target_cwd: str, *, self_pid: int | None = None,
          family: set[int] | None = None,
          named_only: list[PytestProc] | None = None,
          ps_output: str | None = None,
          cwd_of=None) -> dict:
    """Return a report dict. ``status`` is one of: clear / collision / unmeasured.

    `family` — СВОЁ дерево процессов ВХОДОМ, а не окружением. Та же дисциплина,
    что у `pid_alive=` в соседях (`.claude/rules/deployment.md`, § «ЛИЧНОСТЬ
    ПРОЦЕССА»): сцена, которая судит о родстве, обязана его ОБЪЯВЛЯТЬ, иначе
    вердикт зависит от того, какие номера сегодня занял хост. ``None`` ⇒
    родство МЕРИТСЯ (боевой путь).
    """
    target_cwd = os.path.realpath(target_cwd)
    cwd_of = cwd_of if cwd_of is not None else resolve_cwd
    # Таблица НЕ объявлена ⇒ зов идёт ровно в прежней форме. Иначе сцена,
    # подменившая эту дверь более узкой подписью, падала бы на новом
    # именованном аргументе — то есть правка краснила бы соседей не по предмету.
    procs = (list_pytest_processes(self_pid=self_pid) if ps_output is None
             else list_pytest_processes(self_pid=self_pid, ps_output=ps_output))
    if procs is None:
        return {"status": "unmeasured", "reason": "ps enumeration failed", "target_cwd": target_cwd}

    # Кандидаты, у которых слово есть, а прогона нет, — НАЗЫВАЮТСЯ. Отдельным
    # зовом, потому что `list_pytest_processes` выше мог быть подменён сценой.
    if named_only is None:
        named_only = scan_word_only(self_pid=self_pid, ps_output=ps_output)
    if family is None:
        family, family_note = process_family(process_ppid_map(),
                                             self_pid if self_pid is not None else os.getpid())
    else:
        family_note = None
    for p in procs:
        p.own = p.pid in family

    same_cwd = []
    other_cwd = []
    unresolved = []
    for p in procs:
        p.cwd = cwd_of(p.pid)
        if p.cwd is None:
            unresolved.append(p)
        elif os.path.realpath(p.cwd) == target_cwd:
            same_cwd.append(p)
        else:
            other_cwd.append(p)

    owner = _owner_probe()
    entries = None
    log = _announce_log(owner)
    if log is not None:
        try:
            entries, _bad = owner.read_entries(log, None)
        except (OSError, ValueError, TypeError):
            entries = None
    for p in procs:
        p.orphan, p.orphan_why = classify_orphan(p, owner=owner, entries=entries)
        # Вторая ось. Считается ВСЕГДА и для КАЖДОГО процесса, а не только для
        # сирот: прогон с живым заказчиком и удалённым логом — тоже работа в
        # пустоту, и спрашивать о нём только после того, как первая ось скажет
        # «сирота», значило бы сделать вторую ось следствием первой.
        p.verdict, p.verdict_why = verdict_readable(p.pid)

    # ── правило столкновения ────────────────────────────────────────────────
    # Опасность #1 — «в ОДНОМ дереве несколько pytest», а не «чужой pytest»:
    # они портят `data/` ДРУГ ДРУГУ. Поэтому ДВА и больше в целевом дереве —
    # столкновение ВСЕГДА, своё родство их не оправдывает (иначе сессия, сама
    # запустившая два прогона, получила бы «чисто» на подтверждённой порче —
    # fail-OPEN ровно в том классе, ради которого сторож написан).
    # ОДИН прогон и он МОЙ — не столкновение: своему прогону не с чем
    # сталкиваться, и ровно это требует критерий приёмки карточки.
    # ОДИН прогон и он ЧУЖОЙ — столкновение: начни я свой, их станет два.
    own_same = [p for p in same_cwd if p.own]
    if len(same_cwd) >= 2:
        status = "collision"
        collision_why = (f"в целевом дереве {len(same_cwd)} прогон(ов) pytest — они "
                         f"переписывают `data/` друг другу, и родство тут ничего "
                         f"не меняет")
    elif len(same_cwd) == 1 and not own_same:
        status = "collision"
        collision_why = ("в целевом дереве ЧУЖОЙ прогон pytest: начни свой — их "
                         "станет два")
    elif len(same_cwd) == 1:
        status = "clear"
        collision_why = (f"в целевом дереве ровно ОДИН прогон pytest, и он МОЙ "
                         f"(pid{same_cwd[0].pid} в своём дереве процессов) — "
                         f"сталкиваться не с чем")
    else:
        status = "clear"
        collision_why = "в целевом дереве прогонов pytest нет"

    # Нераспознанный argv В ЦЕЛЕВОМ дереве — это «не измерено», а не «чисто»:
    # неизвестно, прогон это или нет. В ЧУЖОМ дереве он на вопрос о МОЁМ числе
    # не влияет и остаётся названной строкой.
    unrecognised_here = []
    for p in named_only:
        if p.identity != UNRECOGNISED:
            continue
        p.cwd = cwd_of(p.pid)
        if p.cwd is not None and os.path.realpath(p.cwd) == target_cwd:
            unrecognised_here.append(p)
    if unrecognised_here and status == "clear":
        return {
            "status": "unmeasured",
            "reason": (f"{len(unrecognised_here)} процесс(ов) в целевом дереве "
                       f"несут слово `pytest`, но их argv не разобран — прогон "
                       f"это или нет, НЕ ИЗМЕРЕНО"),
            "target_cwd": target_cwd,
            "unrecognised": [vars(p) for p in unrecognised_here],
        }

    return {
        "status": status,
        "collision_why": collision_why,
        "family_note": family_note,
        "word_only": [vars(p) for p in named_only if p.identity == WORD_ONLY],
        "unrecognised": [vars(p) for p in named_only if p.identity == UNRECOGNISED],
        "target_cwd": target_cwd,
        "same_cwd": [vars(p) for p in same_cwd],
        "other_cwd": [vars(p) for p in other_cwd],
        "unresolved": [vars(p) for p in unresolved],
        # Отдельными списками, а не флагом на процессе: читатель, которому нужен
        # ответ «есть ли сироты», не должен фильтровать сам — фильтр на стороне
        # читателя и есть способ, которым находка становится необязательной.
        "orphans": [vars(p) for p in procs if p.orphan == ORPHAN],
        "orphan_unmeasured": [vars(p) for p in procs if p.orphan == UNMEASURED],
        # Своим списком, как и сироты: фильтр на стороне читателя и есть способ,
        # которым находка становится необязательной.
        "verdict_unreadable": [vars(p) for p in procs if p.verdict == UNREADABLE],
        "verdict_unmeasured": [vars(p) for p in procs if p.verdict == UNMEASURED],
    }


def _print_human(report: dict) -> None:
    status = report["status"]
    if status == "unmeasured":
        print(f"⚠️  НЕ ИЗМЕРЕНО: {report['reason']} — считать прогон непроверенным, не чистым.")
        return
    if status == "collision":
        print(f"🛑 СТОЛКНОВЕНИЕ: ещё {len(report['same_cwd'])} pytest в ТОМ ЖЕ дереве ({report['target_cwd']}):")
        for p in report["same_cwd"]:
            own = "СВОЙ" if p.get("own") else "чужой"
            print(f"   pid={p['pid']}  start={p['lstart']}  [{own}]  {p['command']}")
            if p.get("identity_why"):
                print(f"      опознан как прогон: {p['identity_why']}")
        print(f"   {report.get('collision_why') or ''}")
        print("   Любой прогон здесь сейчас переписывает data/ вместе с другим — числу верить нельзя.")
        print("   Опознан по lsof -d cwd (командная строка путь дерева не содержит).")
    else:
        print(f"✅ В своём дереве ({report['target_cwd']}): "
              f"{report.get('collision_why') or 'других pytest нет'}.")

    # Кандидаты, у которых СЛОВО есть, а прогона нет. Печатаются ВСЛУХ: до
    # цикла #1339 ровно они и были «столкновением», а молчаливый отсев сделал
    # бы ошибку двери опознания невидимой.
    word_only = report.get("word_only") or []
    if word_only:
        print(f"\n🔤 СЛОВО `pytest` ЕСТЬ, ПРОГОНА НЕТ: {len(word_only)} процесс(ов) — "
              f"это НЕ столкновение:")
        for p in word_only:
            cmd = p["command"]
            at = cmd.find("pytest")
            print(f"   pid={p['pid']}  {p['identity_why']}")
            print(f"      argv {len(cmd)} символов, слово на символе {at}: "
                  f"{cmd[:110]}…")

    unrec = report.get("unrecognised") or []
    if unrec:
        print(f"\n❔ ARGV НЕ РАЗОБРАН: {len(unrec)} процесс(ов) — прогон это или "
              f"нет, НЕ ИЗМЕРЕНО (не «чисто»):")
        for p in unrec:
            print(f"   pid={p['pid']}  cwd={p.get('cwd')}  — {p['identity_why']}")

    if report.get("family_note"):
        print(f"\n⚠️  родство процессов: {report['family_note']}")

    if report["other_cwd"]:
        print(f"\nℹ️  {len(report['other_cwd'])} pytest в ДРУГИХ деревьях (может замедлить, а может и нет — см. журнал):")
        for p in report["other_cwd"]:
            print(f"   pid={p['pid']}  start={p['lstart']}  cwd={p['cwd']}  {p['command']}")

    if report["unresolved"]:
        print(f"\n⚠️  {len(report['unresolved'])} pytest-процесс(ов) — cwd не разрешён (lsof недоступен для pid):")
        for p in report["unresolved"]:
            print(f"   pid={p['pid']}  start={p['lstart']}  {p['command']}")

    orphans = report.get("orphans") or []
    if orphans:
        print(f"\n🪦 ОСИРОТЕВШИХ ПРОГОНОВ: {len(orphans)} — заказчик мёртв, ядро занято, "
              f"результат не прочитает никто:")
        for p in orphans:
            print(f"   pid={p['pid']}  start={p['lstart']}  cwd={p['cwd']}")
            print(f"      {p['orphan_why']}")
            print(f"      снять: kill -TERM {p['pid']}   (это решение сессии, инструмент не убивает)")

    unreadable = report.get("verdict_unreadable") or []
    if unreadable:
        print(f"\n📄 ВЕРДИКТ НЕ ПРОЧИТАЕТ НИКТО: {len(unreadable)} — это ДРУГОЙ вопрос, "
              f"чем «кому нужен прогон», и он не следствие первого:")
        for p in unreadable:
            print(f"   pid={p['pid']}  start={p['lstart']}  cwd={p['cwd']}")
            print(f"      {p['verdict_why']}")
            print(f"      заказчик при этом: {p['orphan']} — {p['orphan_why']}")
            print(f"      снять: kill -TERM {p['pid']}   (это решение сессии, инструмент не убивает)")
        print("   Свой прогон гнать в ИМЕНОВАННЫЙ файл — тогда его вердикт переживёт сессию.")

    unmeasured = report.get("orphan_unmeasured") or []
    if unmeasured:
        # Третий исход печатается ВСЛУХ по той же причине, по какой существует:
        # «не измерено» неотличимо от «сирот нет», пока о нём молчат.
        print(f"\n❔ НЕ ИЗМЕРЕНО, кому нужен прогон: {len(unmeasured)} — это НЕ «сирота» "
              f"и НЕ «всё в порядке»:")
        for p in unmeasured:
            print(f"   pid={p['pid']}  cwd={p['cwd']}  — {p['orphan_why']}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0] if __doc__ else "")
    parser.add_argument("--cwd", default=os.getcwd(), help="tree to check for a collision (default: current dir)")
    parser.add_argument("--json", action="store_true", help="machine-readable output")
    args = parser.parse_args(argv)

    report = check(args.cwd, self_pid=os.getpid())

    if args.json:
        print(json.dumps(report, indent=2, ensure_ascii=False))
    else:
        _print_human(report)

    if report["status"] == "unmeasured":
        return 2
    if report["status"] == "collision":
        # Столкновение перевешивает сироту: код 1 — про доверие к ТВОЕМУ числу,
        # код 3 — только про машину. Сироты при этом уже напечатаны выше.
        return 1
    if report.get("orphans") or report.get("verdict_unreadable"):
        # Код 3 значит «прогон жжёт ядро, а его результат никому не достанется».
        # К этому ведут ДВЕ дороги, и обе кончаются одинаково: заказчик мёртв
        # либо вердикт недостижим. Молчать про вторую значило бы отвечать нулём
        # там, где не измерено ничего.
        return 3
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

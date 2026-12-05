"""Кто ПОЗВАЛ этот прогон — измеренный признак, а не объявленный.

Заказ **G36, п. 1** приказа владельца «Portfolio CIO» (хвост ADR-411).

## Вопрос, на который прибор отвечает

ADR-411 провёл артефакт переписи к производителю ДВУМЯ разными способами и
поставил наблюдение: после **25.09** сверить отметки ``generated_at`` у
``list_identity_census.json`` (ступень моста) и ``python_reader_clock_doors.json``
(строка промпта) и узнать, **стои́т ли строка в промпте чего-нибудь вообще**.

Замер 18.09 показал, что наблюдение в этой форме НЕИЗМЕРИМО, и по построению:

* ``generated_at`` — это часы, а не звавший. Отметка сменится одинаково,
  позвала ли прибор ступень моста или рука цикла, набравшая ``python3 -m``;
* ``generated_by`` у соседа — **константа с именем самого производителя**
  (``PRODUCER``). Она отвечает «какой модуль это написал», и ответ у неё один
  и тот же при любом зове;
* оба документа целиком собирает ``measure(data_dir, tree_root, now=…)`` —
  в её подписи звавшего нет вовсе, поэтому запись не может о нём
  свидетельствовать ни при каком состоянии системы.

Отсюда односторонность, которой заказ не заметил: отметка НЕ сменилась ⇒
ступень молчит (вывод верен); отметка сменилась ⇒ **не известно ничего** —
это мог быть и зов ступени, и рука соседнего цикла. То есть наблюдение,
поставленное чтобы ПОДТВЕРДИТЬ проводку, подтвердить её не может.

Этот модуль добавляет запись, которой не хватало: **точку входа процесса,
который документ пишет**.

## Почему измерение, а не объявление

Звавший, переданный параметром, есть его собственное утверждение о себе:
ступень объявила бы себя ступенью и в том случае, когда её никто не звал, —
ровно тот класс, против которого написан приём «проба меряет ИСХОД, не
структуру» (`.claude/rules/acceptance.md`). Поэтому признак берётся у ПРОЦЕССА:

* ``sys.modules["__main__"].__file__`` — файл точки входа. Для
  ``python3 -m spa_core.monitoring.list_identity_census`` это сам модуль
  переписи, для бегуна моста — ``findings_bridge.py``. Это и есть ось, по
  которой заказ различает две проводки;
* ``sys.argv[0]`` — второе, независимое чтение того же факта. Обычно они
  совпадают; **расхождение записывается, а не разрешается молча** — у
  подтверждающего прибора обязана быть своя частота ошибок, иначе он не
  подтверждает, а удваивает.

## Три исхода, и они различимы (инв. #17)

``__main__`` без ``__file__`` (``python3 -c``, REPL, встроенный интерпретатор)
— это **не измерено** с названной причиной, а не строка ``"unknown"``: такая
строка встала бы в отчёт на место наблюдения и читалась бы как имя звавшего.

## Чего признак НЕ доказывает

* **Не «автоматически ли это».** Точка входа называет ПРОГРАММУ, а не то, кто
  её запустил: тот же ``findings_bridge.py`` может набрать и рука. Прибор
  отвечает на вопрос заказа («какой из двух проводок написан документ»), а не
  на вопрос «был ли человек».
* **Не «из какого дерева».** Путь приводится к корню дерева, поэтому прогон из
  одноразового worktree и прогон из прод-дерева дают ОДНУ запись. Это
  намеренно: заказ различает проводки, а не деревья.
* Признак снят в момент СБОРКИ документа. Если документ потом перепишет чужая
  рука, запись будет о том прогоне, который его собрал, — как и всякая запись
  внутри файла.

Прибор только ЧИТАЕТ собственный процесс: ни файлов, ни сети, ни капитала.
"""
# LLM_FORBIDDEN
from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Any, Optional

SCHEMA = "call_provenance.v1"

#: Признак берётся у двух дверей процесса. Имена дверей попадают в запись,
#: чтобы читатель документа знал, ЧТО именно было прочитано, а не верил слову.
_DOOR_MAIN = "sys.modules['__main__'].__file__"
_DOOR_ARGV = "sys.argv[0]"

#: «Вход не передан» — отдельно от ``None``, который есть ОТВЕТ двери
#: ``__main__`` у программы без файла. См. docstring ``call_provenance``.
_UNSET = object()


def _relative_to_tree(path: Path, tree_root: Optional[Path]) -> tuple[str, bool]:
    """Путь к корню дерева, если он внутри; иначе — одно имя файла.

    Абсолютный путь снаружи дерева в запись не кладётся намеренно: он несёт
    домашний каталог владельца и при этом ничего не добавляет к ответу — для
    чужой точки входа (``pytest``, свой драйвер) различающим является имя.
    """
    if tree_root is not None:
        try:
            return str(path.relative_to(tree_root)), True
        except ValueError:
            pass
    return path.name, False


def _read_door(raw: Optional[str], tree_root: Optional[Path]) -> Optional[dict]:
    """Одно чтение одной двери. ``None`` = дверь ничего не сказала.

    **Дверь обязана назвать СУЩЕСТВУЮЩИЙ файл**, и это не придирка к форме.
    Первый же прогон через настоящую дверь ``python3 -c`` дал ``sys.argv[0] ==
    "-c"``: строка непустая, ``Path("-c").resolve()`` молча приставляет текущий
    каталог, и запись выходила ``{"measured": true, "entry": "-c"}`` — ненаблюдение
    в одежде наблюдения, ровно тот дефект, против которого написан весь модуль.
    Проверка существования разводит «программа — вот этот файл» и «программы-файла
    нет вовсе» замером, а не догадкой по виду строки.
    """
    if not raw:
        return None
    try:
        resolved = Path(raw).resolve()
        if not resolved.is_file():
            return None
    except (OSError, ValueError, RuntimeError):
        return None
    entry, inside = _relative_to_tree(resolved, tree_root)
    return {"entry": entry, "inside_tree": inside}


def call_provenance(*, tree_root: Optional[Path] = None,
                    main_file: Any = _UNSET,
                    argv: Any = _UNSET) -> dict:
    """Точка входа процесса, собирающего документ.

    ``main_file`` и ``argv`` существуют для проверки РАЗБОРА (расхождение
    дверей вживую не подстроишь). Умолчания читают настоящий процесс, и
    положительные контроли разбора идут отдельными подпроцессами через
    настоящие двери — иначе проверился бы только разбор своего же входа.

    **Почему сторож «не передано», а не ``None``.** ``None`` — это ОТВЕТ двери
    ``__main__``, когда у программы нет файла (``python3 -c``, REPL). Пока он же
    означал «вход не передан», подставить молчащую дверь было НЕВОЗМОЖНО:
    ``main_file=None`` молча уходило читать настоящий процесс, и тест про третий
    исход зеленел на чужом наблюдении. Одно значение с двумя смыслами — ровно
    тот класс, ради которого написан инв. #17; найдено своими же тестами.
    """
    if main_file is _UNSET:
        main_module = sys.modules.get("__main__")
        main_file = getattr(main_module, "__file__", None)
    if argv is _UNSET:
        argv = sys.argv

    root = Path(tree_root).resolve() if tree_root is not None else None
    by_main = _read_door(main_file, root)
    by_argv = _read_door(argv[0] if argv else None, root)

    primary = by_main or by_argv
    if primary is None:
        return {
            "schema": SCHEMA,
            "measured": False,
            "reason": (f"точка входа не прочитана ни одной дверью: ни "
                       f"{_DOOR_MAIN}, ни {_DOOR_ARGV} не назвали существующего "
                       f"файла — так выглядит `python3 -c`, REPL или встроенный "
                       f"интерпретатор"),
        }

    doc = {
        "schema": SCHEMA,
        "measured": True,
        "entry": primary["entry"],
        "inside_tree": primary["inside_tree"],
        "read_by": _DOOR_MAIN if by_main is not None else _DOOR_ARGV,
    }
    # Расхождение дверей — САМО по себе свидетельство, и гасить его выбором
    # «главной» двери значило бы выдать одно чтение за два.
    if by_main is not None and by_argv is not None:
        doc["doors_agree"] = by_main["entry"] == by_argv["entry"]
        if not doc["doors_agree"]:
            doc["entry_by_argv"] = by_argv["entry"]
    else:
        doc["doors_agree"] = None
        doc["one_door_silent"] = _DOOR_ARGV if by_argv is None else _DOOR_MAIN
    return doc


# ---------------------------------------------------------------------------
# Кто ЗАПУСТИЛ процесс — вторая ось, которой у точки входа нет (ADR-997)
# ---------------------------------------------------------------------------
#
# `call_provenance` отвечает «какая ПРОГРАММА пишет документ» и сам говорит,
# чего не доказывает: «не „автоматически ли это“ — тот же `findings_bridge.py`
# может набрать и рука». Заказ G985 п. 1а спросил ровно это: прогон моста —
# ЗАДАНИЕ launchd или рука? У процесса есть вторая измеримая ось — цепь его
# родителей. Задание launchd запускается САМИМ launchd (pid 1): у флота
# `python3 -m <модуль>` ← `bash scripts/agent_template.sh <агент> …` ← launchd,
# и это ДВА хода. Рука — всегда глубже: между процессом и launchd стоят
# оболочка, сессия, их запускатели (замер 12.11: у сессии оркестратора — пять
# ходов, `python ← zsh ← claude ← python ← bash agent_orchestrator.sh ← launchd`).
#
# Почему НЕ переменная окружения `XPC_SERVICE_NAME`. Казалось бы, launchd
# кладёт в неё метку задания. Замер 12.11 на живом флоте: у `rtmr_service`,
# `telegram.bot`, `uvicorn spa_core.api.server` — прямых заданий launchd — она
# равна `0`, ровно как у руки в терминале; метку несут только четыре процесса
# другой формы. Признак, одинаковый у задания и у руки, различителем не
# является, и прибор, построенный на нём, назвал бы флот рукой.
#
# Что признак НЕ доказывает: «вложенный» ≠ «человек». Это утверждение о
# СТРУКТУРЕ запуска — между процессом и launchd есть другие процессы, и они
# НАЗВАНЫ в записи; кто сидел за клавиатурой, цепь не знает.
#
# ADR-1192 (цикл #1348, класс ADR-1188): «обёртка ли флота ребёнок launchd»
# спрашивалось у ТЕКСТА командной строки целиком, то есть отвечало на вопрос
# «упомянута ли обёртка», а не «обёртка ли это». Чужая оболочка, лишь ЦИТИРУЮЩАЯ
# путь обёртки аргументом, опознавалась обёрткой флота, и на двух ходах вердикт
# выходил `launchd_job` вместо `nested`: ошибка в сторону «это автоматика» —
# прибор, написанный ОТЛИЧАТЬ руку от задания, утверждал проводку, которой не
# было. Теперь вопрос задаётся ПРИНАДЛЕЖНОСТИ позиции: программу называет ЯДРО
# (`ps -o comm= -p <pid>`), и путь обёртки обязан стоять в позиции СКРИПТА
# собственной команды процесса — см. `_is_fleet_wrapper`.

LAUNCHER_SCHEMA = "launcher_provenance.v1"
LAUNCHD_PID = 1
_DOOR_PS = "ps -o ppid=,command= -p <pid>"
#: Вторая дверь к ОС, и она отвечает на ДРУГОЙ вопрос: какую ПРОГРАММУ процесс
#: исполняет. Её называет ЯДРО, а не текст argv, — см. `_is_fleet_wrapper`.
_DOOR_PS_COMM = "ps -o comm= -p <pid>"
#: Обёртки флота, которыми launchd запускает агентов (`launchd/*.plist` →
#: `scripts/agent_<имя>.sh` → `exec … scripts/agent_template.sh <имя> <модуль>`).
_FLEET_WRAPPER = "scripts/agent_template.sh"

#: Оболочки: программы, у которых ПЕРВЫЙ неопциональный токен командной строки и
#: есть СКРИПТ, исполняемый процессом. Обёртка флота — bash-скрипт, и launchd
#: запускает её именно так (замер 05.12: программой `/bin/bash` объявлены 54 из
#: 57 `launchd/*.plist`; из трёх остальных один зовёт python3 напрямую, а два
#: несут скрипт с shebang, который тем же `exec /bin/bash … agent_template.sh`
#: обёрткой и становится — живой замер пяти обёрток флота дал `comm=/bin/bash` у
#: ВСЕХ пяти).
_SHELLS = frozenset({"bash", "sh", "zsh", "dash", "ksh", "ash"})

#: Короткие флаги оболочки, после которых позиции скрипта в строке НЕТ ВОВСЕ:
#: `-c` берёт программу ТЕКСТОМ аргумента, `-s` — со стандартного ввода.
#: Проверяется КАЖДЫЙ символ группы, потому что `-lc` есть тот же `-c`: читай
#: только целый токен — и `/bin/bash -lc "<путь к обёртке>"` опозналась бы
#: обёрткой флота, то есть класс вернулся бы через группу флагов.
_SHELL_NO_SCRIPT_CHARS = frozenset("cs")
_SHELL_NO_SCRIPT_LONG = frozenset({"--command", "--stdin"})
#: Исходы (инв. #17): прямое задание launchd · вложенный прогон · не измерено.
LAUNCHER_KINDS = ("launchd_job", "nested")
_MAX_HOPS = 24
_COMMAND_WIDTH = 160

#: Кэш ОДНОГО процесса: цепь родителей за время жизни процесса не меняется
#: (переусыновление осиротевшего процесса — к pid 1, и это тот же ответ), а
#: `run_bridge` в тестах зовётся сотнями раз. Ключ — (pid, стартовый pid, корень);
#: подставленная дверь `read_parent` кэш не трогает — у неё свои сцены.
_LAUNCHER_CACHE: dict[tuple, dict] = {}


def _ps_program(pid: int) -> Optional[str]:
    """Программа процесса, НАЗВАННАЯ ЯДРОМ; ``None`` — дверь молчит.

    Это второй, независимый вопрос к ОС, и задаётся он ОТДЕЛЬНЫМ зовом нарочно:
    в одной строке `ppid=,comm=,command=` колонка `comm` есть путь, который МОЖЕТ
    содержать пробел, и разбор «первый токен — ppid, второй — программа, остальное —
    команда» молча врал бы на таком пути. Два зова, каждый разбираемый однозначно,
    дешевле одного неоднозначного.
    """
    import subprocess
    try:
        out = subprocess.run(["ps", "-o", "comm=", "-p", str(int(pid))],
                             capture_output=True, text=True, timeout=5)
    except (OSError, ValueError, subprocess.SubprocessError):
        return None
    line = (out.stdout or "").strip()
    if out.returncode != 0 or not line:
        return None
    return line


def _ps_parent(pid: int) -> Optional[tuple[int, str, Optional[str]]]:
    """Одно чтение процесса: ``(ppid, command, program)``; ``None`` — дверь молчит.

    Живость и родство спрашиваются у ``ps -p <pid>`` — не грепом по колонкам
    (`.claude/rules/deployment.md`, § «ОКНО МУТАЦИОННОГО ПРИБОРА», п. 6).

    **Две пробы возвращаются ОДНИМ значением намеренно.** Пока их было две
    раздельные, подставить в сцене можно было ОДНУ: текст argv подставлен, а
    программу читала живая машина — ровно «половина инъекции», названная
    бомбой в `.claude/rules/deployment.md` (§ ЛИЧНОСТЬ ПРОЦЕССА, замер #453).
    Одно значение делает эту форму невозможной: сцена, не ответившая о программе,
    получает ``None`` и честное НЕ ИЗМЕРЕНО, а не ответ живой ОС.
    """
    import subprocess
    try:
        # `-ww`: предмет ADR-1032. Маркер `scripts/agent_template.sh` в строке ребёнка
        # launchd занимает колонки 59…84 — конец ЗА пределом 80. Замер: вердикт
        # (True, "launchd_job", True) на полной строке против (True, "nested", False)
        # на обрезанной, то есть прямое задание флота читалось бы как вложенный прогон.
        out = subprocess.run(["ps", "-ww", "-o", "ppid=,command=", "-p", str(int(pid))],
                             capture_output=True, text=True, timeout=5)
    except (OSError, ValueError, subprocess.SubprocessError):
        return None
    line = (out.stdout or "").strip()
    if out.returncode != 0 or not line:
        return None
    parts = line.split(None, 1)
    try:
        ppid = int(parts[0])
    except ValueError:
        return None
    return ppid, (parts[1] if len(parts) > 1 else ""), _ps_program(pid)


def _ends_script_position(token: str) -> bool:
    """Кончается ли на этом флаге позиция скрипта. Токен начинается с ``-``."""
    if token in _SHELL_NO_SCRIPT_LONG:
        return True
    if token.startswith("--"):
        return False
    return any(ch in _SHELL_NO_SCRIPT_CHARS for ch in token[1:])


def _script_position(command: str, program: Optional[str]) -> Optional[str]:
    """Токен, который процесс исполняет КАК СКРИПТ; ``None`` — такого токена нет.

    Программу называет ЯДРО (аргумент ``program``), а не голова строки: голову
    процесс вправе написать себе любую, и опознавать по ней значило бы верить
    предмету на слово (тот же приём, что у ADR-1190).
    """
    if not program:
        return None
    if Path(program).name not in _SHELLS:
        return None
    tokens = (command or "").split()
    for token in tokens[1:]:
        if token.startswith("-"):
            if _ends_script_position(token):
                return None
            continue
        return token
    return None


def _is_fleet_wrapper(command: str, program: Optional[str]) -> Optional[bool]:
    """Обёртка ли флота этот процесс. ``None`` — программа не прочитана (инв. #17).

    **Предмет ADR-1192 (класс ADR-1188).** Прежде вопрос задавался ТЕКСТУ целиком —
    ``_FLEET_WRAPPER in launchd_child["command"]``, — а это вопрос «упомянута ли
    обёртка», а не «обёртка ли это». Процесс, лишь ЦИТИРУЮЩИЙ путь обёртки
    аргументом, опознавался обёрткой флота, и на двух ходах до launchd вердикт
    выходил ``launchd_job`` вместо ``nested``: **ошибка в сторону «это автоматика»,
    то есть прибор утверждал проводку, которой не было.** Дифференциал прибора
    класса (`spa_core/tests/_argv_substring_identity.py`) на чужой голове
    ``/bin/zsh -c echo <команда обёртки>``: ``(True, 'launchd_job', True)`` против
    ``(True, 'nested', False)`` у той же головы без цитаты.

    Теперь спрашивается ПРИНАДЛЕЖНОСТЬ позиции: обёртка опознана только тогда,
    когда её путь стои́т в позиции СКРИПТА собственной команды процесса, а
    программой ядро назвало оболочку. Всё, что оболочка лишь НЕСЁТ (имя агента,
    модуль, его флаги, текст за ``-c``), предметом быть не может по построению.

    Сравнение с ``_FLEET_WRAPPER`` остаётся сравнением ПУТИ, а не подстрокой:
    совпадение либо полное (команда уже свёрнута к корню дерева —
    ``_shorten_command``), либо по границе каталога (``/scripts/agent_template.sh``).
    """
    if not program:
        return None
    script = _script_position(command, program)
    if script is None:
        return False
    return script == _FLEET_WRAPPER or script.endswith("/" + _FLEET_WRAPPER)


def _shorten_command(command: str, tree_root: Optional[Path]) -> str:
    """Команда процесса для записи: без корня дерева и без домашнего каталога."""
    text = command or ""
    if tree_root is not None:
        text = text.replace(str(tree_root) + "/", "")
    home = str(Path.home())
    if home:
        text = text.replace(home, "~")
    return text[:_COMMAND_WIDTH]


def launcher_provenance(*, start_pid: Optional[int] = None,
                        read_parent: Any = None,
                        tree_root: Optional[Path] = None,
                        max_hops: int = _MAX_HOPS) -> dict:
    """Цепь родителей процесса до launchd: прямое ли это ЗАДАНИЕ launchd.

    ``read_parent(pid) -> (ppid, command) | None`` существует для проверки
    РАЗБОРА (чужую цепь вживую не подстроишь); умолчание читает настоящую
    ``ps``. Положительный контроль настоящей двери — отдельный подпроцесс.

    Три исхода различимы: ``kind="launchd_job"`` — процесс сам есть ребёнок
    launchd либо его родитель — обёртка флота, запущенная launchd (два хода);
    ``kind="nested"`` — между процессом и launchd есть другие процессы, и они
    названы в ``chain``; ``measured=False`` с причиной — дверь молчит о каком-то
    звене, цепь зациклилась, не дошла до launchd за ``max_hops`` ходов либо (с
    ADR-1192) программа ребёнка launchd не прочитана ЯДРОМ на двух ходах, где от
    неё зависит вердикт.

    ``read_parent(pid)`` отдаёт ТРИ значения: ``(ppid, command, program)``.
    Двухэлементный ответ — это сцена, не ответившая о программе; её вердикт на
    двух ходах будет НЕ ИЗМЕРЕНО, а не ответ живой машины (см. ``_ps_parent``).
    """
    pid = os.getpid() if start_pid is None else int(start_pid)
    root = Path(tree_root).resolve() if tree_root is not None else None
    real_door = read_parent is None
    key = (os.getpid(), pid, str(root))
    if real_door and key in _LAUNCHER_CACHE:
        return dict(_LAUNCHER_CACHE[key])
    reader = _ps_parent if real_door else read_parent

    chain: list[dict] = []
    seen: set[int] = set()
    cur = pid
    doc: dict
    while True:
        if cur in seen:
            doc = {"schema": LAUNCHER_SCHEMA, "measured": False, "read_by": _DOOR_PS,
                   "chain": chain,
                   "reason": f"цепь родителей зациклилась на pid {cur} — до launchd не дошла"}
            break
        if len(chain) >= max_hops:
            doc = {"schema": LAUNCHER_SCHEMA, "measured": False, "read_by": _DOOR_PS,
                   "chain": chain,
                   "reason": f"цепь родителей длиннее {max_hops} ходов — до launchd не дошла"}
            break
        seen.add(cur)
        rec = reader(cur)
        if rec is None:
            doc = {"schema": LAUNCHER_SCHEMA, "measured": False, "read_by": _DOOR_PS,
                   "chain": chain,
                   "reason": f"дверь `{_DOOR_PS}` молчит о pid {cur} — звено цепи не прочитано"}
            break
        ppid, command = int(rec[0]), str(rec[1] if len(rec) > 1 else "")
        program = str(rec[2]) if len(rec) > 2 and rec[2] else None
        chain.append({"pid": cur, "ppid": ppid, "command": _shorten_command(command, root),
                      "program": _shorten_command(program, root) if program else None})
        if ppid == LAUNCHD_PID:
            launchd_child = chain[-1]
            hops = len(chain)
            # Вопрос задаётся СЫРОЙ команде: `_shorten_command` режет строку на 160
            # символах, и позиция скрипта у длинного корня дерева уехала бы за предел —
            # то есть вердикт стал бы функцией длины пути (класс ADR-1032).
            fleet = _is_fleet_wrapper(command, program)
            if hops == 2 and fleet is None:
                doc = {"schema": LAUNCHER_SCHEMA, "measured": False, "read_by": _DOOR_PS,
                       "chain": chain,
                       "reason": (f"обёртка ли флота ребёнок launchd (pid {cur}) — "
                                  f"НЕ ИЗМЕРЕНО: дверь `{_DOOR_PS_COMM}` не назвала его "
                                  f"программу, а на двух ходах вердикт от неё ЗАВИСИТ")}
                break
            direct = hops == 1 or (hops == 2 and fleet is True)
            doc = {"schema": LAUNCHER_SCHEMA, "measured": True,
                   "kind": "launchd_job" if direct else "nested",
                   "hops_to_launchd": hops,
                   "launchd_child": launchd_child["command"],
                   "launchd_child_program": launchd_child["program"],
                   "fleet_wrapper": fleet,
                   "chain": chain, "read_by": _DOOR_PS}
            break
        if ppid <= 0:
            doc = {"schema": LAUNCHER_SCHEMA, "measured": False, "read_by": _DOOR_PS,
                   "chain": chain,
                   "reason": f"у pid {cur} родитель {ppid} — не launchd и не процесс"}
            break
        cur = ppid
    if real_door:
        _LAUNCHER_CACHE[key] = dict(doc)
    return doc


def describe_launcher(doc: Optional[dict]) -> str:
    """Одна строка для отчёта. Отсутствие записи не выдаётся за запись."""
    if not isinstance(doc, dict) or "measured" not in doc:
        return "запущен: НЕ ЗАПИСАНО (в документе нет поля `launched_by`)"
    if not doc.get("measured"):
        return f"запущен: НЕ ИЗМЕРЕНО — {doc.get('reason', 'причина не названа')}"
    hops = doc.get("hops_to_launchd")
    if doc.get("kind") == "launchd_job":
        return (f"запущен: прямое задание launchd ({hops} ход(а) до launchd; "
                f"ребёнок launchd: `{doc.get('launchd_child')}`)")
    between = [c.get("command") for c in (doc.get("chain") or [])[1:]]
    return (f"запущен: вложенный прогон — не прямое задание launchd ({hops} ход(ов); "
            f"между процессом и launchd: {' ← '.join(f'`{c}`' for c in between) or '—'})")


def describe(doc: Optional[dict]) -> str:
    """Одна строка для отчёта. Отсутствие записи не выдаётся за запись."""
    if not isinstance(doc, dict) or "measured" not in doc:
        # Пустой словарь — это ОТСУТСТВИЕ записи, а не запись «не измерено»:
        # у второй обязана быть названная причина, и подменять одно другим
        # значит терять различие между «не звали» и «звали, но не прочли».
        return "позван: НЕ ЗАПИСАНО (в документе нет поля `invoked_by`)"
    if not doc.get("measured"):
        return f"позван: НЕ ИЗМЕРЕНО — {doc.get('reason', 'причина не названа')}"
    line = f"позван из точки входа `{doc.get('entry')}`"
    if doc.get("doors_agree") is False:
        line += f" (двери спорят: {_DOOR_ARGV} назвал `{doc.get('entry_by_argv')}`)"
    elif doc.get("doors_agree") is None:
        line += f" (одна дверь молчала: {doc.get('one_door_silent')})"
    return line


def main() -> int:
    """Печатает провенанс СВОЕГО зова — это стенд для положительных контролей."""
    root = Path(__file__).resolve().parents[2]
    print(json.dumps(call_provenance(tree_root=root), ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

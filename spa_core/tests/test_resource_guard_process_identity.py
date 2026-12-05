"""Расходный процесс опознаётся по СВОЕЙ программе, а не по тексту, который он НЕСЁТ (ADR-1190).

# LLM_FORBIDDEN

**Авария, которую воспроизводит этот файл, ИЗМЕРЕНА на живой машине** (2026-12-05, цикл
#1344, `ps -ww -axo pid=,ppid=,rss=,nice=,etime=,command=`, 726 строк). Образцы класса
DISPOSABLE искались подстрокой по ВСЕЙ командной строке, поэтому расходным оказался
`python3 scripts/claude_run_with_timeout.py … -- …/claude -p <промпт>` — сторож таймаута
САМОГО цикла, ярлык `com.spa.orchestrator` (IMPORTANT, «планировщик расходным не
является»). Совпало ДВАЖДЫ и оба раза по ЧУЖОМУ тексту: `claude -p ` на колонке 380 — за
разделителем `--`, то есть команда, которую процесс ещё только запустит, — и
`/private/tmp/spa_` на колонке 2205 — путь из отчёта шага 0a ВНУТРИ промпта. Под давлением
памяти `protect` снизил бы приоритет сторожу таймаута ровно тогда, когда он нужен.

Это третья форма класса ADR-1188 «вопрос, заданный ТЕКСТУ, не есть вопрос о МИРЕ», и
дверь — вторая из трёх, оставшихся после ADR-1189.

**У каждой проверки есть ОБРАТНАЯ половина.** Починка, которая просто перестаёт кого-то
признавать расходным, не лечит, а глушит: сторож пишется в обе стороны
(`.claude/rules/deployment.md`, § «Проверка сторожа сторожей»). Поэтому рядом с каждым
«чужой текст больше не считается» стои́т «настоящий расходный по-прежнему считается».

Литеральных дат и литеральных номеров процессов, спрашиваемых у живой ОС, здесь нет: ВСЯ
сцена — текст, который дверь получает входом `run=`, и ни одна проверка не спрашивает
настоящую машину (§ «ЛИЧНОСТЬ ПРОЦЕССА», § «Время в тестах»).
"""
from __future__ import annotations

import pytest

from spa_core.monitoring import resource_guard as rg
from spa_core.tests import _ps_column_width as pscw

#: Политика — настоящая, из дерева: сцена, выдумавшая свои образцы, мерила бы себя.
POLICY = rg.load_policy()

#: Настоящая форма аварии: сторож таймаута цикла. За `--` лежит команда, которую он ещё
#: только запустит, а внутри промпта — путь одноразового дерева из отчёта шага 0a.
WRAPPER_CMD = ("/Users/u/miniconda3/bin/python3 /Users/u/Documents/SPA_Claude/scripts/"
               "claude_run_with_timeout.py --timeout-s 14400 --grace-s 120 -- "
               "/Users/u/.local/bin/claude -p ШАГ 0a: доставку измерить нечем: "
               "/private/tmp/spa_c1259/scripts/derived_artifact_census.py")
WRAPPER_PROGRAM = "/Users/u/miniconda3/bin/python3"

#: Настоящий headless-прогон: `claude -p ` стои́т У СВОЕЙ ГОЛОВЫ (колонка 0).
HEADLESS_CMD = "/Users/u/.local/bin/claude -p ШАГ 0a: а дальше промпт на десять тысяч знаков"
HEADLESS_PROGRAM = "/Users/u/.local/bin/claude"

#: Чужая оболочка, ЦИТИРУЮЩАЯ предписанный прогон, — субъект, которым прибор ADR-1188
#: мерит переворот.
QUOTING_SHELL_CMD = "/bin/zsh -c echo /Users/u/miniconda3/bin/python3 -m pytest spa_core/tests/ -q"
SHELL_PROGRAM = "/bin/zsh"

#: Настоящий шард прогона.
PYTEST_CMD = "/Users/u/miniconda3/bin/python3 -m pytest spa_core/tests/ -q -p no:randomly"
PYTEST_PROGRAM = "/Users/u/miniconda3/bin/python3"


def scene(rows):
    """``run`` двери из перечня ``(pid, ppid, rss_kb, nice, etime, command, program)``.

    ``program`` объявляется ОТДЕЛЬНО от ``command`` намеренно: ядро отвечает об исполняемом
    файле, а argv[0] — лишь притязание процесса (`exec -a`), и сцена обязана уметь выразить
    их расхождение. ``program=None`` — номера нет во втором снимке (процесс кончился между
    двумя зовами). Обе таблицы — ОДИН мир (урок цикла #1343): отдай один текст на оба
    вопроса, и дверь ответит «не измерено» на любом субъекте.
    """
    argv_lines, comm_lines = [], []
    for pid, ppid, rss, nice, etime, command, program in rows:
        argv_lines.append(f"{pid} {ppid} {rss} {nice} {etime} {command}")
        if program is not None:
            comm_lines.append(f"{pid} {program}")

    def run(cmd):
        if cmd[0] == "ps" and "pid=,comm=" in tuple(cmd):
            return "\n".join(comm_lines)
        if cmd[0] == "ps":
            return "\n".join(argv_lines)
        return ""            # launchctl: ярлыков в сцене нет, ярлык подаётся отдельно

    return run


def classes(rows, *, run=None):
    rep = rg.measure_processes(POLICY, run=run or scene(rows))
    return rep, {r["pid"]: r["class"] for r in rep.get("top") or []}


# ── 1. Авария: чужой текст больше не делает процесс расходным ────────────────

def test_the_wrapper_that_merely_quotes_its_child_is_not_disposable():
    """Живая авария #1344: сторож таймаута цикла признавался расходным ДВАЖДЫ."""
    rep, cls = classes([(94597, 94500, 92160, 0, "03:12", WRAPPER_CMD, WRAPPER_PROGRAM)])
    assert rep["state"] == rg.OK
    assert cls[94597] != "DISPOSABLE", (
        "программа процесса — python3, а `claude -p ` и `/private/tmp/spa_` лежат в том, "
        f"что он НЕСЁТ: {cls[94597]}")
    assert [r["pid"] for r in rep["disposable"]] == []


def test_the_same_wrapper_keeps_the_label_it_earned():
    """Обратная половина к №1: сняв ложное DISPOSABLE, дверь обязана вернуть ЯРЛЫК, а не
    потерять процесс вовсе. `com.spa.orchestrator` — IMPORTANT («планировщик расходным не
    является»), и именно этот ярлык ложное DISPOSABLE и перебивало."""
    label = "com.spa.orchestrator"
    assert label in POLICY["process_classes"]["IMPORTANT"]["labels"]
    assert rg.classify(WRAPPER_CMD, label, POLICY, WRAPPER_PROGRAM) == "IMPORTANT"


def test_a_genuine_headless_run_is_still_disposable():
    """Обратная половина к №1: `claude -p ` У СВОЕЙ ГОЛОВЫ — настоящий расходный прогон."""
    rep, cls = classes([(94598, 94597, 92160, 0, "03:12", HEADLESS_CMD, HEADLESS_PROGRAM)])
    assert cls[94598] == "DISPOSABLE"
    assert [r["pid"] for r in rep["disposable"]] == [94598]


def test_the_quoting_shell_is_not_disposable_and_the_real_shard_is():
    """Субъект прибора ADR-1188 и его обратная половина — в ОДНОЙ сцене, чтобы разница
    читалась как разница двери, а не как разница двух сцен."""
    _, cls = classes([
        (28279, 28266, 92160, 0, "03:12", PYTEST_CMD, PYTEST_PROGRAM),
        (28280, 28266, 4096, 0, "03:12", QUOTING_SHELL_CMD, SHELL_PROGRAM),
    ])
    assert cls[28279] == "DISPOSABLE", "настоящий шард обязан остаться расходным"
    assert cls[28280] != "DISPOSABLE", "оболочка, лишь ЦИТИРУЮЩАЯ шард, расходной не является"


# ── 2. Программу называет ЯДРО, а не argv[0] ─────────────────────────────────

def test_a_forged_argv0_does_not_make_a_shell_a_python():
    """`exec -a python3 /bin/zsh -c …`: argv[0] притязает на python, ядро отвечает zsh.

    Это несущая половина первой двери: без неё отбрасывание несомого обходилось бы одной
    подделкой головы строки.
    """
    forged = "python3 -c echo /Users/u/miniconda3/bin/python3 -m pytest spa_core/tests/"
    _, cls = classes([(31000, 1, 4096, 0, "01:00", forged, SHELL_PROGRAM)])
    assert cls[31000] != "DISPOSABLE", "программу назвало ядро — это zsh, что бы ни писал argv[0]"


def test_the_same_line_is_disposable_when_the_kernel_names_python():
    """Обратная половина к №5: тот же текст, но ядро называет python ⇒ это и правда
    интерпретатор, и его `-c` отбрасывает несомое — расходным он не становится по ДРУГОЙ
    причине. Поэтому обратная половина берёт форму БЕЗ `-c`."""
    real = "python3 -m pytest spa_core/tests/ -q"
    _, cls = classes([(31001, 1, 4096, 0, "01:00", real, PYTEST_PROGRAM)])
    assert cls[31001] == "DISPOSABLE"


# ── 3. Флаг текста программы спрашивается ТОЛЬКО у интерпретатора ────────────

def test_a_program_text_flag_is_honoured_only_for_an_interpreter():
    """`zsh -c <путь>` — текст программы; `mytool -c <путь>` — у чужой программы та же
    буква значит своё (у `grep -c` это «счёт»), и отбрасывать её аргумент было бы
    выдумыванием семантики, которой ядро не подтверждает."""
    path = "/private/tmp/spa_c1344/run.sh"
    _, cls = classes([
        (32000, 1, 4096, 0, "01:00", f"/bin/zsh -c {path}", "/bin/zsh"),
        (32001, 1, 4096, 0, "01:00", f"/opt/mytool -c {path}", "/opt/mytool"),
    ])
    assert cls[32000] != "DISPOSABLE", "у оболочки за `-c` лежит ПРОГРАММА, а не её предмет"
    assert cls[32001] == "DISPOSABLE", "у неинтерпретатора `-c` ничего не отбрасывает"


def test_a_script_from_a_disposable_tree_is_still_disposable():
    """Обратная половина к №7 и к разделителю: запуск ИЗ одноразового дерева — своя argv."""
    _, cls = classes([
        (32002, 1, 4096, 0, "01:00", "/bin/bash /private/tmp/spa_c1344/run.sh", "/bin/bash"),
        (32003, 1, 4096, 0, "01:00",
         "/Users/u/miniconda3/bin/python3 /private/tmp/spa_c1344/x.py", PYTEST_PROGRAM),
    ])
    assert cls[32002] == "DISPOSABLE"
    assert cls[32003] == "DISPOSABLE"


# ── 4. Своя часть argv кончается, а образец писался против продолжения ───────

def test_the_appended_separator_keeps_a_pattern_that_ends_in_a_space():
    """Образцы (`/pytest `, `claude -p `) писались против строки, у которой команда
    ПРОДОЛЖАЕТСЯ. Своя часть argv кончается там, где начинается несомое, — без дописанного
    хвостового пробела починка МОЛЧА разжаловала бы настоящего расходного."""
    own = rg.own_argv("/usr/local/bin/pytest -- -q", "/usr/local/bin/pytest")
    assert own.endswith(" "), own
    _, cls = classes([(33000, 1, 4096, 0, "01:00",
                       "/usr/local/bin/pytest -- -q", "/usr/local/bin/pytest")])
    assert cls[33000] == "DISPOSABLE"


# ── 5. Три исхода различимы (инв. #17) ───────────────────────────────────────

def test_a_silent_kernel_is_not_measured_and_never_clean():
    """Второй снимок не снялся ВОВСЕ ⇒ классифицировать нечем. Объявить всех «не
    расходными» значило бы выдать НЕ ИЗМЕРЕНО за измеренный ноль."""
    def run(cmd):
        if cmd[0] == "ps" and "pid=,comm=" in tuple(cmd):
            return None
        if cmd[0] == "ps":
            return f"28279 28266 92160 0 03:12 {PYTEST_CMD}"
        return ""

    rep = rg.measure_processes(POLICY, run=run)
    assert rep["state"] == rg.UNMEASURED
    assert "comm" in rep["reason"], rep["reason"]
    assert rep.get("disposable") is None, "на НЕ ИЗМЕРЕНО перечень расходных не выдаётся"
    assert rep["count"] == 1, "перепись измерена и отдаётся — выбрасывать её незачем"


def test_nobody_is_renaced_when_the_class_is_not_measured():
    """`protect` действует ТОЛЬКО по перечню расходных: его отсутствие и есть отказ."""
    def run(cmd):
        if cmd[0] == "ps" and "pid=,comm=" in tuple(cmd):
            return None
        if cmd[0] == "ps":
            return f"28279 28266 92160 0 03:12 {PYTEST_CMD}"
        return ""

    report = {"memory": {"state": rg.CRITICAL},
              "processes": rg.measure_processes(POLICY, run=run)}
    touched = []
    acted = rg.protect(report, POLICY,
                       setpriority=lambda *a: touched.append(a),
                       getpriority=lambda *a: 0)
    assert acted == [] and touched == []


def test_a_pid_that_vanished_between_the_two_snapshots_is_named_not_zeroed():
    """Номер был в первом снимке и пропал из второго — обычная гонка на машине в семь
    сотен процессов. Это НЕ находка и НЕ ноль: отдельный перечень с названной причиной,
    и перепись остаётся измеренной."""
    rep, cls = classes([
        (28279, 28266, 92160, 0, "03:12", PYTEST_CMD, PYTEST_PROGRAM),
        (28281, 1, 4096, 0, "00:01", PYTEST_CMD, None),      # исчез из второго снимка
    ])
    assert rep["state"] == rg.OK
    assert cls[28281] == rg.NOT_CLASSIFIED
    assert [d["pid"] for d in rep["class_unmeasured"]] == [28281]
    assert rep["class_unmeasured_why"]
    assert [r["pid"] for r in rep["disposable"]] == [28279], (
        "НЕ ИЗМЕРЕНО не зачисляется ни в расходные, ни в чистые")
    assert rg.NOT_CLASSIFIED in rep["rss_mb_by_class"], (
        "третий исход обязан быть ВИДЕН в разбивке по классам, а не растворён")


def test_a_critical_label_is_answered_even_when_the_program_is_unmeasured():
    """Ярлык CRITICAL — не свойство текста и не зависит от второго снимка. Спроси его
    ПОСЛЕ программы — и канонический писатель книги на гонке двух зовов перестал бы быть
    критическим, то есть защита пропала бы именно на неизмеренном такте."""
    label = POLICY["process_classes"]["CRITICAL"]["labels"][0]
    assert rg.classify("whatever it carries", label, POLICY, None) == "CRITICAL"


def test_the_door_refuses_to_answer_without_the_kernels_word():
    """`own_argv(…, None)` — третий исход у самой двери, а не «ничего не нашлось»."""
    assert rg.own_argv(PYTEST_CMD, None) is None
    assert rg.classify(PYTEST_CMD, None, POLICY, None) == rg.NOT_CLASSIFIED


def test_classify_has_no_silent_default_for_the_program():
    """Забывший спросить ядро зов обязан упасть ГРОМКО, а не вернуться к опознанию
    подстрокой: умолчание здесь вернуло бы весь класс одной строкой."""
    with pytest.raises(TypeError):
        rg.classify(PYTEST_CMD, None, POLICY)          # type: ignore[call-arg]


# ── 6. Сцена прибора ДОХОДИТ до этой двери (урок цикла #1343) ────────────────

def test_the_probers_scene_actually_reaches_this_door():
    """Без этого контроля «дверь закрыта» и «сцена сломана» выглядят ОДИНАКОВО зелёными.

    Дверь спрашивает систему ДВАЖДЫ, и сцена прибора обязана отвечать на оба вопроса об
    ОДНОМ мире. Отдай она текст argv на вопрос о `comm` — программой каждой строки стала
    бы вся командная строка, класс вышел бы НЕ ИЗМЕРЕННЫМ на ЛЮБОМ субъекте, и прибор
    ADR-1188 объявил бы дверь «не измерено» вместо «не член».
    """
    door = next(d for d in pscw.DOORS
                if d.path == "spa_core/monitoring/resource_guard.py"
                and d.fmt == "pid=,ppid=,rss=,nice=,etime=,command=")
    verdict = door.verdict(door.frozen[0])
    assert verdict[0] != rg.UNMEASURED, f"сцена до опознания не доходит: {verdict}"
    assert verdict[0], "настоящий шард замороженного субъекта обязан быть признан расходным"


def test_the_scene_derives_the_program_column_and_does_not_invent_it():
    """Колонка `comm` ВЫВЕДЕНА из того же текста (argv[0] пятым токеном), а не придумана:
    подстановка своего ответа сделала бы сцену мерой самой себя."""
    text = f"28279 28266 92160 0 03:12 {PYTEST_CMD}"
    assert pscw._d5_comm_column(text) == f"28279 {PYTEST_PROGRAM}"


def test_the_prober_calls_this_door_a_member_again_if_the_fix_is_removed(monkeypatch):
    """Положительный контроль класса в ОБЕ стороны: с починкой — не член, без неё — член.

    Подменяется ДВЕРЬ, которая РЕШАЕТ (`own_argv`), а не производный вид: снять ссылку на
    `classify` значило бы разрешить имя в момент зова, то есть уже подменённое (урок #1343).
    Возврат — за `monkeypatch`, иначе подмена пережила бы сцену и вредила СОСЕДУ по
    процессу (`.claude/rules/deployment.md`, § «СОСЕД ПО ПРОЦЕССУ»).
    """
    from spa_core.tests import _argv_substring_identity as asi
    door = next(d for d in asi.all_doors()
                if d.path == "spa_core/monitoring/resource_guard.py"
                and d.fmt == "pid=,ppid=,rss=,nice=,etime=,command=")

    assert asi.measure(door)["outcome"] == asi.STABLE

    monkeypatch.setattr(rg, "own_argv", lambda cmd, program: cmd)
    assert asi.measure(door)["outcome"] == asi.FLIPS, (
        "вернув опознание по ВСЕЙ командной строке, прибор обязан снова назвать дверь "
        "членом класса — иначе он мерит не то, что починено")


# ── 7. Ответ ядра УСЕЧЁН на Linux, и это не повод терять путь ────────────────

def test_a_truncated_kernel_name_does_not_erase_the_full_head():
    """`ps -eo comm=` на Linux отдаёт базовое имя, обрезанное до 15 знаков.

    Замести им голову БЕЗУСЛОВНО — и образец `/pytest ` (он опознаётся ТОЛЬКО по пути)
    перестал бы находиться на раннере CI, то есть починка молча разжаловала бы настоящих
    расходных там, где её никто не смотрит. Голова остаётся полной, пока ядро её не
    ОПРОВЕРГАЕТ; опровержением считается расхождение БЕЗ родства имён.
    """
    assert rg._head_claim_agrees("/usr/local/bin/pytest", "pytest") is True
    assert rg._head_claim_agrees("/usr/bin/python3.11", "python3.11111"[:15]) is True
    assert rg._head_claim_agrees("python3", "zsh") is False

    own = rg.own_argv("/usr/local/bin/pytest -q", "pytest")   # усечённый ответ ядра
    assert "/pytest " in own, own
    _, cls = classes([(34000, 1, 4096, 0, "01:00", "/usr/local/bin/pytest -q", "pytest")])
    assert cls[34000] == "DISPOSABLE"


def test_a_forged_head_is_still_replaced_when_the_kernel_disagrees():
    """Обратная половина к №17: родства нет ⇒ голова ЛЖЁТ и замещается ответом ядра.

    Субъект здесь БЕЗ `-c` НАМЕРЕННО, и это измерено мутацией: в первом прогоне мутант
    «голову не замещать» ВЫЖИЛ, потому что единственная сцена подделки несла `-c`, и её
    закрывало отбрасывание несомого, а не замещение головы. Сцена обязана отличаться от
    мутанта по ТОЙ оси, которую он двигает.
    """
    own = rg.own_argv("python3 -m pytest spa_core/tests/", "/bin/zsh")
    assert own.startswith("/bin/zsh "), own
    assert "python3 -m pytest" not in own
    _, cls = classes([(31002, 1, 4096, 0, "01:00",
                       "python3 -m pytest spa_core/tests/", "/bin/zsh")])
    assert cls[31002] != "DISPOSABLE", (
        "оболочка, подделавшая argv[0] под интерпретатор, расходной не является")

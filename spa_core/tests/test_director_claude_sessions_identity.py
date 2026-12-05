"""Счёт headless-сессий `claude -p` опознаёт предмет ПРИНАДЛЕЖНОСТЬЮ, а не подстрокой.

# LLM_FORBIDDEN

**Авария, которую воспроизводит каждый тест файла** (ADR-1193, последняя дверь класса
ADR-1188). `director_report.count_claude_sessions` спрашивала у ТЕКСТА всей командной
строки: `re.search(r"(^|/)claude(\\s|$)", cmd) and " -p " in cmd`. Это вопрос «УПОМЯНУТА
ли сессия», а не «сессия ли это», и ошибается он в сторону **«работа идёт»**: всякий
процесс, лишь ЦИТИРУЮЩИЙ вызов — оболочка, редактор, другая сессия, несущая этот текст
в своём промпте, — считался работающей сессией. Счётчик, который владелец читает как
загрузку студии, был ЗАВЫШЕН. Собственная обёртка по сроку гасилась отдельным
исключением ПО ИМЕНИ (`"claude_run_with_timeout" not in cmd`) — заплата той же формы:
она убирала ОДНОГО известного цитирующего и ни одного неизвестного.

**Литеральные номера процессов здесь НЕ бомба** (`.claude/rules/deployment.md`,
§ ЛИЧНОСТЬ ПРОЦЕССА): ни один тест файла не спрашивает у живой ОС ничего о номере —
номера суть ТЕКСТ колонки `pid` в подставленной таблице, и ОБЕ двери к ОС подставлены
ОДНИМ значением (`Proc`), то есть «половина инъекции» здесь невозможна по построению.
Пара 80743/80744 — настоящий замер 2026-12-05 (обёртка по сроку и её же сессия).
"""
from __future__ import annotations

import re
import unittest

from spa_core.studio_os import director_report as dr

#: Настоящая пара с живой машины (`ps -ww -axo pid=,command=`, 2026-12-05): сессия и её
#: обёртка по сроку, чей argv НЕСЁТ весь вызов сессии за `--`. По ТЕКСТУ они неотличимы.
SESSION_CMD = "/Users/yuriikulieshov/.local/bin/claude -p ШАГ 0a-ГОЛОД — НАХОДКА"
WRAPPER_CMD = ("/Users/yuriikulieshov/miniconda3/bin/python3 /Users/yuriikulieshov/Documents/"
               "SPA_Claude/scripts/claude_run_with_timeout.py --timeout-s 14400 -- "
               "/Users/yuriikulieshov/.local/bin/claude -p ШАГ 0a-ГОЛОД")
CLAUDE_BIN = "/Users/yuriikulieshov/.local/bin/claude"
PYTHON_BIN = "/Users/yuriikulieshov/miniconda3/bin/python3"


def _old_predicate(cmd: str) -> bool:
    """Снятая форма — ДОСЛОВНО, чтобы «что именно было неверно» мерилось, а не вспоминалось."""
    return bool(re.search(r"(^|/)claude(\s|$)", cmd)) and " -p " in f" {cmd} " \
        and "claude_run_with_timeout" not in cmd


def scan(*procs: dr.Proc):
    return dr.claude_session_scan(list(procs))


class TheSubjectIsOwnedNotMentioned(unittest.TestCase):
    """Положительные контроли: КАЖДЫЙ — настоящая форма аварии."""

    def test_the_real_session_is_counted(self):
        """Предпосылка сцены проверяется, а не предполагается: предмет дверь ВИДИТ."""
        rep = scan(dr.Proc(80744, SESSION_CMD, CLAUDE_BIN))
        self.assertEqual((rep["count"], rep["unmeasured"]), (1, 0))

    def test_a_foreign_shell_quoting_the_session_is_not_a_session(self):
        """Авария 05.12 дословно: цитирующая оболочка считалась работающей сессией."""
        quoting = f"/bin/zsh -c echo {SESSION_CMD}"
        self.assertTrue(_old_predicate(quoting),
                        "снятая форма обязана СЧИТАТЬ цитирующего — иначе сцена не воспроизводит аварию")
        rep = scan(dr.Proc(99001, quoting, "/bin/zsh"))
        self.assertEqual((rep["count"], rep["unmeasured"]), (0, 0))

    def test_the_timeout_wrapper_is_excluded_by_its_program_not_by_its_name(self):
        """Исключение по ИМЕНИ снято как недостижимое: программу называет ядро."""
        rep = scan(dr.Proc(80743, WRAPPER_CMD, PYTHON_BIN))
        self.assertEqual((rep["count"], rep["unmeasured"]), (0, 0))
        renamed = WRAPPER_CMD.replace("claude_run_with_timeout.py", "run_with_timeout.py")
        self.assertTrue(_old_predicate(renamed),
                        "снятая форма держалась на ИМЕНИ файла обёртки — переименуй его, и она считает")
        self.assertEqual(scan(dr.Proc(80743, renamed, PYTHON_BIN))["count"], 0)

    def test_an_argv_that_lies_about_its_program_is_not_believed(self):
        """ADR-1190: argv[0] процесс вправе написать себе любой — верит дверь ЯДРУ."""
        rep = scan(dr.Proc(77001, SESSION_CMD, PYTHON_BIN))
        self.assertEqual((rep["count"], rep["unmeasured"]), (0, 0))

    def test_a_claude_without_the_headless_flag_is_not_a_worker(self):
        """Интерактивная сессия и настольное приложение — не headless-работники."""
        desktop = "/Applications/Claude.app/Contents/MacOS/claude --output-format stream-json"
        rep = scan(dr.Proc(37947, desktop, "/Applications/Claude.app/Contents/MacOS/claude"),
                   dr.Proc(37948, CLAUDE_BIN, CLAUDE_BIN))
        self.assertEqual((rep["count"], rep["unmeasured"]), (0, 0))

    def test_the_flag_inside_the_prompt_is_carried_not_owned(self):
        """НЕСОМОЕ предметом быть не может: ` -p ` внутри промпта флагом не является."""
        carried = f"{CLAUDE_BIN} --continue разбери заказ -p и его пункты"
        self.assertTrue(_old_predicate(carried),
                        "снятая форма читала флаг внутри промпта — иначе сцена не воспроизводит класс")
        self.assertEqual(scan(dr.Proc(77002, carried, CLAUDE_BIN))["count"], 0)

    def test_the_grouped_short_flag_is_still_the_headless_flag(self):
        """Урок ADR-1192: целый токен — не вся правда, группа флагов читается посимвольно."""
        self.assertEqual(scan(dr.Proc(77003, f"{CLAUDE_BIN} -vp ЗАКАЗ", CLAUDE_BIN))["count"], 1)
        self.assertEqual(scan(dr.Proc(77004, f"{CLAUDE_BIN} --print ЗАКАЗ", CLAUDE_BIN))["count"], 1)


class AbsentObservationIsItsOwnValue(unittest.TestCase):
    """Инв. #17: три исхода различимы, и молчание ни одной двери не становится нулём."""

    def test_a_silent_kernel_leaves_the_candidate_unmeasured(self):
        rep = scan(dr.Proc(80744, SESSION_CMD, None))
        self.assertEqual((rep["count"], rep["unmeasured"], rep["unmeasured_pids"]), (0, 1, [80744]))

    def test_a_silent_argv_door_is_none_and_never_zero(self):
        self.assertIsNone(dr.claude_session_scan(None))
        self.assertIsNone(dr.count_claude_sessions(None))

    def test_an_empty_table_is_measured_and_equal_to_zero(self):
        rep = scan()
        self.assertEqual((rep["count"], rep["unmeasured"]), (0, 0))

    def test_a_non_candidate_without_a_program_is_not_unmeasured(self):
        """Иначе «не измерено» выросло бы на весь список процессов и перестало значить что-либо."""
        rep = scan(dr.Proc(1, "/sbin/launchd", None), dr.Proc(2, "sleep 36000", None))
        self.assertEqual((rep["count"], rep["unmeasured"]), (0, 0))


class BothDoorsArriveAsOneValue(unittest.TestCase):
    """Проводка: «дверь УМЕЕТ» и «ответ ДОШЁЛ» — РАЗНЫЕ утверждения (замер #453)."""

    @staticmethod
    def _run(argv_text, comm_text):
        def run(argv):
            if not argv or argv[0] != "ps":
                return None
            return comm_text if "pid=,comm=" in tuple(argv) else argv_text
        return run

    def test_read_procs_joins_the_two_doors_by_pid(self):
        procs = dr.read_procs(run=self._run(f"80744 {SESSION_CMD}\n80743 {WRAPPER_CMD}\n",
                                            f"80744 {CLAUDE_BIN}\n80743 {PYTHON_BIN}\n"))
        self.assertEqual([(p.pid, p.program) for p in procs],
                         [(80743, PYTHON_BIN), (80744, CLAUDE_BIN)])
        self.assertEqual(dr.count_claude_sessions(procs), 1)

    def test_a_program_path_with_a_space_survives_the_parse(self):
        """Колонка `comm` МОЖЕТ нести пробел (замер 05.12: 34 таких процесса)."""
        spaced = "/Applications/My Tools/claude"
        procs = dr.read_procs(run=self._run(f"77005 {CLAUDE_BIN} -p ЗАКАЗ\n",
                                            f"77005 {spaced}\n"))
        self.assertEqual(procs[0].program, spaced)
        self.assertEqual(dr.count_claude_sessions(procs), 1)

    def test_a_silent_comm_door_does_not_silence_the_argv_door(self):
        procs = dr.read_procs(run=lambda argv: None if "pid=,comm=" in tuple(argv)
                              else f"80744 {SESSION_CMD}\n")
        self.assertEqual(dr.claude_session_scan(procs)["unmeasured"], 1)

    def test_a_silent_argv_door_is_none_for_the_whole_snapshot(self):
        self.assertIsNone(dr.read_procs(run=lambda argv: None))

    def test_a_line_that_does_not_start_with_a_number_is_skipped_not_fatal(self):
        """Разбор обязан пережить строку не своей формы, а не упасть на ней."""
        procs = dr.read_procs(run=self._run(f"PID COMMAND\n\n80744 {SESSION_CMD}\n",
                                            f"PID COMM\n80744 {CLAUDE_BIN}\n"))
        self.assertEqual([p.pid for p in procs], [80744])
        self.assertEqual(dr.count_claude_sessions(procs), 1)

    def test_the_report_carries_the_count_and_the_unmeasured_separately(self):
        """Ответ обязан ДОЙТИ до отчёта: без этого проводка не проверена."""
        rep = dr.collect(dr.Inputs(
            now=dr.datetime(2026, 12, 5, 12, 0, tzinfo=dr.timezone.utc),  # FROZEN-DATE-OK: injected-clock — момент передан входом `now`, стенные часы не читаются
            measure_host=False, launchctl_text="PID\tStatus\tLabel\n", git_log=lambda since: [],
            ps_procs=[dr.Proc(80744, SESSION_CMD, CLAUDE_BIN),
                      dr.Proc(80745, SESSION_CMD, CLAUDE_BIN),
                      dr.Proc(80743, WRAPPER_CMD, PYTHON_BIN),
                      dr.Proc(77006, SESSION_CMD, None)]))
        # Числа РАЗНЫЕ намеренно: равные (1 и 1) не различали бы поля, и перестановка
        # «счёт ↔ не измерено» прошла бы сквозь сцену незамеченной.
        self.assertEqual(rep["claude_sessions"], 2)
        self.assertEqual(rep["claude_sessions_unmeasured"], 1)

    def test_the_report_says_not_measured_when_the_host_is_not_asked(self):
        rep = dr.collect(dr.Inputs(
            now=dr.datetime(2026, 12, 5, 12, 0, tzinfo=dr.timezone.utc),  # FROZEN-DATE-OK: injected-clock — момент передан входом `now`, стенные часы не читаются
            measure_host=False, launchctl_text="PID\tStatus\tLabel\n", git_log=lambda since: []))
        self.assertIsNone(rep["claude_sessions"])
        self.assertIsNone(rep["claude_sessions_unmeasured"])


if __name__ == "__main__":
    unittest.main()

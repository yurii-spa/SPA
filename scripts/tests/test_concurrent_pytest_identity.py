#!/usr/bin/env python3
"""Опознание прогона pytest у сторожа параллельных прогонов — по ТОКЕНАМ argv.

Предмет (карточка `inbox-storozh-parallelnyh-progonov-krichit-sto`, причина 2
из двух; замер цикла #1339, 2026-12-04, живой хост).

Сторож опознавал прогон подстрокой: `if "pytest" not in command`. Замер 04.12
нашёл случай ХУЖЕ записанного в карточке 30.08. Тогда слово лежало в argv
ОБОЛОЧКИ, которая прогон запускала; теперь — в ПРОЗЕ: argv обёртки оркестратора
(`claude_run_with_timeout.py … -- claude -p <ВЕСЬ ПРОМПТ ПРОТОКОЛА>`) несёт
слово `pytest` на символе 3780 из 10996, потому что промпт цитирует
предписанную команду прогона. Настоящих прогонов на машине не было НИ ОДНОГО
(`pgrep -f '-m pytest'` → 0), а сторож печатал:

    🛑 СТОЛКНОВЕНИЕ: ещё 2 pytest в ТОМ ЖЕ дереве
       … Любой прогон здесь сейчас переписывает data/ … числу верить нельзя.

и предлагал `kill -TERM` на СОБСТВЕННУЮ обёртку цикла. То есть обязательная
пред-полётная проверка была ЛОЖНОЙ на КАЖДОМ цикле — и ошибалась в опасную
сторону: велела не верить верному числу приёмки.

Тот же класс, что § «ЛИЧНОСТЬ ПРОЦЕССА» и § ОКНО МУТАЦИОННОГО ПРИБОРА п. 6 в
`.claude/rules/deployment.md`: вопрос задан ТЕКСТОВОМУ ФОРМАТУ, а не миру.

**У каждой отвечающей сцены здесь есть обратная половина.** Починка, которая
гасит аварию, ради которой сторож написан, была бы хуже самой аварии: опасность
#1 — подтверждённая порча `data/` (цикл #352, три прогона в одном дереве).
"""
from __future__ import annotations

import os
import sys
import unittest
from pathlib import Path
from unittest import mock

_REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(_REPO_ROOT))

from scripts import check_concurrent_pytest as ccp  # noqa: E402


#: Дословное начало argv обёртки оркестратора, снятое с живого хоста 04.12
#: (`ps -ww -ax -o command=`, pid 49434). Хвост промпта сокращён, а слово
#: `pytest` сохранено ровно там, где оно стояло — В ПРОЗЕ.
ORCHESTRATOR_WRAPPER_ARGV = (
    "/Users/yuriikulieshov/miniconda3/bin/python3 "
    "/Users/yuriikulieshov/Documents/SPA_Claude/scripts/claude_run_with_timeout.py "
    "--timeout-s 14400 --grace-s 120 --log /tmp/spa_orchestrator.log "
    "--label orchestrator -- /Users/yuriikulieshov/.local/bin/claude -p "
    "ШАГ 0a-ГОЛОД ... ОБЯЗАТЕЛЬНО: ТЕСТЫ ЗЕЛЁНЫЕ до пуша, прогон командой "
    "SPA_ENV=ci PYTHONHASHSEED=0 python3 -m pytest tests/ spa_core/tests/ -q ..."
)

#: И сам `claude`, которому тот же промпт достался аргументом (pid 49435).
CLAUDE_CHILD_ARGV = (
    "/Users/yuriikulieshov/.local/bin/claude -p ШАГ 0a-ГОЛОД ... "
    "python3 -m pytest tests/ spa_core/tests/ -q ..."
)

#: Настоящий предписанный прогон — такой, каким он стоит в `CLAUDE.md`.
REAL_RUN_ARGV = (
    "/Users/yuriikulieshov/miniconda3/bin/python3 -m pytest tests/ "
    "spa_core/tests/ scripts/tests/ -q --tb=short -p no:randomly"
)


def _ps_line(pid: int, command: str, ppid: int = 42) -> str:
    return f"{pid} {ppid} Thu Dec  4 10:00:00 2026 {command}"


def _proc(pid: int, command: str = REAL_RUN_ARGV, *, ppid: int = 42) -> ccp.PytestProc:
    identity, why = ccp.classify_command(command)
    return ccp.PytestProc(pid=pid, ppid=ppid, lstart="Thu Dec  4 10:00:00 2026",
                          command=command, identity=identity, identity_why=why)


class TestClassifyCommand(unittest.TestCase):
    """Дверь опознания. Обе половины: что ПРОГОН и что НЕ прогон."""

    def test_the_2026_12_04_incident_the_orchestrator_wrapper_is_not_a_run(self):
        kind, why = ccp.classify_command(ORCHESTRATOR_WRAPPER_ARGV)
        self.assertEqual(kind, ccp.WORD_ONLY, why)
        self.assertIn("СКРИПТ", why)
        # Контроль самой СЦЕНЫ: слово в этом argv действительно есть — иначе
        # сцена доказывала бы не то, что нужно (её прошёл бы любой код).
        self.assertIn("pytest", ORCHESTRATOR_WRAPPER_ARGV)

    def test_the_claude_child_carrying_the_prompt_is_not_a_run(self):
        kind, why = ccp.classify_command(CLAUDE_CHILD_ARGV)
        self.assertEqual(kind, ccp.WORD_ONLY, why)
        self.assertIn("pytest", CLAUDE_CHILD_ARGV)

    def test_the_prescribed_run_is_a_run(self):
        kind, why = ccp.classify_command(REAL_RUN_ARGV)
        self.assertEqual(kind, ccp.PYTEST_RUN, why)

    def test_bare_pytest_argv0_is_a_run(self):
        for cmd in ("pytest -q", "/tmp/x/.venv/bin/pytest spa_core/tests/",
                    "/usr/local/bin/py.test -q"):
            with self.subTest(cmd=cmd):
                kind, why = ccp.classify_command(cmd)
                self.assertEqual(kind, ccp.PYTEST_RUN, why)

    def test_interpreter_flags_before_m_do_not_hide_the_run(self):
        """Обратная половина `-X`/`-W`: эти флаги берут значение ОТДЕЛЬНЫМ
        токеном, и наивный разбор прочёл бы значение как имя скрипта — то есть
        ПОТЕРЯЛ бы настоящий прогон. Это fail-OPEN, он опаснее ложной тревоги.
        """
        for cmd in ("python3 -u -m pytest tests/",
                    "python3 -X faulthandler -m pytest tests/",
                    "python3 -W ignore::DeprecationWarning -m pytest tests/",
                    "python3 -u -X dev -m pytest tests/",
                    "python3 -mpytest tests/"):
            with self.subTest(cmd=cmd):
                kind, why = ccp.classify_command(cmd)
                self.assertEqual(kind, ccp.PYTEST_RUN, why)

    def test_env_prefix_does_not_hide_the_run(self):
        kind, why = ccp.classify_command(
            "/usr/bin/env SPA_ENV=ci PYTHONHASHSEED=0 python3 -m pytest tests/")
        self.assertEqual(kind, ccp.PYTEST_RUN, why)

    def test_a_shell_that_launches_pytest_is_not_itself_a_run(self):
        """Причина 1 карточки (цикл #426): оболочка и её дочерний pytest — ОДИН
        прогон. Оболочка прогоном не является; её ребёнок стои́т в `ps` своей
        строкой и опознаётся сам.
        """
        kind, why = ccp.classify_command(
            "/bin/zsh -c cd /tmp/spa_c426 && python3 -m pytest tests/ -q")
        self.assertEqual(kind, ccp.WORD_ONLY, why)

    def test_a_non_interpreter_with_its_own_dash_m_is_not_a_run(self):
        """Свидетель РАННЕЙ проверки argv[0], найденный мутацией (цикл #1339).

        Без неё `-m pytest` в собственных флагах НЕ-интерпретатора читается как
        прогон: замер под мутацией `if not head.startswith("python")` → `if
        False` даёт `pytest_run` вместо `word_only`. То есть любая оболочка,
        которой достался флаг `-m`, снова становилась бы «столкновением».
        """
        for cmd in ("/bin/zsh -m pytest tests/", "/bin/sh -m pytest"):
            with self.subTest(cmd=cmd):
                kind, why = ccp.classify_command(cmd)
                self.assertEqual(kind, ccp.WORD_ONLY, why)

    def test_another_module_whose_name_merely_starts_with_pytest(self):
        kind, why = ccp.classify_command("python3 -m pytest_randomly --help")
        self.assertEqual(kind, ccp.WORD_ONLY, why)
        self.assertIn("pytest_randomly", why)

    def test_dash_c_string_is_not_a_run(self):
        kind, why = ccp.classify_command('python3 -c import pytest; print(pytest)')
        self.assertEqual(kind, ccp.WORD_ONLY, why)

    def test_empty_argv_is_unrecognised_not_clean(self):
        """Третий исход (инв. #17): «не разобрано» ≠ «это не pytest»."""
        kind, why = ccp.classify_command("   ")
        self.assertEqual(kind, ccp.UNRECOGNISED, why)
        self.assertIn("опознать нечем", why)

    def test_env_without_a_command_is_unrecognised(self):
        kind, why = ccp.classify_command("/usr/bin/env FOO=bar")
        self.assertEqual(kind, ccp.UNRECOGNISED, why)


class TestListFiltersByIdentity(unittest.TestCase):
    def test_word_only_candidate_is_dropped_from_the_run_list(self):
        raw = "\n".join([
            _ps_line(111, REAL_RUN_ARGV),
            _ps_line(222, ORCHESTRATOR_WRAPPER_ARGV),
        ])
        with mock.patch.object(ccp, "_run", return_value=raw):
            procs = ccp.list_pytest_processes()
        self.assertEqual([p.pid for p in procs], [111])

    def test_word_only_candidate_is_still_RETRIEVABLE_not_silently_lost(self):
        """Молчаливый отсев сделал бы ошибку двери опознания невидимой ровно в
        ту сторону, в которую сторож слепнет. Поэтому `keep` — вход.
        """
        raw = _ps_line(222, ORCHESTRATOR_WRAPPER_ARGV)
        with mock.patch.object(ccp, "_run", return_value=raw):
            named = ccp.list_pytest_processes(keep=(ccp.WORD_ONLY, ccp.UNRECOGNISED))
        self.assertEqual([p.pid for p in named], [222])
        self.assertEqual(named[0].identity, ccp.WORD_ONLY)


class TestProcessFamily(unittest.TestCase):
    def test_ancestors_and_descendants_are_own(self):
        # 1 → 10 → 20 (self) → 30 → 40 ;  50 — сосед (ребёнок 10)
        m = {10: 1, 20: 10, 30: 20, 40: 30, 50: 10}
        family, note = ccp.process_family(m, 20)
        self.assertIsNone(note)
        self.assertEqual(family, {1, 10, 20, 30, 40})

    def test_a_sibling_run_is_NOT_own(self):
        """Обратная половина: прогон, запущенный моим же родителем отдельной
        ветвью, — ЧУЖОЙ прогон. Ошибаться здесь надо в сторону находки.
        """
        m = {10: 1, 20: 10, 50: 10}
        family, _ = ccp.process_family(m, 20)
        self.assertNotIn(50, family)

    def test_missing_map_is_named_not_passed_off_as_no_kin(self):
        family, note = ccp.process_family(None, 777)
        self.assertEqual(family, {777})
        self.assertIsNotNone(note)
        self.assertIn("НЕ ИЗМЕРЕНО", note)

    def test_broken_ancestor_chain_is_named(self):
        family, note = ccp.process_family({20: 99}, 20)
        self.assertIn(20, family)
        self.assertIsNotNone(note)
        self.assertIn("НЕПОЛНОЕ", note)

    def test_a_ppid_cycle_does_not_hang(self):
        family, _ = ccp.process_family({10: 20, 20: 10}, 10)
        self.assertEqual(family, {10, 20})


class TestCollisionRule(unittest.TestCase):
    """Правило столкновения. Родство — ВХОД (`family=`), не окружение."""

    TREE = "/tmp/spa_c1339_scene"

    def _check(self, procs, family):
        with mock.patch.object(ccp, "list_pytest_processes", return_value=procs), \
             mock.patch.object(ccp, "resolve_cwd", return_value=self.TREE), \
             mock.patch.object(ccp, "classify_orphan",
                               return_value=(ccp.ATTENDED, "сцена")), \
             mock.patch.object(ccp, "verdict_readable",
                               return_value=(ccp.READABLE, "сцена")), \
             mock.patch.object(ccp, "_announce_log", return_value=None):
            return ccp.check(self.TREE, self_pid=20, family=family)

    def test_one_own_run_is_not_a_collision(self):
        """Критерий приёмки 1 карточки: ОДИН штатный фоновый прогон ⇒ «чисто»."""
        rep = self._check([_proc(30)], family={20, 30})
        self.assertEqual(rep["status"], "clear")
        self.assertIn("МОЙ", rep["collision_why"])

    def test_one_foreign_run_is_still_a_collision(self):
        """Обратная половина: чужой прогон в моём дереве — по-прежнему находка."""
        rep = self._check([_proc(555)], family={20})
        self.assertEqual(rep["status"], "collision")

    def test_two_runs_in_one_tree_collide_even_when_BOTH_are_own(self):
        """Критерий приёмки 2 и главный fail-OPEN-контроль.

        Опасность #1 — порча `data/` прогонами ДРУГ ДРУГУ (цикл #352, три
        прогона в одном дереве). Сессия, сама запустившая два прогона, обязана
        получить находку: «родство» не делает порчу безопасной.
        """
        rep = self._check([_proc(30), _proc(31)], family={20, 30, 31})
        self.assertEqual(rep["status"], "collision")
        self.assertIn("друг другу", rep["collision_why"])

    def test_no_runs_is_clear(self):
        rep = self._check([], family={20})
        self.assertEqual(rep["status"], "clear")


class TestUnrecognisedInTargetTree(unittest.TestCase):
    TREE = "/tmp/spa_c1339_scene"

    def _check(self, named_only, family):
        with mock.patch.object(ccp, "list_pytest_processes", return_value=[]), \
             mock.patch.object(ccp, "resolve_cwd", return_value=self.TREE), \
             mock.patch.object(ccp, "_announce_log", return_value=None):
            return ccp.check(self.TREE, self_pid=20, family=family,
                             named_only=named_only)

    def test_unparsed_argv_in_my_tree_is_unmeasured_not_clear(self):
        p = ccp.PytestProc(pid=909, ppid=1, lstart="x", command="   ",
                           identity=ccp.UNRECOGNISED, identity_why="пусто")
        rep = self._check([p], family={20})
        self.assertEqual(rep["status"], "unmeasured")
        self.assertIn("НЕ ИЗМЕРЕНО", rep["reason"])

    def test_word_only_in_my_tree_is_NOT_unmeasured(self):
        """Обратная половина: «слово есть, прогона нет» — измеренный ответ, а
        не «не измерено». Иначе каждый цикл получал бы код 2 вместо кода 1 —
        тот же отказ с другой стороны.
        """
        p = _proc(910, ORCHESTRATOR_WRAPPER_ARGV)
        rep = self._check([p], family={20})
        self.assertEqual(rep["status"], "clear")
        self.assertEqual([q["pid"] for q in rep["word_only"]], [910])


class TestBehaviourThroughTheUNCHANGEDApi(unittest.TestCase):
    """Контроль ДИФФЕРЕНЦИАЛЬНЫЙ, и он намеренно не трогает НИ ОДНОГО нового имени.

    Сцены выше падают на чистом `origin/main` потому, что там нет
    `classify_command`/`process_family` — то есть доказывают «новый код
    появился», а не «поведение изменилось». Это разные утверждения, и второе
    сильнее. Эта сцена зовёт РОВНО ту дверь, что существовала до правки
    (`check(target_cwd, self_pid=…)`), и судит ВЕРДИКТ: до правки — `collision`,
    после — `clear`. Замер цикла #1339 на чистом `origin/main`: `collision`.
    """

    def test_the_incident_verdict_through_the_old_door(self):
        tree = "/tmp/spa_c1339_old_api"
        raw = "\n".join([
            _ps_line(49434, ORCHESTRATOR_WRAPPER_ARGV, ppid=45686),
            _ps_line(49435, CLAUDE_CHILD_ARGV, ppid=49434),
        ])
        with mock.patch.object(ccp, "_run", return_value=raw), \
             mock.patch.object(ccp, "resolve_cwd", return_value=tree), \
             mock.patch.object(ccp, "classify_orphan",
                               return_value=(ccp.ATTENDED, "сцена")), \
             mock.patch.object(ccp, "verdict_readable",
                               return_value=(ccp.READABLE, "сцена")), \
             mock.patch.object(ccp, "_announce_log", return_value=None):
            rep = ccp.check(tree, self_pid=20)
        self.assertEqual(rep["status"], "clear",
                         "argv обёртки оркестратора несёт слово `pytest` в ПРОЗЕ "
                         "промпта; прогона нет — вердикт обязан быть «чисто»")

    def test_a_real_run_verdict_through_the_old_door(self):
        """Обратная половина той же двери: настоящий чужой прогон — находка."""
        tree = "/tmp/spa_c1339_old_api"
        raw = _ps_line(777, REAL_RUN_ARGV, ppid=1)
        with mock.patch.object(ccp, "_run", return_value=raw), \
             mock.patch.object(ccp, "resolve_cwd", return_value=tree), \
             mock.patch.object(ccp, "classify_orphan",
                               return_value=(ccp.ATTENDED, "сцена")), \
             mock.patch.object(ccp, "verdict_readable",
                               return_value=(ccp.READABLE, "сцена")), \
             mock.patch.object(ccp, "_announce_log", return_value=None):
            rep = ccp.check(tree, self_pid=20)
        self.assertEqual(rep["status"], "collision")


class TestMainExitCodeOnTheIncident(unittest.TestCase):
    def test_the_incident_exits_0_and_names_the_two_processes(self):
        """Сквозная половина: на сцене 04.12 живой CLI обязан выйти НУЛЁМ."""
        raw = "\n".join([
            _ps_line(49434, ORCHESTRATOR_WRAPPER_ARGV, ppid=45686),
            _ps_line(49435, CLAUDE_CHILD_ARGV, ppid=49434),
        ])
        with mock.patch.object(ccp, "_run", return_value=raw), \
             mock.patch.object(ccp, "process_ppid_map", return_value={45686: 1}), \
             mock.patch.object(ccp, "_announce_log", return_value=None):
            rc = ccp.main(["--cwd", os.getcwd()])
        self.assertEqual(rc, 0)

    def test_a_real_foreign_run_in_my_tree_still_exits_1(self):
        """Обратная половина того же сквозного пути."""
        raw = _ps_line(777, REAL_RUN_ARGV, ppid=1)
        tree = os.getcwd()
        with mock.patch.object(ccp, "_run", return_value=raw), \
             mock.patch.object(ccp, "resolve_cwd", return_value=tree), \
             mock.patch.object(ccp, "process_ppid_map", return_value={}), \
             mock.patch.object(ccp, "classify_orphan",
                               return_value=(ccp.ATTENDED, "сцена")), \
             mock.patch.object(ccp, "verdict_readable",
                               return_value=(ccp.READABLE, "сцена")), \
             mock.patch.object(ccp, "_announce_log", return_value=None):
            rc = ccp.main(["--cwd", tree])
        self.assertEqual(rc, 1)


if __name__ == "__main__":
    unittest.main()

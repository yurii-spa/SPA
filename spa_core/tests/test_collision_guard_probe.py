#!/usr/bin/env python3
"""Контроль пробы приёмки `collision_guard_names_pytest_by_token`.

Правило `.claude/rules/acceptance.md` п. 3: новая проба регистрируется ТОЛЬКО
с тестом, где она зелена на ЦЕЛОМ контуре и красна на КАЖДОМ порванном звене —
с названным звеном, — и где она НЕ проходит подстрокой (ADR-333).

Каждое звено здесь рвётся в ОДНОРАЗОВОЙ копии прибора, живое дерево не
тронуто. Звенья — не выдумка: три из них воспроизводят ровно те редакции
починки, которые выглядят правильными и ломают предмет:

* звено «подстрока вернулась» — поведение `origin/main` до цикла #1339;
* звено «родство оправдывает порчу» — наивный Вариант 1 карточки, который
  гасит аварию #1 (цикл #352, три прогона в одном дереве);
* звено «флаг со значением теряет прогон» — наивный разбор `-X faulthandler`,
  fail-OPEN, то есть ошибка в ОПАСНУЮ сторону.
"""
from __future__ import annotations

import shutil
import sys
import unittest
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(_REPO_ROOT))

from spa_core.monitoring import card_acceptance as ca  # noqa: E402

PROBE = "collision_guard_names_pytest_by_token"
GUARD_REL = "scripts/check_concurrent_pytest.py"
SIBLING_REL = "scripts/check_undelivered_work.py"


class CollisionGuardProbeControl(unittest.TestCase):
    def setUp(self) -> None:
        import tempfile
        self._tmp = tempfile.mkdtemp(prefix="cguard_probe_")
        self.addCleanup(shutil.rmtree, self._tmp, True)
        self.root = Path(self._tmp)
        (self.root / "scripts").mkdir(parents=True)
        shutil.copy2(_REPO_ROOT / GUARD_REL, self.root / GUARD_REL)
        if (_REPO_ROOT / SIBLING_REL).is_file():
            shutil.copy2(_REPO_ROOT / SIBLING_REL, self.root / SIBLING_REL)

    def _run(self, arg: str | None = None):
        return ca.PROBES[PROBE](arg, repo_root=str(self.root))

    def _mutate(self, old: str, new: str) -> None:
        path = self.root / GUARD_REL
        src = path.read_text(encoding="utf-8")
        # Якорь обязан быть УНИКАЛЕН: правка, ушедшая в чужое место, читалась бы
        # как «звено порвать не удалось», то есть как зелёный контроль.
        self.assertEqual(src.count(old), 1,
                         f"якорь звена не уникален ({src.count(old)} вхождений)")
        path.write_text(src.replace(old, new), encoding="utf-8")

    # ── целый контур ────────────────────────────────────────────────────────
    def test_whole_contour_is_satisfied(self):
        state, why = self._run()
        self.assertEqual(state, ca.SATISFIED, why)
        self.assertIn("шести сценах", why)

    # ── звено: прибора нет ──────────────────────────────────────────────────
    def test_missing_instrument_is_unmeasured_not_satisfied(self):
        (self.root / GUARD_REL).unlink()
        state, why = self._run()
        self.assertEqual(state, ca.UNMEASURED, why)
        self.assertIn("нет в дереве", why)

    # ── звено: прибор не ввозится ───────────────────────────────────────────
    def test_unimportable_instrument_is_unmeasured(self):
        (self.root / GUARD_REL).write_text("def (\n", encoding="utf-8")
        state, why = self._run()
        self.assertEqual(state, ca.UNMEASURED, why)
        self.assertIn("не ввозится", why)

    # ── звено: двери опознания нет ──────────────────────────────────────────
    def test_instrument_without_the_token_door_is_unmeasured(self):
        self._mutate("def classify_command(command: str)",
                     "def _classify_command_renamed(command: str)")
        state, why = self._run()
        self.assertEqual(state, ca.UNMEASURED, why)
        self.assertIn("classify_command", why)

    # ── звено: ПОДСТРОКА вернулась (поведение до цикла #1339) ───────────────
    def test_substring_recognition_restored_is_not_satisfied(self):
        self._mutate('    tokens = command.split()\n',
                     '    return PYTEST_RUN, "подстрока"\n    tokens = command.split()\n')
        state, why = self._run()
        self.assertEqual(state, ca.NOT_SATISFIED, why)
        self.assertIn("инцидент 04.12", why)

    # ── звено: родство ОПРАВДЫВАЕТ порчу (наивный Вариант 1) ────────────────
    def test_family_exempting_two_runs_is_not_satisfied(self):
        """Главный fail-OPEN-контроль: починка, ГАСЯЩАЯ аварию #1, обязана
        краснеть. Два прогона в одном дереве портят `data/` друг другу, и то,
        что оба запустила одна сессия, порчу безопасной не делает.
        """
        self._mutate("    if len(same_cwd) >= 2:",
                     "    if len([p for p in same_cwd if not p.own]) >= 2:")
        state, why = self._run()
        self.assertEqual(state, ca.NOT_SATISFIED, why)
        self.assertIn("ДВА прогона в одном дереве", why)

    # ── звено: флаг со ЗНАЧЕНИЕМ теряет настоящий прогон ────────────────────
    def test_losing_a_real_run_on_a_value_flag_is_not_satisfied(self):
        self._mutate('_PY_VALUE_FLAGS = frozenset({"-W", "-X", "--check-hash-based-pycs"})',
                     '_PY_VALUE_FLAGS = frozenset()')
        state, why = self._run()
        self.assertEqual(state, ca.NOT_SATISFIED, why)
        self.assertIn("fail-OPEN", why)

    # ── звено: прогон в ДРУГОМ дереве потерян ───────────────────────────────
    def test_dropping_the_other_tree_section_is_not_satisfied(self):
        self._mutate('        "other_cwd": [vars(p) for p in other_cwd],',
                     '        "other_cwd": [],')
        state, why = self._run()
        self.assertEqual(state, ca.NOT_SATISFIED, why)
        self.assertIn("может замедлить", why)

    # ── звено: третий исход схлопнут в «чисто» ──────────────────────────────
    def test_collapsing_the_third_outcome_is_not_satisfied(self):
        self._mutate("    if unrecognised_here and status == \"clear\":",
                     "    if False and unrecognised_here:")
        state, why = self._run()
        self.assertEqual(state, ca.NOT_SATISFIED, why)
        self.assertIn("НЕ РАЗОБРАН", why)

    # ── звено: оболочка снова считается прогоном ────────────────────────────
    def test_counting_the_launching_shell_as_a_run_is_not_satisfied(self):
        self._mutate('    if not head.startswith("python"):',
                     '    if False:')
        state, why = self._run()
        self.assertEqual(state, ca.NOT_SATISFIED, why)

    # ── проба не проходит ПОДСТРОКОЙ и не принимает аргумента ───────────────
    def test_probe_refuses_an_argument(self):
        state, why = self._run("какой-то-файл.md")
        self.assertEqual(state, ca.UNMEASURED, why)
        self.assertIn("не принимает аргумента", why)

    def test_prose_about_tokens_does_not_satisfy_the_probe(self):
        """ADR-333: проба меряет ИСХОД, а не наличие слов. Прибор, который
        только РАССКАЗЫВАЕТ про опознание по токенам, обязан краснеть.
        """
        (self.root / GUARD_REL).write_text(
            '"""Опознание прогона pytest по ТОКЕНАМ argv, classify_command, '
            'process_family, PYTEST_RUN, WORD_ONLY, UNRECOGNISED."""\n',
            encoding="utf-8")
        state, why = self._run()
        self.assertEqual(state, ca.UNMEASURED, why)

    def test_the_probe_is_registered(self):
        self.assertIn(PROBE, ca.PROBES)


if __name__ == "__main__":
    unittest.main()

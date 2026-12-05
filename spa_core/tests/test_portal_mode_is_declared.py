"""Контроль пробы приёмки `portal_mode_is_declared_not_guessed` (ADR-1195, цикл #1353).

Проба заявляет ИСХОД: портал владельца берёт режим ИЗ ОБЪЯВЛЕНИЯ источника, а не
угадывает его по подстроке, и взвод книги — отдельный вопрос с тремя исходами. Правило
`.claude/rules/acceptance.md` п. 3 требует у новой пробы контроль В ОБЕ СТОРОНЫ: зелёная
на целом контуре и красная на КАЖДОМ порванном звене — с названным звеном.

Каждое звено рвётся в ОДНОРАЗОВОЙ копии настоящего прибора (`scripts/cartographer/`), а
не подменой строк в ответе: проба обязана мерить прибор, а не прозу о нём. Поэтому
последняя проверка файла — что проба НЕ проходит подстрокой (ADR-333): дерево, где у
прибора осталось только имя двери, пробу не удовлетворяет.

FROZEN-DATE-OK: no-dates — ни одна сцена этого файла о сроках не судит.
"""
from __future__ import annotations

import os
import shutil
import tempfile
import unittest

from spa_core.monitoring import card_acceptance as ca

PROBE = "portal_mode_is_declared_not_guessed"
REPO = ca.REPO_ROOT
_SRC = os.path.join(REPO, "scripts", "cartographer")

# Подстрочная ветка ДОСЛОВНО в том виде, в котором она жила на origin/main до ADR-1195.
_GUESS_BRANCH = """    mode = _MODE_WORDS.get(text)
    if mode is None:
        for word, value in _MODE_WORDS.items():
            if word in text:
                mode = value
                break
"""
_EXACT_ONLY = "    mode = _MODE_WORDS.get(text)\n"


def _tree(**mutate):
    """Одноразовое дерево с НАСТОЯЩИМ прибором портала; `mutate` правит его байты."""
    td = tempfile.mkdtemp(prefix="c1353probe")
    dst = os.path.join(td, "scripts", "cartographer")
    shutil.copytree(_SRC, dst)
    path = os.path.join(dst, "investments.py")
    with open(path, encoding="utf-8") as fh:
        src = fh.read()
    for old, new in mutate.get("edits", ()):
        assert src.count(old) == 1, f"якорь не уникален ({src.count(old)}): {old[:60]!r}"
        src = src.replace(old, new)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(src)
    return td


def _ask(repo_root):
    return ca._probe_portal_mode_is_declared_not_guessed(None, repo_root=repo_root)


class TheProbeIsGreenOnTheWholeCircuit(unittest.TestCase):
    def test_the_real_tree_satisfies_the_probe(self):
        verdict, why = _ask(REPO)
        self.assertEqual(verdict, ca.SATISFIED, why)
        self.assertIn("ИЗ ОБЪЯВЛЕНИЯ", why)

    def test_the_probe_is_registered_under_its_name(self):
        self.assertIn(PROBE, ca.PROBES)
        self.assertIs(ca.PROBES[PROBE],
                      ca._probe_portal_mode_is_declared_not_guessed)

    def test_an_argument_is_refused_rather_than_ignored(self):
        verdict, why = ca.PROBES[PROBE]("что-нибудь")
        self.assertEqual(verdict, ca.UNMEASURED)
        self.assertIn("не принимает аргумента", why)


class TheProbeIsRedOnEveryBrokenLink(unittest.TestCase):
    def tearDown(self):
        for td in getattr(self, "_trees", ()):
            shutil.rmtree(td, ignore_errors=True)

    def _broken(self, edits):
        self._trees = getattr(self, "_trees", [])
        td = _tree(edits=edits)
        self._trees.append(td)
        return _ask(td)

    def test_link_one_restoring_the_substring_guess_turns_the_probe_red(self):
        """Звено 1 — ровно та авария, из-за которой проба написана."""
        verdict, why = self._broken([(_EXACT_ONLY, _GUESS_BRANCH)])
        self.assertEqual(verdict, ca.NOT_SATISFIED, why)
        self.assertIn("подстрока предметом НЕ является", why)
        self.assertIn("'not_live' -> REAL", why)

    def test_link_two_a_door_that_stopped_reading_turns_the_probe_red(self):
        """Звено 2 — обратная половина. Без неё «всегда UNKNOWN» прошло бы пробу."""
        verdict, why = self._broken([(_EXACT_ONLY, "    mode = None\n")])
        self.assertEqual(verdict, ca.NOT_SATISFIED, why)
        self.assertIn("объявление читается", why)
        self.assertIn("перестала понимать слова самих источников", why)

    def test_link_three_a_negation_reaching_the_owner_as_real_turns_it_red(self):
        """Звено 3 — сквозь весь прибор: дверь честна, а снимок всё равно «доказал» REAL.

        Рвётся НЕ дверь режима, а вывод о реальном капитале, — иначе звено 3 было бы
        неотличимо от звена 1 и ловило бы тот же дефект дважды.
        """
        verdict, why = self._broken([
            ("    real_proven = any(s['mode'] == 'REAL' for s in sources)\n",
             "    real_proven = True\n")])
        self.assertEqual(verdict, ca.NOT_SATISFIED, why)
        self.assertIn("сквозь прибор", why)
        self.assertIn("real_capital_proven", why)

    def test_link_four_an_absent_arming_door_turns_the_probe_red(self):
        verdict, why = self._broken([("def declared_arming(", "def _removed_arming(")])
        self.assertEqual(verdict, ca.NOT_SATISFIED, why)
        self.assertIn("взвод", why)
        self.assertIn("нет двери взвода", why)

    def test_link_four_collapsing_unmeasured_into_advisory_turns_it_red(self):
        """Подстановка одной из сторон: «поля нет» начинает значить «советует»."""
        verdict, why = self._broken([
            ("    if field not in doc:\n        return None, _evidence(",
             "    if field not in doc:\n        return False, _evidence(")])
        self.assertEqual(verdict, ca.NOT_SATISFIED, why)
        self.assertIn("тремя исходами", why)
        self.assertIn("неотличимым от «советует»", why)


class AbsenceOfTheToolIsAThirdOutcomeNotAPass(unittest.TestCase):
    def test_a_tree_without_the_tool_is_unmeasured_with_a_named_reason(self):
        with tempfile.TemporaryDirectory() as td:
            verdict, why = _ask(td)
        self.assertEqual(verdict, ca.UNMEASURED)
        self.assertIn("не ввезён", why)
        self.assertIn("НЕ ИЗМЕРЕНО", why)

    def test_the_probe_does_not_pass_on_a_name_without_behaviour(self):
        """ADR-333: проба НЕ проходит подстрокой. Дерево, где от двери осталось только
        имя, пробу не удовлетворяет — иначе зелёный вердикт означал бы «слово нашлось».
        """
        self._trees = [_tree(edits=[
            ("def declared_arming(doc, field, where, mode):",
             "def declared_arming(doc, field, where, mode):\n    return None, None"),
        ])]
        verdict, why = _ask(self._trees[0])
        shutil.rmtree(self._trees[0], ignore_errors=True)
        self.assertEqual(verdict, ca.NOT_SATISFIED, why)
        self.assertIn("тремя исходами", why)
        self.assertIn("вместо (True, False, None)", why)


if __name__ == "__main__":
    unittest.main()

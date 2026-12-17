#!/usr/bin/env python3
"""Контроль пробы `the_detector_reads_the_dotted_module_item_form` (ADR-1293).

Правило приёмки (`.claude/rules/acceptance.md`, п. 3): новая проба
регистрируется ТОЛЬКО с контролем, где она зелена на целом контуре и КРАСНА на
КАЖДОМ порванном звене — с НАЗВАННЫМ звеном, и где она НЕ проходит подстрокой
(ADR-333).

Звенья контура, и каждое рвётся отдельной сценой на КОПИИ дерева:

1. формы нет вовсе (чистая вершина) ⇒ `not_satisfied`;
2. форма есть, но объявлена МИМО закрытого перечня `ITEM_FORMS` ⇒ `not_satisfied`;
3. дверь отвечает о ФОРМЕ ЗАПИСИ, а не о провенансе ⇒ `not_satisfied`;
4. дверь зачла ПАКЕТ за модуль ⇒ `not_satisfied`;
5. у прибора ширины завелась СВОЯ копия двери ⇒ `not_satisfied`;
6. живой пары в дереве нет ⇒ `unmeasured` (НЕ «пробы нет»);
7. детектор не разбирается ⇒ `unmeasured` с названной причиной.

Третий исход предъявлен ОТДЕЛЬНО от второго: «не измерено» и «не выполнено» —
разные ответы (инв. #17), и проба, у которой они совпали бы, мерой не является.
"""
from __future__ import annotations

import importlib.util
import pathlib
import shutil
import sys
import tempfile
import unittest

_REPO = pathlib.Path(__file__).resolve().parents[2]
_PROBE = "the_detector_reads_the_dotted_module_item_form"
_DETECTOR_REL = "spa_core/monitoring/known_member_probe_census.py"
_WIDTH_REL = "scripts/unread_probe_form_census.py"
_SUBJECT_REL = "spa_core/tests/_orphan_producer.py"
_BATTERY_REL = "spa_core/tests/test_ci_control_verdict_wiring.py"
_MEMBER_REL = "spa_core/monitoring/findings_bridge.py"

#: Файлы, без которых вопрос не задаётся вовсе. Копируется РОВНО они: копия
#: целого дерева стоила бы минуты на сцену, а предмет контроля — вердикт пробы.
_NEEDED = (_DETECTOR_REL, _WIDTH_REL, _SUBJECT_REL, _BATTERY_REL, _MEMBER_REL)


def _acceptance():
    spec = importlib.util.spec_from_file_location(
        "ca_dotted_probe_control", _REPO / "spa_core/monitoring/card_acceptance.py")
    mod = importlib.util.module_from_spec(spec)          # type: ignore[arg-type]
    sys.modules["ca_dotted_probe_control"] = mod
    spec.loader.exec_module(mod)                         # type: ignore[union-attr]
    return mod


CA = _acceptance()


class DottedModuleFormProbeControl(unittest.TestCase):
    """Проба зелена на целом контуре и красна на КАЖДОМ порванном звене."""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tree = pathlib.Path(self._tmp.name)
        self.addCleanup(self._tmp.cleanup)
        for rel in _NEEDED:
            dst = self.tree / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(_REPO / rel, dst)

    # ── инструмент ──────────────────────────────────────────────────────────

    def _ask(self) -> tuple[str, str]:
        return CA.PROBES[_PROBE](None, repo_root=str(self.tree))

    def _patch(self, rel: str, old: str, new: str) -> None:
        path = self.tree / rel
        source = path.read_text(encoding="utf-8")
        self.assertEqual(source.count(old), 1,
                         f"якорь {old!r} в {rel} встречается не один раз — "
                         "сцена рвала бы не то звено")
        path.write_text(source.replace(old, new), encoding="utf-8")

    # ── целый контур ────────────────────────────────────────────────────────

    def test_the_probe_is_green_on_the_whole_wiring(self):
        outcome, why = self._ask()
        self.assertEqual(outcome, CA.SATISFIED, why)
        self.assertIn("dotted_module", why)

    def test_the_probe_is_registered_under_its_name(self):
        self.assertIn(_PROBE, CA.PROBES)

    def test_the_probe_refuses_an_argument(self):
        outcome, why = CA.PROBES[_PROBE]("some/file.py", repo_root=str(self.tree))
        self.assertEqual(outcome, CA.UNMEASURED)
        self.assertIn("аргумент", why)

    # ── звено 1: формы нет вовсе ────────────────────────────────────────────

    def test_red_when_the_door_of_provenance_is_absent(self):
        self._patch(_DETECTOR_REL, "def names_a_module(", "def _gone_names_a_module(")
        outcome, why = self._ask()
        self.assertEqual(outcome, CA.NOT_SATISFIED, why)
        self.assertIn("names_a_module", why)

    def test_red_when_the_form_never_reaches_the_verdict(self):
        """Дверь есть, вердикт её не читает ⇒ пробы у живой пары НЕ ВИДНО.

        Звено отдельное от «двери нет»: дверь можно провести и не позвать, и
        тогда `no_probe` о живом члене остаётся признанием «я не смотрел».
        """
        self._patch(_DETECTOR_REL,
                    "            if in_tree(sub.value):\n"
                    "                return ITEM_DOTTED_MODULE",
                    "            if False:\n"
                    "                return ITEM_DOTTED_MODULE")
        outcome, why = self._ask()
        self.assertEqual(outcome, CA.NOT_SATISFIED, why)
        self.assertIn("НЕ ВИДИТ", why)

    # ── звено 2: форма мимо закрытого перечня ───────────────────────────────

    def test_red_when_the_form_is_declared_outside_the_closed_list(self):
        self._patch(_DETECTOR_REL,
                    "                               ITEM_DECLARED_SLOT, ITEM_DOTTED_MODULE)",
                    "                               ITEM_DECLARED_SLOT)")
        outcome, why = self._ask()
        self.assertEqual(outcome, CA.NOT_SATISFIED, why)
        self.assertIn("ITEM_FORMS", why)

    # ── звено 3: форма записи вместо провенанса ─────────────────────────────

    def test_red_when_the_door_answers_about_the_shape_not_the_tree(self):
        """Самое дорогое звено: так за имя члена прошла бы `'self.data_dir'`."""
        self._patch(_DETECTOR_REL,
                    "    module = pathlib.Path(root).joinpath(*parts[:-1]) / (parts[-1] + \".py\")\n"
                    "    return module.is_file()",
                    "    return True")
        outcome, why = self._ask()
        self.assertEqual(outcome, CA.NOT_SATISFIED, why)
        self.assertIn("провенанс", why.lower())

    def test_red_when_the_door_ignores_the_tree_for_this_literal_alone(self):
        """РАЗЛИЧАЮЩАЯ сцена для половины провенанса — построена РУКАМИ.

        Сцена «дверь всегда True» эту половину НЕ различает: там успевает
        отказать половина ПРОЗЫ (`'self.data_dir'` тоже становится членом), и
        мутация, снявшая половину провенанса, ВЫЖИВАЕТ при зелёном наборе
        (замер #1471). Различает её дверь, игнорирующая дерево РОВНО для
        одного литерала: тогда отвечает ТОЛЬКО нужная половина.
        """
        self._patch(_DETECTOR_REL,
                    "    if not _DOTTED_NAME.match(dotted):\n        return False",
                    "    if dotted == \"spa_core.monitoring.findings_bridge\":\n"
                    "        return True\n"
                    "    if not _DOTTED_NAME.match(dotted):\n        return False")
        outcome, why = self._ask()
        self.assertEqual(outcome, CA.NOT_SATISFIED, why)
        self.assertIn("провенанс", why.lower())

    def test_red_when_the_door_lets_prose_through_alone(self):
        """РАЗЛИЧАЮЩАЯ сцена для половины ПРОЗЫ — тоже построена РУКАМИ.

        Половины «провенанс» и «проза» взаимно прикрывают друг друга на сцене
        «дверь всегда True», и мутация, снявшая любую из них, там ВЫЖИВАЕТ
        (замер #1471: M19 пережила 33 зелёных теста). Различает её дверь,
        ошибающаяся РОВНО на прозе: тогда отвечает только эта половина.
        """
        self._patch(_DETECTOR_REL,
                    "    if not _DOTTED_NAME.match(dotted):\n        return False",
                    "    if dotted == \"self.data_dir\":\n"
                    "        return True\n"
                    "    if not _DOTTED_NAME.match(dotted):\n        return False")
        outcome, why = self._ask()
        self.assertEqual(outcome, CA.NOT_SATISFIED, why)
        self.assertIn("self.data_dir", why)

    # ── звено 4: пакет зачтён за модуль ─────────────────────────────────────

    def test_red_when_a_package_is_counted_as_a_module(self):
        (self.tree / "spa_core/monitoring/__init__.py").write_text("", encoding="utf-8")
        self._patch(_DETECTOR_REL,
                    "    return module.is_file()",
                    "    return module.is_file() or (pathlib.Path(root)"
                    ".joinpath(*parts) / \"__init__.py\").is_file()")
        outcome, why = self._ask()
        self.assertEqual(outcome, CA.NOT_SATISFIED, why)
        self.assertIn("акет", why)

    # ── звено 5: вторая копия двери ─────────────────────────────────────────

    def test_red_when_the_width_census_grows_its_own_copy_of_the_door(self):
        path = self.tree / _WIDTH_REL
        path.write_text(path.read_text(encoding="utf-8")
                        + "\n\ndef names_a_module(root, dotted):\n    return False\n",
                        encoding="utf-8")
        outcome, why = self._ask()
        self.assertEqual(outcome, CA.NOT_SATISFIED, why)
        self.assertIn("копия", why)

    # ── звено 6: живой пары нет ⇒ НЕ ИЗМЕРЕНО, а не «пробы нет» ─────────────

    def test_unmeasured_when_the_live_pair_is_gone(self):
        (self.tree / _BATTERY_REL).unlink()
        outcome, why = self._ask()
        self.assertEqual(outcome, CA.UNMEASURED, why)
        self.assertIn(_BATTERY_REL, why)

    def test_unmeasured_when_the_live_battery_stops_naming_the_member(self):
        self._patch(_BATTERY_REL, "spa_core.monitoring.findings_bridge",
                    "spa_core.monitoring.other_thing")
        outcome, why = self._ask()
        self.assertEqual(outcome, CA.UNMEASURED, why)

    # ── звено 7: детектор не разбирается ⇒ НЕ ИЗМЕРЕНО с причиной ───────────

    def test_unmeasured_with_a_named_cause_when_the_detector_is_broken(self):
        """Причина НАЗВАНА, и её род — часть ответа, а не украшение.

        Первая редакция сцены дописывала `this is not python` и ждала
        `SyntaxError`: строка РАЗБИРАЕТСЯ (это выражение), и настоящей причиной
        вышел `NameError`. Сцена чинится, а не ожидание: тип причины обязан
        прийти ОТ МИРА, и ради этого рвутся ОБА рода — разбор и исполнение.
        """
        path = self.tree / _DETECTOR_REL
        whole = path.read_text(encoding="utf-8")
        path.write_text(whole + "\ndef (\n", encoding="utf-8")
        outcome, why = self._ask()
        self.assertEqual(outcome, CA.UNMEASURED, why)
        self.assertIn("SyntaxError", why)

        path.write_text(whole + "\nraise RuntimeError('дверь взорвалась')\n",
                        encoding="utf-8")
        outcome, why = self._ask()
        self.assertEqual(outcome, CA.UNMEASURED, why)
        self.assertIn("RuntimeError", why)

    def test_unmeasured_when_the_detector_is_absent(self):
        (self.tree / _DETECTOR_REL).unlink()
        outcome, why = self._ask()
        self.assertEqual(outcome, CA.UNMEASURED, why)
        self.assertIn("детектора нет", why)

    # ── проба НЕ проходит подстрокой (ADR-333) ─────────────────────────────

    def test_the_probe_does_not_pass_on_a_mere_mention_of_the_form(self):
        """Слово в тексте пробой не является: дверь обязана ОТВЕЧАТЬ."""
        path = self.tree / _DETECTOR_REL
        source = path.read_text(encoding="utf-8")
        source = source.replace("def names_a_module(", "def _hidden_names_a_module(")
        source += ('\n# dotted_module ITEM_DOTTED_MODULE names_a_module — '
                   'одно упоминание, ни одного ответа\n')
        path.write_text(source, encoding="utf-8")
        outcome, why = self._ask()
        self.assertEqual(outcome, CA.NOT_SATISFIED, why)

    # ── три исхода РАЗЛИЧИМЫ ───────────────────────────────────────────────

    def test_the_three_outcomes_are_distinct(self):
        self.assertEqual(len({CA.SATISFIED, CA.NOT_SATISFIED, CA.UNMEASURED}), 3)


if __name__ == "__main__":
    unittest.main()

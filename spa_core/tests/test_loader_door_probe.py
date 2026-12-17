"""Контроль пробы приёмки `the_loader_import_door_is_read_by_the_detector`.

# LLM_FORBIDDEN

`.claude/rules/acceptance.md` п. 3: новая проба регистрируется ТОЛЬКО с
тестом, где она ЗЕЛЕНА на целом контуре и КРАСНА на КАЖДОМ порванном звене —
с названным звеном, — и где она НЕ проходит ПОДСТРОКОЙ (ADR-333).

Контур собирается в одноразовом дереве из НАСТОЯЩИХ файлов: детектор
`spa_core/monitoring/known_member_probe_census.py` и четыре ЖИВЫЕ батареи,
ввозящие свой прибор ТОЛЬКО загрузчиком. Сцена ломает по одному звену за раз
и читает ПРИЧИНУ, а не только цвет: проба, краснеющая не тем, контролем не
подтверждается.

Литеральных дат в файле нет ни одной: о свежести проба не судит, дверей к
календарю, pid, сети и подпроцессам у неё нет по построению.
"""
from __future__ import annotations

import pathlib
import shutil
import sys
import tempfile
import unittest

_REPO = pathlib.Path(__file__).resolve().parents[2]
if str(_REPO) not in sys.path:
    sys.path.insert(0, str(_REPO))

from spa_core.monitoring import card_acceptance as ca  # noqa: E402

_PROBE_NAME = "the_loader_import_door_is_read_by_the_detector"
_DETECTOR = "spa_core/monitoring/known_member_probe_census.py"


def _circuit(tmp: str) -> pathlib.Path:
    """Одноразовое дерево: детектор + ЧЕТЫРЕ живые батареи-известных члена."""
    root = pathlib.Path(tmp)
    rels = [_DETECTOR] + [battery for _s, battery, _f in ca._LOADER_ONLY_BATTERIES]
    for rel in rels:
        dst = root / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(_REPO / rel, dst)
    return root


def _ask(root: pathlib.Path) -> tuple[str, str]:
    return ca.PROBES[_PROBE_NAME](None, repo_root=str(root))


def _break(root: pathlib.Path, old: str, new: str) -> None:
    path = root / _DETECTOR
    source = path.read_text(encoding="utf-8")
    assert source.count(old) == 1, f"якорь не уникален: {source.count(old)}"
    path.write_text(source.replace(old, new), encoding="utf-8")


class TheProbeIsGreenOnTheWholeCircuit(unittest.TestCase):

    def test_the_registry_knows_the_probe(self):
        self.assertIn(_PROBE_NAME, ca.PROBES)

    def test_the_whole_circuit_is_satisfied(self):
        with tempfile.TemporaryDirectory() as tmp:
            status, why = _ask(_circuit(tmp))
        self.assertEqual(status, ca.SATISFIED, why)
        self.assertIn("4", why, "число предъявленных живых батарей не названо")

    def test_the_control_names_known_members_on_both_sides(self):
        """Набор известных членов вычитан РУКАМИ и несёт ФОРМУ ввоза у каждого.

        Форм ввоза четыре, и чинились они разным: одним членом контроль был бы
        односторонним по форме, а не только по числу.
        """
        self.assertGreaterEqual(len(ca._LOADER_ONLY_BATTERIES), 4)
        for subject, battery, form in ca._LOADER_ONLY_BATTERIES:
            self.assertTrue((_REPO / subject).is_file(), subject)
            self.assertTrue((_REPO / battery).is_file(), battery)
            self.assertTrue(form.strip(), f"форма ввоза у {subject} не названа")


class EachBrokenLinkTurnsTheProbeRed(unittest.TestCase):
    """Каждое звено рвётся ОТДЕЛЬНО, и читается ПРИЧИНА, а не только цвет."""

    def test_a_detector_without_the_loader_door_is_not_satisfied(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = _circuit(tmp)
            _break(root, "def loader_bindings(", "def loader_bindings_renamed(")
            status, why = _ask(root)
        self.assertEqual(status, ca.NOT_SATISFIED, why)
        self.assertIn("loader_bindings", why)

    def test_a_door_that_is_not_poured_into_the_bindings_is_not_satisfied(self):
        """ПОДСТРОКОЙ не проходит: дверь на месте и названа в тексте, а в
        привязки батареи не влита — проба обязана краснеть."""
        with tempfile.TemporaryDirectory() as tmp:
            root = _circuit(tmp)
            _break(root, "    mods |= loader_bindings(tree, keys)\n    return mods, funcs",
                   "    return mods, funcs")
            status, why = _ask(root)
        self.assertEqual(status, ca.NOT_SATISFIED, why)
        self.assertIn("НЕ ВИДИТ привязки", why)

    def test_a_detector_binding_a_disposable_copy_is_not_satisfied(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = _circuit(tmp)
            _break(root, '    return "__file__" in src or bool(_names(value) & live)',
                   "    return True")
            status, why = _ask(root)
        self.assertEqual(status, ca.NOT_SATISFIED, why)
        self.assertIn("ОДНОРАЗОВОМ", why)

    def test_a_detector_binding_the_answer_is_not_satisfied(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = _circuit(tmp)
            _break(root,
                   "        if isinstance(sub.value, ast.Name) and sub.value.id in locals_mod:\n"
                   "            return True",
                   "        if _names(sub.value) & locals_mod:\n            return True")
            status, why = _ask(root)
        self.assertEqual(status, ca.NOT_SATISFIED, why)
        self.assertIn("ОТВЕТА", why)

    def test_a_detector_binding_a_sibling_is_not_satisfied(self):
        """Звено рвётся ТАМ, где отвечает ТОЛЬКО половина про соседа.

        Порядок проверок внутри пробы есть часть МЕРЫ: сломай `_is_loader_
        module_call` — и первой краснеет половина про одноразовую копию, то
        есть контроль подтвердил бы не то звено. Поэтому здесь ломается зов
        фабрики, которого не касается ни одна предыдущая сцена (в них фабрики
        нет вовсе).
        """
        with tempfile.TemporaryDirectory() as tmp:
            root = _circuit(tmp)
            _break(root,
                   "    carried, params, joins_live = factory[0], factory[1], factory[2]",
                   "    carried, params, joins_live = factory[0], factory[1], factory[2]\n"
                   "    return True")
            status, why = _ask(root)
        self.assertEqual(status, ca.NOT_SATISFIED, why)
        self.assertIn("СОСЕДА", why)

    def test_a_detector_binding_the_bare_self_is_not_satisfied(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = _circuit(tmp)
            _break(root, '                    if name == "self":\n                        continue',
                   '                    if name == "__never__":\n                        continue')
            status, why = _ask(root)
        self.assertEqual(status, ca.NOT_SATISFIED, why)
        self.assertIn("self", why)


class TheThirdOutcomeIsDistinguishable(unittest.TestCase):
    """Инв. #17: измерено · измерено и равно нулю · НЕ ИЗМЕРЕНО."""

    def test_a_missing_detector_is_unmeasured_not_a_verdict(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = _circuit(tmp)
            (root / _DETECTOR).unlink()
            status, why = _ask(root)
        self.assertEqual(status, ca.UNMEASURED, why)
        self.assertIn("детектора нет", why)

    def test_a_missing_known_member_battery_is_unmeasured_not_a_verdict(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = _circuit(tmp)
            (root / ca._LOADER_ONLY_BATTERIES[0][1]).unlink()
            status, why = _ask(root)
        self.assertEqual(status, ca.UNMEASURED, why)
        self.assertIn("батареи известного члена нет", why)

    def test_an_argument_is_refused_with_a_named_reason(self):
        status, why = ca.PROBES[_PROBE_NAME]("spa_core/monitoring/x.py",
                                             repo_root=str(_REPO))
        self.assertEqual(status, ca.UNMEASURED, why)
        self.assertIn("не принимает аргумента", why)

    def test_an_unparsable_detector_is_unmeasured_not_a_verdict(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = _circuit(tmp)
            (root / _DETECTOR).write_text("def broken(:\n", encoding="utf-8")
            status, why = _ask(root)
        self.assertEqual(status, ca.UNMEASURED, why)
        self.assertIn("не импортируется", why)


if __name__ == "__main__":  # pragma: no cover
    unittest.main()

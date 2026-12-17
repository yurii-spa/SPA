#!/usr/bin/env python3
"""Форма `ITEM_DOTTED_MODULE` детектора ADR-1114 — контроль в ОБЕ стороны.

Предмет (ADR-1293). Детектор читал ПУТЬ члена
(`'spa_core/monitoring/findings_bridge.py'`) и не читал ТОЧЕЧНОЕ имя того же
члена (`'spa_core.monitoring.findings_bridge'`), хотя это ОДИН И ТОТ ЖЕ член в
другой нотации. Замер #1471 нашёл так ровно одного члена класса
(`spa_core/tests/_orphan_producer.py`, батарея
`spa_core/tests/test_ci_control_verdict_wiring.py`).

ПОЧЕМУ ПРОВЕНАНС, А НЕ ФОРМА — и это ИЗМЕРЕНО, а не выведено. Среди 31 литерала
рода `item_form_unread` живёт `'self.data_dir'`: точки и идентификаторы в ней
есть, членом она не является. Дверь, спросившая ТОЛЬКО форму записи, пустила бы
её за имя члена; дверь, спросившая ДЕРЕВО («есть ли такой модуль»), отсекает её,
не отсекая настоящего члена. Обе стороны ниже — сцены на РЕАЛЬНОМ дереве-копии,
а не на регулярном выражении.

Чего эта батарея НЕ утверждает: что проба самого `_orphan_producer` ВЕРНА. Она
утверждает ровно одно — детектор её ВИДИТ.
"""
from __future__ import annotations

import ast
import importlib.util
import pathlib
import sys
import unittest

_REPO = pathlib.Path(__file__).resolve().parents[2]
_DETECTOR_REL = "spa_core/monitoring/known_member_probe_census.py"


def _detector():
    """Детектор, ввезённый ПО ПУТИ из дерева этой батареи (ADR-796)."""
    spec = importlib.util.spec_from_file_location(
        "kmpc_dotted_form", _REPO / _DETECTOR_REL)
    mod = importlib.util.module_from_spec(spec)          # type: ignore[arg-type]
    sys.modules["kmpc_dotted_form"] = mod
    spec.loader.exec_module(mod)                         # type: ignore[union-attr]
    return mod


KM = _detector()

#: Батарея-сцена: живой зов прибора + утверждение, предъявляющее ТОЧЕЧНОЕ имя.
#: Текст один на обе стороны — различает их только ДЕРЕВО, которое спросят.
_BATTERY = '''
import pathlib
from spa_core.tests import _orphan_producer as op

_ROOT = pathlib.Path(__file__).resolve().parents[2]

def test_the_artifact_is_reachable_on_the_real_repo():
    rows = op.measure(_ROOT)["rows"]
    assert "spa_core.monitoring.findings_bridge" in rows[0]["writers"]
'''

_SUBJECT = "spa_core/tests/_orphan_producer.py"


def _form(tree_root: pathlib.Path, battery: str = _BATTERY) -> str | None:
    """Форма имени члена, которую детектор прочтёт в сцене на дереве `tree_root`."""
    probes = KM.probes_in_battery(battery, "spa_core/tests/test_scene.py",
                                  _SUBJECT, "", root=tree_root)
    return probes[0].item_form if probes else None


#: Сцена-батарея прибора `scripts/thing_census.py`: живой зов + утверждение,
#: предъявляющее ТОЧЕЧНОЕ имя модуля и больше ничего. Ни пути, ни заглавной
#: константы в ней нет НАМЕРЕННО — иначе ответ был бы о чужой форме.
_SCENE_BATTERY = '''
import importlib.util
import pathlib

_ROOT = pathlib.Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location(
    "tc", _ROOT / "scripts" / "thing_census.py")
_census = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_census)


def test_a_known_member_is_named_by_its_dotted_module():
    doc = _census.measure(_ROOT)
    assert "spa_core.monitoring.findings_bridge" in doc["rows"]
'''


def _plant(root: pathlib.Path, rel: str, body: str = "x = 1\n") -> None:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(body, encoding="utf-8")


class TheDoorOfProvenance(unittest.TestCase):
    """`names_a_module` — ВОПРОС К ДЕРЕВУ, а не к форме записи."""

    def setUp(self) -> None:
        import tempfile
        self._tmp = tempfile.TemporaryDirectory()
        self.root = pathlib.Path(self._tmp.name)
        self.addCleanup(self._tmp.cleanup)

    def test_a_dotted_name_whose_module_exists_is_a_member_name(self):
        _plant(self.root, "spa_core/monitoring/findings_bridge.py")
        self.assertTrue(
            KM.names_a_module(self.root, "spa_core.monitoring.findings_bridge"))

    def test_the_same_dotted_name_is_refused_where_the_module_is_absent(self):
        """ОБРАТНАЯ половина с РОВНО одним отличием — дерево без файла."""
        self.assertFalse(
            KM.names_a_module(self.root, "spa_core.monitoring.findings_bridge"),
            "дверь ответила о ФОРМЕ записи: такой же литерал в дереве БЕЗ "
            "модуля обязан быть отвергнут, иначе провенанса в ней нет")

    def test_prose_naming_an_attribute_is_not_a_member_name(self):
        """`'self.data_dir'` — ИЗМЕРЕННЫЙ ложный пропуск формы без провенанса."""
        _plant(self.root, "spa_core/monitoring/findings_bridge.py")
        self.assertFalse(KM.names_a_module(self.root, "self.data_dir"))

    def test_a_status_label_is_not_a_member_name(self):
        for label in ("unmeasured", "НЕ ИЗМЕРЕНО", "rows", "asks_ww", "measured"):
            with self.subTest(label=label):
                self.assertFalse(KM.names_a_module(self.root, label))

    def test_a_bare_name_is_not_a_member_name_even_if_its_module_exists(self):
        """Односегментное имя НЕ ЧЛЕН, и шаблон `_DOTTED_NAME` этим не избыточен.

        Без требования ДВУХ сегментов литерал `'push_to_github'` разрешился бы
        в `<корень>/push_to_github.py`, а такой файл в дереве ЕСТЬ: ярлык
        состояния, случайно совпавший с именем модуля верхнего уровня, стал бы
        именем известного члена. Член поверхности назван ОТНОСИТЕЛЬНЫМ путём, и
        голое слово его не называет.
        """
        _plant(self.root, "push_to_github.py")
        self.assertFalse(KM.names_a_module(self.root, "push_to_github"))

    def test_a_package_is_not_a_member_of_the_surface(self):
        """Направление ошибки: расширение формы двигает класс в сторону МЕНЬШЕГО."""
        _plant(self.root, "spa_core/monitoring/__init__.py")
        self.assertFalse(KM.names_a_module(self.root, "spa_core.monitoring"))

    def test_the_tree_is_an_input_with_no_default(self):
        """Умолчания у дерева нет: читатель без корня спросил бы ЧУЖОЙ граф."""
        import inspect
        params = inspect.signature(KM.names_a_module).parameters
        self.assertEqual(params["root"].default, inspect.Parameter.empty)
        battery = inspect.signature(KM.probes_in_battery).parameters["root"]
        self.assertEqual(battery.default, inspect.Parameter.empty)
        self.assertEqual(battery.kind, inspect.Parameter.KEYWORD_ONLY)


class TheFormReachesTheVerdict(unittest.TestCase):
    """Дверь — половина дела; вторая половина в том, что её ЧИТАЕТ вердикт."""

    def setUp(self) -> None:
        import tempfile
        self._tmp = tempfile.TemporaryDirectory()
        self.root = pathlib.Path(self._tmp.name)
        self.addCleanup(self._tmp.cleanup)

    def test_the_detector_names_the_dotted_form_where_the_module_exists(self):
        _plant(self.root, "spa_core/monitoring/findings_bridge.py")
        _plant(self.root, _SUBJECT)
        self.assertEqual(_form(self.root), KM.ITEM_DOTTED_MODULE)

    def test_the_detector_sees_no_probe_where_the_module_is_absent(self):
        """РОВНО одно отличие от прямой половины — отсутствующий модуль."""
        _plant(self.root, _SUBJECT)
        self.assertIsNone(
            _form(self.root),
            "вердикт вынесен по ФОРМЕ записи, а не по провенансу: тот же "
            "литерал в дереве без модуля пробой известного члена не является")

    def test_prose_dotted_attribute_does_not_become_a_probe(self):
        _plant(self.root, _SUBJECT)
        _plant(self.root, "spa_core/monitoring/findings_bridge.py")
        battery = _BATTERY.replace("spa_core.monitoring.findings_bridge",
                                   "self.data_dir")
        self.assertIsNone(_form(self.root, battery))

    def test_the_item_text_agrees_with_the_verdict(self):
        """Отчёт не вправе называть членом то, по чему форма не признана."""
        _plant(self.root, "spa_core/monitoring/findings_bridge.py")
        _plant(self.root, _SUBJECT)
        probes = KM.probes_in_battery(_BATTERY, "spa_core/tests/test_scene.py",
                                      _SUBJECT, "", root=self.root)
        self.assertEqual(probes[0].item, "spa_core.monitoring.findings_bridge")

    def test_a_dotted_name_born_of_the_answer_is_not_a_member(self):
        """Сверка ответа с его же ответом пробой известного члена не является."""
        _plant(self.root, "spa_core/monitoring/findings_bridge.py")
        _plant(self.root, _SUBJECT)
        battery = '''
import pathlib
from spa_core.tests import _orphan_producer as op

_ROOT = pathlib.Path(__file__).resolve().parents[2]

def test_the_artifact_is_reachable_on_the_real_repo():
    rows = op.measure(_ROOT)["rows"]
    assert rows[0]["writers"] == rows[0]["writers"]
'''
        self.assertIsNone(_form(self.root, battery))


class TheFormIsDeclaredOnce(unittest.TestCase):
    """Форма объявлена в ОДНОМ месте, и её читатели ввозят её, а не копируют."""

    def test_the_form_is_named_in_the_closed_list(self):
        self.assertIn(KM.ITEM_DOTTED_MODULE, KM.ITEM_FORMS)

    def test_the_census_of_the_width_imports_the_door_and_has_no_copy(self):
        source = (_REPO / "scripts/unread_probe_form_census.py") \
            .read_text(encoding="utf-8")
        self.assertIn("names_a_module", source,
                      "прибор ширины обязан спрашивать форму ТОЙ ЖЕ дверью")
        tree = ast.parse(source)
        own = [node.name for node in ast.walk(tree)
               if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
               and node.name == "names_a_module"]
        self.assertEqual(own, [], "у прибора ширины появилась СВОЯ копия двери — "
                                  "разойдись она с детектором, прибор называл бы "
                                  "неузнанной формой то, что детектор читает")


class TheWidthCensusAgreesWithTheDetector(unittest.TestCase):
    """Прибор ширины обязан спрашивать форму ТОЙ ЖЕ дверью на ТОМ ЖЕ дереве.

    Научить детектор и не спросить прибор ширины значило бы оставить число
    предмета прежним при починенной двери — то есть рассказывать о ширине
    ошибки, которой уже нет. Сцена даёт ДВА ПРОТИВОПОЛОЖНЫХ ответа на одном и
    том же тексте: различает их РОВНО наличие модуля в судимом дереве.
    """

    def setUp(self) -> None:
        import tempfile
        self._tmp = tempfile.TemporaryDirectory()
        self.root = pathlib.Path(self._tmp.name)
        self.addCleanup(self._tmp.cleanup)
        spec = importlib.util.spec_from_file_location(
            "upfc_dotted", _REPO / "scripts/unread_probe_form_census.py")
        self.upfc = importlib.util.module_from_spec(spec)   # type: ignore[arg-type]
        sys.modules["upfc_dotted"] = self.upfc
        spec.loader.exec_module(self.upfc)                  # type: ignore[union-attr]
        _plant(self.root, "scripts/thing_census.py", "def measure(root):\n"
                                                     "    return {'rows': []}\n")
        _plant(self.root, "spa_core/tests/test_thing_census.py", _SCENE_BATTERY)

    def _genus(self) -> str:
        report = self.upfc.measure(repo_root=self.root,
                                   subjects=["scripts/thing_census.py"],
                                   door=KM)
        return report["rows"][0]["genus"]

    def test_the_missing_door_is_unmeasured_and_not_a_clean_verdict(self):
        """Двери нет ⇒ НЕ ИЗМЕРЕНО с причиной, а не «неузнанных форм не нашлось».

        Перечень `DETECTOR_DOORS` и есть это обещание: пропажа любой двери
        обязана дать отказ, а не падение на полпути и не пустой перечень форм
        (инв. #17).
        """
        self.assertIn("names_a_module", self.upfc.DETECTOR_DOORS)
        blind = type("Blind", (), {})()
        for name in self.upfc.DETECTOR_DOORS:
            if name != "names_a_module":
                setattr(blind, name, getattr(KM, name))
        with self.assertRaises(self.upfc.Refused) as caught:
            self.upfc.measure(repo_root=self.root,
                              subjects=["scripts/thing_census.py"], door=blind)
        self.assertIn("НЕ ИЗМЕРЕНО", str(caught.exception))
        self.assertIn("names_a_module", str(caught.exception))

    def test_the_subject_is_named_where_the_module_is_absent(self):
        self.assertEqual(self._genus(), self.upfc.ITEM_FORM_UNREAD)

    def test_the_subject_is_gone_where_the_module_exists(self):
        """РОВНО одно отличие — названный модуль в судимом дереве ЕСТЬ."""
        _plant(self.root, "spa_core/monitoring/findings_bridge.py")
        self.assertNotEqual(
            self._genus(), self.upfc.ITEM_FORM_UNREAD,
            "прибор ширины по-прежнему числит члена предметом, хотя детектор "
            "его форму ЧИТАЕТ: значит дверь провенанса до него не дошла, и "
            "число ширины говорит об ошибке, которой уже нет")


if __name__ == "__main__":
    unittest.main()

"""Батарея ПРОБЫ приёмки `one_predicate_class_population_is_measured` (ADR-1213).

У пробы приёмки обязана быть СВОЯ батарея, и сцена — МИНИМАЛЬНОЕ дерево
(урок G1171 п. 7): проба читает три файла, и сцена собирает ровно их, правя
текст ОДНИМ якорем с проверкой `count(old) == 1`. Копия всего дерева на сцену
была бы дорогой на Linux (там нет `clonefile`) и точнее не различала бы.

Каждая проверка рвёт РОВНО одно звено и называет его; рядом стои́т обратная
половина — «нерваное дерево НЕ краснеет ни одним звеном».

Урок #1373, применённый здесь дословно: сверять ВЕРДИКТ **И** ПРИЧИНУ, а
подстроку — никогда, если отрицание причины содержит её саму.
"""
from __future__ import annotations

import json
import shutil
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from spa_core.monitoring import card_acceptance as ca

_PROBE = "one_predicate_class_population_is_measured"
_REPO = Path(__file__).resolve().parents[2]
_CENSUS_REL = Path("scripts") / "one_predicate_axis_census.py"
_OFFICE_REL = Path("scripts") / "consume_office_reports.py"
_BASELINE_REL = Path("spa_core") / "tests" / "unwired_scripts_baseline.json"

#: Минимальный читатель: ввоз ОДИН, зов ОДИН, ответ СВЯЗАН и ПЕЧАТАЕТСЯ.
#: Копия живого семитысячного шага сцену не уточнила бы, а стоила бы секунды.
_OFFICE_OK = '''#!/usr/bin/env python3
"""Минимальный читатель сцены: ввоз ОДИН, зов ОДИН, ответ печатается."""
import os

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def main():
    from scripts.one_predicate_axis_census import verdict as _opc_verdict
    _opc_code, _opc_lines, _ = _opc_verdict(REPO_ROOT)
    for _ln in _opc_lines:
        print(f"   {_ln}")
    if _opc_code == 2:
        print("   [НЕ ИЗМЕРЕНО] вердикт не снят")
    return _opc_code


if __name__ == "__main__":
    raise SystemExit(main())
'''


def _scene(tmp: Path, *, office: str = _OFFICE_OK,
           baseline: dict | None = None) -> Path:
    """Собрать минимальное дерево: прибор, читатель, база храповика."""
    root = tmp / "tree"
    (root / "scripts").mkdir(parents=True)
    (root / "spa_core" / "tests").mkdir(parents=True)
    shutil.copy2(_REPO / _CENSUS_REL, root / _CENSUS_REL)
    (root / _OFFICE_REL).write_text(office, encoding="utf-8")
    (root / _BASELINE_REL).write_text(
        json.dumps(baseline if baseline is not None
                   else {"scripts": [], "revealed_by_stricter_detector": {}}),
        encoding="utf-8")
    return root


def _edit(path: Path, old: str, new: str) -> None:
    """ОДИН якорь, и его единственность ИЗМЕРЯЕТСЯ.

    Правка, ушедшая не туда, читалась бы как «звено не несущее» — ровно та
    ошибка, против которой правило `src.count(old) == 1` и написано.
    """
    text = path.read_text(encoding="utf-8")
    assert text.count(old) == 1, f"якорь не уникален ({text.count(old)}): {old[:60]!r}"
    path.write_text(text.replace(old, new), encoding="utf-8")


def _ask(root: Path):
    return ca.PROBES[_PROBE](None, repo_root=str(root))


class TestTheIntactSceneIsSatisfied(unittest.TestCase):
    """Обратная половина батареи: нерваное дерево НЕ краснеет ни одним звеном."""

    def test_the_intact_scene_is_satisfied(self):
        with TemporaryDirectory() as tmp:
            status, why = _ask(_scene(Path(tmp)))
        self.assertEqual(status, ca.SATISFIED, why)
        self.assertIn("население класса ИЗМЕРЕНО", why)
        self.assertIn("мерка различает", why)

    def test_the_live_tree_is_satisfied_too(self):
        """Проба зелена и на ЖИВОМ дереве — иначе она про сцену, а не про мир."""
        status, why = ca.PROBES[_PROBE](None)
        self.assertEqual(status, ca.SATISFIED, why)

    def test_an_argument_is_refused_because_the_criterion_is_whole(self):
        status, why = ca.PROBES[_PROBE]("что-нибудь")
        self.assertEqual(status, ca.UNMEASURED)
        self.assertIn("не принимает аргумента", why)


class TestTheProberMustExistAndDeclareItself(unittest.TestCase):

    def test_a_missing_prober_is_unmeasured_not_satisfied(self):
        with TemporaryDirectory() as tmp:
            root = _scene(Path(tmp))
            (root / _CENSUS_REL).unlink()
            status, why = _ask(root)
        self.assertEqual(status, ca.UNMEASURED, why)
        self.assertIn("не ввозится", why)

    def test_a_prober_that_does_not_parse_is_unmeasured(self):
        with TemporaryDirectory() as tmp:
            root = _scene(Path(tmp))
            (root / _CENSUS_REL).write_text("def broken(:\n", encoding="utf-8")
            status, why = _ask(root)
        self.assertEqual(status, ca.UNMEASURED, why)
        self.assertIn("не ввозится", why)

    def test_a_missing_door_is_unmeasured_with_the_door_named(self):
        with TemporaryDirectory() as tmp:
            root = _scene(Path(tmp))
            _edit(root / _CENSUS_REL, "def report_lines(", "def report_lines_RENAMED(")
            status, why = _ask(root)
        self.assertEqual(status, ca.UNMEASURED, why)
        self.assertIn("report_lines", why)
        self.assertIn("нет двери", why)

    def test_a_missing_vocabulary_is_unmeasured_because_the_kind_is_unnamed(self):
        with TemporaryDirectory() as tmp:
            root = _scene(Path(tmp))
            _edit(root / _CENSUS_REL,
                  "THRESHOLD_WORDS: Tuple[str, ...] = (",
                  "THRESHOLD_WORDS_RENAMED: Tuple[str, ...] = (")
            status, why = _ask(root)
        self.assertEqual(status, ca.UNMEASURED, why)
        self.assertIn("THRESHOLD_WORDS", why)
        self.assertIn("тавтология", why)


class TestTheCalibrationLinksAreLoadBearing(unittest.TestCase):
    """Звенья 2-3 — несущие, и сцены у них СВОИ, а не прибора."""

    def test_a_prober_blind_to_the_known_member_is_not_satisfied(self):
        """Ослепим порог: известный член перестаёт находиться."""
        with TemporaryDirectory() as tmp:
            root = _scene(Path(tmp))
            _edit(root / _CENSUS_REL,
                  "    return bool(set(key.lower().strip(\"_\").split(\"_\")) & set(THRESHOLD_WORDS))",
                  "    return False")
            status, why = _ask(root)
        self.assertEqual(status, ca.NOT_SATISFIED, why)
        self.assertIn("НЕ НАХОДИТ известного члена", why)
        self.assertNotIn("не различает починку", why,
                         "подменена ПРИЧИНА при верном вердикте: звено «слеп» и звено "
                         "«не различает» рвутся по-разному и обязаны называться по-разному")

    def test_a_prober_that_cannot_see_the_fix_is_not_satisfied(self):
        """Ослепим суждение: находка остаётся и ПОСЛЕ починки."""
        with TemporaryDirectory() as tmp:
            root = _scene(Path(tmp))
            # Якорь переехал в ЕДИНСТВЕННУЮ дверь сравнений
            # (`pair_comparisons`, ADR-1216): прежний стоял в `judged_pairs`,
            # которая стала её тонкой обёрткой. Ослепление осталось ТЕМ ЖЕ —
            # дверь возвращает пустоту, то есть «сравнений нет ни одного».
            _edit(root / _CENSUS_REL,
                  "    out: Dict[frozenset, List[ast.Compare]] = {}\n\n"
                  "    def note(x: str, y: str, node: ast.Compare) -> None:",
                  "    out: Dict[frozenset, List[ast.Compare]] = {}\n"
                  "    return out\n\n"
                  "    def note(x: str, y: str, node: ast.Compare) -> None:")
            status, why = _ask(root)
        self.assertEqual(status, ca.NOT_SATISFIED, why)
        self.assertIn("не различает починку", why)
        self.assertNotIn("НЕ НАХОДИТ известного члена", why)

    def test_the_probe_builds_its_own_scenes_and_not_the_probers(self):
        """Сцены пробы — СВОИ: иначе прибор подтверждал бы себя сам (ADR-913).

        Контроль: сломаем КАЛИБРОВКУ прибора, оставив сам разбор целым. Если
        проба спрашивала бы `self_check()`, она бы покраснела; она не краснеет,
        потому что обе сцены строит сама.
        """
        with TemporaryDirectory() as tmp:
            root = _scene(Path(tmp))
            _edit(root / _CENSUS_REL,
                  '_SCENE_BEFORE = \'\'\'\nLIMIT_S = 0.001',
                  '_SCENE_BEFORE = \'\'\'\nX = 0.001  # сцена прибора испорчена\nLIMIT_S = 0.001')
            status, why = _ask(root)
        self.assertEqual(status, ca.SATISFIED, why)


class TestTheOutputMustCarryCoverageAndTheFork(unittest.TestCase):

    def test_a_report_that_hides_the_coverage_is_not_satisfied(self):
        """«Предмет N» без охвата есть ответ об ОХВАТЕ, а не о мире (ADR-1179)."""
        with TemporaryDirectory() as tmp:
            root = _scene(Path(tmp))
            _edit(root / _CENSUS_REL,
                  'out.append(f"охват ОБЪЯВЛЕН и НАПЕЧАТАН: {\' · \'.join(doc[\'roots\'])} "\n'
                  '               f"(дерево {doc[\'repo\']}; тесты вне охвата намеренно)")',
                  'out.append("охват: не скажу")')
            status, why = _ask(root)
        self.assertEqual(status, ca.NOT_SATISFIED, why)
        self.assertIn("в выводе не назван", why)

    def test_a_report_that_hides_the_third_outcome_is_not_satisfied(self):
        with TemporaryDirectory() as tmp:
            root = _scene(Path(tmp))
            _edit(root / _CENSUS_REL,
                  'out.append("НЕ ИЗМЕРЕНО: 0 — это ИЗМЕРЕННЫЙ ноль по объявленному охвату")',
                  'out.append("всё чисто")')
            _edit(root / _CENSUS_REL,
                  'out.append(f"НЕ ИЗМЕРЕНО: {len(unmeasured)} — нулём это не считается")',
                  'out.append(f"прочее: {len(unmeasured)}")')
            status, why = _ask(root)
        self.assertEqual(status, ca.NOT_SATISFIED, why)
        self.assertIn("третий исход в выводе не назван", why)

    def test_a_report_that_prints_one_number_instead_of_the_fork_is_not_satisfied(self):
        with TemporaryDirectory() as tmp:
            root = _scene(Path(tmp))
            _edit(root / _CENSUS_REL,
                  'out.append(f"ПРЕДМЕТ: {low} пар(а/ы) — вилка {low}…{high} СОШЛАСЬ")',
                  'out.append("ПРЕДМЕТ: столько-то пар")')
            status, why = _ask(root)
        self.assertEqual(status, ca.NOT_SATISFIED, why)
        self.assertIn("вилка 0…0", why)
        self.assertIn("не напечатана ни одной границей", why)


class TestTheThirdOutcomeMustStayFailClosed(unittest.TestCase):

    def test_a_prober_that_swallows_an_unparsable_file_is_not_satisfied(self):
        """«Не измерено», выданное за «чисто», — тот же класс наизнанку."""
        with TemporaryDirectory() as tmp:
            root = _scene(Path(tmp))
            _edit(root / _CENSUS_REL,
                  '''            except SyntaxError as exc:
                doc["unmeasured"].append({"path": rel, "nature": "not_parsed",
                                          "reason": f"{type(exc).__name__}: {exc}"})
                continue''',
                  '''            except SyntaxError:
                continue''')
            status, why = _ask(root)
        self.assertEqual(status, ca.NOT_SATISFIED, why)
        self.assertIn("третьего исхода", why)

    def test_a_nature_outside_the_producer_vocabulary_is_not_satisfied(self):
        with TemporaryDirectory() as tmp:
            root = _scene(Path(tmp))
            _edit(root / _CENSUS_REL, '"nature": "not_parsed"', '"nature": "oops"')
            status, why = _ask(root)
        self.assertEqual(status, ca.NOT_SATISFIED, why)
        self.assertIn("род третьего исхода", why)


class TestTheReaderLinkIsLoadBearing(unittest.TestCase):

    def test_a_reader_that_does_not_import_the_door_is_not_satisfied(self):
        with TemporaryDirectory() as tmp:
            root = _scene(Path(tmp), office=_OFFICE_OK.replace(
                "    from scripts.one_predicate_axis_census import verdict as _opc_verdict\n"
                "    _opc_code, _opc_lines, _ = _opc_verdict(REPO_ROOT)",
                "    _opc_code, _opc_lines, _ = 0, [], None"))
            status, why = _ask(root)
        self.assertEqual(status, ca.NOT_SATISFIED, why)
        self.assertIn("не ввозит", why)

    def test_two_imports_are_two_places_to_drift(self):
        with TemporaryDirectory() as tmp:
            root = _scene(Path(tmp), office=_OFFICE_OK.replace(
                "    from scripts.one_predicate_axis_census import verdict as _opc_verdict\n",
                "    from scripts.one_predicate_axis_census import verdict as _opc_verdict\n"
                "    from scripts.one_predicate_axis_census import verdict as _twin\n"))
            status, why = _ask(root)
        self.assertEqual(status, ca.NOT_SATISFIED, why)
        self.assertIn("ввозов", why)

    def test_two_calls_are_two_places_to_drift(self):
        with TemporaryDirectory() as tmp:
            root = _scene(Path(tmp), office=_OFFICE_OK.replace(
                "    _opc_code, _opc_lines, _ = _opc_verdict(REPO_ROOT)",
                "    _opc_code, _opc_lines, _ = _opc_verdict(REPO_ROOT)\n"
                "    _again = _opc_verdict(REPO_ROOT)"))
            status, why = _ask(root)
        self.assertEqual(status, ca.NOT_SATISFIED, why)
        self.assertIn("зовов двери", why)

    def test_a_call_whose_answer_is_thrown_away_is_reading_in_vain(self):
        with TemporaryDirectory() as tmp:
            root = _scene(Path(tmp), office=_OFFICE_OK.replace(
                "    _opc_code, _opc_lines, _ = _opc_verdict(REPO_ROOT)\n"
                "    for _ln in _opc_lines:\n"
                "        print(f\"   {_ln}\")\n"
                "    if _opc_code == 2:\n"
                "        print(\"   [НЕ ИЗМЕРЕНО] вердикт не снят\")\n"
                "    return _opc_code",
                "    _opc_verdict(REPO_ROOT)\n"
                "    return 0"))
            status, why = _ask(root)
        self.assertEqual(status, ca.NOT_SATISFIED, why)
        self.assertIn("никуда не связан", why)

    def test_a_reader_that_binds_but_never_prints_is_reading_in_vain(self):
        with TemporaryDirectory() as tmp:
            root = _scene(Path(tmp), office=_OFFICE_OK.replace(
                "    for _ln in _opc_lines:\n"
                "        print(f\"   {_ln}\")\n"
                "    if _opc_code == 2:\n"
                "        print(\"   [НЕ ИЗМЕРЕНО] вердикт не снят\")\n",
                ""))
            status, why = _ask(root)
        self.assertEqual(status, ca.NOT_SATISFIED, why)
        self.assertIn("ВХОЛОСТУЮ", why)

    def test_a_reader_that_cannot_be_parsed_is_unmeasured(self):
        with TemporaryDirectory() as tmp:
            root = _scene(Path(tmp), office="def broken(:\n")
            status, why = _ask(root)
        self.assertEqual(status, ca.UNMEASURED, why)
        self.assertIn("не разобран", why)


class TestTheOrphanRatchetLinkIsLoadBearing(unittest.TestCase):

    def test_writing_the_stem_into_the_baseline_is_not_satisfied(self):
        """Дописать имя в базу, чтобы погасить падение, ЗАПРЕЩЕНО (инв. #16)."""
        with TemporaryDirectory() as tmp:
            root = _scene(Path(tmp), baseline={
                "scripts": ["one_predicate_axis_census"],
                "revealed_by_stricter_detector": {}})
            status, why = _ask(root)
        self.assertEqual(status, ca.NOT_SATISFIED, why)
        self.assertTrue(why.startswith("one_predicate_axis_census дописан в базу"), why)
        self.assertNotIn("НЕ дописан", why,
                         "отрицание причины содержит её саму — подстрокой такую "
                         "мерку не ставить (урок M32 цикла #1373)")

    def test_an_unreadable_baseline_is_unmeasured_not_a_clean_pass(self):
        with TemporaryDirectory() as tmp:
            root = _scene(Path(tmp))
            (root / _BASELINE_REL).unlink()
            status, why = _ask(root)
        self.assertEqual(status, ca.UNMEASURED, why)
        self.assertIn("храповик неподключённых скриптов не опрошен", why)


class TestTheProbeIsRegisteredWhereTheQueueLooks(unittest.TestCase):

    def test_the_probe_is_in_the_registry_under_its_declared_name(self):
        self.assertIn(_PROBE, ca.PROBES)
        self.assertTrue(callable(ca.PROBES[_PROBE]))

    def test_the_card_declares_this_probe(self):
        """Критерий объявлен У КАРТОЧКИ, а не только в реестре."""
        card = _REPO / "nimbalyst-local" / "tracker" / (
            "inbox-izmerit-naselenie-klassa-odin-predikat-na.md")
        if not card.exists():
            self.skipTest(f"карточки нет в этом дереве: {card}")
        self.assertIn(f"acceptance_probe: {_PROBE}",
                      card.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()

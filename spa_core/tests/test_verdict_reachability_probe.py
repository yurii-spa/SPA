"""Батарея пробы `verdict_reachability_axis_population_is_measured` (ADR-1216).

Каждая проверка — ПОЛОЖИТЕЛЬНЫЙ КОНТРОЛЬ: сцена рвёт РОВНО ОДНО звено мерки, и
проба обязана покраснеть С НАЗВАННЫМ звеном. Обратная половина — нерваное
дерево и живое дерево зелены: мерка, краснеющая всегда, отвечает о себе.

Сцены строятся ЗАМЕНОЙ по якорю, и единственность якоря ИЗМЕРЯЕТСЯ: правка,
ушедшая не туда, читалась бы как «звено не несущее» — ровно та ошибка, против
которой правило `src.count(old) == 1` и написано.
"""

from __future__ import annotations

import shutil
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from spa_core.monitoring import card_acceptance as ca

_PROBE = "verdict_reachability_axis_population_is_measured"
_REPO = Path(__file__).resolve().parents[2]
_CENSUS_REL = Path("scripts") / "one_predicate_axis_census.py"
_OFFICE_REL = Path("scripts") / "consume_office_reports.py"

#: Читатель сцены: ввоз ЕДИНСТВЕННОЙ двери вердикта плюс печать её ответа.
_OFFICE = (
    "def step():\n"
    "    from scripts.one_predicate_axis_census import verdict as _opc_verdict\n"
    "    code, lines, doc = _opc_verdict('.')\n"
    "    for line in lines:\n"
    "        print(line)\n"
)


def _scene(tmp: Path, office: str = _OFFICE) -> Path:
    root = tmp / "tree"
    (root / "scripts").mkdir(parents=True)
    (root / "spa_core").mkdir(parents=True)
    shutil.copy2(_REPO / _CENSUS_REL, root / _CENSUS_REL)
    (root / _OFFICE_REL).write_text(office, encoding="utf-8")
    return root


def _edit(path: Path, old: str, new: str) -> None:
    text = path.read_text(encoding="utf-8")
    assert text.count(old) == 1, f"якорь не уникален ({text.count(old)}): {old[:70]!r}"
    path.write_text(text.replace(old, new), encoding="utf-8")


def _ask(root: Path):
    return ca.PROBES[_PROBE](None, repo_root=str(root))


class TestTheIntactSceneIsSatisfied(unittest.TestCase):
    """Обратная половина: нерваное дерево НЕ краснеет ни одним звеном."""

    def test_the_intact_scene_is_satisfied(self):
        with TemporaryDirectory() as tmp:
            status, why = _ask(_scene(Path(tmp)))
        self.assertEqual(status, ca.SATISFIED, why)
        self.assertIn("ОСЬ 2 вилка", why)
        self.assertIn("три сцены ПРОБЫ различены", why)

    def test_the_live_tree_is_satisfied_too(self):
        """Зелена и на ЖИВОМ дереве — иначе проба про сцену, а не про мир."""
        status, why = ca.PROBES[_PROBE](None)
        self.assertEqual(status, ca.SATISFIED, why)

    def test_an_argument_is_refused_because_the_criterion_is_whole(self):
        status, why = ca.PROBES[_PROBE]("что-нибудь")
        self.assertEqual(status, ca.UNMEASURED, why)
        self.assertIn("не принимает аргумента", why)


class TestTheDoorsAndTheDictionaryAreLoadBearing(unittest.TestCase):

    def test_a_missing_door_is_unmeasured_not_satisfied(self):
        with TemporaryDirectory() as tmp:
            root = _scene(Path(tmp))
            _edit(root / _CENSUS_REL, "def reach_of(", "def reach_of_renamed(")
            status, why = _ask(root)
        self.assertEqual(status, ca.UNMEASURED, why)
        self.assertIn("нет двери", why)

    def test_a_missing_kind_dictionary_is_unmeasured(self):
        """Род, сверенный сам с собой, есть тавтология (урок ADR-1174)."""
        with TemporaryDirectory() as tmp:
            root = _scene(Path(tmp))
            _edit(root / _CENSUS_REL,
                  'REACHES: Tuple[str, ...] = ("verdict", "control", "dead")',
                  'REACHES = ("verdict", "verdict", "verdict")')
            status, why = _ask(root)
        self.assertEqual(status, ca.UNMEASURED, why)
        self.assertIn("РОДОВ достижимости", why)

    def test_a_third_outcome_without_a_declared_nature_is_not_satisfied(self):
        with TemporaryDirectory() as tmp:
            root = _scene(Path(tmp))
            _edit(root / _CENSUS_REL,
                  '"calibration_lost", "reach_not_resolved")',
                  '"calibration_lost")')
            status, why = _ask(root)
        self.assertEqual(status, ca.NOT_SATISFIED, why)
        self.assertIn("reach_not_resolved", why)

    def test_an_unparsable_prober_is_unmeasured(self):
        with TemporaryDirectory() as tmp:
            root = _scene(Path(tmp))
            (root / _CENSUS_REL).write_text("def (\n", encoding="utf-8")
            status, why = _ask(root)
        self.assertEqual(status, ca.UNMEASURED, why)
        self.assertIn("не ввозится", why)


class TestTheThreeScenesAreLoadBearing(unittest.TestCase):
    """Несущие звенья: мерка обязана РАЗЛИЧАТЬ три роли потребителя."""

    def test_a_measure_blind_to_a_discarded_result_is_not_satisfied(self):
        """Всё — вердикт ⇒ нижняя граница пуста, и ноль есть ответ о мерке."""
        with TemporaryDirectory() as tmp:
            root = _scene(Path(tmp))
            _edit(root / _CENSUS_REL,
                  "    cur: ast.AST = node\n    for _ in range(64):",
                  "    return _R_VERDICT\n    cur: ast.AST = node\n"
                  "    for _ in range(64):")
            status, why = _ask(root)
        self.assertEqual(status, ca.NOT_SATISFIED, why)
        self.assertIn("НЕ НАХОДИТ отброшенного результата", why)

    def test_a_measure_that_calls_a_verdict_result_a_finding_is_not_satisfied(self):
        """Ошибка в сторону НАХОДКИ: объявит находкой починенное.

        Рвётся РОВНО ОДНО звено — узнавание цели `row["outcome"] = …`. Глобальная
        подмена `reach_of` рвала бы ДВА (и верхнюю границу тоже), а контроль,
        рвущий два звена, не говорит, какое из них несущее.
        """
        with TemporaryDirectory() as tmp:
            root = _scene(Path(tmp))
            _edit(root / _CENSUS_REL,
                  '    """Цель вида `row["outcome"]` — то есть САМ вердикт."""\n'
                  "    for sub in ast.walk(target):",
                  '    """Цель вида `row["outcome"]` — то есть САМ вердикт."""\n'
                  "    return False\n"
                  "    for sub in ast.walk(target):")
            status, why = _ask(root)
        self.assertEqual(status, ca.NOT_SATISFIED, why)
        self.assertIn("в сторону НАХОДКИ", why)

    def test_a_measure_that_merges_the_two_borders_is_not_satisfied(self):
        """«Отброшен» и «не доехал» — РАЗНЫЕ границы, и слить их нельзя."""
        with TemporaryDirectory() as tmp:
            root = _scene(Path(tmp))
            _edit(root / _CENSUS_REL,
                  "            return _R_CONTROL\n"
                  "        if isinstance(parent, ast.IfExp) and parent.test is cur:",
                  "            return _R_DEAD\n"
                  "        if isinstance(parent, ast.IfExp) and parent.test is cur:")
            status, why = _ask(root)
        self.assertEqual(status, ca.NOT_SATISFIED, why)
        self.assertIn("не верхней границей", why)

    def test_a_branch_check_that_ignores_the_verdict_is_not_satisfied(self):
        """`if wall <= limit: return 'honoured'` — ПОЧИНЕННАЯ форма (ADR-1212).

        Мерка, не спрашивающая, несёт ли ветка вердикт, объявляет находкой
        именно её: первая редакция этой оси так и ответила — 6 находок в одном
        починенном файле.
        """
        with TemporaryDirectory() as tmp:
            root = _scene(Path(tmp))
            _edit(root / _CENSUS_REL,
                  "            if branch_carries_a_verdict(branches, verdict_names):\n"
                  "                return _R_VERDICT\n",
                  "")
            status, why = _ask(root)
        self.assertEqual(status, ca.NOT_SATISFIED, why)
        self.assertIn("ПОЧИНЕННАЯ форма", why)


class TestTheOutputMustCarryTheForkAndTheGenerosity(unittest.TestCase):

    def test_a_report_without_the_axis_line_is_not_satisfied(self):
        with TemporaryDirectory() as tmp:
            root = _scene(Path(tmp))
            _edit(root / _CENSUS_REL,
                  'out.append(f"ОСЬ 2 «сравнение ЕСТЬ, до ВЕРДИКТА не доезжает»: {u_low} "\n'
                  '                   f"пар(а/ы) — вилка {u_low}…{u_high} СОШЛАСЬ")',
                  'out.append("ось 2: как-нибудь")')
            status, why = _ask(root)
        self.assertEqual(status, ca.NOT_SATISFIED, why)
        self.assertIn("строки оси 2 в выводе нет", why)

    def test_a_report_that_prints_one_number_instead_of_the_fork_is_not_satisfied(self):
        with TemporaryDirectory() as tmp:
            root = _scene(Path(tmp))
            _edit(root / _CENSUS_REL,
                  'out.append(f"ОСЬ 2 «сравнение ЕСТЬ, до ВЕРДИКТА не доезжает»: {u_low} "\n'
                  '                   f"пар(а/ы) — вилка {u_low}…{u_high} СОШЛАСЬ")',
                  'out.append(f"ОСЬ 2 «сравнение ЕСТЬ, до ВЕРДИКТА не доезжает»: '
                  'столько-то пар")')
            status, why = _ask(root)
        self.assertEqual(status, ca.NOT_SATISFIED, why)
        self.assertIn("не напечатана ни одной границей", why)

    def test_a_report_that_hides_the_generosity_is_not_satisfied(self):
        """Ноль, молча выданный за точное число, — тот же класс наизнанку."""
        with TemporaryDirectory() as tmp:
            root = _scene(Path(tmp))
            _edit(root / _CENSUS_REL,
                  'out.append("ЩЕДРОСТЬ МЕРКИ ИЗМЕРЕНА: 0 — ни одна пара не стала чистой за счёт "\n'
                  '                   "имени вердикта из чужой функции; это ИЗМЕРЕННЫЙ ноль")',
                  'out.append("всё чисто")')
            status, why = _ask(root)
        self.assertEqual(status, ca.NOT_SATISFIED, why)
        self.assertIn("щедрость мерки не напечатана", why)


class TestTheAnswerMustReachALiveReader(unittest.TestCase):

    def test_a_reader_that_does_not_import_the_door_is_not_satisfied(self):
        """Отказ fail-CLOSED БЕЗ читателя неотличим от тишины (ADR-1211)."""
        with TemporaryDirectory() as tmp:
            root = _scene(Path(tmp), office="def step():\n    return None\n")
            status, why = _ask(root)
        self.assertEqual(status, ca.NOT_SATISFIED, why)
        self.assertIn("не ввозит дверь вердикта", why)

    def test_an_unreadable_reader_is_unmeasured(self):
        with TemporaryDirectory() as tmp:
            root = _scene(Path(tmp))
            (root / _OFFICE_REL).unlink()
            status, why = _ask(root)
        self.assertEqual(status, ca.UNMEASURED, why)
        self.assertIn("не прочитан", why)

    def test_an_axis_printed_outside_the_shared_door_is_not_satisfied(self):
        """Второй путь печати и есть место, где CLI и шаг расходятся МОЛЧА."""
        with TemporaryDirectory() as tmp:
            root = _scene(Path(tmp))
            # ОДНО понятие, два якоря: общая дверь печати перестаёт печатать
            # ось, а вердикт печатает её СВОИМ путём. Иначе проба покраснела бы
            # соседним звеном («строки оси 2 нет вовсе»), и это звено осталось
            # бы без контроля.
            _edit(root / _CENSUS_REL,
                  '    out.append("ADVISORY: прибор только ЧИТАЕТ — ни risk-логика, '
                  'ни стоп-кран, ни "\n'
                  '               "аллокатор, ни живой трек, ни landing/, ни карточки '
                  'им не трогаются")\n'
                  "    return out",
                  '    out.append("ADVISORY: прибор только ЧИТАЕТ — ни risk-логика, '
                  'ни стоп-кран, ни "\n'
                  '               "аллокатор, ни живой трек, ни landing/, ни карточки '
                  'им не трогаются")\n'
                  '    return [ln for ln in out if "ОСЬ 2" not in ln]')
            _edit(root / _CENSUS_REL,
                  "    out = lines + report_lines(doc)",
                  '    out = lines + report_lines(doc) + \\\n'
                  '          [f"ОСЬ 2 своей печатью: вилка {len(doc[\'unreached\'])}…"\n'
                  '           f"{len(doc[\'unreached\']) + len(doc[\'unreached_band\'])}"]')
            status, why = _ask(root)
        self.assertEqual(status, ca.NOT_SATISFIED, why)
        self.assertIn("не дверью `report_lines`", why)


if __name__ == "__main__":
    unittest.main()

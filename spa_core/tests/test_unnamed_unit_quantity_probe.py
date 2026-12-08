"""Контроль САМОЙ пробы приёмки `unnamed_unit_class_population_is_measured` (ADR-1217).

Проба обязана быть зелёной на ЦЕЛОМ контуре и красной на КАЖДОМ порванном
звене — с НАЗВАННЫМ звеном (`.claude/rules/acceptance.md` п. 3). Иначе она
меряет не исход, а своё собственное присутствие.

Каждая сцена рвёт РОВНО ОДНО звено: иначе красноту нечем приписать входу.
Сцены строятся на ОДНОРАЗОВОЙ копии дерева — живое дерево не трогается ни
байтом, и никакой `monkeypatch` модуля прибора в них не участвует (подмена,
пережившая сцену, глушит контроль у СОСЕДА по процессу — ADR-1075).

`FROZEN-DATE-OK: no-dates` — ни одна сцена не несёт ни отметки времени, ни
срока: предмет пробы СИНТАКСИЧЕСКИЙ, и календарь на вердикт не влияет.
"""

from __future__ import annotations

import os
import shutil
import tempfile
import unittest
from pathlib import Path

from spa_core.monitoring.card_acceptance import (
    NOT_SATISFIED,
    PROBES,
    SATISFIED,
    UNMEASURED,
)

_REPO = Path(__file__).resolve().parents[2]
_PROBE_NAME = "unnamed_unit_class_population_is_measured"

#: Файлы, без которых пробе нечего мерить. Копируются в одноразовое дерево
#: ЦЕЛИКОМ — копирование по одному файлу между версиями дерева запрещено
#: правилом доставки, а здесь оно к тому же сделало бы сцену неверной.
_NEEDED = (
    os.path.join("scripts", "unnamed_unit_quantity_census.py"),
    os.path.join("scripts", "one_predicate_axis_census.py"),
    os.path.join("scripts", "consume_office_reports.py"),
)


class _Scene:
    """Одноразовая копия ровно тех файлов, которые проба читает."""

    def __init__(self) -> None:
        self.root = tempfile.mkdtemp(prefix="uuq_probe_scene_")
        for rel in _NEEDED:
            dst = os.path.join(self.root, rel)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copy2(os.path.join(str(_REPO), rel), dst)
        # Прибор мерит ОХВАТ `scripts` + `spa_core`; второй корень обязан
        # существовать, иначе сцена ответит «корня охвата нет» вместо предмета.
        os.makedirs(os.path.join(self.root, "spa_core"), exist_ok=True)
        Path(os.path.join(self.root, "spa_core", "__init__.py")).write_text(
            "", encoding="utf-8")

    def path(self, rel: str) -> str:
        return os.path.join(self.root, rel)

    def read(self, rel: str) -> str:
        return Path(self.path(rel)).read_text(encoding="utf-8")

    def write(self, rel: str, text: str) -> None:
        Path(self.path(rel)).write_text(text, encoding="utf-8")

    def patch(self, rel: str, old: str, new: str) -> None:
        """Правка с ЕДИНСТВЕННЫМ якорем: иначе сцена рвёт не то звено."""
        src = self.read(rel)
        assert src.count(old) == 1, (
            f"якорь сцены не уникален в {rel}: встретился {src.count(old)} раз(а)")
        self.write(rel, src.replace(old, new))

    def verdict(self) -> tuple[str, str]:
        return PROBES[_PROBE_NAME](None, repo_root=self.root)

    def close(self) -> None:
        shutil.rmtree(self.root, ignore_errors=True)


class ProbeIsGreenOnTheWholeContour(unittest.TestCase):
    def test_the_intact_contour_is_satisfied(self) -> None:
        scene = _Scene()
        self.addCleanup(scene.close)
        status, why = scene.verdict()
        self.assertEqual(status, SATISFIED, why)
        self.assertIn("ВИЛКА", why)
        self.assertIn("ИЗВЕСТНОМ ЧЛЕНЕ", why)

    def test_the_probe_refuses_an_argument(self) -> None:
        status, why = PROBES[_PROBE_NAME]("что-нибудь", repo_root=str(_REPO))
        self.assertEqual(status, UNMEASURED)
        self.assertIn("не принимает аргумента", why)

    def test_the_probe_does_not_pass_by_substring(self) -> None:
        """Проба обязана ЗВАТЬ прибор, а не искать свои слова в его тексте."""
        scene = _Scene()
        self.addCleanup(scene.close)
        scene.patch(
            os.path.join("scripts", "unnamed_unit_quantity_census.py"),
            "def verdict(root: str, surface_roots: Tuple[str, ...]",
            "def _verdict_disabled(root: str, surface_roots: Tuple[str, ...]")
        status, why = scene.verdict()
        self.assertEqual(status, UNMEASURED, why)
        self.assertIn("verdict", why)


class EachBrokenLinkIsRedAndNamed(unittest.TestCase):
    """Десять сцен, и каждая рвёт РОВНО ОДНО звено (число — замер, не заявка)."""

    def setUp(self) -> None:
        self.scene = _Scene()
        self.addCleanup(self.scene.close)
        self.census = os.path.join("scripts", "unnamed_unit_quantity_census.py")

    def test_a_missing_prober_is_unmeasured(self) -> None:
        os.remove(self.scene.path(self.census))
        status, why = self.scene.verdict()
        self.assertEqual(status, UNMEASURED, why)
        self.assertIn("не ввозится", why)

    def test_link_1_a_missing_natures_dictionary_is_unmeasured(self) -> None:
        # Якорь берётся со ПЕРЕВОДОМ СТРОКИ: `UNMEASURED_NATURES: Tuple[...]`
        # СОДЕРЖИТ `NATURES: Tuple[...]` подстрокой, и без \n правка ушла бы в
        # соседний словарь — то есть сцена рвала бы НЕ ТО звено.
        self.scene.patch(self.census, "\nNATURES: Tuple[str, ...] = (",
                         "\nNATURES_RENAMED: Tuple[str, ...] = (")
        status, why = self.scene.verdict()
        self.assertEqual(status, UNMEASURED, why)
        self.assertIn("NATURES", why)

    def test_link_1_a_missing_third_outcome_nature_is_not_satisfied(self) -> None:
        self.scene.patch(self.census, '"calibration_lost")', '"calibration_gone")')
        status, why = self.scene.verdict()
        self.assertEqual(status, NOT_SATISFIED, why)
        self.assertIn("calibration_lost", why)

    def test_link_2_an_own_units_dictionary_is_not_satisfied(self) -> None:
        """Второй словарь единиц — ровно то, из-за чего дверь единственная."""
        src = self.scene.read(self.census)
        self.scene.write(self.census,
                         src + '\n\nUNITS = ("_s", "_usd")  # вторая копия\n')
        status, why = self.scene.verdict()
        self.assertEqual(status, NOT_SATISFIED, why)
        self.assertIn("UNITS", why)

    def test_link_3_a_blind_form_losing_the_known_member_is_not_satisfied(self) -> None:
        """Мерка, не видящая `seconds × limit_s`, отвечает О СЕБЕ, а не о мире."""
        self.scene.patch(
            self.census,
            "    if set(spelled_units(key)) & threshold_units:\n"
            "        return _N_SPELLING\n",
            "    if False:\n"
            "        return _N_SPELLING\n")
        status, why = self.scene.verdict()
        self.assertEqual(status, NOT_SATISFIED, why)
        self.assertIn("известного члена", why)

    def test_link_4_a_form_naming_the_repaired_twin_is_not_satisfied(self) -> None:
        """Мерка, объявляющая находкой видимое, ошибается в сторону НАХОДКИ."""
        # Щедрость вносится в ЕДИНСТВЕННУЮ дверь разбора: имя С единицей
        # (`wall_s`) начинает числиться «без единицы». Это ровно та ошибка,
        # которую звено 4 обязано поймать, — пара, которую ADR-1213 видит САМ,
        # уходит в находки. Якорь ОДИН, и он в двери, а не в читателе.
        #
        # Щедрость НЕ ТРОГАЕТ порог (`is_threshold`), и это существенно: первая
        # редакция сцены слепила и `limit_s`, поэтому порога в строке не
        # оставалось вовсе и первым краснело звено 3. Сцена, рвущая ДВА звена,
        # не говорит ни об одном — вердикт нечем приписать входу.
        self.scene.patch(
            os.path.join("scripts", "one_predicate_axis_census.py"),
            "        unit = unit_of(key)\n        if unit is None:",
            "        unit = unit_of(key)\n"
            "        if unit is None or (not is_threshold(key)\n"
            "                            and key.endswith('_s')):  # сцена: щедрая дверь")
        status, why = self.scene.verdict()
        self.assertEqual(status, NOT_SATISFIED, why)
        self.assertIn("ПОЧИНЕННЫЙ двойник", why)

    def test_link_7_an_unprinted_fork_is_not_satisfied(self) -> None:
        self.scene.patch(
            self.census,
            'lines.append(f"НАСЕЛЕНИЕ КЛАССА — ВИЛКА {low}…{high}: снизу пары НАЗЫВАЕМЫЕ, "\n'
            '                 "сверху — вместе с теми, чью соизмеримость из имени не прочитать")',
            'lines.append("НАСЕЛЕНИЕ КЛАССА: посчитано")')
        status, why = self.scene.verdict()
        self.assertEqual(status, NOT_SATISFIED, why)
        self.assertIn("вилк", why.lower())

    def test_link_8_unmeasured_generosity_is_not_satisfied(self) -> None:
        self.scene.patch(
            self.census,
            'lines.append(f"ЩЕДРОСТЬ ВЕРХНЕЙ ГРАНИЦЫ ИЗМЕРЕНА: у {strings} из {len(band)} "',
            'lines.append(f"граница посчитана: {len(band)} "')
        status, why = self.scene.verdict()
        self.assertEqual(status, NOT_SATISFIED, why)
        self.assertIn("щедрость", why.lower())

    def test_the_reader_link_is_red_when_the_office_stops_importing(self) -> None:
        """Замер без читателя есть ТИШИНА (урок ADR-1211)."""
        office = os.path.join("scripts", "consume_office_reports.py")
        self.scene.patch(
            office,
            "            from scripts.unnamed_unit_quantity_census import (",
            "            from scripts.one_predicate_axis_census import (  # сцена")
        status, why = self.scene.verdict()
        self.assertEqual(status, NOT_SATISFIED, why)
        self.assertIn("читател", why.lower())

    def test_a_missing_office_reader_file_is_unmeasured(self) -> None:
        os.remove(self.scene.path(os.path.join("scripts",
                                               "consume_office_reports.py")))
        status, why = self.scene.verdict()
        self.assertEqual(status, UNMEASURED, why)
        self.assertIn("не прочитан", why)


class ProbeIsRegistered(unittest.TestCase):
    def test_the_probe_is_in_the_registry_under_its_declared_name(self) -> None:
        self.assertIn(_PROBE_NAME, PROBES)
        self.assertTrue(callable(PROBES[_PROBE_NAME]))

    def test_the_card_declares_this_probe(self) -> None:
        card = os.path.join(str(_REPO), "nimbalyst-local", "tracker",
                            "inbox-izmerit-naselenie-klassa-velichina-bez-e.md")
        if not os.path.exists(card):
            self.skipTest("карточки нет в этом дереве — утверждение о дереве, "
                          "а не о классе")
        text = Path(card).read_text(encoding="utf-8")
        self.assertIn(f"acceptance_probe: {_PROBE_NAME}", text,
                      "критерий приёмки обязан стоять У КАРТОЧКИ, а не только в "
                      "реестре проб: делающая сессия его не правит")


if __name__ == "__main__":
    unittest.main()

"""Батарея прибора населения класса «величина БЕЗ единицы в ИМЕНИ» (ADR-1217).

Каждая проверка — положительный контроль: она краснеет, если мерка теряет
известного члена, объявляет находкой починенное или сливает роды (инв. #17).

`FROZEN-DATE-OK: no-dates` — ни одна сцена этой батареи не несёт ни отметки
времени, ни срока: предмет здесь СИНТАКСИЧЕСКИЙ (имя ключа и выражение
значения), и календарь на вердикт не влияет ни одной веткой.
"""

from __future__ import annotations

import ast
import importlib.util
import os
import unittest
from pathlib import Path

_REPO = Path(__file__).resolve().parents[2]


def _load(name: str, rel: str):
    path = os.path.join(str(_REPO), rel)
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None, rel
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


CEN = _load("_unnamed_unit_census_under_test",
            os.path.join("scripts", "unnamed_unit_quantity_census.py"))


def _door():
    door, why = CEN.load_door(str(_REPO))
    assert door is not None, why
    return door


def _analyse(text: str):
    return CEN.analyse(ast.parse(text), _door())


# Сцена-основа. Отличаться сцены друг от друга обязаны РОВНО одним входом —
# ИМЕНЕМ или ВЫРАЖЕНИЕМ величины, — иначе вердикт нечем приписать входу.
_BASE = (
    "LIMIT_S = 0.01\n"
    "\n"
    "def trace(*, limit_s: float = LIMIT_S):\n"
    "    t0 = clock()\n"
    "    QUANTITY = clock() - t0\n"
    "    return {'limit_s': limit_s, 'got': bool(ok()),\n"
    "            'QUANTITY': VALUE}\n")


def _scene(quantity: str, value: str) -> str:
    return _BASE.replace("QUANTITY", quantity).replace("VALUE", value)


class DoorIsImportedNotCopied(unittest.TestCase):
    """Дверь разбора — ЧУЖАЯ, и своей копии у прибора нет ни одной."""

    def test_the_single_door_comes_from_the_adr_1213_prober(self) -> None:
        door = _door()
        self.assertTrue(callable(door.row_split))
        self.assertEqual(
            door.__file__ and os.path.basename(door.__file__),
            "one_predicate_axis_census.py",
            "дверь разбора обязана быть ввезена у ADR-1213: своя копия "
            "расходится молча, и класс мерился бы по ЧУЖОМУ определению порога")

    def test_the_census_declares_no_units_dictionary_of_its_own(self) -> None:
        """Словарь ЕДИНИЦ прибор ADR-1213 не дублирует — он ввозится."""
        source = Path(os.path.join(str(_REPO), "scripts",
                                   "unnamed_unit_quantity_census.py")).read_text(encoding="utf-8")
        tree = ast.parse(source)
        assigned = {t.id for node in tree.body if isinstance(node, ast.Assign)
                    for t in node.targets if isinstance(t, ast.Name)}
        self.assertNotIn("UNITS", assigned,
                         "свой `UNITS` означал бы ВТОРОЙ словарь единиц: "
                         "расхождение с ADR-1213 стало бы невидимым")

    def test_a_door_module_without_row_split_is_refused_by_name(self) -> None:
        """Дыра покрытия, найденная МУТАЦИЕЙ (цикл #1380), и закрытая СЦЕНОЙ.

        Снятие имени `row_split` из перечня дверей `load_door` переживало всю
        батарею: ни одна сцена не подавала прибору дверь БЕЗ этой функции, и
        проверка перечня была зелена ПО ПОСТРОЕНИЮ. Выжившую мутацию
        ЗАПИСЫВАЮТ и закрывают различающей сценой, а не замазывают.

        Без перечня отсутствие двери всплыло бы `AttributeError` в середине
        обхода дерева — то есть «нечем измерить» стало бы похоже на поломку
        прибора, а не на НАЗВАННЫЙ третий исход.
        """
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            os.makedirs(os.path.join(tmp, "scripts"))
            # Дверь ЕСТЬ, модуль ввозится — не хватает РОВНО `row_split`.
            Path(os.path.join(tmp, "scripts", "one_predicate_axis_census.py")).write_text(
                "OUTCOME_KEYS = ('got',)\n"
                "def observation_rows(tree):\n    return []\n"
                "def unit_of(key):\n    return None\n"
                "def is_threshold(key):\n    return False\n"
                "def module_numeric_constants(tree):\n    return set()\n"
                "def params_with_declared_default(tree, consts):\n    return set()\n"
                "def mentions(node, keys, blind=True):\n    return set()\n",
                encoding="utf-8")
            door, why = CEN.load_door(tmp)
            self.assertIsNone(door, "дверь без `row_split` принята за годную")
            self.assertIn("row_split", str(why),
                          "отказ обязан НАЗВАТЬ пропавшую дверь")
            code, lines, doc = CEN.verdict(tmp, ("scripts",))
        self.assertEqual(code, CEN.EXIT_UNMEASURED)
        self.assertEqual([r["nature"] for r in doc["unmeasured"]], ["door_absent"])
        self.assertEqual(doc["subject"], [],
                         "предмет без двери разбора обязан быть ПУСТ, а не выдан числом")
        self.assertTrue(any("row_split" in ln for ln in lines))

    def test_a_missing_door_is_the_third_outcome_not_a_clean_zero(self) -> None:
        door, why = CEN.load_door("/private/tmp/_нет_такого_дерева_ADR1217")
        self.assertIsNone(door)
        self.assertIsInstance(why, str)
        code, lines, doc = CEN.verdict("/private/tmp/_нет_такого_дерева_ADR1217",
                                       CEN.SURFACE_ROOTS)
        self.assertEqual(code, CEN.EXIT_UNMEASURED)
        self.assertEqual(doc["verdict"], CEN.VERDICTS[2])
        self.assertEqual([r["nature"] for r in doc["unmeasured"]], ["door_absent"])
        self.assertTrue(any("door_absent" in ln for ln in lines))


class FormDistinguishesTheKnownMember(unittest.TestCase):
    """Калибровка — ДО замера, и у неё две стороны."""

    def test_the_known_member_is_found(self) -> None:
        got = _analyse(CEN.KNOWN_MEMBER_SCENE)
        names = [r["quantity"] for r in got["subject"]]
        self.assertEqual(names, ["seconds"],
                         "форма ТЕРЯЕТ известного члена `seconds × limit_s` — "
                         "класс она не сужает, а ПОДМЕНЯЕТ (урок G1172 п. 5)")

    def test_the_repaired_twin_is_not_a_finding(self) -> None:
        got = _analyse(CEN.NAMED_UNIT_SCENE)
        self.assertEqual((got["subject"], got["band"], got["scene"]), ([], [], []),
                         "пару `wall_s × limit_s` ADR-1213 видит САМ: назвав её, "
                         "мерка ошибается в сторону НАХОДКИ")

    def test_calibration_refuses_when_the_known_member_is_lost(self) -> None:
        """Положительный контроль САМОЙ калибровки: слепую форму она обязана завернуть."""
        class _Blind:
            def __getattr__(self, name):
                return getattr(_door(), name)

            @staticmethod
            def row_split(items, consts, declared_params):
                split = _door().row_split(items, consts, declared_params)
                return dict(split, unitless=[])

        cal = CEN.calibrate(_Blind())
        self.assertFalse(cal["ok"])
        self.assertIn("ТЕРЯЕТ известного члена", str(cal["reason"]))

    def test_lost_calibration_is_unmeasured_and_never_a_zero(self) -> None:
        real = CEN.calibrate
        try:
            CEN.calibrate = lambda door: {"ok": False, "reason": "сцена порвана"}
            code, lines, doc = CEN.verdict(str(_REPO), CEN.SURFACE_ROOTS)
        finally:
            CEN.calibrate = real
        self.assertEqual(code, CEN.EXIT_UNMEASURED)
        self.assertEqual([r["nature"] for r in doc["unmeasured"]], ["calibration_lost"])
        self.assertEqual(doc["subject"], [],
                         "предмет при потерянной калибровке обязан быть ПУСТ, а не "
                         "выдан числом: прибор, который «что-то нашёл», меркой себя "
                         "не подтверждает")
        self.assertTrue(any("КАЛИБРОВКА ПОТЕРЯНА" in ln for ln in lines))


class NaturesAreNotConflated(unittest.TestCase):
    """Три рода различимы, и ни один не выдан за другой (инв. #17)."""

    def test_an_unlisted_spelling_of_the_threshold_unit_is_the_subject(self) -> None:
        got = _analyse(_scene("seconds", "round(seconds, 6)"))
        self.assertEqual([r["nature"] for r in got["subject"]],
                         [CEN.NATURES[0]])
        self.assertEqual(got["band"], [])

    def test_a_name_without_any_unit_word_is_the_upper_bound_not_a_finding(self) -> None:
        got = _analyse(_scene("elapsed", "round(elapsed, 6)"))
        self.assertEqual(got["subject"], [],
                         "«elapsed» не называет единицы ни одним сегментом: "
                         "соизмеримость с порогом из имени не читается, и находкой "
                         "это объявлять нельзя")
        self.assertEqual([r["nature"] for r in got["band"]], [CEN.NATURES[1]])

    def test_a_quantity_derived_from_the_threshold_is_a_scene(self) -> None:
        got = _analyse(_scene("seconds", "limit_s * 20"))
        self.assertEqual((got["subject"], got["band"]), ([], []))
        self.assertEqual([r["nature"] for r in got["scene"]], [CEN.NATURES[2]])
        self.assertEqual(got["scene"][0]["derived_from"], ["limit_s"],
                         "сцена обязана НАЗВАТЬ порог, из которого выведена")

    def test_a_spelling_of_a_DIFFERENT_unit_is_not_the_subject(self) -> None:
        """Несоизмеримые числа никто и не собирался сравнивать."""
        got = _analyse(_scene("usd", "round(total(), 2)"))
        self.assertEqual(got["subject"], [],
                         "`usd` против порога `limit_s` — разные единицы: пара, "
                         "которую не собирался сравнивать никто")
        self.assertEqual([r["nature"] for r in got["band"]], [CEN.NATURES[1]])

    def test_the_unit_word_is_a_SEGMENT_not_a_substring(self) -> None:
        """Урок ADR-1213: `ms` живёт внутри `terms`, и величиной их не делает."""
        self.assertEqual(CEN.spelled_units("terms"), ())
        self.assertEqual(CEN.spelled_units("params"), ())
        self.assertEqual(CEN.spelled_units("items"), ())
        self.assertIn("_s", CEN.spelled_units("seconds"))
        self.assertIn("_ms", CEN.spelled_units("elapsed_ms"))


class RowsWithoutAThresholdAreNotJudged(unittest.TestCase):
    """Без ОБЪЯВЛЕННОГО порога сравнивать нечего."""

    def test_a_row_with_no_threshold_yields_nothing(self) -> None:
        got = _analyse("def f():\n    return {'got': ok(), 'seconds': m()}\n")
        self.assertEqual((got["subject"], got["band"], got["scene"]), ([], [], []),
                         "«величина невидима» без порога было бы утверждением ни о чём")

    def test_a_row_whose_pair_adr_1213_already_names_is_skipped(self) -> None:
        """Строка, где величина с единицей ЕСТЬ, этому прибору не предмет."""
        text = ("LIMIT_S = 0.01\n"
                "\n"
                "def trace(*, limit_s: float = LIMIT_S):\n"
                "    return {'limit_s': limit_s, 'got': ok(),\n"
                "            'wall_s': round(m(), 6), 'seconds': round(m(), 6)}\n")
        got = _analyse(text)
        self.assertEqual(got["subject"], [],
                         "пару этой строки ADR-1213 называет САМ — объявив её "
                         "находкой, прибор доложил бы о видимом")

    def test_an_outcome_key_is_never_a_quantity(self) -> None:
        """Ключ ИСХОДА и делает словарь строкой наблюдения — величиной он не бывает."""
        got = _analyse(_scene("status", "verdict_of(x)"))
        self.assertEqual((got["subject"], got["band"], got["scene"]), ([], [], []))
        door = _door()
        self.assertIn("status", door.OUTCOME_KEYS,
                      "словарь ключей исхода ВВОЗИТСЯ: своя копия разошлась бы молча")


class ForkAndGenerosityArePrinted(unittest.TestCase):
    """Одно число выдало бы неизвестное за ноль (инв. #17)."""

    def test_the_fork_is_printed_with_both_bounds_in_its_own_line(self) -> None:
        code, lines, doc = CEN.verdict(str(_REPO), CEN.SURFACE_ROOTS)
        self.assertIn(code, (CEN.EXIT_NONE, CEN.EXIT_FOUND))
        low = len(doc["subject"])
        high = low + len(doc["band"])
        self.assertEqual(doc["fork"], [low, high])
        fork_lines = [ln for ln in lines if "ВИЛКА" in ln]
        self.assertTrue(fork_lines, "строки вилки в выводе нет вовсе")
        self.assertTrue(any(f"{low}…{high}" in ln for ln in fork_lines),
                        f"вилка {low}…{high} не напечатана обеими границами")

    def test_generosity_of_the_upper_bound_is_measured_and_printed(self) -> None:
        _, lines, doc = CEN.verdict(str(_REPO), CEN.SURFACE_ROOTS)
        strings = sum(1 for row in doc["band"] if row.get("string_valued"))
        self.assertTrue(any("ЩЕДРОСТЬ ВЕРХНЕЙ ГРАНИЦЫ ИЗМЕРЕНА" in ln
                            and f"{strings} из {len(doc['band'])}" in ln
                            for ln in lines),
                        "щедрость верхней границы не измерена и не напечатана: "
                        "читатель принял бы её за население класса")

    def test_a_string_valued_expression_is_named_as_generosity(self) -> None:
        self.assertTrue(CEN.looks_string_valued(ast.parse("'ok' if x else 'no'",
                                                          mode="eval").body))
        self.assertFalse(CEN.looks_string_valued(ast.parse("round(x, 6)",
                                                           mode="eval").body))
        self.assertFalse(CEN.looks_string_valued(ast.parse("'за ' + str(x * 2)",
                                                           mode="eval").body),
                         "число в выражении есть ⇒ щедростью это не объявляется")

    def test_the_declared_surface_is_printed(self) -> None:
        _, lines, _ = CEN.verdict(str(_REPO), CEN.SURFACE_ROOTS)
        head = "\n".join(lines)
        for root in CEN.SURFACE_ROOTS:
            self.assertIn(root, head, "«предмет пуст» без ОХВАТА есть ответ об "
                                      "охвате, а не о мире (ADR-1179)")


class UnreadableFilesAreTheThirdOutcome(unittest.TestCase):
    """Нечем измерить != «чисто» (инв. #17)."""

    def test_an_unparsable_file_is_unmeasured_with_a_named_reason(self) -> None:
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            os.makedirs(os.path.join(tmp, "scripts"))
            Path(os.path.join(tmp, "scripts", "broken.py")).write_text(
                "def f(:\n", encoding="utf-8")
            # Дверь ввозится из НАСТОЯЩЕГО дерева: предмет сцены — нечитаемый
            # файл охвата, а не отсутствие прибора.
            real = CEN.load_door
            try:
                CEN.load_door = lambda root: real(str(_REPO))
                code, lines, doc = CEN.verdict(tmp, ("scripts",))
            finally:
                CEN.load_door = real
        self.assertEqual(code, CEN.EXIT_UNMEASURED)
        natures = {r["nature"] for r in doc["unmeasured"]}
        self.assertIn("not_parsed", natures)
        self.assertTrue(any("НЕ ИЗМЕРЕНО" in ln for ln in lines))

    def test_a_missing_surface_root_is_unmeasured_not_an_empty_class(self) -> None:
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            real = CEN.load_door
            try:
                CEN.load_door = lambda root: real(str(_REPO))
                code, _, doc = CEN.verdict(tmp, ("scripts",))
            finally:
                CEN.load_door = real
        self.assertEqual(code, CEN.EXIT_UNMEASURED)
        self.assertIn("no_surface_root", {r["nature"] for r in doc["unmeasured"]})

    def test_every_declared_unmeasured_nature_is_spelled_by_the_producer(self) -> None:
        """Род живёт У ПРОИЗВОДИТЕЛЯ: сверенный сам с собой он есть тавтология."""
        self.assertEqual(len(set(CEN.UNMEASURED_NATURES)),
                         len(CEN.UNMEASURED_NATURES))
        self.assertEqual(len(set(CEN.NATURES)), 3)
        self.assertEqual(len(set(CEN.VERDICTS)), 3)


class ExitCodesAreDistinct(unittest.TestCase):
    def test_three_codes_are_three_values(self) -> None:
        self.assertEqual(
            sorted({CEN.EXIT_NONE, CEN.EXIT_FOUND, CEN.EXIT_UNMEASURED}),
            [0, 1, 2])

    def test_found_subject_gives_code_one(self) -> None:
        """Код «находка» обязан отличаться от «чисто», иначе читатель их не различит."""
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            os.makedirs(os.path.join(tmp, "scripts"))
            Path(os.path.join(tmp, "scripts", "member.py")).write_text(
                CEN.KNOWN_MEMBER_SCENE, encoding="utf-8")
            real = CEN.load_door
            try:
                CEN.load_door = lambda root: real(str(_REPO))
                code, _, doc = CEN.verdict(tmp, ("scripts",))
            finally:
                CEN.load_door = real
        self.assertEqual(code, CEN.EXIT_FOUND)
        self.assertEqual(doc["verdict"], CEN.VERDICTS[0])
        self.assertEqual([r["quantity"] for r in doc["subject"]], ["seconds"])

    def test_a_clean_tree_gives_code_zero(self) -> None:
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            os.makedirs(os.path.join(tmp, "scripts"))
            Path(os.path.join(tmp, "scripts", "clean.py")).write_text(
                CEN.NAMED_UNIT_SCENE, encoding="utf-8")
            real = CEN.load_door
            try:
                CEN.load_door = lambda root: real(str(_REPO))
                code, _, doc = CEN.verdict(tmp, ("scripts",))
            finally:
                CEN.load_door = real
        self.assertEqual(code, CEN.EXIT_NONE)
        self.assertEqual(doc["verdict"], CEN.VERDICTS[1])


class TheAdr1213ProberIsUnchangedInBehaviour(unittest.TestCase):
    """Вынос двери `row_split` не смеет менять ответ соседа ни на байт."""

    def test_candidate_pairs_still_names_the_adr_1212_pair(self) -> None:
        door = _door()
        text = ("LIMIT_S = 0.01\n"
                "\n"
                "def trace(*, limit_s: float = LIMIT_S):\n"
                "    return {'limit_s': limit_s, 'outcome': ok(),\n"
                "            'wall_s': round(m(), 6)}\n")
        self.assertEqual(door.candidate_pairs(ast.parse(text)),
                         {("wall_s", "limit_s")})

    def test_row_split_keeps_the_threshold_predicate_of_adr_1213(self) -> None:
        door = _door()
        tree = ast.parse("LIMIT_S = 0.01\n"
                         "def f(*, limit_s=LIMIT_S):\n"
                         "    return {'limit_s': limit_s, 'got': ok(),\n"
                         "            'wall_s': round(m(), 6), 'seconds': round(m(), 6)}\n")
        consts = door.module_numeric_constants(tree)
        params = door.params_with_declared_default(tree, consts)
        rows = list(door.observation_rows(tree))
        self.assertEqual(len(rows), 1)
        split = door.row_split(rows[0], consts, params)
        self.assertEqual([k for k, _ in split["thresholds"]], ["limit_s"])
        self.assertEqual([k for k, _ in split["quantities"]], ["wall_s"])
        self.assertEqual([k for k, _ in split["unitless"]], ["got", "seconds"],
                         "третий род обязан нести ОБА ключа без единицы: отсев "
                         "ключа исхода — решение ЧИТАТЕЛЯ, а не двери")

    def test_capital_usd_is_still_not_a_threshold(self) -> None:
        """Урок ADR-1213: `cap` подстрокой — не порог."""
        door = _door()
        self.assertFalse(door.is_threshold("capital_usd"))
        self.assertTrue(door.is_threshold("max_deployable_usd"))


if __name__ == "__main__":
    unittest.main()

"""Контроль РЯДА прибора «литерал соседа на ЖИВОМ корне» (ADR-1182).

Предмет — п. 2 карточки `inbox-klass-literal-soseda-v-teste-zhivogo-zam`:
положительный контроль обязан накрывать КАЖДЫЙ шаг ряда
``UNMEASURED_*_POPULATION``, а не тот один, на котором бомба собрана впервые.

**Каждая сцена — авария, а не украшение** (`.claude/rules/acceptance.md`
п. 3): у отвечающей сцены есть обратная половина с отказом, и ненакрытый шаг
обязан быть НАЗВАН, а не спрятан в сумме.

**Разбор ряда проверяется на НАСТОЯЩЕМ дереве**, собранном сценой: ряд,
шаг-владелец, цепочка ``measure()``, дверь ``population=`` по умолчанию и
круговая сверка литерала — всё это код, и проверять его подстановкой значило
бы проверять свою подстановку. Дерево сцены крошечное, поэтому настоящий
прибор на нём стои́т секунды, а не минуты.
"""

from __future__ import annotations

import json
import subprocess
import sys
import textwrap
import unittest
from pathlib import Path

from spa_core.tests import _literal_neighbour_door as door

ROW_RED, ROW_NOT_RED, ROW_UNMEASURED = (door.ROW_RED, door.ROW_NOT_RED,
                                        door.ROW_UNMEASURED)


def _row(steps: dict, *, row: list[str] | None = None) -> dict:
    """Ответ разбора ряда — то, что отдаёт `row_neighbours`."""
    return {"status": "MEASURED", "chain_s": 1.0,
            "row": list(row if row is not None else steps),
            "steps": steps}


def _ok_step(func: str, local: str, *, kwonly: str | None = None,
             frozen: str = "{'status': 'MEASURED'}") -> dict:
    return {"func": func, "local": local, "kwonly": kwonly,
            "neighbour_exprs": [local], "frozen": [frozen],
            "frozen_chars": [len(frozen)], "step_status": "MEASURED"}


#: Имена тестов внутри бомбы читаются У ПРИБОРА, а не набираются литералом:
#: своя копия имени разошлась бы с шаблоном бомбы молча, и сцена искала бы
#: вердикт, которого прогон не печатает.
_GREEN = door.ROW_BOMB_NAME_GREEN
_CLASS = door.ROW_BOMB_NAME_CLASS

#: Число сцен роста — тоже У ПРИБОРА (ADR-912: своя копия числа есть счётный
#: потолок, устаревающий в день доставки).
def _scene_count() -> int:
    return len(door.row_scene_files())


def _diff(flipped: list[str], *, status: str = "MEASURED",
          reason: str | None = None, base: dict | None = None,
          grown: dict | None = None, cls_base: dict | None = None,
          cls_grown: dict | None = None, seen: list | None = None) -> dict:
    """Дифференциал: у названных файлов PASSED -> FAILED, у прочих ничего.

    ``base`` / ``grown`` задают вердикт ПЕРВОГО имени бомбы («покраснела
    ли»), ``cls_base`` / ``cls_grown`` — ВТОРОГО («по населению ли»).
    Умолчания названы врознь нарочно: «бомба не была зелёной» и «покраснела
    не по населению» — ОТДЕЛЬНЫЕ исходы, и подставлять их молча нельзя.
    """
    def _fn(tree_root, files, *, timeout_s, **kw):
        if seen is not None:
            seen.append(kw)
        if status != "MEASURED":
            return {"status": status, "reason": reason}
        bv = {f"{f}::{_GREEN}": (base or {}).get(f, "PASSED") for f in files}
        gv = {f"{f}::{_GREEN}": (grown or {}).get(
            f, "FAILED" if f in flipped else "PASSED") for f in files}
        bv.update({f"{f}::{_CLASS}": (cls_base or {}).get(f, "PASSED")
                   for f in files})
        gv.update({f"{f}::{_CLASS}": (cls_grown or {}).get(f, "PASSED")
                   for f in files})
        bv = {k: v for k, v in bv.items() if v is not None}
        gv = {k: v for k, v in gv.items() if v is not None}
        return {"status": "MEASURED",
                "canary": {"base_sites": 10, "grown_sites": 11, "delta": 1},
                "changed": [{"nodeid": k, "base": bv.get(k, "ABSENT"),
                             "grown": gv.get(k, "ABSENT")}
                            for k in sorted(set(bv) | set(gv))
                            if bv.get(k, "ABSENT") != gv.get(k, "ABSENT")],
                "base_verdicts": bv, "grown_verdicts": gv,
                "files": list(files)}
    return _fn


class RowControlCoversEveryStep(unittest.TestCase):
    """Накрыт весь ряд ⇒ согласие; накрыт не весь ⇒ НАХОДКА с именами."""

    def test_every_step_reddens_and_the_row_is_covered(self):
        steps = {"UNMEASURED_A_POPULATION": _ok_step("step_a", "a_loc"),
                 "UNMEASURED_B_POPULATION": _ok_step("step_b", "b_loc")}
        tree = Path(self.enterContext(__import__("tempfile").TemporaryDirectory()))
        rels = [door.ROW_BOMB_FMT.format(slug=s) for s in ("a", "b")]
        out = door.positive_control_row(
            tree, row_fn=lambda *_a, **_k: _row(steps),
            differential_fn=_diff(rels))
        self.assertEqual(out["status"], "MEASURED", out.get("reason"))
        self.assertEqual(out["counts"],
                         {"row": 2, "scenes": _scene_count(), "covered": 2,
                          "not_red": 0, "unmeasured": 0})
        self.assertEqual(out["steps_covered"], ["UNMEASURED_A_POPULATION",
                                                "UNMEASURED_B_POPULATION"])

    def test_a_step_that_does_not_redden_is_named_not_summed(self):
        """ОБРАТНАЯ половина: шаг, до которого рост не доходит, НАЗВАН."""
        steps = {"UNMEASURED_A_POPULATION": _ok_step("step_a", "a_loc"),
                 "UNMEASURED_B_POPULATION": _ok_step("step_b", "b_loc")}
        tree = Path(self.enterContext(__import__("tempfile").TemporaryDirectory()))
        only_a = [door.ROW_BOMB_FMT.format(slug="a")]
        out = door.positive_control_row(
            tree, row_fn=lambda *_a, **_k: _row(steps),
            differential_fn=_diff(only_a))
        self.assertEqual(out["counts"]["covered"], 1)
        self.assertEqual(out["counts"]["not_red"], 1)
        self.assertEqual(out["steps_covered"], ["UNMEASURED_A_POPULATION"])
        b = out["steps"]["UNMEASURED_B_POPULATION"]
        self.assertEqual(b["status"], ROW_NOT_RED)
        self.assertIn("НЕ ИЗМЕРЕНО", b["reason"])
        self.assertEqual(b["func"], "step_b")


class NeverGreenIsNotTheSameAsNotReddening(unittest.TestCase):
    """Два РАЗНЫХ исхода, и первый — о приборе, а не о наборе.

    Замер #1335: из семи «не покрасневших» шагов ряда ОДИН
    (`key_origin_before_the_short_circuit`) отвечал ``UNMEASURED`` ещё на
    БАЗОВОМ дереве, то есть бомба не была зелёной ни на одной стороне.
    Строка «рост до этого шага не доходит» была бы о нём ЛОЖНОЙ.
    """

    def _one(self, *, flipped: bool = False, **kw) -> dict:
        steps = {"UNMEASURED_A_POPULATION": _ok_step("step_a", "a_loc")}
        tree = Path(self.enterContext(
            __import__("tempfile").TemporaryDirectory()))
        rel = door.ROW_BOMB_FMT.format(slug="a")
        out = door.positive_control_row(
            tree, row_fn=lambda *_a, **_k: _row(steps),
            differential_fn=_diff([rel] if flipped else [],
                                  **{k: {rel: v} for k, v in kw.items()}))
        return out["steps"]["UNMEASURED_A_POPULATION"]

    def test_green_on_both_sides_is_growth_not_reaching_the_step(self):
        got = self._one()
        self.assertEqual(got["status"], ROW_NOT_RED)
        self.assertIn("зелена на базовом дереве", got["reason"])
        self.assertIn("рост до ЭТОГО шага не доходит", got["reason"])

    def test_a_bomb_red_already_on_the_base_tree_is_unmeasured(self):
        """ОБРАТНАЯ половина: о росте этот контроль сказать НЕ МОЖЕТ."""
        got = self._one(base="FAILED")
        self.assertEqual(got["status"], ROW_UNMEASURED)
        self.assertIn("НЕ БЫЛА ЗЕЛЁНОЙ", got["reason"])
        self.assertIn("НЕ «рост не доходит»", got["reason"])
        self.assertEqual(got["base_verdict"], "FAILED")

    def test_a_bomb_without_any_verdict_is_unmeasured_too(self):
        """Третья форма: вердикта нет ВОВСЕ — ни зелена, ни красна."""
        got = self._one(base=None, grown=None)
        self.assertEqual(got["status"], ROW_UNMEASURED)
        self.assertIn("вердикта НЕТ ВОВСЕ", got["reason"])

    def test_a_skipped_bomb_is_not_counted_as_reddening(self):
        """`SKIPPED` — не покраснение: урок #465 (тест ИСЧЕЗАЕТ, а не падает)."""
        got = self._one(grown="SKIPPED")
        self.assertNotEqual(got["status"], ROW_RED)
        self.assertEqual(got["grown_verdict"], "SKIPPED")


class ReddeningIsNotYetCoverage(unittest.TestCase):
    """Ось ADR-1183: «покраснела» и «покраснела ПО НАСЕЛЕНИЮ» — разное.

    До этой оси шагу зачёлся бы ЛЮБОЙ чужой отказ выросшего дерева —
    сломанный контроль шага, неизмеренный сосед, нечитаемый файл, — и
    «накрыто N из M» считало бы рост дерева там, где его не было.
    """

    def _one(self, **kw) -> dict:
        steps = {"UNMEASURED_A_POPULATION": _ok_step("step_a", "a_loc")}
        tree = Path(self.enterContext(
            __import__("tempfile").TemporaryDirectory()))
        rel = door.ROW_BOMB_FMT.format(slug="a")
        out = door.positive_control_row(
            tree, row_fn=lambda *_a, **_k: _row(steps),
            differential_fn=_diff([rel],
                                  **{k: {rel: v} for k, v in kw.items()}))
        return out["steps"]["UNMEASURED_A_POPULATION"]

    def test_red_with_the_population_named_is_coverage(self):
        """Отвечающая половина: вторая половина бомбы ОСТАЛАСЬ зелёной."""
        got = self._one()
        self.assertEqual(got["status"], ROW_RED)
        self.assertIsNone(got["reason"])
        self.assertEqual(got["class_verdict"], ["PASSED", "PASSED"])

    def test_red_for_another_reason_is_unmeasured_not_coverage(self):
        """ОБРАТНАЯ половина: отказ НЕ по населению — не накрытие."""
        got = self._one(cls_grown="FAILED")
        self.assertEqual(got["status"], ROW_UNMEASURED)
        self.assertIn("НЕ ПО НАСЕЛЕНИЮ", got["reason"])
        self.assertEqual(got["class_verdict"], ["PASSED", "FAILED"])

    def test_a_second_half_without_a_verdict_is_unmeasured(self):
        """Третья форма: вторую половину спросить НЕЧЕМ (вердикта нет)."""
        got = self._one(cls_grown=None)
        self.assertEqual(got["status"], ROW_UNMEASURED)
        self.assertIn("сама НЕ ИЗМЕРЕНА", got["reason"])

    def test_a_second_half_red_already_on_the_base_is_unmeasured(self):
        """Четвёртая форма: вторая половина не была зелёной и на базе."""
        got = self._one(cls_base="FAILED")
        self.assertEqual(got["status"], ROW_UNMEASURED)
        self.assertIn("сама НЕ ИЗМЕРЕНА", got["reason"])


class TheRowRunsItsOwnSceneSet(unittest.TestCase):
    """Сцена — ВХОД дифференциала, и набор ряда ПЕЧАТАЕТСЯ.

    Общая сцена сдвигает население ПЕРВОГО шага воронки, и замер #1335
    назвал цену: у шести шагов из пятнадцати бомба оставалась зелёной. Шагу,
    чьё население общая сцена не двигает, нужна СВОЯ сцена.
    """

    def test_the_differential_is_handed_the_row_scene_set(self):
        steps = {"UNMEASURED_A_POPULATION": _ok_step("step_a", "a_loc")}
        tree = Path(self.enterContext(
            __import__("tempfile").TemporaryDirectory()))
        rel = door.ROW_BOMB_FMT.format(slug="a")
        seen: list = []
        out = door.positive_control_row(
            tree, row_fn=lambda *_a, **_k: _row(steps),
            differential_fn=_diff([rel], seen=seen))
        self.assertEqual(len(seen), 1, seen)
        self.assertIs(seen[0]["plant"], door.apply_row_scenes)
        self.assertIs(seen[0]["unplant"], door.drop_row_scenes)
        self.assertEqual(seen[0]["scenes"], sorted(door.row_scene_files()))
        self.assertEqual(out["scenes"], sorted(door.row_scene_files()))
        self.assertEqual(out["counts"]["scenes"], _scene_count())

    def test_the_set_holds_the_common_scene_and_every_declared_step(self):
        """Полнота набора спрашивается у НЕЗАВИСИМОГО источника.

        Мутация «набор свёрнут до общей сцены» ВЫЖИЛА первым проходом #1336:
        число сцен сцена брала у ТОЙ ЖЕ двери, которую проверяла
        (`len(row_scene_files())`), и набор, усохший до одной, сверялся сам с
        собой. Полнота мерится перечнем ОБЪЯВЛЕННЫХ шагов
        (`ROW_SCENE_SOURCES`) плюс общая сцена — дословный класс «величина,
        постоянная ПО ПОСТРОЕНИЮ, прячет мутацию».
        """
        files = door.row_scene_files()
        self.assertIn(door.GROWN_REL, files,
                      "на общей сцене стои́т канарейка")
        for slug in door.ROW_SCENE_SOURCES:
            with self.subTest(slug):
                self.assertIn(door.ROW_SCENE_FMT.format(slug=slug), files)
        self.assertEqual(len(files), len(door.ROW_SCENE_SOURCES) + 1,
                         sorted(files))

    def test_every_scene_is_parseable_python(self):
        for rel, source in door.row_scene_files().items():
            with self.subTest(rel):
                __import__("ast").parse(source)

    def test_each_scene_lands_in_the_population_of_its_own_step(self):
        """Сцена шага обязана попасть ИМЕННО в его население.

        Форма каждой сцены взята у объявленного материала шага; проверяется
        это ТОЙ ЖЕ дверью переписи, которой шаг и считает своё население, а
        не словом в докстринге.
        """
        census = __import__(
            "spa_core.monitoring.rule_second_copy_census",
            fromlist=["x"])
        ast = __import__("ast")
        want = {
            "bound": (census._bound_name_sites, "bound_step",
                      census.ONE_STEP_SPLITS),
            "tail": (census._defensive_tail_sites, "tail_step",
                     census.ONE_STEP_SPLITS),
            "loop": (census._loop_key_sites, "loop_step",
                     census.ONE_STEP_SPLITS),
            "kind": (census._binding_kind_sites, "writer_gap",
                     census.WRITER_GAP_NO_BINDING),
        }
        self.assertEqual(sorted(want), sorted(door.ROW_SCENE_SOURCES),
                         "у каждой сцены ряда обязана быть своя дверь")
        for slug, (site_fn, key, expect) in want.items():
            with self.subTest(slug):
                tree = ast.parse(door.ROW_SCENE_SOURCES[slug])
                got = [r.get(key) for r in site_fn(f"<{slug}>", tree)]
                self.assertIn(expect, got, got)

    def test_the_common_scene_lands_in_none_of_them(self):
        """ОБРАТНАЯ половина, и она ОБЪЯСНЯЕТ замер #1335.

        Общая сцена не попадает ни в одно из четырёх населений — ровно
        поэтому бомбы шести шагов оставались зелёными. Попади она туда,
        своих сцен не требовалось бы вовсе.
        """
        census = __import__(
            "spa_core.monitoring.rule_second_copy_census",
            fromlist=["x"])
        ast = __import__("ast")
        tree = ast.parse(door.SCENE_SOURCE)
        for site_fn, key, expect in (
                (census._bound_name_sites, "bound_step",
                 census.ONE_STEP_SPLITS),
                (census._defensive_tail_sites, "tail_step",
                 census.ONE_STEP_SPLITS),
                (census._loop_key_sites, "loop_step",
                 census.ONE_STEP_SPLITS),
                (census._binding_kind_sites, "writer_gap",
                 census.WRITER_GAP_NO_BINDING)):
            with self.subTest(key):
                got = [r.get(key) for r in site_fn("<common>", tree)]
                self.assertNotIn(expect, got, got)

    def test_scenes_are_planted_as_a_set_and_dropped_as_a_set(self):
        tree = Path(self.enterContext(
            __import__("tempfile").TemporaryDirectory()))
        placed = door.apply_row_scenes(tree)
        self.assertEqual(len(placed), _scene_count())
        for rel, source in door.row_scene_files().items():
            self.assertEqual((tree / rel).read_text(encoding="utf-8"), source)
        self.assertEqual(sorted(door.drop_row_scenes(tree)),
                         sorted(door.row_scene_files()))
        self.assertEqual(door.drop_row_scenes(tree), [])

    def test_a_leftover_scene_refuses_before_the_first_write(self):
        """ОБРАТНАЯ половина: наследство прошлого прогона — ОТКАЗ, и до
        первой записи, иначе половина набора осталась бы в дереве."""
        tree = Path(self.enterContext(
            __import__("tempfile").TemporaryDirectory()))
        last = sorted(door.row_scene_files())[-1]
        (tree / last).parent.mkdir(parents=True, exist_ok=True)
        (tree / last).write_text("# наследство\n", encoding="utf-8")
        with self.assertRaises(RuntimeError) as box:
            door.apply_row_scenes(tree)
        self.assertIn("сцена уже стоит", str(box.exception))
        others = [r for r in door.row_scene_files() if r != last]
        self.assertFalse([r for r in others if (tree / r).exists()],
                         "отказ обязан случиться ДО первой записи")

    def test_the_canary_measures_the_same_perturbation_it_will_run(self):
        """Канарейка мерит ТО ЖЕ возмущение, которым пойдёт прогон.

        Зашей она общую сцену константой — и контроль ряда докладывал бы
        сдвиг от ОДНОГО файла, идя набором.
        """
        tree = Path(self.enterContext(
            __import__("tempfile").TemporaryDirectory()))
        seen: list = []

        def _plant(root):
            seen.append(("plant", root))
            return []

        def _unplant(root):
            seen.append(("unplant", root))
            return []

        def _once(root, *, timeout_s):
            return {"status": "MEASURED",
                    door.CANARY_FIELD: 10 + sum(
                        1 for k, _ in seen if k == "plant")}

        import unittest.mock as mock
        with mock.patch.object(door, "_canary_once", _once):
            out = door.canary(tree, timeout_s=5, plant=_plant,
                              unplant=_unplant)
        self.assertEqual(out["status"], "MEASURED", out)
        self.assertEqual(out["delta"], 1)
        self.assertEqual([k for k, _ in seen], ["unplant", "plant", "unplant"])


class TheSceneReachesTheRunAndTheDeclaration(unittest.TestCase):
    """Проводка набора: от `positive_control_row` до прогона и объявления."""

    def test_the_differential_plants_the_set_it_was_handed(self):
        """Дифференциал ставит ТО, что ему дали, а не свою константу."""
        tree = Path(self.enterContext(
            __import__("tempfile").TemporaryDirectory()))
        seen: list = []
        out = door.differential(
            tree, ["a.py"], timeout_s=5,
            plant=lambda r: seen.append("plant"),
            unplant=lambda r: seen.append("unplant"),
            scenes=["s1", "s2"],
            canary_fn=lambda *_a, **_k: {"status": "MEASURED", "delta": 1},
            runner=lambda *_a, **_k: ({"a.py::t": "PASSED"}, "", 0))
        self.assertEqual(out["status"], "MEASURED", out.get("reason"))
        self.assertEqual(seen, ["unplant", "plant", "unplant"])
        self.assertEqual(out["scenes"], ["s1", "s2"])

    def test_the_default_perturbation_is_still_the_single_declared_scene(self):
        """ОБРАТНАЯ половина: умолчание не двигается — класс объявлен ИМ."""
        tree = Path(self.enterContext(
            __import__("tempfile").TemporaryDirectory()))
        out = door.differential(
            tree, ["a.py"], timeout_s=5, skip_canary=True,
            runner=lambda *_a, **_k: ({"a.py::t": "PASSED"}, "", 0))
        self.assertEqual(out["scenes"], [door.GROWN_REL])
        self.assertEqual(out["scene"], door.GROWN_REL)

    def test_the_bomb_source_declares_both_names(self):
        """У бомбы ДВА имени, и второе спрашивает ИМЯ КЛАССА отказа."""
        ast = __import__("ast")
        source = door.ROW_BOMB_SOURCE.format(
            const="UNMEASURED_A_POPULATION", func="step_a", call="FROZEN[0]",
            measured="a_loc", frozen="[\n{'status': 'MEASURED'},\n]")
        tree = ast.parse(source)
        names = [n.name for n in tree.body
                 if isinstance(n, ast.FunctionDef)]
        self.assertEqual(names, [_GREEN, _CLASS], names)
        second = next(n for n in tree.body
                      if isinstance(n, ast.FunctionDef) and n.name == _CLASS)
        text = ast.unparse(second)
        self.assertIn("unmeasured_class", text)
        self.assertIn("UNMEASURED_A_POPULATION", text)

    def test_the_declaration_half_names_the_scene_set(self):
        """«Накрыто N из M» без прибора есть число без мерки."""
        pcr = {"status": "MEASURED", "row": ["UNMEASURED_A_POPULATION"],
               "chain_s": 1.0, "scenes": ["s1", "s2"],
               "canary": {"base_sites": 1, "grown_sites": 2, "delta": 1},
               "steps": {"UNMEASURED_A_POPULATION": {"status": ROW_RED,
                                                     "func": "step_a"}},
               "steps_covered": ["UNMEASURED_A_POPULATION"]}
        half = door.row_half({"positive_control": {}}, pcr,
                             tree_root=Path("/tmp"))
        self.assertEqual(half["row_scenes"], ["s1", "s2"])


class OneUnparsedStepDoesNotLockTheRest(unittest.TestCase):
    """Один непонятый шаг — его СВОЯ причина, а не запертый ряд."""

    def test_unmeasured_step_keeps_its_reason_and_the_others_are_measured(self):
        steps = {"UNMEASURED_A_POPULATION": _ok_step("step_a", "a_loc"),
                 "UNMEASURED_B_POPULATION": {
                     "func": "step_b", "local": None,
                     "unmeasured": "шаг не вызван в measure()"}}
        tree = Path(self.enterContext(__import__("tempfile").TemporaryDirectory()))
        out = door.positive_control_row(
            tree, row_fn=lambda *_a, **_k: _row(steps),
            differential_fn=_diff([door.ROW_BOMB_FMT.format(slug="a")]))
        self.assertEqual(out["status"], "MEASURED")
        self.assertEqual(out["counts"],
                         {"row": 2, "scenes": _scene_count(), "covered": 1,
                          "not_red": 0, "unmeasured": 1})
        b = out["steps"]["UNMEASURED_B_POPULATION"]
        self.assertEqual(b["status"], ROW_UNMEASURED)
        self.assertEqual(b["reason"], "шаг не вызван в measure()")

    def test_not_a_single_bomb_built_is_unmeasured_not_zero_covered(self):
        """Ни одной бомбы ⇒ НЕ ИЗМЕРЕНО, а не «накрыто 0»: разница несущая."""
        steps = {"UNMEASURED_A_POPULATION": {"func": "step_a",
                                             "unmeasured": "нет двери"}}
        tree = Path(self.enterContext(__import__("tempfile").TemporaryDirectory()))
        called = []
        out = door.positive_control_row(
            tree, row_fn=lambda *_a, **_k: _row(steps),
            differential_fn=lambda *a, **k: called.append(1) or {})
        self.assertEqual(out["status"], "UNMEASURED")
        self.assertIn("ни одной бомбы", out["reason"])
        self.assertEqual(called, [], "дифференциал звать было незачем")


class TheRowIsReadFromTheProducer(unittest.TestCase):
    """Пустой ряд — «НЕ ПРОЧИТАН», а не «пуст»; отказ разбора — третий исход."""

    def test_an_empty_row_is_unmeasured_not_an_empty_class(self):
        tree = Path(self.enterContext(__import__("tempfile").TemporaryDirectory()))
        out = door.positive_control_row(
            tree, row_fn=lambda *_a, **_k: {"status": "UNMEASURED",
                                            "reason": "перечень НЕ ПРОЧИТАН"},
            differential_fn=_diff([]))
        self.assertEqual(out["status"], "UNMEASURED")
        self.assertIn("НЕ ПРОЧИТАН", out["reason"])

    def test_an_unmeasured_differential_names_itself_at_every_planted_step(self):
        steps = {"UNMEASURED_A_POPULATION": _ok_step("step_a", "a_loc")}
        tree = Path(self.enterContext(__import__("tempfile").TemporaryDirectory()))
        out = door.positive_control_row(
            tree, row_fn=lambda *_a, **_k: _row(steps),
            differential_fn=_diff([], status="UNMEASURED",
                                  reason="канарейка сцены не сдвинула"))
        self.assertEqual(out["status"], "UNMEASURED")
        self.assertIn("канарейка", out["reason"])
        self.assertIn("канарейка",
                      out["steps"]["UNMEASURED_A_POPULATION"]["reason"])


class BombsNeverOutliveTheRun(unittest.TestCase):
    """Окно прибора: байты, которых никто не писал, в дереве НЕ ОСТАЮТСЯ."""

    def test_bombs_are_removed_even_when_the_differential_raises(self):
        steps = {"UNMEASURED_A_POPULATION": _ok_step("step_a", "a_loc"),
                 "UNMEASURED_B_POPULATION": _ok_step("step_b", "b_loc")}
        tree = Path(self.enterContext(__import__("tempfile").TemporaryDirectory()))
        seen: list[Path] = []

        def _boom(tree_root, files, *, timeout_s, **kw):
            seen.extend(Path(tree_root) / f for f in files)
            raise RuntimeError("прогон умер посреди окна")

        with self.assertRaises(RuntimeError):
            door.positive_control_row(
                tree, row_fn=lambda *_a, **_k: _row(steps),
                differential_fn=_boom)
        self.assertEqual(len(seen), 2, "бомбы не были поставлены вовсе")
        for bomb in seen:
            self.assertTrue(bomb.exists() is False,
                            f"бомба пережила прогон: {bomb}")

    def test_a_bomb_already_in_the_tree_is_unmeasured_not_overwritten(self):
        steps = {"UNMEASURED_A_POPULATION": _ok_step("step_a", "a_loc")}
        tree = Path(self.enterContext(__import__("tempfile").TemporaryDirectory()))
        rel = door.ROW_BOMB_FMT.format(slug="a")
        (tree / rel).parent.mkdir(parents=True, exist_ok=True)
        (tree / rel).write_text("# чужие байты\n", encoding="utf-8")
        out = door.positive_control_row(
            tree, row_fn=lambda *_a, **_k: _row(steps),
            differential_fn=_diff([]))
        self.assertEqual(out["status"], "UNMEASURED")
        self.assertEqual(out["steps"]["UNMEASURED_A_POPULATION"]["status"],
                         ROW_UNMEASURED)
        self.assertIn("уже лежит",
                      out["steps"]["UNMEASURED_A_POPULATION"]["reason"])
        self.assertEqual((tree / rel).read_text(encoding="utf-8"),
                         "# чужие байты\n", "чужие байты перезаписаны")


class TheBombCarriesItsStepAndItsDoor(unittest.TestCase):
    """Бомба компилируется, несёт ИМЯ шага и зовёт его ОБЪЯВЛЕННОЙ дверью."""

    def _written(self, step: dict, slug: str) -> str:
        """Текст бомбы, прочитанный ВНУТРИ окна: снаружи её уже нет."""
        tree = Path(self.enterContext(
            __import__("tempfile").TemporaryDirectory()))
        const = f"UNMEASURED_{slug.upper()}_POPULATION"
        grabbed: list[str] = []

        def _grab(tree_root, files, *, timeout_s, **kw):
            for rel in files:
                grabbed.append((Path(tree_root) / rel).read_text(
                    encoding="utf-8"))
            return {"status": "MEASURED", "changed": [], "files": list(files)}

        door.positive_control_row(tree, row_fn=lambda *_a, **_k: _row(
            {const: step}), differential_fn=_grab)
        self.assertEqual(len(grabbed), 1, "бомба не поставлена")
        return grabbed[0]

    def test_a_positional_neighbour_is_passed_positionally(self):
        text = self._written(_ok_step("step_a", "a_loc"), "a")
        compile(text, "<bomb>", "exec")
        self.assertIn("UNMEASURED_A_POPULATION", text,
                      "падение бомбы не назвало бы шаг")
        self.assertIn("step_a(REPO_ROOT, FROZEN[0])", text)

    def test_a_keyword_only_neighbour_is_passed_by_its_declared_name(self):
        """У двух шагов ряда сосед идёт `population=` — позиционно НЕЛЬЗЯ.

        Обратная половина соседней сцены: передай такого соседа позиционно, и
        бомба упала бы `TypeError`-ом на ЛЮБОМ дереве, то есть «краснеет» она
        стала бы от своей же формы, а не от роста.
        """
        text = self._written(_ok_step("step_k", "k_loc", kwonly="population"),
                             "k")
        compile(text, "<bomb>", "exec")
        self.assertIn("step_k(REPO_ROOT, population=FROZEN[0])", text)

    def test_the_slug_names_the_step(self):
        self.assertEqual(door._row_slug("UNMEASURED_FIELD_POPULATION"), "field")
        self.assertEqual(door._row_slug("UNMEASURED_HANDOVER_POPULATION"),
                         "handover")


#: Сцена разбора: КРОШЕЧНАЯ перепись той же формы, что настоящая.
#: Четыре шага нарочно разные: позиционный сосед · сосед `population=` через
#: дверь по умолчанию · шаг, не вызванный в `measure()` · сосед, который
#: литералом НЕ выражается.
_FAKE_CENSUS = '''
from pathlib import Path
from typing import Optional

UNMEASURED_POS_POPULATION = "pos"
UNMEASURED_KW_POPULATION = "kw"
UNMEASURED_ORPHAN_POPULATION = "orphan"
UNMEASURED_NONLITERAL_POPULATION = "nonliteral"


def first(root):
    return {"status": "MEASURED", "n": 1}


def step_pos(root, neighbour):
    if neighbour is None:
        return {"status": "UNMEASURED", "unmeasured_class": UNMEASURED_POS_POPULATION}
    return {"status": "MEASURED", "unmeasured_class": UNMEASURED_POS_POPULATION}


def _kw_producer(root):
    return {"status": "MEASURED", "n": 2}


def _decoy_producer(root):
    return {"status": "MEASURED", "n": 999}


def step_kw(root, *, population: Optional[dict] = None):
    # ДЕКОЙ: та же форма IfExp, но тест НЕ про `population is None`. Он стои́т
    # РАНЬШЕ настоящей двери нарочно: правило «брать первый IfExp» взяло бы
    # его, и мутация «не смотреть на тест» прошла бы незамеченной.
    label = _decoy_producer(root) if root is None else {"n": 0}
    pop = _kw_producer(root) if population is None else population
    assert label is not None
    return {"status": "MEASURED", "pop": pop,
            "unmeasured_class": UNMEASURED_KW_POPULATION}


def step_orphan(root, neighbour):
    return {"status": "MEASURED", "unmeasured_class": UNMEASURED_ORPHAN_POPULATION}


def nonliteral_neighbour(root):
    return {"status": "MEASURED", "where": Path(root)}


def step_nonliteral(root, neighbour):
    return {"status": "MEASURED", "unmeasured_class": UNMEASURED_NONLITERAL_POPULATION}


def measure(root):
    base = first(root)
    pos_step = step_pos(root, base)
    kw_step = step_kw(root)
    bad = nonliteral_neighbour(root)
    nonlit_step = step_nonliteral(root, bad)
    return {"pos": pos_step, "kw": kw_step, "nonlit": nonlit_step}
'''


class RowDiscoveryOnARealTree(unittest.TestCase):
    """Разбор ряда — НАСТОЯЩИМ прибором на дереве сцены, а не подстановкой."""

    def setUp(self):
        self.tree = Path(self.enterContext(
            __import__("tempfile").TemporaryDirectory()))
        pkg = self.tree / "spa_core" / "monitoring"
        pkg.mkdir(parents=True)
        (self.tree / "spa_core" / "__init__.py").write_text("", encoding="utf-8")
        (pkg / "__init__.py").write_text("", encoding="utf-8")
        (pkg / "rule_second_copy_census.py").write_text(
            textwrap.dedent(_FAKE_CENSUS), encoding="utf-8")
        self.out = door.row_neighbours(self.tree, timeout_s=600)

    def test_the_row_is_taken_from_the_producer_not_from_a_literal(self):
        self.assertEqual(self.out["status"], "MEASURED", self.out.get("reason"))
        self.assertEqual(self.out["row"], [
            "UNMEASURED_KW_POPULATION", "UNMEASURED_NONLITERAL_POPULATION",
            "UNMEASURED_ORPHAN_POPULATION", "UNMEASURED_POS_POPULATION"])

    def test_a_positional_neighbour_is_frozen_from_the_chain(self):
        rec = self.out["steps"]["UNMEASURED_POS_POPULATION"]
        self.assertEqual(rec["func"], "step_pos")
        self.assertEqual(rec["local"], "pos_step")
        self.assertIsNone(rec["kwonly"])
        self.assertEqual(rec["neighbour_exprs"], ["base"])
        self.assertEqual(json.loads(rec["frozen"][0].replace("'", '"')),
                         {"status": "MEASURED", "n": 1})

    def test_a_default_door_neighbour_comes_from_the_step_s_own_producer(self):
        """Зов в `measure()` соседа не передаёт — производителя назвал ШАГ."""
        rec = self.out["steps"]["UNMEASURED_KW_POPULATION"]
        self.assertEqual(rec["kwonly"], "population")
        self.assertEqual(rec["neighbour_exprs"], ["_kw_producer(root)"])
        self.assertEqual(json.loads(rec["frozen"][0].replace("'", '"')),
                         {"status": "MEASURED", "n": 2})

    def test_a_step_absent_from_the_chain_is_unmeasured_with_its_reason(self):
        rec = self.out["steps"]["UNMEASURED_ORPHAN_POPULATION"]
        self.assertIn("не вызван в measure()", rec["unmeasured"])

    def test_a_neighbour_that_is_not_a_literal_is_unmeasured_not_frozen(self):
        """Круговая сверка: `repr` объекта, который `literal_eval` не берёт."""
        rec = self.out["steps"]["UNMEASURED_NONLITERAL_POPULATION"]
        self.assertNotIn("frozen", rec)
        self.assertIn("не выражается литералом", rec["unmeasured"])


class RowDiscoveryRefusesLoudly(unittest.TestCase):
    """Подпроцесс не ответил — третий исход с НАЗВАННОЙ причиной."""

    def test_a_tree_without_the_census_is_unmeasured(self):
        tree = Path(self.enterContext(
            __import__("tempfile").TemporaryDirectory()))
        out = door.row_neighbours(tree, timeout_s=300)
        self.assertEqual(out["status"], "UNMEASURED")
        self.assertIn("не ответил", out["reason"])

    def test_an_empty_row_is_read_as_not_read(self):
        tree = Path(self.enterContext(
            __import__("tempfile").TemporaryDirectory()))
        pkg = tree / "spa_core" / "monitoring"
        pkg.mkdir(parents=True)
        (tree / "spa_core" / "__init__.py").write_text("", encoding="utf-8")
        (pkg / "__init__.py").write_text("", encoding="utf-8")
        (pkg / "rule_second_copy_census.py").write_text(
            "def measure(root):\n    return {}\n", encoding="utf-8")
        out = door.row_neighbours(tree, timeout_s=300)
        self.assertEqual(out["status"], "UNMEASURED")
        self.assertIn("НЕ ПРОЧИТАН", out["reason"])


class TheWrittenHalfKeepsWhatAnotherRunMeasured(unittest.TestCase):
    """Прежняя половина переносится КАК ЕСТЬ: её мерил другой прогон.

    Перезаписать `declared` числами этого прогона значило бы выдать один
    замер за другой — и объявление перестало бы называть, чем доказана
    находчивость пайплайна у шага «уехал полем».
    """

    def _half(self) -> dict:
        doc = {"members": [], "positive_control": {
            "status": "MEASURED", "declared": 104,
            "flipped": ["spa_core/tests/test_x.py::test_y"]}}
        pcr = {"status": "MEASURED", "chain_s": 170.7,
               "row": ["UNMEASURED_A_POPULATION", "UNMEASURED_B_POPULATION"],
               "steps_covered": ["UNMEASURED_A_POPULATION"],
               "canary": {"base_sites": 1, "grown_sites": 2, "delta": 1,
                          "field": "лишнее"},
               "steps": {"UNMEASURED_A_POPULATION": {
                             "status": ROW_RED, "func": "step_a",
                             "reason": None, "frozen_chars": [7]},
                         "UNMEASURED_B_POPULATION": {
                             "status": ROW_NOT_RED, "func": "step_b",
                             "reason": "рост не доходит",
                             "base_verdict": "PASSED",
                             "grown_verdict": "PASSED"}}}
        return door.row_half(doc, pcr, tree_root=Path("/private/tmp/x"))

    def test_the_other_run_s_numbers_are_carried_not_recomputed(self):
        half = self._half()
        self.assertEqual(half["declared"], 104)
        self.assertEqual(half["flipped"], ["spa_core/tests/test_x.py::test_y"])
        self.assertEqual(half["status"], "MEASURED")

    def test_every_step_keeps_its_reason_so_the_sum_cannot_hide_it(self):
        half = self._half()
        self.assertEqual(half["steps_covered"], ["UNMEASURED_A_POPULATION"])
        self.assertEqual(len(half["row"]), 2)
        b = half["steps"]["UNMEASURED_B_POPULATION"]
        self.assertEqual(b["status"], ROW_NOT_RED)
        self.assertEqual(b["reason"], "рост не доходит")
        self.assertEqual(b["base_verdict"], "PASSED")

    def test_the_canary_is_carried_by_its_three_declared_keys_only(self):
        self.assertEqual(self._half()["row_canary"],
                         {"base_sites": 1, "grown_sites": 2, "delta": 1})


class TheWriteBackRefusesOnItsOwnAxis(unittest.TestCase):
    """Каждый отказ записи — СВОЯ сцена, и у каждой обратная половина.

    Сцена, спрашивающая только код возврата у `main()`, НЕ РАЗЛИЧАЕТ эти
    отказы: в `main()` их прикрывал более ранний возврат по НЕ ИЗМЕРЕННОМУ
    ряду. Замер #1335: так выжили две мутации из восемнадцати, и дефект был
    у СЦЕНЫ, а не у кода — отказы вынесены в `row_write_back`.
    """

    def _doc(self) -> dict:
        return {"order": "G907.2", "members": [], "member_count": 0,
                "upper_bound": 0, "surface_count": 3,
                "positive_control": {"status": "MEASURED", "declared": 104,
                                     "flipped": ["старое::имя"]}}

    def _measured(self) -> dict:
        return {"status": "MEASURED", "chain_s": 1.0,
                "row": ["UNMEASURED_A_POPULATION"],
                "steps_covered": ["UNMEASURED_A_POPULATION"],
                "canary": {"base_sites": 1, "grown_sites": 2, "delta": 1},
                "steps": {"UNMEASURED_A_POPULATION": {"status": ROW_RED,
                                                      "func": "step_a"}}}

    def _target(self, doc: dict) -> Path:
        tree = Path(self.enterContext(
            __import__("tempfile").TemporaryDirectory()))
        target = tree / "decl.json"
        target.write_text(json.dumps(doc, ensure_ascii=False),
                          encoding="utf-8")
        return target

    def test_a_measured_row_is_written(self):
        """ОТВЕЧАЮЩАЯ половина: при измеренном ряде запись ИДЁТ."""
        target = self._target(self._doc())
        rc, line = door.row_write_back(target, self._measured(),
                                       tree_root=Path("/private/tmp/x"))
        self.assertEqual(rc, 0, line)
        self.assertIn("накрыто 1 из 1", line)
        got = json.loads(target.read_text(encoding="utf-8"))
        self.assertEqual(got["positive_control"]["steps_covered"],
                         ["UNMEASURED_A_POPULATION"])
        self.assertEqual(got["positive_control"]["declared"], 104,
                         "дорогая половина перезаписана")

    def test_an_unmeasured_row_leaves_the_declaration_byte_for_byte(self):
        """ОБРАТНАЯ половина: «накрыто 0» от слепого прогона НЕ пишется."""
        target = self._target(self._doc())
        before = target.read_bytes()
        rc, line = door.row_write_back(
            target, {"status": "UNMEASURED", "reason": "цепочка не ответила"},
            tree_root=Path("/private/tmp/x"))
        self.assertEqual(rc, 2)
        self.assertIn("не измерен", line)
        self.assertEqual(target.read_bytes(), before,
                         "объявление тронуто при НЕ ИЗМЕРЕННОМ ряде")
        self.assertNotIn("steps_covered",
                         json.loads(before.decode())["positive_control"])

    def test_a_file_without_members_is_refused_even_with_a_measured_row(self):
        """Ось «это объявление класса?» — ОТДЕЛЬНАЯ от оси «ряд измерен?»."""
        target = self._target({"order": "G907.2"})
        before = target.read_bytes()
        rc, line = door.row_write_back(target, self._measured(),
                                       tree_root=Path("/private/tmp/x"))
        self.assertEqual(rc, 2)
        self.assertIn("не объявление класса", line)
        self.assertEqual(target.read_bytes(), before)

    def test_an_unreadable_declaration_is_a_named_third_outcome(self):
        tree = Path(self.enterContext(
            __import__("tempfile").TemporaryDirectory()))
        target = tree / "decl.json"
        target.write_text("{не json", encoding="utf-8")
        rc, line = door.row_write_back(target, self._measured(),
                                       tree_root=Path("/private/tmp/x"))
        self.assertEqual(rc, 2)
        self.assertIn("не прочитано", line)

    def test_the_row_mode_refuses_without_a_disposable_tree(self):
        """Прибор ставит бомбы в дерево — оно обязано быть НАЗВАНО."""
        self.assertEqual(door.main(["--positive-control-row"]), 2)


if __name__ == "__main__":                               # pragma: no cover
    unittest.main()

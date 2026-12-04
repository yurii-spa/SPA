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


#: Имя теста внутри бомбы — одно, и оно объявлено прибором.
_NODE = "test_the_row_bomb_is_green_until_the_tree_grows"


def _diff(flipped: list[str], *, status: str = "MEASURED",
          reason: str | None = None, base: dict | None = None,
          grown: dict | None = None) -> dict:
    """Дифференциал: у названных файлов PASSED -> FAILED, у прочих ничего.

    ``base`` / ``grown`` задают вердикт бомбы ПОИМЁННО там, где сцена про это
    и спрашивает: умолчание — зелена на обеих сторонах, потому что «бомба не
    была зелёной» это ОТДЕЛЬНЫЙ исход, и подставлять его молча нельзя.
    """
    def _fn(tree_root, files, *, timeout_s, **kw):
        if status != "MEASURED":
            return {"status": status, "reason": reason}
        bv = {f"{f}::{_NODE}": (base or {}).get(f, "PASSED") for f in files}
        gv = {f"{f}::{_NODE}": (grown or {}).get(
            f, "FAILED" if f in flipped else "PASSED") for f in files}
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
        self.assertEqual(out["counts"], {"row": 2, "covered": 2,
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

    def _one(self, **kw) -> dict:
        steps = {"UNMEASURED_A_POPULATION": _ok_step("step_a", "a_loc")}
        tree = Path(self.enterContext(
            __import__("tempfile").TemporaryDirectory()))
        rel = door.ROW_BOMB_FMT.format(slug="a")
        out = door.positive_control_row(
            tree, row_fn=lambda *_a, **_k: _row(steps),
            differential_fn=_diff([], **{k: {rel: v} for k, v in kw.items()}))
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
        self.assertEqual(out["counts"], {"row": 2, "covered": 1,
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

"""Контроль сводного замера §50 приказа «Portfolio CIO» (`scripts/cio_dod_rollup.py`).

Каждый тест здесь — положительный контроль на КОНКРЕТНЫЙ способ соврать, а не
проверка, что функция что-то вернула. Способов ровно столько, сколько у прибора
дверей, и у §50 есть своя, которой у §49 нет: **строка-анкер**. Владелец начал
§50 запретом считать работу законченной по признакам «code implemented · tests
green · agent exists» — разбор, берущий тело раздела целиком, зачёл бы эти
признаки-обманки в приёмку и ответил бы НАОБОРОТ.

Литеральных дат в файле нет ни одной: ни прибор, ни его сцены к календарю не
обращаются, поэтому и закреплять нечего.
"""
from __future__ import annotations

import importlib.util
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

_REPO = Path(__file__).resolve().parents[2]
if str(_REPO) not in sys.path:
    sys.path.insert(0, str(_REPO))
_SCRIPTS = _REPO / "scripts"
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

import cio_dod_rollup as dod  # noqa: E402

from spa_core.monitoring import card_acceptance as ca  # noqa: E402
from spa_core.monitoring.card_acceptance import (  # noqa: E402
    NOT_SATISFIED,
    SATISFIED,
    UNMEASURED,
)

#: Отрицательная преамбула владельца — ДОСЛОВНО, включая вводную строку.
_PREAMBLE = ["Не считать задачу завершенной после:", "code implemented",
             "tests green", "agent exists"]


def _card(criteria, *, preamble=_PREAMBLE, anchor=dod.POPULATION_ANCHOR,
          head=dod.SECTION_HEAD, heads=1, anchors=1) -> str:
    """Собрать тело карточки вокруг §50. Форма — ровно как у владельца."""
    out = ["---", "title: fake", "---", "", "49. Acceptance criteria", "", "⸻", ""]
    for _ in range(heads):
        out.append(head)
        out.extend(preamble)
        for _ in range(anchors):
            if anchor is not None:
                out.append(anchor)
        out.extend(criteria)
        out.extend(["", "⸻", ""])
    out.extend(["51. Required final report", "итог владельцу.", ""])
    return "\n".join(out)


def _tree(card_text: str) -> str:
    """Одноразовое дерево с карточкой и БЕЗ git — `ref` честно не прочитается.

    Дерева без git здесь достаточно и оно намеренно: вторая копия карточки — это
    отдельная ось (`comparison`), и мешать её в сцены про РАЗБОР значило бы
    мерить две вещи одной пробой.
    """
    root = tempfile.mkdtemp(prefix="dod_scene_")
    path = Path(root) / dod.CARD_REL
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(card_text, encoding="utf-8")
    return root


def _runner(verdicts):
    """Подменная мерка: имя пробы → (вердикт, деталь). Считает свои зовы."""
    calls = []

    def run(name, **kw):
        calls.append((name, kw))
        return verdicts.get(name, (UNMEASURED, "сцена об этой пробе не говорит"))

    run.calls = calls
    return run


class TheAnchorIsTheBorderOfThePopulation(unittest.TestCase):
    """Про единственную дверь, которой у §49 нет, — и про то, как она врёт."""

    def test_the_owners_negative_preamble_is_NOT_counted_as_acceptance(self):
        # Положительный контроль на дефект «взять тело раздела целиком»: тогда в
        # население попали бы «code implemented», «tests green», «agent exists»,
        # то есть РОВНО те признаки, которые владелец назвал недостаточными.
        parsed = dod.parse_s50_criteria(_card(["Сделано А.", "Сделано Б."]))
        self.assertEqual(parsed["criteria"], ["Сделано А.", "Сделано Б."])
        self.assertEqual([r["text"] for r in parsed["rejected"]], _PREAMBLE)
        for bad in parsed["rejected"]:
            self.assertIn("ДО анкера", bad["reason"])
        # Отброшенное ПЕЧАТАЕТСЯ числом: «отбросил четыре строки» и «их там не
        # было» — разные наблюдения, и слить их значило бы потерять ось.
        self.assertEqual(parsed["body_lines"],
                         len(_PREAMBLE) + 1 + len(parsed["criteria"]))

    def test_a_missing_anchor_is_UNMEASURED_not_the_whole_body(self):
        with self.assertRaises(dod.Unmeasured) as got:
            dod.parse_s50_criteria(_card(["Сделано А."], anchor=None))
        self.assertIn("анкера", str(got.exception))
        self.assertIn("НЕ ИЗМЕРЕНО", str(got.exception))

    def test_two_anchors_are_UNMEASURED_not_the_first_one(self):
        with self.assertRaises(dod.Unmeasured) as got:
            dod.parse_s50_criteria(_card(["Сделано А."], anchors=2))
        self.assertIn("2 раз", str(got.exception))

    def test_two_sections_numbered_50_are_UNMEASURED_not_the_first_one(self):
        with self.assertRaises(dod.Unmeasured) as got:
            dod.parse_s50_criteria(_card(["Сделано А."], heads=2))
        self.assertIn("какую", str(got.exception))

    def test_a_missing_section_is_UNMEASURED(self):
        with self.assertRaises(dod.Unmeasured) as got:
            dod.parse_s50_criteria("---\ntitle: fake\n---\n\n51. Отчёт\n")
        self.assertIn("не найден", str(got.exception))

    def test_an_anchor_with_nothing_after_it_is_UNMEASURED_not_green(self):
        # Пустое население зелено ПО ПОСТРОЕНИЮ — это и есть способ соврать.
        with self.assertRaises(dod.Unmeasured) as got:
            dod.parse_s50_criteria(_card([]))
        self.assertIn("НЕТ НИ ОДНОЙ строки", str(got.exception))

    def test_a_duplicated_criterion_is_UNMEASURED_not_deduplicated(self):
        with self.assertRaises(dod.Unmeasured) as got:
            dod.parse_s50_criteria(_card(["Сделано А.", "Сделано А."]))
        self.assertIn("дважды", str(got.exception))

    def test_the_population_comes_from_the_CARD_not_from_the_instrument(self):
        # Двадцать нигде не зашито: сцена даёт три критерия — прибор отвечает
        # про три, и порядок ТЗ сохранён.
        parsed = dod.parse_s50_criteria(_card(["Раз.", "Два.", "Три."]))
        self.assertEqual(parsed["criteria"], ["Раз.", "Два.", "Три."])


class TheThreeOutcomesAreDistinguishable(unittest.TestCase):
    """Инв. #17 у СВОДКИ: «мерки нет» ≠ «мера говорит нет» ≠ «выполнено»."""

    def setUp(self):
        self.root = _tree(_card(["Есть мерка и да.", "Есть мерка и нет.",
                                 "Мерки нет."]))
        self.declared = {"Есть мерка и да.": ["p_yes"],
                         "Есть мерка и нет.": ["p_no"]}

    def _measure(self, runner, declared=None):
        real = ca.probes_by_s50_criterion
        real_inputs = dod.probe_tree_inputs
        ca.probes_by_s50_criterion = lambda: dict(
            self.declared if declared is None else declared)
        dod.probes_by_s50_criterion = ca.probes_by_s50_criterion
        dod.probe_tree_inputs = lambda name: ()
        try:
            return dod.measure(self.root, probe_runner=runner)
        finally:
            ca.probes_by_s50_criterion = real
            dod.probes_by_s50_criterion = real
            dod.probe_tree_inputs = real_inputs

    def test_each_of_the_three_lands_in_its_own_counter(self):
        rep = self._measure(_runner({"p_yes": (SATISFIED, "да"),
                                     "p_no": (NOT_SATISFIED, "нет")}))
        self.assertEqual(rep["counts"][SATISFIED], 1)
        self.assertEqual(rep["counts"][NOT_SATISFIED], 1)
        self.assertEqual(rep["counts"][UNMEASURED], 1)

    def test_a_criterion_without_a_probe_is_unmeasured_with_the_class_NAMED(self):
        rep = self._measure(_runner({"p_yes": (SATISFIED, "да"),
                                     "p_no": (NOT_SATISFIED, "нет")}))
        row = next(r for r in rep["rows"] if r["criterion"] == "Мерки нет.")
        self.assertEqual(row["verdict"], UNMEASURED)
        self.assertIsNone(row["probe"])
        self.assertEqual(row["unmeasured_class"], dod.s49.UNMEASURED_NO_MEASURE)
        self.assertEqual(rep["unmeasured_classes"][dod.s49.UNMEASURED_NO_MEASURE], 1)

    def test_a_measured_row_carries_the_class_as_None_not_as_a_missing_field(self):
        # `None` значит «вопрос не стои́т» и обязан быть отличим от «класс не
        # считали вовсе»: второе читалось бы как отсутствие оси.
        rep = self._measure(_runner({"p_yes": (SATISFIED, "да"),
                                     "p_no": (NOT_SATISFIED, "нет")}))
        row = next(r for r in rep["rows"] if r["criterion"] == "Есть мерка и да.")
        self.assertIn("unmeasured_class", row)
        self.assertIsNone(row["unmeasured_class"])

    def test_two_probes_on_one_criterion_is_unmeasured_not_a_silent_pick(self):
        rep = self._measure(_runner({"p_yes": (SATISFIED, "да")}),
                            declared={"Есть мерка и да.": ["p_yes", "p_other"]})
        row = next(r for r in rep["rows"] if r["criterion"] == "Есть мерка и да.")
        self.assertEqual(row["verdict"], UNMEASURED)
        self.assertIn("столкновение объявлений", row["detail"])

    def test_a_declaration_pointing_PAST_the_population_is_a_finding(self):
        rep = self._measure(_runner({"p_yes": (SATISFIED, "да")}),
                            declared={"Есть мерка и да.": ["p_yes"],
                                      "Критерия с таким текстом в §50 нет.": ["p_x"]})
        self.assertIn("Критерия с таким текстом в §50 нет.",
                      rep["orphan_declarations"])
        # И он НЕ попадает в население: сводка остаётся о том, что написал владелец.
        self.assertEqual(len(rep["rows"]), 3)

    def test_the_injected_runner_really_REPLACES_the_measure(self):
        # Контроль на «половину инъекции» (`.claude/rules/deployment.md`): если
        # подмена не доходит, сцены выше зелены по построению и мерят настоящие
        # пробы. Здесь это проверяется СМЕНОЙ вердикта на тех же байтах.
        yes = self._measure(_runner({"p_yes": (SATISFIED, "да"),
                                     "p_no": (SATISFIED, "и да")}))
        no = self._measure(_runner({"p_yes": (NOT_SATISFIED, "нет"),
                                    "p_no": (NOT_SATISFIED, "нет")}))
        self.assertEqual(yes["counts"][SATISFIED], 2)
        self.assertEqual(no["counts"][NOT_SATISFIED], 2)


class TheDeclarationDoorIsSingleAndReadsTheRegistry(unittest.TestCase):
    """Про дверь объявления: одна копия обхода, и реестр, а не модуль."""

    def test_both_acceptance_doors_route_through_ONE_traversal(self):
        # Две копии одной мерки расходятся МОЛЧА (ADR-220), и разошлись бы они
        # ровно у читателя-человека — в ИТОГЕ. Контроль прямой: подменяем
        # единственную дверь и смотрим, что ОБА читателя это видят.
        real = ca._probes_by_declared_criterion
        seen = []

        def fake(attr):
            seen.append(attr)
            return {"-": ["-"]}

        ca._probes_by_declared_criterion = fake
        try:
            self.assertEqual(ca.probes_by_s49_criterion(), {"-": ["-"]})
            self.assertEqual(ca.probes_by_s50_criterion(), {"-": ["-"]})
        finally:
            ca._probes_by_declared_criterion = real
        self.assertEqual(seen, ["s49_criterion", "s50_criterion"])

    def test_a_declaration_on_an_UNREGISTERED_probe_does_not_count(self):
        # Проба, потерявшая регистрацию, измерять уже ничего не может, и считать
        # её объявление действующим значило бы записать критерий в измеренные по
        # мёртвой ссылке.
        #
        # Объявляющая функция кладётся в НАЗВАННОЕ ПРОСТРАНСТВО МОДУЛЯ, а не
        # остаётся локальной в тесте, и это не придирка к сцене: мутация,
        # заменяющая обход реестра обходом модуля, на локальной функции
        # ВЫЖИВАЕТ — её там не видно, поэтому вердикт мутанта совпадает с
        # вердиктом кода (замер цикла #1213, M13). Мутация без РАЗЛИЧАЮЩЕЙ
        # сцены выживает, и лечится это сценой, а не мутацией.
        def orphan():
            return (SATISFIED, "я вне реестра")

        orphan.s50_criterion = "Объявлено мёртвой ссылкой."
        self.assertNotIn("orphan_probe_outside_the_registry", ca.PROBES)
        ca.orphan_probe_outside_the_registry = orphan
        try:
            declared = ca.probes_by_s50_criterion()
        finally:
            del ca.orphan_probe_outside_the_registry
        self.assertNotIn("Объявлено мёртвой ссылкой.", declared)

    def test_the_same_holds_for_the_s49_door_sharing_the_traversal(self):
        # Обход ОДИН, значит и дыра была бы одна: контроль ставится у обеих
        # дверей, иначе «реестр, а не модуль» доказано только у одной.
        def orphan():
            return (SATISFIED, "я вне реестра")

        orphan.s49_criterion = "Объявлено мёртвой ссылкой у §49."
        ca.orphan_probe_outside_the_registry_49 = orphan
        try:
            declared = ca.probes_by_s49_criterion()
        finally:
            del ca.orphan_probe_outside_the_registry_49
        self.assertNotIn("Объявлено мёртвой ссылкой у §49.", declared)

    def test_the_two_doors_do_not_read_each_others_attribute(self):
        # Если бы дверь читала чужой атрибут, §50 «измерялся» бы объявлениями
        # §49 — тринадцать критериев приёмки появились бы из ниоткуда.
        s49_names = set(ca.probes_by_s49_criterion())
        s50_names = set(ca.probes_by_s50_criterion())
        self.assertTrue(s49_names)
        self.assertTrue(s50_names)
        self.assertEqual(s49_names & s50_names, set())


class TheLiveDeclarationsMatchTheLiveCard(unittest.TestCase):
    """Сцена на ЖИВОМ дереве: объявления и карточка обязаны сходиться по байту."""

    def test_every_live_s50_declaration_EXISTS_in_the_live_population(self):
        # Расхождение на байт делает объявление СИРОТОЙ, и критерий тихо
        # перестаёт считаться измеренным. Этот тест и есть то, что краснеет,
        # когда строку §50 в ТЗ поправят, а объявление забудут.
        card = (_REPO / dod.CARD_REL).read_text(encoding="utf-8")
        population = set(dod.parse_s50_criteria(card)["criteria"])
        orphans = sorted(set(ca.probes_by_s50_criterion()) - population)
        self.assertEqual(orphans, [], f"объявления указывают мимо §50: {orphans}")

    def test_the_live_population_is_read_and_is_not_empty(self):
        card = (_REPO / dod.CARD_REL).read_text(encoding="utf-8")
        parsed = dod.parse_s50_criteria(card)
        self.assertGreater(len(parsed["criteria"]), 0)
        # Преамбула владельца в живой карточке ЕСТЬ, и прибор её отбрасывает:
        # пустой `rejected` здесь означал бы, что дверь анкера не работала.
        self.assertEqual([r["text"] for r in parsed["rejected"]], _PREAMBLE)


class TheSplitTreeIsNamedOutLoud(unittest.TestCase):
    """Сборный замер обязан называть себя — иначе это вердикт ни об одном дереве."""

    def setUp(self):
        self.root = _tree(_card(["Мерки нет."]))

    def _measure(self, **kw):
        real = dod.probes_by_s50_criterion
        dod.probes_by_s50_criterion = lambda: {}
        try:
            return dod.measure(self.root, probe_runner=_runner({}), **kw)
        finally:
            dod.probes_by_s50_criterion = real

    def test_a_data_dir_from_ANOTHER_tree_is_reported_as_split(self):
        # Самый частый зов: из worktree живого `data/` нет по построению,
        # поэтому `--data-dir` прод-дерева передают БЕЗ `--measure-tree`.
        rep = self._measure(data_dir="/somewhere/else/data")
        self.assertTrue(rep["split_tree"])

    def test_the_tree_own_data_dir_is_NOT_reported_as_split(self):
        rep = self._measure(data_dir=os.path.join(self.root, "data"))
        self.assertFalse(rep["split_tree"])

    def test_no_data_dir_at_all_is_NOT_split(self):
        self.assertFalse(self._measure()["split_tree"])


class TheExitCodesAreThree(unittest.TestCase):
    """0 · 1 · 2 — и второй отличим от третьего, иначе «не измерено» = «чисто»."""

    def _run(self, root, extra=()):
        out = subprocess.run(
            [sys.executable, str(_SCRIPTS / "cio_dod_rollup.py"),
             "--repo-root", root, *extra],
            capture_output=True, timeout=300)
        return out.returncode, out.stdout.decode("utf-8", errors="replace")

    def test_an_unparsable_section_exits_2_and_says_NOTHING_is_known(self):
        rc, text = self._run(_tree(_card(["Сделано А."], anchor=None)))
        self.assertEqual(rc, 2)
        self.assertIn("НЕ ИЗМЕРЕНО", text)
        self.assertIn("НЕ СКАЗАНО НИЧЕГО", text)

    def test_a_missing_card_exits_2(self):
        rc, text = self._run(tempfile.mkdtemp(prefix="dod_nocard_"))
        self.assertEqual(rc, 2)
        self.assertIn("НЕ ИЗМЕРЕНО", text)

    def test_a_population_without_measures_exits_1_not_0(self):
        # Самый важный из трёх: «мерки нет у всех» НЕ есть «всё выполнено».
        rc, text = self._run(_tree(_card(["Мерки нет ни у кого."])))
        self.assertEqual(rc, 1)
        self.assertIn("НЕ ИЗМЕРЕНО 1", text)

    def test_the_live_tree_is_measurable_and_exits_1(self):
        # Живой зов: сводка §50 сегодня не «всё выполнено», и код это говорит.
        rc, text = self._run(str(_REPO))
        self.assertEqual(rc, 1)
        self.assertIn("ИТОГ:", text)


class TheInstrumentOnlyReads(unittest.TestCase):
    """ADVISORY — заявление обязано быть проверяемым, а не строкой в докстринге."""

    def test_the_source_does_not_write_anywhere(self):
        src = (_SCRIPTS / "cio_dod_rollup.py").read_text(encoding="utf-8")
        for forbidden in ('open(', 'atomic_save', 'os.remove', 'shutil.',
                          'launchctl'):
            if forbidden == 'open(':
                # Чтение разрешено; запрещён режим записи у любого `open`.
                self.assertNotIn('"w"', src)
                self.assertNotIn("'w'", src)
                continue
            self.assertNotIn(forbidden, src)

    def test_the_module_imports_without_touching_the_fleet(self):
        spec = importlib.util.spec_from_file_location(
            "_dod_under_test", _SCRIPTS / "cio_dod_rollup.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        self.assertTrue(callable(mod.measure))
        self.assertEqual(mod.SECTION_HEAD, "50. Definition of Done")


if __name__ == "__main__":
    unittest.main()


class TheNamedTreeIsTheOfferedTree(unittest.TestCase):
    """ADR-1149: напечатанное дерево И предложенное пробе — ОДНО значение.

    Предмет замерен, а не предположен. Прежде отчёт получал
    `measure_tree or repo_root`, а пробам предлагалось `measure_tree`, поэтому
    при ПРЕДПИСАННОМ зове (`--data-dir <прод>/data` без `--measure-tree`) вход
    `repo_root` не доходил ВОВСЕ, проба выводила дерево КОДА из каталога ДАННЫХ
    и читала прод-дерево, отстающее на сотни коммитов (ADR-152), — а заголовок
    утверждал дерево прибора. Замер #1295 на `origin/main` 620e8d717 с живым
    `data/`: сводка §50 была `5·11·4` без флага против `5·12·3` с флагом, и у
    критерия «Новый CIO показывает понятный Yield Gap» вердикт менялся
    `НЕ ИЗМЕРЕНО` ↔ `НЕ ВЫПОЛНЕНО` — то есть зависел от флага, про который
    заголовок говорил, что он ничего не меняет.
    """

    def setUp(self):
        self.root = _tree(_card(["Есть мерка."]))

    def _measure(self, *, inputs=("repo_root", "data_dir"), **kw):
        seen: dict = {}

        def runner(spec, **got):
            seen.update(got)
            return SATISFIED, "ок"

        real = dod.probes_by_s50_criterion
        real_inputs = dod.probe_tree_inputs
        dod.probes_by_s50_criterion = lambda: {"Есть мерка.": ["p1"]}
        dod.probe_tree_inputs = lambda name: tuple(inputs)
        try:
            return dod.measure(self.root, probe_runner=runner, **kw), seen
        finally:
            dod.probes_by_s50_criterion = real
            dod.probe_tree_inputs = real_inputs

    def test_a_data_dir_alone_still_offers_the_NAMED_tree(self):
        rep, seen = self._measure(data_dir="/live/data")
        self.assertEqual(seen, {"repo_root": self.root, "data_dir": "/live/data"})
        self.assertEqual(rep["measure_tree"], self.root)
        row = rep["rows"][0]
        self.assertEqual(row["tree_inputs_reached"], ["repo_root", "data_dir"])

    def test_a_named_flag_reaches_the_probe_verbatim(self):
        rep, seen = self._measure(measure_tree="/surfaces", data_dir="/live/data")
        self.assertEqual(seen, {"repo_root": "/surfaces",
                                "data_dir": "/live/data"})
        self.assertEqual(rep["measure_tree"], "/surfaces")

    def test_the_data_dir_defaults_to_the_named_trees_own_data(self):
        """Обратная половина: `--data-dir` не назван ⇒ берётся data/ ПРЕДМЕТА."""
        rep, seen = self._measure(measure_tree="/surfaces")
        self.assertEqual(seen["data_dir"], os.path.join("/surfaces", "data"))
        self.assertFalse(rep["split_tree"])

    def test_the_tracker_dir_is_NEVER_derived_from_the_code_tree(self):
        """Карточки живые, их git-копия заморожена — класс ADR-1080/1083.

        Вывести трекер из дерева кода значило бы судить ЖИВОЙ ответ владельца по
        снимку worktree: замер 25.11 на реестре агентов показал, что такой снимок
        даёт ЛОЖНУЮ находку и прячет верную.
        """
        rep, seen = self._measure(inputs=("repo_root", "tracker_dir"),
                                  measure_tree="/surfaces")
        self.assertEqual(seen, {"repo_root": "/surfaces", "tracker_dir": None})
        self.assertEqual(rep["rows"][0]["tree_inputs_reached"], ["repo_root"])
        self.assertTrue(rep["tree_input_provenance"]["tracker_dir"].startswith(
            "НЕ ПРЕДЛОЖЕН"))

    def test_the_tracker_dir_reaches_the_probe_when_NAMED(self):
        rep, seen = self._measure(inputs=("repo_root", "tracker_dir"),
                                  measure_tree="/surfaces",
                                  tracker_dir="/live/tracker")
        self.assertEqual(seen, {"repo_root": "/surfaces",
                                "tracker_dir": "/live/tracker"})
        self.assertEqual(rep["rows"][0]["tree_inputs_reached"],
                         ["repo_root", "tracker_dir"])

    def test_only_the_inputs_the_probe_DECLARED_are_offered(self):
        """Обратная сторона: предлагается объявленное, иначе проба упала бы."""
        _, seen = self._measure(inputs=("data_dir",), data_dir="/live/data")
        self.assertEqual(seen, {"data_dir": "/live/data"})

    def test_the_provenance_of_every_input_is_NAMED_not_implied(self):
        rep, _ = self._measure(data_dir="/live/data")
        prov = rep["tree_input_provenance"]
        self.assertEqual(prov["repo_root"], "умолчание: дерево прибора")
        self.assertEqual(prov["data_dir"], "названо флагом --data-dir")
        self.assertTrue(prov["tracker_dir"].startswith("НЕ ПРЕДЛОЖЕН"))

    def test_a_row_without_a_probe_keeps_reach_as_None(self):
        """`None` ≠ `[]`: «вопрос не стои́т» и «спросили, не дошло» — разное."""
        real = dod.probes_by_s50_criterion
        dod.probes_by_s50_criterion = lambda: {}
        try:
            rep = dod.measure(self.root, probe_runner=_runner({}),
                              data_dir="/live/data")
        finally:
            dod.probes_by_s50_criterion = real
        row = rep["rows"][0]
        self.assertIsNone(row["probe"])
        self.assertIsNone(row["tree_inputs_reached"])
        self.assertIsNone(row["tree_inputs_declared"])


class ThePrintoutNamesWhatDidNotReach(unittest.TestCase):
    """Дыра сцены, найденная мутацией M07 прогона #1295.

    Печать §50 называла только ДОШЕДШЕЕ. «входы дерева: объявлены
    ['repo_root', 'tracker_dir'], дошли ['repo_root']» читается как «дерево
    дошло», хотя вторая дверь осталась закрыта; мутация «не печатать НЕ ДОШЛИ»
    выжила, потому что ни одна сцена печати §50 этого не спрашивала.
    """

    def setUp(self):
        self.root = _tree(_card(["Есть мерка."]))

    def _run(self, extra=()):
        out = subprocess.run(
            [sys.executable, str(_SCRIPTS / "cio_dod_rollup.py"),
             "--repo-root", self.root, *extra],
            capture_output=True, timeout=300)
        return out.returncode, out.stdout.decode("utf-8", errors="replace")

    def test_a_criterion_without_a_probe_prints_no_reach_question(self):
        # Контроль шума: у строки без мерки входов нет ВОВСЕ
        # (`tree_inputs_declared is None`), поэтому строка о входах не печатается,
        # и «НЕ ДОШЛИ» здесь означало бы выдуманную дверь.
        code, out = self._run()
        self.assertEqual(code, 1)
        self.assertNotIn("НЕ ДОШЛИ", out)
        self.assertNotIn("входы дерева", out)
        # Провенанс входов — свойство СВОДКИ, а не строки, и он сказан всегда.
        self.assertIn("вход tracker_dir: НЕ ПРЕДЛОЖЕН", out)

    def test_a_criterion_WITH_a_probe_prints_the_inputs_line(self):
        """Обратная половина пары: мерка есть ⇒ строка о входах печатается."""
        real = dod.probes_by_s50_criterion
        real_inputs = dod.probe_tree_inputs
        dod.probes_by_s50_criterion = lambda: {"Есть мерка.": ["p1"]}
        dod.probe_tree_inputs = lambda name: ("repo_root", "tracker_dir")
        try:
            rep = dod.measure(self.root,
                              probe_runner=_runner({"p1": (SATISFIED, "ок")}))
        finally:
            dod.probes_by_s50_criterion = real
            dod.probe_tree_inputs = real_inputs
        self.assertEqual(rep["rows"][0]["tree_inputs_declared"],
                         ["repo_root", "tracker_dir"])
        self.assertEqual(rep["rows"][0]["tree_inputs_reached"], ["repo_root"])


class ThePartialArrivalIsPrintedByName(unittest.TestCase):
    """Та же дыра на СОБРАННОМ отчёте: пара «назвали всё» / «назвали часть»."""

    def _rows(self, *, inputs, **kw):
        real = dod.probes_by_s50_criterion
        real_inputs = dod.probe_tree_inputs
        dod.probes_by_s50_criterion = lambda: {"Есть мерка.": ["p1"]}
        dod.probe_tree_inputs = lambda name: tuple(inputs)
        try:
            rep = dod.measure(_tree(_card(["Есть мерка."])),
                              probe_runner=_runner({"p1": (SATISFIED, "ок")}), **kw)
        finally:
            dod.probes_by_s50_criterion = real
            dod.probe_tree_inputs = real_inputs
        return rep

    def test_a_partial_arrival_leaves_the_missing_input_out_of_reached(self):
        rep = self._rows(inputs=("repo_root", "tracker_dir"))
        self.assertEqual(rep["rows"][0]["tree_inputs_declared"],
                         ["repo_root", "tracker_dir"])
        self.assertEqual(rep["rows"][0]["tree_inputs_reached"], ["repo_root"])

    def test_a_full_arrival_leaves_nothing_missing(self):
        rep = self._rows(inputs=("repo_root", "tracker_dir"),
                         tracker_dir="/live/tracker")
        self.assertEqual(rep["rows"][0]["tree_inputs_reached"],
                         ["repo_root", "tracker_dir"])

    # Поля отчёта проверены выше; здесь — что до ЧИТАТЕЛЯ доходит ИМЕННО НЕ
    # ДОШЕДШИЙ вход. Прогон 2 мутации M07 показал, почему пара обязана быть
    # на ПЕЧАТИ, а не на полях: сцена, читающая `tree_inputs_reached`, мутацию
    # «не печатать НЕ ДОШЛИ» не убивает — печать и поле суть два наблюдения.
    # Зов в ЭТОМ процессе (не подпроцессом): реестр проб подменяется, а
    # подпроцесс унаследовал бы настоящий.
    def _printout(self, *, inputs, **kw):
        import contextlib
        import io
        real = dod.probes_by_s50_criterion
        real_inputs = dod.probe_tree_inputs
        real_runner = dod.run_probe
        dod.probes_by_s50_criterion = lambda: {"Есть мерка.": ["p1"]}
        dod.probe_tree_inputs = lambda name: tuple(inputs)
        dod.run_probe = lambda spec, **got: (SATISFIED, "ок")
        buf = io.StringIO()
        try:
            with contextlib.redirect_stdout(buf):
                code = dod.main(["--repo-root", _tree(_card(["Есть мерка."])), *kw.get("argv", ())])
        finally:
            dod.probes_by_s50_criterion = real
            dod.probe_tree_inputs = real_inputs
            dod.run_probe = real_runner
        return code, buf.getvalue()

    def test_the_printout_NAMES_the_input_that_did_not_reach(self):
        _, out = self._printout(inputs=("repo_root", "tracker_dir"))
        self.assertIn("НЕ ДОШЛИ", out)
        self.assertIn("tracker_dir", out)

    def test_the_printout_says_nothing_about_missing_when_all_reached(self):
        """Обратная половина пары — иначе «НЕ ДОШЛИ всегда» неотличимо."""
        _, out = self._printout(inputs=("repo_root", "tracker_dir"),
                                argv=("--tracker-dir", "/live/tracker"))
        self.assertNotIn("НЕ ДОШЛИ", out)
        self.assertIn("дошли ['repo_root', 'tracker_dir']", out)

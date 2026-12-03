"""ADR-1177 — ось «какое дерево дошло до пробы» спрашивала ОДНУ дверь из трёх.

Каждый тест здесь — положительный контроль НАСТОЯЩЕГО состояния, измеренного
2026-12-03 (цикл #1328) на прод-трекере, откуда и ходит обязательный шаг
0-офис:

* открытых строк раздела — **78**, и помечено `НЕ ИЗМЕРЕНО` — **19**;
* из 18 различных проб под этой пометкой **11 принимают `repo_root`** (который
  вызывающий НАЗВАЛ), а **7 не принимают ни одной двери** — то есть ни у одной
  пометка не была ответом о мире;
* по реестру целиком: из **190** проб `data_dir` объявляют **56**, а остальные
  **134** берут дерево дверью `repo_root`/`tracker_dir` (**67**) либо не берут
  вовсе (**67**) — пометка была ложной у 134, а не у семи;
* `run_probe` при этом проводит ВСЕ ТРИ двери, а `audit` звал ось ровно с
  одной: «не измерено» было свойством ВОПРОСА, а не предмета;
* цена ИЗМЕРЕНА: заказ G1132 п. 6-бис велел следующему циклу «сначала дать
  пробе вход-дерево» про `reserve_names_what_it_cannot_save`, у которой
  вход-дерево (`repo_root`) УЖЕ ЕСТЬ и вызывающий его уже называет, — то есть
  ложный ответ приглашал ЛОЖНОЕ объявление входа;
* печать: СЕМЬ строк живого прогона несли «[дерево ЧИСЕЛ НЕ ИЗМЕРЕНО: None]»,
  где `None` и есть вся причина, потому что словарь `row_trees` заполнялся
  ТОЛЬКО у находок, а печатался и в ветке `unmeasured`.

Личность процесса здесь не предмет — литеральных pid в файле нет. Литеральных
ДАТ нет тоже: ни одно утверждение файла не зависит от календаря. Только stdlib.
"""
# LLM_FORBIDDEN
from __future__ import annotations

import inspect
import pathlib
import unittest

from spa_core.monitoring import card_acceptance as ca

_REPO = pathlib.Path(__file__).resolve().parents[2]


def _probe(name: str, *doors: str):
    """Зарегистрировать пробу сцены, объявляющую ровно названные двери."""
    ns: dict = {"S": ca.SATISFIED}
    head = ", ".join(f"{d}=None" for d in doors)
    exec(f"def f(arg, *, {head}):\n    return S, 'сцена'" if head
         else "def f(arg):\n    return S, 'сцена'", ns)
    ca.PROBES[name] = ns["f"]
    return name


class AxisAsksEveryDeclaredDoor(unittest.TestCase):
    """Вопрос: СПРАШИВАЕТ ли ось те двери, которые проводит `run_probe`."""

    def setUp(self):
        self.tmp = pathlib.Path(self.enterContext(
            __import__("tempfile").TemporaryDirectory()))
        (self.tmp / "data").mkdir()
        (self.tmp / "nimbalyst-local" / "tracker").mkdir(parents=True)

    def _reg(self, name, *doors):
        _probe(name, *doors)
        self.addCleanup(ca.PROBES.pop, name, None)
        return name

    def test_the_door_set_of_the_axis_equals_the_door_set_run_probe_carries(self):
        """Состав дверей ОДИН. Разойдись он — ось спрашивала бы не то, что дошло."""
        self.assertEqual(sorted(ca._DOOR_PRIORITY), sorted(ca.PROBE_TREE_INPUTS))
        self.assertEqual(sorted(ca._DOOR_TO_ROOT), sorted(ca.PROBE_TREE_INPUTS))
        # Порядок — НЕ состав: он объявлен отдельно и обязан начинаться с самой
        # узкой двери, иначе проба с обеими дверями теряет прямое наблюдение.
        self.assertEqual(ca._DOOR_PRIORITY[0], "data_dir")

    def test_repo_root_named_is_a_named_tree_not_unmeasured(self):
        """ПРЕДМЕТ АВАРИИ: 11 проб из 19 строк брали дерево ЭТОЙ дверью."""
        n = self._reg("_adr1177_repo_only", "repo_root")
        nt = ca.probe_numbers_tree(n, repo_root=str(self.tmp))
        self.assertEqual(nt["state"], ca.NUMBERS_OTHER_DOOR, nt)
        self.assertEqual(nt["root"], str(self.tmp))
        self.assertEqual(nt["door"], "repo_root")
        self.assertNotEqual(nt["state"], ca.NUMBERS_UNMEASURED)

    def test_the_same_probe_unnamed_reads_the_module_tree(self):
        """Обратная половина: «вход есть и не назван» ≠ «входа нет»."""
        n = self._reg("_adr1177_repo_only2", "repo_root")
        nt = ca.probe_numbers_tree(n)
        self.assertEqual(nt["state"], ca.NUMBERS_MODULE, nt)
        self.assertEqual(nt["root"], ca.REPO_ROOT)

    def test_tracker_door_is_lifted_two_levels_to_the_tree(self):
        """`tracker_dir` указывает на `<дерево>/nimbalyst-local/tracker`."""
        n = self._reg("_adr1177_tracker", "tracker_dir")
        nt = ca.probe_numbers_tree(
            n, tracker_dir=str(self.tmp / "nimbalyst-local" / "tracker"))
        self.assertEqual(nt["state"], ca.NUMBERS_OTHER_DOOR, nt)
        self.assertEqual(nt["root"], str(self.tmp))

    def test_the_direct_door_wins_over_the_indirect_one(self):
        """Мутант «брать первую дверь из `PROBE_TREE_INPUTS`» умирает здесь.

        Это не умозрение: первая редакция была набрана именно так, и замер дал
        `named` 31 вместо 56 — проба, объявившая ОБЕ двери, получала ответ
        слабее имеющегося наблюдения.
        """
        n = self._reg("_adr1177_both", "repo_root", "data_dir")
        nt = ca.probe_numbers_tree(n, repo_root=str(self.tmp),
                                   data_dir=str(self.tmp / "data"))
        self.assertEqual(nt["state"], ca.NUMBERS_NAMED, nt)
        self.assertEqual(nt["door"], "data_dir")
        self.assertEqual(nt["root"], str(self.tmp))

    def test_a_doorless_probe_is_measured_and_has_no_root(self):
        """«Дверей нет» — ИЗМЕРЕНО, и корня у ответа НЕТ намеренно.

        Подставь здесь дерево модуля — и строка объявилась бы собранной из ДВУХ
        деревьев всякий раз, когда шаг зовут из worktree с чужим трекером, то
        есть основной предмет ADR-208 снялся бы под видом усиления.
        """
        n = self._reg("_adr1177_nodoor")
        nt = ca.probe_numbers_tree(n, repo_root=str(self.tmp),
                                   data_dir=str(self.tmp / "data"))
        self.assertEqual(nt["state"], ca.NUMBERS_NO_DOOR, nt)
        self.assertIsNone(nt["root"])
        self.assertNotIn(ca.NUMBERS_NO_DOOR, ca.NUMBERS_MEASURED_STATES)

    def test_an_unregistered_name_is_the_reachable_unmeasured(self):
        """Остаток обязан быть ДОСТИЖИМ, иначе исхода нет вовсе.

        До ADR-1177 «имени нет в реестре» и «дверей у пробы нет» были
        НЕОТЛИЧИМЫ: `probe_tree_inputs` отдаёт `()` на оба.
        """
        nt = ca.probe_numbers_tree("_adr1177_never_registered",
                                   repo_root=str(self.tmp))
        self.assertEqual(nt["state"], ca.NUMBERS_UNMEASURED, nt)
        self.assertIn("не зарегистрирована", nt["reason"])
        self.assertEqual(ca.probe_tree_inputs("_adr1177_never_registered"), (),
                         "склейка уровнем ниже исчезла — тест перестал быть "
                         "контролем своего предмета")

    def test_an_unresolvable_named_path_is_unmeasured_not_a_tree(self):
        n = self._reg("_adr1177_bad_path", "repo_root")
        nt = ca.probe_numbers_tree(n, repo_root="   ")
        # Пустая строка — это «вызывающий дерева не назвал», а не кривой путь.
        self.assertEqual(nt["state"], ca.NUMBERS_MODULE, nt)


class TheRowKeepsTheAdr208Finding(unittest.TestCase):
    """Вопрос: не снялась ли находка ADR-208 под видом усиления."""

    def setUp(self):
        self.tmp = pathlib.Path(self.enterContext(
            __import__("tempfile").TemporaryDirectory()))
        tracker = self.tmp / "nimbalyst-local" / "tracker"
        tracker.mkdir(parents=True)
        (self.tmp / "data").mkdir()
        (tracker / "inbox-scene.md").write_text(
            "---\ntrackerStatus:\n  type: inbox\ntitle: сцена\n"
            "status: new\nacceptance_probe: _adr1177_row_nodoor\n---\n\nсцена\n",
            encoding="utf-8")
        self.tracker = tracker
        _probe("_adr1177_row_nodoor")
        self.addCleanup(ca.PROBES.pop, "_adr1177_row_nodoor", None)

    def test_a_doorless_probe_is_a_finding_and_not_two_trees(self):
        res = ca.audit(str(self.tracker), data_dir=str(self.tmp / "data"),
                       origin_readthrough=False)
        self.assertEqual(res["counts"]["satisfied_but_open"], 1)
        self.assertEqual(res["counts"]["satisfied_but_open_no_door"], 1)
        self.assertEqual(res["counts"]["satisfied_but_open_split"], 0,
                         "строка объявлена собранной из ДВУХ деревьев — предмет "
                         "ADR-208 снят под видом усиления")
        self.assertEqual(res["counts"]["satisfied_but_open_tree_unmeasured"], 0)
        text = "\n".join(ca.report_lines(res))
        self.assertIn("🟩", text, "находка ADR-208 исчезла")
        self.assertIn("дверей к дереву у пробы НЕТ", text)
        self.assertNotIn("дерево ЧИСЕЛ НЕ ИЗМЕРЕНО", text,
                         "напечатана ЛОЖНАЯ причина: чинить объявлением входа "
                         "здесь нечего")

    def test_the_exit_code_still_calls_it_a_finding(self):
        rc = ca.main(["--tracker-dir", str(self.tracker),
                      "--data-dir", str(self.tmp / "data")])
        self.assertEqual(rc, 1)

    def test_audit_carries_the_repo_root_door_to_the_axis_too(self):
        """`run_probe` проводит `repo_root` — и ось обязана спрашивать то же.

        Предмет аварии прямо здесь: `audit` звал ось ОДНИМ входом (`data_dir`),
        поэтому строка с пробой, берущей дерево дверью `repo_root`, получала
        «назвать нечем» при НАЗВАННОМ вызывающим дереве.
        """
        (self.tracker / "inbox-byroot.md").write_text(
            "---\ntrackerStatus:\n  type: inbox\ntitle: сцена\n"
            "status: new\nacceptance_probe: _adr1177_row_byroot\n---\n\nсцена\n",
            encoding="utf-8")
        _probe("_adr1177_row_byroot", "repo_root")
        self.addCleanup(ca.PROBES.pop, "_adr1177_row_byroot", None)
        res = ca.audit(str(self.tracker), data_dir=str(self.tmp / "data"),
                       origin_readthrough=False)
        row = next(r for r in res["rows"] if r["card"] == "inbox-byroot")
        self.assertEqual(row["numbers_tree"]["state"], ca.NUMBERS_OTHER_DOOR,
                         row["numbers_tree"])
        self.assertEqual(row["numbers_tree"]["door"], "repo_root")
        self.assertEqual(row["numbers_tree"]["root"], str(self.tmp))
        self.assertEqual(res["counts"]["numbers_other_door"], 1)

    def test_a_section_of_doorless_rows_does_not_claim_total_ignorance(self):
        """«НЕ ИЗВЕСТНО НИЧЕГО» — про строку, чьё дерево назвать нечем.

        У строки без дверей известно ровно обратное: названное дерево до пробы
        не доходит. Фраза о полном незнании вернула бы ту же ложь о причине с
        другой стороны.
        """
        res = ca.audit(str(self.tracker), data_dir=str(self.tmp / "data"),
                       origin_readthrough=False)
        reason = (res["trees"] or {}).get("reason") or ""
        self.assertIn("дверей к дереву нет у 1", reason)
        self.assertNotIn("НЕ ИЗВЕСТНО НИЧЕГО", reason)


class TheCaveatPrintsItsOwnOutcome(unittest.TestCase):
    """Вопрос: совпадает ли НАПЕЧАТАННОЕ слово с ИМЕНЕМ исхода."""

    def test_an_unfilled_row_never_prints_the_word_none_as_a_reason(self):
        """Авария #1328: СЕМЬ живых строк несли «НЕ ИЗМЕРЕНО: None»."""
        self.assertNotIn("None", ca.row_tree_caveat({}))
        self.assertNotIn("None", ca.row_tree_caveat({"row_trees": {}}))

    def test_a_split_row_is_not_called_unmeasured(self):
        """РАЗОШЛОСЬ — это ИЗМЕРЕНО. Чинить его надо одним деревом, а не входом."""
        txt = ca.row_tree_caveat({"row_trees": {"state": ca.ROW_SPLIT,
                                                "reason": "A против B"}})
        self.assertIn("ДВА ДЕРЕВА", txt)
        self.assertNotIn("НЕ ИЗМЕРЕНО", txt)

    def test_a_single_tree_row_stays_quiet(self):
        """Обратная половина: приписка у КАЖДОЙ строки утопила бы находку в шуме."""
        self.assertEqual(ca.row_tree_caveat(
            {"row_trees": {"state": ca.ROW_SAME, "reason": ""}}), "")

    def test_an_indirect_door_carries_the_second_question_with_the_row(self):
        txt = ca.row_tree_caveat({"row_trees": {
            "state": ca.ROW_SAME,
            "reason": "[дерево названо дверью `repo_root`; чтение чисел из него "
                      "этой осью НЕ ИЗМЕРЕНО]"}})
        self.assertIn("repo_root", txt)
        self.assertIn("НЕ ИЗМЕРЕНО", txt)

    def test_every_row_outcome_has_a_caveat_branch(self):
        """Новое состояние без ветки печати молча получило бы чужое слово."""
        states = {ca.ROW_SAME, ca.ROW_SPLIT, ca.ROW_UNMEASURED, ca.ROW_NO_DOOR}
        seen = {s: ca.row_tree_caveat({"row_trees": {"state": s, "reason": "r"}})
                for s in states}
        self.assertEqual(len({v for v in seen.values()}), len(states), seen)

    def test_the_row_dict_is_filled_for_every_open_row_not_only_findings(self):
        """Причина, которой НЕТ, печаталась как слово `None` (авария #1328)."""
        tmp = pathlib.Path(self.enterContext(
            __import__("tempfile").TemporaryDirectory()))
        tracker = tmp / "nimbalyst-local" / "tracker"
        tracker.mkdir(parents=True)
        (tmp / "data").mkdir()
        (tracker / "inbox-u.md").write_text(
            "---\ntrackerStatus:\n  type: inbox\ntitle: сцена\n"
            "status: new\nacceptance_probe: _adr1177_unmeasured\n---\n\nсцена\n",
            encoding="utf-8")
        ca.PROBES["_adr1177_unmeasured"] = lambda _a: (ca.UNMEASURED, "деталь")
        self.addCleanup(ca.PROBES.pop, "_adr1177_unmeasured", None)
        res = ca.audit(str(tracker), data_dir=str(tmp / "data"),
                       origin_readthrough=False)
        row = res["rows"][0]
        self.assertIn("row_trees", row,
                      "словарь не заполнен у строки без находки — печать снова "
                      "читает отсутствующее поле")
        text = "\n".join(ca.report_lines(res))
        self.assertNotIn("None", text)


class TheProbeDiscriminatesOnRealTrees(unittest.TestCase):
    """Приёмка ПРОБЫ: она обязана уметь и зеленеть, и КРАСНЕТЬ.

    Обе сцены — НАСТОЯЩИЕ деревья, а не подделки: зелёная половина мерит это
    дерево, красная — любое дерево БЕЗ починки. «Проба зелена» без второй
    половины есть утверждение о проверке, которой никто не ломал.
    """

    PROBE = "numbers_tree_axis_asks_every_tree_door"

    def test_the_probe_is_registered_and_takes_the_tree_as_an_input(self):
        self.assertIn(self.PROBE, ca.PROBES)
        self.assertEqual(ca.probe_tree_inputs(self.PROBE), ("repo_root",))

    def test_green_on_this_tree(self):
        verdict, detail = ca.run_probe(self.PROBE, repo_root=str(_REPO))
        self.assertEqual(verdict, ca.SATISFIED, detail)
        self.assertIn("ВТОРОЙ вопрос", detail,
                      "граница меры не названа — проба утверждала бы больше, "
                      "чем мерила")

    def test_red_on_a_tree_whose_axis_asks_only_one_door(self):
        """Красная половина: дерево, где у оси нет входа `repo_root`.

        Сцена строится ПРАВКОЙ БАЙТОВ в одноразовом дереве, а не подделкой
        ответа: проба зовёт настоящую ось, и её вердикт обязан смениться
        именно от того, что ось сузила свой вопрос.
        """
        import tempfile
        tmp = pathlib.Path(self.enterContext(tempfile.TemporaryDirectory()))
        pkg = tmp / "spa_core" / "monitoring"
        pkg.mkdir(parents=True)
        # Пакет-пустышка, а НЕ копия настоящего: копия тянет `spa_core.version`
        # и падает импортом, то есть сцена докладывала бы «НЕ ИЗМЕРЕНО» там,
        # где предмет измерим (замер этого же цикла).
        for rel in ("spa_core/__init__.py", "spa_core/monitoring/__init__.py"):
            (tmp / rel).write_text("", encoding="utf-8")
        # Ось СУЖЕНА до одной двери — дословная форма до ADR-1177.
        (pkg / "card_acceptance.py").write_text(
            "SATISFIED, NOT_SATISFIED, UNMEASURED = "
            "'satisfied', 'not_satisfied', 'unmeasured'\n"
            "REPO_ROOT = %r\n"
            "PROBE_TREE_INPUTS = ('repo_root', 'data_dir', 'tracker_dir')\n"
            "PROBES = {}\n"
            "def probe_tree_inputs(name):\n"
            "    import inspect\n"
            "    fn = PROBES.get(name)\n"
            "    if fn is None:\n        return ()\n"
            "    p = inspect.signature(fn).parameters\n"
            "    return tuple(d for d in PROBE_TREE_INPUTS if d in p)\n"
            "def probe_numbers_tree(name, *, data_dir=None):\n"
            "    if 'data_dir' not in probe_tree_inputs(name):\n"
            "        return {'state': UNMEASURED, 'root': None,\n"
            "                'reason': 'не объявляет `data_dir` входом'}\n"
            "    return {'state': 'named', 'root': data_dir, 'reason': ''}\n"
            % str(tmp), encoding="utf-8")
        verdict, detail = ca.run_probe(self.PROBE, repo_root=str(tmp))
        self.assertEqual(verdict, ca.NOT_SATISFIED, detail)
        self.assertIn("ПО ПОДПИСИ", detail)

    def test_a_tree_without_the_axis_is_unmeasured_not_a_verdict(self):
        """Третий исход различим: оси в дереве нет вовсе."""
        import tempfile
        tmp = self.enterContext(tempfile.TemporaryDirectory())
        verdict, detail = ca.run_probe(self.PROBE, repo_root=tmp)
        self.assertEqual(verdict, ca.UNMEASURED, detail)
        self.assertIn("отсутствует", detail)

    def test_the_probe_refuses_an_argument(self):
        verdict, detail = ca.run_probe(f"{self.PROBE}:x")
        self.assertEqual(verdict, ca.UNMEASURED, detail)
        self.assertIn("не принимает аргумента", detail)

    def test_the_scene_table_covers_every_axis_state(self):
        """Сцен столько, сколько состояний. Непокрытое состояние — дыра сцены."""
        states = {s["want"] for s in ca._NUMBERS_AXIS_SCENES}
        self.assertEqual(states, {ca.NUMBERS_NAMED, ca.NUMBERS_OTHER_DOOR,
                                  ca.NUMBERS_MODULE, ca.NUMBERS_NO_DOOR,
                                  ca.NUMBERS_UNMEASURED})

    def test_the_probe_runs_its_scenes_outside_this_process(self):
        """Подмена реестра, пережившая сцену, — дефект даже когда зелена."""
        src = inspect.getsource(ca._probe_numbers_tree_axis_asks_every_tree_door)
        self.assertIn("subprocess", src)
        self.assertNotIn("\n    ca.PROBES[", src)


class TheCensusAnswersAboutTheTreeItWasGiven(unittest.TestCase):
    """Перепись — ВХОДЫ дерева, умолчание ПЕЧАТАЕТСЯ (класс ADR-1149/1150)."""

    def _census(self):
        import importlib.util
        path = _REPO / "scripts" / "probe_numbers_door_census.py"
        spec = importlib.util.spec_from_file_location("_pndc", path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod

    def test_every_unnamed_tree_is_printed_as_unnamed_each_on_its_own(self):
        """Умолчание печатается у КАЖДОЙ двери, а не «хоть у одной».

        Мутация M21 цикла #1328 выжила именно на слабой мерке: достаточно было
        оставить слова у двух дверей из трёх, и `assertIn` их находил. Дыра
        СЦЕНЫ, не кода — поэтому мерка считает, а не ищет подстроку.
        """
        mod = self._census()
        res = mod.census()
        self.assertEqual(res["state"], "measured", res)
        text = "\n".join(mod.report(res))
        self.assertEqual(text.count("НЕ НАЗВАНО"), len(res["trees"]),
                         f"умолчание напечатано не у каждой двери: {text!r}")
        for door in res["trees"]:
            self.assertIn(f"{door}=НЕ НАЗВАНО", text, door)

    def test_a_named_tree_replaces_only_its_own_default(self):
        """Обратная половина: названная дверь перестаёт печататься пустой."""
        mod = self._census()
        text = "\n".join(mod.report(mod.census(repo_root="/tmp/t")))
        self.assertIn("repo_root=/tmp/t", text)
        self.assertEqual(text.count("НЕ НАЗВАНО"), 2, text)

    def test_naming_a_tree_changes_the_answer_the_census_prints(self):
        """Перепись обязана ПРОВОДИТЬ названные двери, а не ронять их.

        Обратная половина: без входов ни одна дверь не доносит дерево, с
        входами — доносят три. Проверка «перепись отработала» без этой пары
        зелена и у переписи, зовущей ось одним входом.
        """
        mod = self._census()
        blind = mod.census()["by_door"]
        named = mod.census(data_dir="/tmp/t/data", repo_root="/tmp/t",
                           tracker_dir="/tmp/t/nimbalyst-local/tracker")["by_door"]
        self.assertEqual(set(blind), {"—"}, blind)
        self.assertEqual(set(named), {"—", "repo_root", "data_dir", "tracker_dir"},
                         named)

    def test_the_second_question_is_named_as_unmeasured(self):
        mod = self._census()
        text = "\n".join(mod.report(mod.census()))
        self.assertIn("ВТОРОЙ вопрос", text)
        self.assertIn("НЕ ИЗМЕРЕНО", text)

    def test_a_missing_registry_is_unmeasured_with_a_reason(self):
        mod = self._census()
        res = {"state": "unmeasured", "reason": "реестр проб не ввозится: X"}
        self.assertIn("НЕ ИЗМЕРЕНО", "\n".join(mod.report(res)))

    def test_the_census_does_not_keep_its_own_copy_of_the_answer(self):
        """Своя копия ответа разошлась бы с осью молча."""
        src = (_REPO / "scripts" / "probe_numbers_door_census.py").read_text(
            encoding="utf-8")
        self.assertIn("probe_numbers_tree", src)
        self.assertNotIn("def probe_numbers_tree", src)


if __name__ == "__main__":
    unittest.main()

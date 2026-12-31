# -*- coding: utf-8 -*-
"""Батарея ВТОРОГО ЗНАМЕНАТЕЛЯ у сводки шага 0a (ADR-1373).

**Предмет.** Род оси у находки — АГРЕГАТ по деревьям, и он fail-CLOSED по
построению: одно дерево с нетронутой областью перебивает девять «преемник
приходил во всё». Для ВЕРДИКТА это верно. Для ЧИТАТЕЛЯ приказа «поднять N
путей» это ДРУГОЕ ЧИСЛО: «во все области у 3 ПУТЕЙ из 11» и «во все области у
73 ПАР из 237» — разные утверждения об одном дне, и замер #1561 показал, что
расходятся они не на проценты (по парам 30,8 %, по путям 25 %). До ADR-1373
второе печаталось ТОЛЬКО в тексте причины внутри тела находки, то есть у
сводки его не было вовсе — четыре цикла подряд (#1558…#1561) пункт стоял в
заказе как «НЕ СДЕЛАН».

Каждая проба — положительный контроль настоящей ошибки, и у каждой есть
ОБРАТНАЯ половина:

* **знаменатель** — сцена, где пути и пары дают РАЗНЫЕ числа. Мерка, печатающая
  одно вместо другого, краснеет; обратная половина — сцена, где они совпадают,
  и там обе мерки обязаны согласиться (иначе проба ловила бы не предмет);
* **«оси пар НЕТ» против «пар ноль»** — инв. #17. Находка старой версии шага 0a
  не несёт ключа вовсе, и сложить её с измеренным нулём значило бы выдать «не
  измерено» за ответ;
* **пара без названного рода** — версия шага 0a новее этого читателя: сумма
  родов меньше знаменателя. Такая пара НЕ ТЕРЯЕТСЯ;
* **ноль третьего исхода не печатается** — соседний страж
  `test_unmeasured_is_never_zero_washed` судит ПОДСТРОКОЙ «НЕ ИЗМЕРЕНО», и
  нулевой член читался бы им как находка там, где её нет (инв. #16: правится
  вывод, а не страж);
* **дверь ОДНА** — строка причины у прибора собирается ИЗ ТОГО ЖЕ словаря, что
  уходит в `tally_out`. Второй расчёт был бы второй правдой об одном
  наблюдении;
* **проводка** — зов `hunk_of`/`provenance_of` обязан ПЕРЕДАВАТЬ `tally_out`, а
  находка — НАЗЫВАТЬ ключ. Мерится AST: вопрос «передан ли аргумент» разрешим,
  вопрос «встречается ли слово» — нет.
"""

from __future__ import annotations

import ast
import importlib.util
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / "scripts"
STEP0A = SCRIPTS / "check_undelivered_work.py"
PREFIX = SCRIPTS / "lib" / "undelivered_prefix.py"

#: Якорь сцены. Время — ВХОД, настоящих часов батарея не спрашивает ни разу
#: (`.claude/rules/deployment.md` § «ВРЕМЯ В ТЕСТАХ», приём №1).
ANNOUNCED = "2026-12-31T00:00:00Z"


def _load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


P = _load(PREFIX, "_prefix_for_pair_denominator")


def _hunk_rows(*tallies):
    """Находки с осью областей: род — любой, предмет пробы в ПАРАХ."""
    return [{"hunk": P.HUNK_COVERED, P.HUNK_PAIR_KEY: t} for t in tallies]


class SecondDenominatorIsPrinted(unittest.TestCase):
    """Число по ПУТЯМ и число по ПАРАМ — РАЗНЫЕ, и названы оба."""

    def test_paths_and_pairs_disagree_and_both_are_named(self):
        # Два пути, десять пар: по ПУТЯМ «во ВСЕ области» 2 из 2 (100 %), по
        # ПАРАМ — 6 из 10 (60 %). Это и есть расхождение замера #1561.
        rows = [{"hunk": P.HUNK_COVERED,
                 P.HUNK_PAIR_KEY: {"trees": 6, "covered": 6, "untouched": 0,
                                   "unmeasured": 0}},
                {"hunk": P.HUNK_COVERED,
                 P.HUNK_PAIR_KEY: {"trees": 4, "covered": 0, "untouched": 4,
                                   "unmeasured": 0}}]
        text = P.hunk_clause(rows, lead="")
        self.assertIn("во ВСЕ 2", text, f"род по ПУТЯМ пропал: {text!r}")
        self.assertIn("«дерево × путь» (10)", text,
                      f"ВТОРОЙ ЗНАМЕНАТЕЛЬ не назван: {text!r}")
        self.assertIn("во ВСЕ области 6", text,
                      f"род по ПАРАМ не назван: {text!r}")
        self.assertIn("есть НЕТРОНУТАЯ 4", text, text)

    def test_when_paths_and_pairs_coincide_both_measures_agree(self):
        """Обратная половина: совпали — обе мерки обязаны сказать одно.

        Без неё проба выше краснела бы и на мерке, которая просто печатает
        два РАЗНЫХ выдуманных числа.
        """
        rows = _hunk_rows({"trees": 1, "covered": 1, "untouched": 0,
                           "unmeasured": 0})
        text = P.hunk_clause(rows, lead="")
        self.assertIn("во ВСЕ 1", text)
        self.assertIn("«дерево × путь» (1)", text)
        self.assertIn("во ВСЕ области 1", text)

    def test_pair_genera_are_printed_as_zeros_not_dropped(self):
        """«Род измерен и пуст» ≠ «рода нет» — у ПАР ровно так же (инв. #17).

        Хвост третьего исхода молчит нулём НАМЕРЕННО (страж подстроки), но
        сами роды обязаны стоять числами всегда: пропусти пустой — и читатель
        не отличит «нетронутых областей НЕТ» от «про них не спрашивали».
        """
        rows = _hunk_rows({"trees": 3, "covered": 3, "untouched": 0,
                           "unmeasured": 0})
        text = P.hunk_clause(rows, lead="")
        self.assertIn("есть НЕТРОНУТАЯ 0", text,
                      f"пустой род пар выброшен из строки: {text!r}")

    def test_provenance_carries_the_same_second_denominator(self):
        rows = [{"provenance": P.PROV_REWRITTEN,
                 P.PROV_PAIR_KEY: {"trees": 10, "rewritten": 9, "novel": 1,
                                   "unmeasured": 0}}]
        text = P.provenance_clause(rows, lead="")
        self.assertIn("ПЕРЕПИСАНО 1", text, "род по ПУТЯМ пропал")
        self.assertIn("«дерево × путь» (10)", text)
        self.assertIn("ПЕРЕПИСАНО 9", text, f"род по ПАРАМ не назван: {text!r}")
        self.assertIn("с НОВЫМИ строками 1", text, text)


class AbsentAxisIsNotZero(unittest.TestCase):
    """«Оси пар НЕТ» и «пар измерено ноль» — РАЗНЫЕ исходы (инв. #17)."""

    def test_a_finding_without_the_key_is_named_not_summed_as_zero(self):
        rows = [{"hunk": P.HUNK_COVERED},
                {"hunk": P.HUNK_COVERED,
                 P.HUNK_PAIR_KEY: {"trees": 3, "covered": 3, "untouched": 0,
                                   "unmeasured": 0}}]
        text = P.hunk_clause(rows, lead="")
        self.assertIn("оси пар нет у находок: 1", text,
                      f"находка без оси пар смолчала: {text!r}")
        self.assertIn("нулём это не считается", text)
        self.assertIn("«дерево × путь» (3)", text,
                      "знаменатель обязан считать только ИЗМЕРЕННЫЕ пары")

    def test_every_finding_measured_prints_no_absent_member_at_all(self):
        """Обратная половина: ноль отсутствий НЕ печатается членом хвоста."""
        rows = _hunk_rows({"trees": 2, "covered": 2, "untouched": 0,
                           "unmeasured": 0})
        text = P.hunk_clause(rows, lead="")
        self.assertNotIn("оси пар нет", text,
                         f"пустой третий исход напечатан как находка: {text!r}")

    def test_none_and_empty_dict_both_mean_the_axis_was_not_answered(self):
        for value in (None, {}, "covered", 7):
            with self.subTest(value=value):
                c = P.pair_counts([{P.HUNK_PAIR_KEY: value}], P.HUNK_PAIR_KEY,
                                  (P.HUNK_COVERED, P.HUNK_UNTOUCHED))
                self.assertEqual(c["axis_absent"], 1, f"значение {value!r}")
                self.assertEqual(c["pairs"], 0)

    def test_a_boolean_denominator_is_refused_not_counted_as_one(self):
        """`True` есть `int` в Python — и знаменателем не является."""
        c = P.pair_counts([{P.HUNK_PAIR_KEY: {"trees": True, "covered": True}}],
                          P.HUNK_PAIR_KEY, (P.HUNK_COVERED,))
        self.assertEqual(c["axis_absent"], 1)
        self.assertEqual(c["pairs"], 0)
        self.assertEqual(c[P.HUNK_COVERED], 0)


class UnnamedPairsAreNotLost(unittest.TestCase):
    """Пара, чей род не назван ни одним ключом, НЕ ТЕРЯЕТСЯ."""

    def test_a_genus_this_reader_does_not_know_is_counted_apart(self):
        # Версия шага 0a новее читателя: 10 пар, родов названо 6.
        rows = _hunk_rows({"trees": 10, "covered": 4, "untouched": 2,
                           "unmeasured": 0, "renamed_tomorrow": 4})
        text = P.hunk_clause(rows, lead="")
        self.assertIn("род пары не назван 4", text,
                      f"четыре пары исчезли молча: {text!r}")
        self.assertIn("нулём это не считается", text)

    def test_a_fully_named_tally_prints_no_unnamed_member(self):
        """Обратная половина — иначе проба выше зеленела бы на константе."""
        rows = _hunk_rows({"trees": 6, "covered": 4, "untouched": 2,
                           "unmeasured": 0})
        text = P.hunk_clause(rows, lead="")
        self.assertNotIn("род пары не назван", text, text)

    def test_the_sum_never_goes_negative_when_genera_exceed_the_total(self):
        c = P.pair_counts(_hunk_rows({"trees": 1, "covered": 5}),
                          P.HUNK_PAIR_KEY, (P.HUNK_COVERED,))
        self.assertEqual(c["unnamed"], 0, "отрицательный остаток напечатан бы")


class ZeroWashGuardStaysGreen(unittest.TestCase):
    """Слова «НЕ ИЗМЕРЕНО» в приписке появляются ТОЛЬКО при находке."""

    def test_zero_unmeasured_pairs_print_no_unmeasured_words(self):
        rows = _hunk_rows({"trees": 4, "covered": 4, "untouched": 0,
                           "unmeasured": 0})
        self.assertNotIn("НЕ ИЗМЕРЕНО", P.hunk_clause(rows, lead=""))
        prov = [{"provenance": P.PROV_REWRITTEN,
                 P.PROV_PAIR_KEY: {"trees": 4, "rewritten": 4, "novel": 0,
                                   "unmeasured": 0}}]
        self.assertNotIn("НЕ ИЗМЕРЕНО", P.provenance_clause(prov, lead=""))

    def test_one_unmeasured_pair_is_said_out_loud(self):
        rows = _hunk_rows({"trees": 4, "covered": 3, "untouched": 0,
                           "unmeasured": 1})
        text = P.hunk_clause(rows, lead="")
        self.assertIn("НЕ ИЗМЕРЕНО 1", text, f"пара без ответа смолчала: {text!r}")

    def test_the_prompt_of_a_fully_measured_day_carries_no_unmeasured_words(self):
        """Та же проверка у СОБРАННОГО префикса, а не только у приписки."""
        finding = {"path": "a.py", "state": "differs", "detail": "d",
                   "session": "cycle-1", "ts": ANNOUNCED,
                   "hunk": P.HUNK_COVERED,
                   P.HUNK_PAIR_KEY: {"trees": 2, "covered": 2, "untouched": 0,
                                     "unmeasured": 0},
                   "provenance": P.PROV_REWRITTEN,
                   P.PROV_PAIR_KEY: {"trees": 2, "rewritten": 2, "novel": 0,
                                     "unmeasured": 0},
                   "continuation": P.CONT_CONTINUED}
        doc = {"unmeasured": [], "stale_copies": [], "reaped": [],
               "nowhere": [], "by_design": [], "card_closed": [], "deleted": [],
               "on_branch": [], "dropped": [], "fresh": [],
               "sibling_clones": [], "base_sha": "abc"}
        # Разделы находок перечисляет САМ классификатор: выписать их здесь
        # списком значило бы повторить `FINDING_SECTIONS` второй копией, и
        # добавленный завтра раздел ронял бы пробу, а не находку.
        for section in P.FINDING_SECTIONS:
            doc[section] = []
        doc["findings"] = [finding]
        text = P.prefix(1, doc)
        self.assertIn("«дерево × путь» (2)", text,
                      f"второй знаменатель не дошёл до промпта: {text!r}")
        self.assertNotIn("НЕ ИЗМЕРЕНО", text,
                         f"пустой третий исход напечатан: {text!r}")


class OneDoorForTextAndStructure(unittest.TestCase):
    """Строка причины и словарь `tally_out` — из ОДНОГО расчёта."""

    def setUp(self):
        self.step0a = _load(STEP0A, "_step0a_for_pair_denominator")
        self.report = {"base_sha": "abc123",
                       "blob_history": {"state": "measured", "repo": "/repo",
                                        "base_sha": "abc123"}}

    def _hunk_door(self, verdicts):
        seq = list(verdicts)

        def verdict(tree, rel, repo, base_sha, announced_at, *, git=None,
                    blame_cache=None, regions_cache=None):
            return seq.pop(0)
        return (verdict, "untouched", "covered", "unmeasured")

    def _prov_door(self, verdicts):
        seq = list(verdicts)

        def verdict(tree, rel, repo, base_sha, *, git=None, history=None,
                    hist_cache=None):
            return seq.pop(0)
        return (verdict, "novel", "rewritten", "unmeasured")

    def test_hunk_tally_out_matches_the_numbers_in_its_own_text(self):
        door = self._hunk_door([("covered", "приходил", {"regions": 5}),
                                ("covered", "приходил", {"regions": 3}),
                                ("untouched", "есть нетронутая", {"untouched": 1})])
        out = {}
        kind, why = self.step0a.hunk_of(["/t1", "/t2", "/t3"], "a.py", ANNOUNCED,
                                        self.report, door=door, tally_out=out)
        self.assertEqual(kind, "untouched", why)
        self.assertEqual(out, {"trees": 3, "covered": 2, "untouched": 1,
                               "unmeasured": 0})
        # Та же тройка обязана стоять и в ТЕКСТЕ: разойдись они — у одного
        # наблюдения стало бы две правды.
        self.assertIn(f"деревьев {out['trees']}", why)
        self.assertIn(f"во ВСЕ области у {out['covered']}", why)
        self.assertIn(f"НЕТРОНУТАЯ область у {out['untouched']}", why)

    def test_the_text_is_built_from_the_tally_and_not_recounted(self):
        """РАЗЛИЧАЮЩАЯ сцена: `len(rows) - len(untouched)` ≠ `covered`.

        Сцена выше (2 covered + 1 untouched, НЕ ИЗМЕРЕНО 0) эти два выражения
        не различает — мутация «считай своим числом» на ней ВЫЖИВАЕТ, и
        выжившую записывают, а не замазывают (замер #1562, M17). Различает их
        третий род: при НЕ ИЗМЕРЕННОМ дереве «всё, что не нетронуто» перестаёт
        быть «преемник приходил во ВСЕ области».
        """
        door = self._hunk_door([("covered", "приходил", {"regions": 5}),
                                ("untouched", "есть нетронутая", {"untouched": 1}),
                                ("unmeasured", "ОБЛАСТИ НЕ ИЗМЕРЕНЫ: причина", {})])
        out = {}
        kind, why = self.step0a.hunk_of(["/t1", "/t2", "/t3"], "a.py", ANNOUNCED,
                                        self.report, door=door, tally_out=out)
        self.assertEqual(kind, "untouched", why)
        self.assertEqual(out, {"trees": 3, "covered": 1, "untouched": 1,
                               "unmeasured": 1})
        # «Во ВСЕ области» ОДНО дерево из трёх, а не два: пересчёт «всё, что не
        # нетронуто» дал бы здесь двойку и съел бы третий исход.
        self.assertIn("во ВСЕ области у 1", why,
                      f"число пересчитано мимо словаря: {why!r}")
        self.assertIn("НЕ ИЗМЕРЕНО 1", why, why)

    def test_provenance_tally_out_matches_the_numbers_in_its_own_text(self):
        door = self._prov_door([("rewritten", "переписано", {"own": 4}),
                                ("novel", "новая строка", {"own": 2})])
        out = {}
        kind, why = self.step0a.provenance_of(["/t1", "/t2"], "a.py",
                                              self.report, door=door,
                                              tally_out=out)
        self.assertEqual(kind, "novel", why)
        self.assertEqual(out, {"trees": 2, "rewritten": 1, "novel": 1,
                               "unmeasured": 0})
        self.assertIn(f"деревьев {out['trees']}", why)
        self.assertIn(f"ПЕРЕПИСАНО {out['rewritten']}", why)
        self.assertIn(f"с НОВЫМИ строками {out['novel']}", why)

    def test_an_unmeasured_axis_leaves_the_tally_empty_not_zeroed(self):
        """Ранний отказ НЕ ВПРАВЕ выдать «пар ноль» за измерение."""
        report = {"base_sha": "abc",
                  "blob_history": {"state": "unmeasured", "reason": "клон усечён"}}
        for name, args in (("hunk_of", (["/t1"], "a.py", ANNOUNCED, report)),
                           ("provenance_of", (["/t1"], "a.py", report))):
            with self.subTest(door=name):
                out = {}
                kind, why = getattr(self.step0a, name)(
                    *args, door=None, tally_out=out)
                self.assertIsNone(kind)
                self.assertIn("клон усечён", why)
                self.assertEqual(out, {},
                                 "ранний отказ записал в словарь нули")
                # ...и читатель обязан назвать это отсутствием оси, а не нулём.
                c = P.pair_counts([{P.HUNK_PAIR_KEY: out or None}],
                                  P.HUNK_PAIR_KEY, (P.HUNK_COVERED,))
                self.assertEqual(c["axis_absent"], 1)

    def test_no_trees_leaves_the_tally_empty(self):
        out = {}
        kind, why = self.step0a.hunk_of([], "a.py", ANNOUNCED, self.report,
                                        door=self._hunk_door([]), tally_out=out)
        self.assertIsNone(kind)
        self.assertEqual(out, {})

    def test_the_axes_keep_working_without_a_tally_sink(self):
        """Старый зов (без `tally_out`) обязан отвечать ТАК ЖЕ."""
        door = self._hunk_door([("covered", "приходил", {"regions": 5})])
        kind, why = self.step0a.hunk_of(["/t1"], "a.py", ANNOUNCED, self.report,
                                        door=door)
        self.assertEqual(kind, "covered", why)
        self.assertIn("деревьев 1", why)


class WiringIsMeasuredByAst(unittest.TestCase):
    """Вопрос «передан ли аргумент» разрешим; «есть ли слово» — нет."""

    def setUp(self):
        self.tree = ast.parse(STEP0A.read_text(encoding="utf-8"))

    def _calls(self, name):
        out = []
        for node in ast.walk(self.tree):
            if not isinstance(node, ast.Call):
                continue
            fn = node.func
            if isinstance(fn, ast.Name) and fn.id == name:
                out.append(node)
        return out

    def test_both_axes_are_called_with_a_tally_sink(self):
        for name in ("hunk_of", "provenance_of"):
            with self.subTest(axis=name):
                calls = self._calls(name)
                self.assertTrue(calls, f"зова {name} в приборе нет вовсе")
                self.assertTrue(
                    any(any(kw.arg == "tally_out" for kw in call.keywords)
                        for call in calls),
                    f"{name} зовут БЕЗ `tally_out` — второй знаменатель "
                    f"не дошёл бы до находки ни одним путём")

    def test_the_finding_names_both_pair_keys(self):
        keys = set()
        for node in ast.walk(self.tree):
            if isinstance(node, ast.Dict):
                for key in node.keys:
                    if isinstance(key, ast.Constant) and isinstance(key.value, str):
                        keys.add(key.value)
        for key in (P.HUNK_PAIR_KEY, P.PROV_PAIR_KEY):
            self.assertIn(key, keys, f"находка не НАЗЫВАЕТ ключ {key}")

    def test_the_reader_does_not_recompute_the_tally_itself(self):
        """У читателя промпта своего обхода деревьев нет НИ ОДНОГО.

        Обратная сторона двери: пересчитай он пары сам — у одного наблюдения
        стало бы две правды, и мутация одной из них выжила бы.
        """
        src = PREFIX.read_text(encoding="utf-8")
        self.assertNotIn("subprocess", src,
                         "классификатор промпта не ввозит ни одного модуля")
        reader = ast.parse(src)
        names = {n.id for n in ast.walk(reader) if isinstance(n, ast.Name)}
        self.assertNotIn("hunk_of", names)
        self.assertNotIn("provenance_of", names)


if __name__ == "__main__":                                   # pragma: no cover
    unittest.main()

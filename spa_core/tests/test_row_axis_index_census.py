# -*- coding: utf-8 -*-
"""Батарея переписи класса ADR-1308 — ``scripts/row_axis_index_census.py``.

Предмет класса: читатель достаёт вердикт ОСИ жёстким индексом
(``row["ОСЬ"]["поле"]``), а строку мог произвести зовущий, который этой оси не
знает — тогда отсутствие вердикта есть `KeyError`, то есть НЕ третий исход
(инв. #17). Прибор мерит население, и у КАЖДОГО его утверждения здесь стои́т
обратная половина: мера, у которой обратной половины нет, зелена на сцене,
которая ничего не различает (урок ADR-1246…1264).

FROZEN-DATE-OK: нет ни одной даты — предмет класса к календарю не относится.
"""
# LLM_FORBIDDEN
from __future__ import annotations

import ast
import importlib.util
import pathlib
import sys
import unittest

_REPO = pathlib.Path(__file__).resolve().parents[2]
_NL = "\n"


def _load():
    path = _REPO / "scripts" / "row_axis_index_census.py"
    spec = importlib.util.spec_from_file_location("row_axis_index_census",
                                                  path)
    assert spec and spec.loader, f"прибор не грузится: {path}"
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


class CollectionIdentity(unittest.TestCase):
    """Коллекция, которую обходит цикл, — ИМЯ, и третий исход у неё есть."""

    def setUp(self) -> None:
        self.mod = _load()

    def _iter_of(self, src: str) -> ast.expr:
        tree = ast.parse(src)
        for node in ast.walk(tree):
            if isinstance(node, (ast.For, ast.comprehension)):
                return node.iter
        raise AssertionError("в сцене нет цикла — предпосылка НЕ ОБЕСПЕЧЕНА")

    def test_a_name_resolves_to_itself(self):
        self.assertEqual(
            "third", self.mod.collection_key(self._iter_of("for t in third: p")))

    def test_a_subscript_resolves_to_its_string_key(self):
        """``census["third"]`` — та же коллекция, что локальная ``third``."""
        self.assertEqual("third", self.mod.collection_key(
            self._iter_of('for t in census["third"]: p')))

    def test_an_attribute_resolves_to_its_attr(self):
        self.assertEqual("rows", self.mod.collection_key(
            self._iter_of("for t in self.rows: p")))

    def test_a_call_does_not_resolve_and_that_is_the_third_outcome(self):
        """ОБРАТНАЯ половина: зов не сводится, и это НЕ догадка, а `None`.

        Подставь сюда имя функции — и прибор приписал бы строке производителя,
        которого не видел; это ошибка в сторону находки, то есть ровно то, за
        что ADR-1074 забраковал греп.
        """
        self.assertIsNone(self.mod.collection_key(
            self._iter_of("for t in sorted(third): p")))


class ScopedCollection(unittest.TestCase):
    """Коллекция берётся у БЛИЖАЙШЕГО связывающего цикла, а не по имени файла."""

    def setUp(self) -> None:
        self.mod = _load()

    def test_one_variable_over_two_collections_keeps_both(self):
        """Предмет: одна ``t`` обходит и ``third``, и ``named``.

        Именно эта форма ТЕРЯЛА член класса у первой редакции прибора: сбор
        коллекций по имени переменной на весь файл давал «коллекция не
        сведена», то есть прибор молчал о том самом долге, который назвал
        ADR-1308.
        """
        src = (
            "def a(third):\n"
            "    for t in third:\n"
            '        print(t["narrowing"]["ground"])\n'
            "def b(named):\n"
            "    for t in named:\n"
            '        print(t["narrowing"]["prefix"])\n')
        got = {(r["collection"], r["axis"], r["field"])
               for r in self.mod.axis_reads(ast.parse(src))}
        self.assertEqual(
            {("third", "narrowing", "ground"),
             ("named", "narrowing", "prefix")}, got)

    def test_a_read_outside_any_loop_is_not_a_candidate(self):
        """ОБРАТНАЯ половина: вне цикла строки переписи нет, и кандидата тоже."""
        src = 'def a(t):\n    print(t["narrowing"]["ground"])\n'
        self.assertEqual([], self.mod.axis_reads(ast.parse(src)))

    def test_a_non_literal_outer_index_is_not_a_verdict(self):
        """``row["ОСЬ"][i]`` — обращение к последовательности, не к вердикту."""
        src = ("def a(third, i):\n"
               "    for t in third:\n"
               '        print(t["narrowing"][i])\n')
        self.assertEqual([], self.mod.axis_reads(ast.parse(src)))


class ProducerAxis(unittest.TestCase):
    """Производители строки — четыре формы, и ни одна не выдумана."""

    def setUp(self) -> None:
        self.mod = _load()

    def test_append_assign_extend_and_scene_are_all_found(self):
        src = (
            "def a():\n"
            "    rows = []\n"
            '    rows.append({"x": 1, "narrowing": n})\n'
            '    rows.extend([{"x": 2}])\n'
            "def b():\n"
            '    rows = [{"x": 3}]\n'
            '    report({"rows": [{"x": 4}]})\n')
        got = self.mod.own_producers(ast.parse(src))
        self.assertEqual(4, len(got.get("rows", [])), got)

    def test_a_spread_literal_is_not_a_producer(self):
        """ОБРАТНАЯ половина: ``{**other}`` — состав ключей НЕИЗВЕСТЕН.

        «Ключа не вижу» не есть «ключа нет»: объяви такой литерал
        производителем — и прибор выдумает находку из собственной слепоты.
        """
        src = ("def a(other):\n"
               "    rows = []\n"
               '    rows.append({**other, "x": 1})\n')
        self.assertEqual([], self.mod.own_producers(ast.parse(src)).get(
            "rows", []))


class HopScope(unittest.TestCase):
    """Связка «имя → список» живёт в ОБЛАСТИ ФУНКЦИИ, а не в файле."""

    def setUp(self) -> None:
        self.mod = _load()

    def test_two_probes_with_the_same_local_name_do_not_bleed(self):
        """Предмет: две пробы с локальной ``third`` — сцены РАЗНЫЕ.

        Файловая карта имён на ``card_acceptance.py`` слила их и приписала
        сцену одной пробы зову другой: находка была ВЫДУМАНА областью.
        """
        src = (
            "def probe_one(census):\n"
            '    third = [{"battery": "b", "line": 1, "narrowing": {}}]\n'
            "    census.excluded_by_prefix(third)\n"
            "def probe_two(census):\n"
            '    third = [{"battery": "b", "line": 2, "leaf": {}}]\n'
            "    census.excluded_by_leaf(third)\n")
        got = self.mod.handed_to_module(
            ast.parse(src), {"excluded_by_prefix", "excluded_by_leaf"})
        by_callee = {}
        for item in got:
            by_callee.setdefault(item["callee"], []).append(item["keys"])
        self.assertEqual([["battery", "line", "narrowing"]],
                         by_callee.get("excluded_by_prefix"))
        self.assertEqual([["battery", "leaf", "line"]],
                         by_callee.get("excluded_by_leaf"))

    def test_a_call_to_a_foreign_name_is_not_a_hop(self):
        """ОБРАТНАЯ половина: зов НЕ функции модуля хопом не является."""
        src = ("def probe(other):\n"
               '    third = [{"battery": "b"}]\n'
               "    other.something_else(third)\n")
        self.assertEqual([], self.mod.handed_to_module(
            ast.parse(src), {"excluded_by_prefix"}))


class VerdictRods(unittest.TestCase):
    """Роды вердикта различимы, и ни один не схлопнут в соседний."""

    def setUp(self) -> None:
        self.mod = _load()

    def _row(self, verdict: str) -> dict:
        return {"file": "f.py", "var": "t", "collection": "third",
                "axis": "leaf", "fields": ["ground"], "sites": [1],
                "readers": ["report"], "producers": 1,
                "producers_without_axis": [], "verdict": verdict, "why": "w"}

    def test_the_red_rod_needs_a_reader_of_that_axis(self):
        """Хоп, дошедший до ЧИТАТЕЛЯ оси, — находка."""
        entry = {"file": "f.py", "var": "t", "collection": "third",
                 "axis": "leaf", "fields": {"ground"}, "sites": [10],
                 "readers": {"report"}}
        hop = [{"keys": ["battery", "line"], "line": 5,
                "callee": "report", "where": "scene.py"}]
        got = self.mod._judge(entry, {}, hop, {"report": {"leaf"}})
        self.assertEqual(self.mod.VERDICT_RED, got["verdict"], got["why"])

    def test_the_latent_rod_is_the_same_producer_without_that_reader(self):
        """ОБРАТНАЯ половина той же сцены: читателя оси у хопа НЕТ ⇒ ДОЛГ.

        Ровно этим родом ADR-1308 описал свой названный долг: «сегодня он не
        красен». Схлопни его в `subject_red` — и прибор объявит падением то,
        что падением не является; выброси — и потеряешь долг.
        """
        entry = {"file": "f.py", "var": "t", "collection": "third",
                 "axis": "leaf", "fields": {"ground"}, "sites": [10],
                 "readers": {"report"}}
        hop = [{"keys": ["battery", "line"], "line": 5,
                "callee": "report", "where": "scene.py"}]
        got = self.mod._judge(entry, {}, hop, {"report": {"narrowing"}})
        self.assertEqual(self.mod.VERDICT_LATENT, got["verdict"], got["why"])

    def test_a_name_only_producer_is_the_weak_axis_not_a_finding(self):
        """Именно́й род — ВЕРХНЯЯ граница: замер забраковал его находки.

        На вершине `af8c25142` он дал РОВНО ДВЕ находки, и обе ложны при
        чтении. Сделай его находкой — и прибор вернёт те две обратно.
        """
        entry = {"file": "f.py", "var": "t", "collection": "rows",
                 "axis": "fields", "fields": {"x"}, "sites": [10],
                 "readers": {"report"}}
        own = {"rows": [{"keys": ["a", "b"], "line": 3, "where": "(сам файл)"}]}
        got = self.mod._judge(entry, own, [], {"report": {"fields"}})
        self.assertEqual(self.mod.VERDICT_WEAK, got["verdict"], got["why"])

    def test_no_producer_is_unmeasured_and_not_clean(self):
        entry = {"file": "f.py", "var": "t", "collection": "third",
                 "axis": "leaf", "fields": {"ground"}, "sites": [10],
                 "readers": {"report"}}
        got = self.mod._judge(entry, {}, [], {})
        self.assertEqual(self.mod.VERDICT_NO_PRODUCER, got["verdict"])
        self.assertIn("не нашлось", got["why"])

    def test_an_unresolved_collection_is_its_own_outcome(self):
        entry = {"file": "f.py", "var": "t", "collection": None,
                 "axis": "leaf", "fields": {"ground"}, "sites": [10],
                 "readers": {"report"}}
        got = self.mod._judge(entry, {}, [], {})
        self.assertEqual(self.mod.VERDICT_UNRESOLVED, got["verdict"])

    def test_every_producer_setting_the_axis_is_clean(self):
        """ОБРАТНАЯ половина всех родов: ось ставят ВСЕ ⇒ жёсткий индекс цел."""
        entry = {"file": "f.py", "var": "t", "collection": "third",
                 "axis": "leaf", "fields": {"ground"}, "sites": [10],
                 "readers": {"report"}}
        own = {"third": [{"keys": ["battery", "leaf"], "line": 3,
                          "where": "(сам файл)"}]}
        got = self.mod._judge(entry, own, [], {"report": {"leaf"}})
        self.assertEqual(self.mod.VERDICT_CLEAN, got["verdict"], got["why"])


class ReportReadsThroughItsOwnDoor(unittest.TestCase):
    """Прибор класса не имеет права повторять класс на себе."""

    def setUp(self) -> None:
        self.mod = _load()

    def test_a_row_without_a_verdict_does_not_crash_the_report(self):
        """Строка БЕЗ поля вердикта — значение, а не падение.

        Это ровно предмет ADR-1308, применённый к самому прибору: читай он
        `row["verdict"]` индексом — отчёт умер бы на строке, которую построил
        зовущий, не знающий его словаря.
        """
        census = {"repo_root": "/x", "surface_roots": ["/x"],
                  "surface_source": "сцена", "files_seen": 1,
                  "files_parsed": 1, "unparsed": [],
                  "rows": [{"file": "f.py", "var": "t", "collection": "third",
                            "axis": "leaf", "fields": ["ground"], "sites": [1],
                            "readers": ["report"], "producers": 0,
                            "producers_without_axis": [], "why": "w"}]}
        text = _NL.join(self.mod.report(census))
        self.assertIn("НЕ ИЗМЕРЕНО", text)
        self.assertEqual(self.mod.VERDICT_NO_PRODUCER,
                         self.mod.verdict_of(census["rows"][0]))

    def test_garbage_in_the_verdict_field_is_absence_not_a_verdict(self):
        """ОБРАТНАЯ половина двери: не-строка в поле есть ОТСУТСТВИЕ."""
        self.assertEqual(self.mod.VERDICT_NO_PRODUCER,
                         self.mod.verdict_of({"verdict": 17}))
        self.assertEqual(self.mod.VERDICT_NO_PRODUCER,
                         self.mod.verdict_of({"verdict": None}))

    def test_a_present_verdict_comes_back_unchanged(self):
        """ОБРАТНАЯ половина: дверь, всегда отвечающая «нет», молчала бы обо всём."""
        self.assertEqual(self.mod.VERDICT_CLEAN,
                         self.mod.verdict_of({"verdict": "clean"}))

    def test_the_door_is_the_only_reader_and_that_is_measured_by_ast(self):
        """«Дверь ОДНА» меряется AST: слово `verdict` стои́т и в прозе файла."""
        path = _REPO / "scripts" / "row_axis_index_census.py"
        tree = ast.parse(path.read_bytes())
        hard = []
        for node in ast.walk(tree):
            if not isinstance(node, ast.Subscript):
                continue
            key = node.slice
            if isinstance(key, ast.Constant) and key.value == "verdict":
                hard.append(node.lineno)
        # Единственное законное место — сама дверь `verdict_of` (через
        # `observed`), а она индексом не читает вовсе.
        self.assertEqual([], hard, f"вердикт читают индексом в строках {hard}")


class SurfaceIsAnInput(unittest.TestCase):
    """Охват — ВХОД, а пустой корень — ТРЕТИЙ исход (урок ADR-1219)."""

    def setUp(self) -> None:
        self.mod = _load()

    def test_an_empty_root_is_unmeasured_not_clean(self):
        census = self.mod.measure(_REPO, [_REPO / "no-such-dir"], "сцена")
        code, why = self.mod.verdict_code(census)
        self.assertEqual(2, code)
        self.assertEqual(self.mod.WHY_EMPTY_SURFACE, why)

    def test_the_chosen_surface_is_printed(self):
        """ОБРАТНАЯ половина: молча подставленный корень хуже ошибки."""
        census = self.mod.measure(_REPO, [_REPO / "scripts"], "сцена-охвата")
        self.assertIn("сцена-охвата", _NL.join(self.mod.report(census)))


class TheNamedDebtOfAdr1308(unittest.TestCase):
    """Приёмка: долг, названный ADR-1308, ЗАКРЫТ, и это меряется AST."""

    def test_the_narrowing_axis_is_read_through_a_door(self):
        path = _REPO / "scripts" / "dynamic_import_battery_census.py"
        tree = ast.parse(path.read_bytes())
        hard = []
        for node in ast.walk(tree):
            if not isinstance(node, ast.Subscript):
                continue
            inner = node.value
            if not isinstance(inner, ast.Subscript):
                continue
            key = inner.slice
            if isinstance(key, ast.Constant) and key.value == "narrowing":
                hard.append(node.lineno)
        self.assertEqual([], hard,
                         f"сужение достают индексом в строках {hard}")

    def test_the_door_names_absence_as_its_own_value(self):
        path = _REPO / "scripts" / "dynamic_import_battery_census.py"
        spec = importlib.util.spec_from_file_location(
            "dynamic_import_battery_census", path)
        assert spec and spec.loader
        mod = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = mod
        spec.loader.exec_module(mod)
        got = mod.narrowing_of({"battery": "b.py", "line": 1})
        self.assertEqual(mod.GROUND_NO_ROW, got["ground"])
        self.assertIn("не знает", got["why"])
        # И обратная половина: присутствующий вердикт возвращается КАК ЕСТЬ.
        kept = {"prefix": "x.", "candidates": [], "ground": mod.GROUND_NAMED,
                "why": ""}
        self.assertIs(kept, mod.narrowing_of({"narrowing": kept}))
        # Род «у строки нет вердикта» НЕ равен роду «у двери нет поля»:
        # починки у них РАЗНЫЕ (ADR-1308 п. 2).
        self.assertNotEqual(mod.GROUND_NO_ROW, mod.GROUND_NO_FIELD)


if __name__ == "__main__":  # pragma: no cover - CLI
    unittest.main()

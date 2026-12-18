#!/usr/bin/env python3
"""РОД ОСТАТКА третьего исхода — ПОЛЕ двери, а не подстрока её прозы (ADR-1305).

Дверь `dynamic_import_sites` (ADR-1303/1304) объявляет честное «НЕ ИЗМЕРЕНО»,
когда точечное имя зова не литерал, и остаток этот решение объявило «НАЗВАННЫМ
ПО РОДАМ». Род, однако, доставался читателем ОБРАТНО ИЗ ПРОЗЫ: таблица игл
`scripts/dynamic_import_battery_census.py` была набрана под написание
``форма `JoinedStr```, а правка M10 цикла #1485 сняла этот повтор как
избыточный — равенство того мутанта измерили на байтах СООБЩЕНИЯ внешней двери,
и байты действительно не изменились. Пропала игла у ЧИТАТЕЛЯ.

Замер 2026-12-18 на `407a339e0`: **21 зов из 42** назван «род НЕ РАЗОБРАН
прибором», то есть долг перестал быть названным МОЛЧА — ни один сторож этого
не сказал, потому что ни один не спрашивал.

У КАЖДОЙ сцены здесь есть ОБРАТНАЯ половина: сцена без неё не отличает «дверь
ответила верно» от «дверь отвечает так всегда» (урок #1470). И мерой класса
служит ИСХОД читателя, а не слово в докстринге (ADR-333).
"""

from __future__ import annotations

import ast
import dataclasses
import importlib.util
import pathlib
import unittest

from spa_core.monitoring import known_member_probe_census as kmp

_NL = chr(10)
_DOTTED = "spa_core.monitoring.thing_census"
_REPO = pathlib.Path(__file__).resolve().parent.parent.parent
_CENSUS_PATH = _REPO / "scripts" / "dynamic_import_battery_census.py"

#: Имена узлов, по которым читатель КОГДА-ТО доставал род подстрокой. Литерал
#: любого из них в тексте читателя и есть вернувшийся предмет ADR-1305.
_STALE_NEEDLES = ("JoinedStr", "BinOp", "Attribute", "Subscript")


def _census_module():
    """Читатель ввозится ПО ПУТИ: он скрипт, пакетом не является."""
    spec = importlib.util.spec_from_file_location(
        "spa_dyn_census_under_test", _CENSUS_PATH)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _sites(source: str) -> list[kmp.DynImport]:
    return kmp.dynamic_import_sites(ast.parse(source))


def _one_unresolved(source: str) -> kmp.DynImport:
    got = [s for s in _sites(source) if s.outcome == kmp.DYN_UNMEASURED]
    assert len(got) == 1, got
    return got[0]


class RemainderFormDoorTest(unittest.TestCase):
    """Дверь рода: что именно стои́т в зове вместо литерала."""

    def test_an_fstring_is_named_as_an_fstring(self):
        site = _one_unresolved(
            "import importlib" + _NL
            + 'm = importlib.import_module(f"spa_core.adapters.{n}")' + _NL)
        self.assertEqual(kmp.FORM_FSTRING, site.form)

    def test_a_concatenation_is_named_as_a_concatenation(self):
        site = _one_unresolved(
            "import importlib" + _NL
            + 'm = importlib.import_module("spa_core.adapters." + n)' + _NL)
        self.assertEqual(kmp.FORM_CONCAT, site.form)

    def test_an_attribute_is_named_as_an_attribute(self):
        site = _one_unresolved(
            "import importlib" + _NL
            + "m = importlib.import_module(ca.TARGET_MODULE)" + _NL)
        self.assertEqual(kmp.FORM_ATTRIBUTE, site.form)

    def test_a_subscript_is_named_as_a_datum(self):
        site = _one_unresolved(
            "import importlib" + _NL
            + 'm = importlib.import_module(spec["module"])' + _NL)
        self.assertEqual(kmp.FORM_SUBSCRIPT, site.form)

    def test_a_shadowed_name_is_named_as_shadowed(self):
        site = _one_unresolved(
            "import importlib" + _NL + f'name = "{_DOTTED}"' + _NL
            + "def f(name):" + _NL
            + "    return importlib.import_module(name)" + _NL)
        self.assertEqual(kmp.FORM_SHADOWED, site.form)

    def test_a_free_name_without_a_literal_is_named_as_such(self):
        """Два рода ИМЕНИ различимы: затенено ≠ литерала нет вовсе.

        Схлопни их — и починка «снять затенение» читалась бы как находка о
        модульной константе, которой в файле никогда не было.
        """
        site = _one_unresolved(
            "import importlib" + _NL
            + "m = importlib.import_module(name)" + _NL)
        self.assertEqual(kmp.FORM_NO_LITERAL, site.form)

    def test_an_unknown_node_form_is_the_third_outcome(self):
        """Форма, которой дверь НЕ ЗНАЕТ, называется вслух (инв. #17).

        Ближайший похожий род здесь был бы ровно тем молчанием, против
        которого решение и написано: новая форма уехала бы в чужой счёт.
        """
        site = _one_unresolved(
            "import importlib" + _NL
            + "m = importlib.import_module(make_name())" + _NL)
        self.assertEqual(kmp.FORM_UNMEASURED, site.form)

    def test_a_resolved_name_carries_no_remainder(self):
        """ОБРАТНАЯ: у добытого имени остатка НЕТ, и поле это говорит."""
        got = _sites("import importlib" + _NL
                     + f'm = importlib.import_module("{_DOTTED}")' + _NL)
        self.assertEqual([kmp.DYN_BINDS], [s.outcome for s in got])
        self.assertEqual(kmp.FORM_RESOLVED, got[0].form)

    def test_a_hopped_name_carries_no_remainder_either(self):
        """ОБРАТНАЯ половина той же стороны: хоп тоже ДОБЫЛ имя."""
        got = _sites("import importlib" + _NL + f'_M = "{_DOTTED}"' + _NL
                     + "m = importlib.import_module(_M)" + _NL)
        self.assertEqual([kmp.DYN_BINDS], [s.outcome for s in got])
        self.assertEqual(kmp.VIA_HOP, got[0].via)
        self.assertEqual(kmp.FORM_RESOLVED, got[0].form)

    def test_every_declared_form_has_a_label(self):
        """Род без ярлыка — тот же немой долг, только с другой стороны."""
        declared = {v for k, v in vars(kmp).items()
                    if k.startswith("FORM_") and isinstance(v, str)}
        self.assertTrue(declared, "родов не объявлено ни одного")
        self.assertEqual(set(), declared - set(kmp.FORM_LABELS),
                         "у объявленного рода нет ярлыка у двери")

    def test_the_forms_are_distinct_values(self):
        """ОБРАТНАЯ: склей два рода — и починка одного станет находкой о другом."""
        values = [kmp.FORM_RESOLVED, kmp.FORM_SHADOWED, kmp.FORM_NO_LITERAL,
                  kmp.FORM_FSTRING, kmp.FORM_CONCAT, kmp.FORM_ATTRIBUTE,
                  kmp.FORM_SUBSCRIPT, kmp.FORM_UNMEASURED]
        self.assertEqual(len(values), len(set(values)))


class ReaderReadsTheFieldTest(unittest.TestCase):
    """Читатель ЧИТАЕТ род, а не выводит его заново из прозы."""

    def setUp(self):
        self.census = _census_module()

    def test_the_verdict_does_not_depend_on_the_wording_of_the_reason(self):
        """ПРЯМАЯ половина предмета: переписанная проза род НЕ МЕНЯЕТ.

        Это и есть ИСХОД, которым предмет мерится: в декабре 2026 ровно такая
        переписка сняла разбор у 21 зова из 42.
        """
        labels, why = self.census._form_labels()
        site = _one_unresolved(
            "import importlib" + _NL
            + 'm = importlib.import_module(f"spa_core.adapters.{n}")' + _NL)
        before = self.census._third_form(site.form, labels, why)
        reworded = dataclasses.replace(
            site, why="причина переписана и формы в ней больше нет")
        after = self.census._third_form(reworded.form, labels, why)
        self.assertEqual(before, after)
        self.assertEqual(kmp.FORM_LABELS[kmp.FORM_FSTRING], before)

    def test_a_site_without_the_field_is_unmeasured_not_a_label(self):
        """ОБРАТНАЯ: поля нет ⇒ «род НЕ ИЗМЕРЕН», а не ближайший ярлык."""
        labels, why = self.census._form_labels()
        got = self.census._third_form(None, labels, why)
        self.assertIn("НЕ ИЗМЕРЕН", got)
        self.assertNotIn(got, set(kmp.FORM_LABELS.values()))

    def test_a_door_without_labels_is_unmeasured_with_a_named_cause(self):
        """ОБРАТНАЯ: ярлыков у двери нет ⇒ ось названа вслух, а не молчит."""
        saved = kmp.FORM_LABELS
        try:
            kmp.FORM_LABELS = {}
            labels, why = self.census._form_labels()
            self.assertEqual({}, labels)
            self.assertIn("НЕ ИЗМЕРЕН", why)
            self.assertIn("ADR-1305", why)
            self.assertEqual(why, self.census._third_form(
                kmp.FORM_FSTRING, labels, why),
                "при неизмеренной оси ярлык выдавать нельзя — это «не измерено», "
                "выданное за ответ")
        finally:
            kmp.FORM_LABELS = saved

    def test_a_form_the_door_names_without_a_label_is_unmeasured(self):
        """ОБРАТНАЯ: ось измерена, а ИМЕННО ЭТОГО рода в словаре нет."""
        labels, why = self.census._form_labels()
        got = self.census._third_form("род_которого_нет", labels, why)
        self.assertIn("НЕ ИЗМЕРЕН", got)

    def test_an_unparsed_file_is_the_readers_own_form(self):
        """Род, который производит САМ прибор: зова нет вовсе."""
        labels, why = self.census._form_labels()
        got = self.census._third_form(self.census.FORM_UNPARSED, labels, why)
        self.assertEqual("файл НЕ РАЗОБРАН", got)

    def test_the_reader_holds_no_stale_needle_of_the_doors_prose(self):
        """Иглы по прозе двери у читателя нет НИ ОДНОЙ — меряется AST.

        Положительный контроль здесь и есть сама авария: литерал `JoinedStr`
        в тексте читателя означает, что род снова выводится из чужой
        формулировки, и следующая её правка снимет разбор молча.
        """
        tree = ast.parse(_CENSUS_PATH.read_text(encoding="utf-8"))
        found = [n.value for n in ast.walk(tree)
                 if isinstance(n, ast.Constant) and isinstance(n.value, str)
                 and any(needle in n.value for needle in _STALE_NEEDLES)]
        self.assertEqual([], found, found)

    def test_the_reader_does_not_pass_the_reason_text_to_the_form_door(self):
        """Проводка меряется AST: в дверь рода уходит ПОЛЕ, а не причина."""
        tree = ast.parse(_CENSUS_PATH.read_text(encoding="utf-8"))
        calls = [n for n in ast.walk(tree) if isinstance(n, ast.Call)
                 and isinstance(n.func, ast.Name) and n.func.id == "_third_form"]
        self.assertTrue(calls, "читатель не зовёт дверь рода ни разу")
        for call in calls:
            names = {sub.attr for sub in ast.walk(call)
                     if isinstance(sub, ast.Attribute)}
            names |= {sub.value for sub in ast.walk(call)
                      if isinstance(sub, ast.Constant)
                      and isinstance(sub.value, str)}
            self.assertNotIn("why", names,
                             "род снова выводится из текста причины")


if __name__ == "__main__":  # pragma: no cover
    unittest.main()

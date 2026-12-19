# -*- coding: utf-8 -*-
"""ПЯТАЯ ОСЬ класса ADR-1308 — приёмка прибора ``nested_axis_index_census``.

Каждая проверка ниже есть ПОЛОЖИТЕЛЬНЫЙ КОНТРОЛЬ: она воспроизводит либо
настоящий отказ мерки, либо ОБРАТНУЮ ПОЛОВИНУ той же сцены. Контроль без
обратной половины зеленел бы у двери, которая отвечает ОДНО И ТО ЖЕ всегда, —
а «обратная половина, ничего не увидевшая, половиной не является».

Сцены — одноразовые деревья: живое дерево отвечает на СВОЙ вопрос и меняется
под ногами, а предмет здесь — ПОВЕДЕНИЕ двери, а не сегодняшнее население.

**Сцены РАЗЛИЧАЮЩИЕ.** Урок #1492 (M33) и #1202: мутация, расширяющая
поверхность на чужую форму, не меняет НИ ОДНОЙ строки в сцене, где чужой формы
нет, и ВЫЖИВАЕТ при зелёной батарее. Поэтому сцены захвата подают ВСЕ ПЯТЬ
форм семьи РАЗОМ, а не по одной.

**ГЛАВНАЯ СЦЕНА БАТАРЕИ — `TheClassBodyIsAskedOnlyForSelf`.** Первая редакция
прибора спрашивала тело класса у ЛЮБОГО корня, и все ПЯТЬ названных ею
предметов оказались ЛОЖНЫМИ: производителем местного имени она объявляла
присваивание из СОСЕДНЕГО МЕТОДА того же тест-класса. Нашло это не падение
батареи, а СВЕРКА НАЗВАННЫХ ИМЁН С КОДОМ.
"""
from __future__ import annotations

import ast
import importlib.util
import pathlib
import tempfile
import unittest

_REPO = pathlib.Path(__file__).resolve().parents[2]
_PROBER = _REPO / "scripts" / "nested_axis_index_census.py"
_ROW_SIBLING = _REPO / "scripts" / "row_axis_index_census.py"
_PARAM_SIBLING = _REPO / "scripts" / "param_axis_index_census.py"
_ATTR_SIBLING = _REPO / "scripts" / "attr_axis_index_census.py"
_CALL_SIBLING = _REPO / "scripts" / "call_axis_index_census.py"


def _load(path: pathlib.Path, name: str):
    """Прибор берётся ИЗ ТОГО ЖЕ дерева, что и батарея (ADR-796)."""
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _tree(files: dict[str, str]) -> pathlib.Path:
    root = pathlib.Path(tempfile.mkdtemp(prefix="naic_"))
    for rel, text in files.items():
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    return root


class _Scene(unittest.TestCase):
    def setUp(self) -> None:
        self.mod = _load(_PROBER, "_naic_1314")

    def census(self, files: dict[str, str], surface: str = "pkg") -> dict:
        root = _tree(files)
        return self.mod.measure(root, [root / surface], "сцена")

    def rows(self, files: dict[str, str], surface: str = "pkg") -> list[dict]:
        return self.census(files, surface)["rows"]

    def one(self, files: dict[str, str], **where) -> dict:
        got = [r for r in self.rows(files)
               if all(r.get(k) == v for k, v in where.items())]
        self.assertEqual(len(got), 1, f"ожидалась ОДНА строка {where}: {got}")
        return got[0]


class SubjectAndItsReverseHalf(_Scene):
    """Предмет и его обратная половина — иначе дверь молчала бы всегда."""

    def test_an_absent_key_in_a_module_literal_is_the_subject(self) -> None:
        row = self.one({"pkg/a.py": (
            'CFG = {"a": {"x": 1}}\n'
            'def read():\n'
            '    return CFG["a"]["b"]\n')}, key="b")
        self.assertEqual(row["verdict"], self.mod.VERDICT_RED)
        self.assertEqual(row["base"], 'CFG["a"]')

    def test_a_key_the_literal_does_carry_is_clean(self) -> None:
        row = self.one({"pkg/a.py": (
            'CFG = {"a": {"b": 1}}\n'
            'def read():\n'
            '    return CFG["a"]["b"]\n')}, key="b")
        self.assertEqual(row["verdict"], self.mod.VERDICT_CLEAN)

    def test_a_direct_assignment_to_the_whole_path_is_a_producer(self) -> None:
        row = self.one({"pkg/a.py": (
            'def read():\n'
            '    cfg = {}\n'
            '    cfg["a"] = {"x": 1}\n'
            '    return cfg["a"]["b"]\n')}, key="b")
        self.assertEqual(row["verdict"], self.mod.VERDICT_RED)

    def test_a_direct_assignment_that_does_carry_the_key_is_clean(self) -> None:
        row = self.one({"pkg/a.py": (
            'def read():\n'
            '    cfg = {}\n'
            '    cfg["a"] = {"b": 1}\n'
            '    return cfg["a"]["b"]\n')}, key="b")
        self.assertEqual(row["verdict"], self.mod.VERDICT_CLEAN)

    def test_a_three_level_path_is_judged_at_its_outer_key(self) -> None:
        row = self.one({"pkg/a.py": (
            'CFG = {"a": {"b": {"x": 1}}}\n'
            'def read():\n'
            '    return CFG["a"]["b"]["c"]\n')}, key="c")
        self.assertEqual(row["verdict"], self.mod.VERDICT_RED)
        self.assertEqual(row["base"], 'CFG["a"]["b"]')


class TheClassBodyIsAskedOnlyForSelf(_Scene):
    """НАСТОЯЩИЙ отказ мерки: сосед по МЕТОДУ не есть производитель.

    Первая редакция прибора добавляла узлы тела класса к области поиска при
    ЛЮБОМ корне. На живом дереве это дало ПЯТЬ предметов, и все пять ложны:
    производителем местного ``doc``/``report`` объявлялось присваивание из
    ДРУГОГО тест-метода, то есть из другого вызова и другого объекта.

    Обратная половина обязательна: у корня ``self.…`` межметодный
    производитель ЗАКОНЕН (``self.x = {...}`` в ``__init__``), и запрети его —
    прибор перестал бы видеть целый законный род.
    """

    _LOCAL = ("class T:\n"
              "    def a(self):\n"
              '        doc = build()\n'
              '        doc["axis"] = {}\n'
              "    def b(self):\n"
              '        doc = build()\n'
              '        return doc["axis"]["fork"]\n')
    _SELF = ("class T:\n"
             "    def __init__(self):\n"
             '        self.doc = {"axis": {"x": 1}}\n'
             "    def b(self):\n"
             '        return self.doc["axis"]["fork"]\n')

    def test_a_sibling_methods_local_name_is_not_a_producer(self) -> None:
        row = self.one({"pkg/a.py": self._LOCAL}, key="fork")
        self.assertEqual(row["verdict"], self.mod.VERDICT_SHAPE,
                         "присваивание из СОСЕДНЕГО метода объявлено "
                         "производителем местного имени — ровно те пять "
                         "ложных предметов замера #1494 (под дефектом тут "
                         "стои́т `subject_red`)")
        self.assertEqual([s["kind"] for s in row["producers"]],
                         ["root_no_path"],
                         "ПРЯМОГО присваивания в области чтения нет — а под "
                         "дефектом сюда приезжал `direct` из метода `a`")

    def test_a_self_rooted_path_does_use_the_class_body(self) -> None:
        row = self.one({"pkg/a.py": self._SELF}, key="fork")
        self.assertEqual(row["verdict"], self.mod.VERDICT_RED,
                         "у корня `self.…` производитель из `__init__` "
                         "ЗАКОНЕН — запрети его, и законный род исчезнет")
        self.assertTrue(row["producers"])

    def test_the_two_halves_really_differ(self) -> None:
        """Без этой проверки обе половины могли бы отвечать ОДНО И ТО ЖЕ."""
        local = self.one({"pkg/a.py": self._LOCAL}, key="fork")
        own = self.one({"pkg/b.py": self._SELF}, key="fork")
        self.assertNotEqual(local["verdict"], own["verdict"])

    def test_the_root_form_is_asked_by_the_siblings_own_door(self) -> None:
        """Сверка с НАШЕЙ копией канона краснела бы на ВЕРНОМ коде: два
        независимых ввоза одного файла дают РАЗНЫЕ объекты. Спрашивать надо
        модуль, ВВЕЗЁННЫЙ САМИМ прибором."""
        self.assertIs(self.mod.is_self_rooted,
                      self.mod._attraxis.is_self_rooted,
                      "форму корня обязана отвечать ВВЕЗЁННАЯ дверь соседа, "
                      "а не своя копия правила")


class TheRowSiblingKeepsItsOwnReads(_Scene):
    """Граница с ADR-1309 проводится ЕГО СОБСТВЕННОЙ дверью, а не моей копией.

    ``axis_reads`` требует РОВНО двух уровней индекса, то есть судит базу-ИНДЕКС
    с корнем-ПЕРЕМЕННОЙ ЦИКЛА. Считать такое чтение здесь второй раз значило бы
    раздуть население чужим предметом; не считать ВООБЩЕ ничего — потерять
    своё.
    """

    _ROW = ("def read(third):\n"
            "    for t in third:\n"
            '        yield t["leaf"]["ground"]\n')

    def test_a_loop_rooted_nested_read_is_handed_over(self) -> None:
        row = self.one({"pkg/a.py": self._ROW}, key="ground")
        self.assertEqual(row["verdict"], self.mod.VERDICT_ROW)

    def test_a_handed_read_is_neither_subject_nor_clean(self) -> None:
        census = self.census({"pkg/a.py": self._ROW})
        kinds = [self.mod.verdict_of(r) for r in census["rows"]]
        self.assertNotIn(self.mod.VERDICT_RED, kinds)
        self.assertNotIn(self.mod.VERDICT_CLEAN, kinds)

    def test_a_handed_read_is_not_counted_as_unmeasured(self) -> None:
        self.assertNotIn(self.mod.VERDICT_ROW, self.mod.UNMEASURED_KINDS)
        self.assertNotIn(self.mod.VERDICT_ROW, self.mod.SUBJECT_KINDS)

    def test_a_module_rooted_nested_read_is_NOT_handed_over(self) -> None:
        """Обратная половина: иначе «передано» отвечало бы всегда."""
        row = self.one({"pkg/a.py": (
            'CFG = {"leaf": {"x": 1}}\n'
            'def read():\n'
            '    return CFG["leaf"]["ground"]\n')}, key="ground")
        self.assertEqual(row["verdict"], self.mod.VERDICT_RED)

    def test_the_boundary_is_the_siblings_own_door(self) -> None:
        self.assertIs(self.mod.axis_reads, self.mod._rowaxis.axis_reads,
                      "границу обязана проводить ВВЕЗЁННАЯ дверь соседа")


class ThreeGuardStatesStayThree(_Scene):
    """Защита ПО КЛЮЧУ · СЛАБАЯ · её НЕТ — три ответа, и средний не крайний."""

    _HEAD = 'CFG = {"a": {"x": 1}}\n'

    def test_a_membership_test_naming_the_key_guards(self) -> None:
        row = self.one({"pkg/a.py": self._HEAD + (
            'def read():\n'
            '    if "b" in CFG["a"]:\n'
            '        return CFG["a"]["b"]\n')}, key="b")
        self.assertEqual(row["verdict"], self.mod.VERDICT_GUARDED)

    def test_a_condition_naming_only_the_path_is_weak_not_guarded(self) -> None:
        row = self.one({"pkg/a.py": self._HEAD + (
            'def read():\n'
            '    if CFG["a"]:\n'
            '        return CFG["a"]["b"]\n')}, key="b")
        self.assertEqual(row["verdict"], self.mod.VERDICT_GUARD_WEAK)

    def test_no_condition_at_all_is_the_subject(self) -> None:
        row = self.one({"pkg/a.py": self._HEAD + (
            'def read():\n'
            '    return CFG["a"]["b"]\n')}, key="b")
        self.assertEqual(row["verdict"], self.mod.VERDICT_RED)

    def test_a_weak_guard_does_not_hide_a_clean_row(self) -> None:
        row = self.one({"pkg/a.py": (
            'CFG = {"a": {"b": 1}}\n'
            'def read():\n'
            '    if CFG["a"]:\n'
            '        return CFG["a"]["b"]\n')}, key="b")
        self.assertEqual(row["verdict"], self.mod.VERDICT_CLEAN,
                         "СЛАБАЯ защита — про отсутствие ключа, а не про "
                         "его присутствие")

    def test_a_membership_test_about_another_path_guards_nothing(self) -> None:
        row = self.one({"pkg/a.py": (
            'CFG = {"a": {"x": 1}, "z": {"q": 1}}\n'
            'def read():\n'
            '    if "b" in CFG["z"]:\n'
            '        return CFG["a"]["b"]\n')}, key="b")
        self.assertEqual(row["verdict"], self.mod.VERDICT_RED)

    def test_a_membership_test_about_another_key_is_weak(self) -> None:
        row = self.one({"pkg/a.py": self._HEAD + (
            'def read():\n'
            '    if "q" in CFG["a"]:\n'
            '        return CFG["a"]["b"]\n')}, key="b")
        self.assertEqual(row["verdict"], self.mod.VERDICT_GUARD_WEAK)

    def test_a_get_with_the_key_guards(self) -> None:
        row = self.one({"pkg/a.py": self._HEAD + (
            'def read():\n'
            '    if CFG["a"].get("b"):\n'
            '        return CFG["a"]["b"]\n')}, key="b")
        self.assertEqual(row["verdict"], self.mod.VERDICT_GUARDED)

    def test_a_get_with_another_key_does_not_guard_by_key(self) -> None:
        row = self.one({"pkg/a.py": self._HEAD + (
            'def read():\n'
            '    if CFG["a"].get("q"):\n'
            '        return CFG["a"]["b"]\n')}, key="b")
        self.assertEqual(row["verdict"], self.mod.VERDICT_GUARD_WEAK)

    def test_a_caught_key_error_guards(self) -> None:
        row = self.one({"pkg/a.py": self._HEAD + (
            'def read():\n'
            '    try:\n'
            '        return CFG["a"]["b"]\n'
            '    except KeyError:\n'
            '        return None\n')}, key="b")
        self.assertEqual(row["verdict"], self.mod.VERDICT_GUARDED)

    def test_a_caught_value_error_guards_nothing(self) -> None:
        row = self.one({"pkg/a.py": self._HEAD + (
            'def read():\n'
            '    try:\n'
            '        return CFG["a"]["b"]\n'
            '    except ValueError:\n'
            '        return None\n')}, key="b")
        self.assertEqual(row["verdict"], self.mod.VERDICT_RED)

    def test_an_early_exit_guard_protects_the_rest_of_the_block(self) -> None:
        row = self.one({"pkg/a.py": self._HEAD + (
            'def read():\n'
            '    if "b" not in CFG["a"]:\n'
            '        return None\n'
            '    return CFG["a"]["b"]\n')}, key="b")
        self.assertEqual(row["verdict"], self.mod.VERDICT_GUARDED)

    def test_a_non_terminal_if_does_not_guard_the_rest(self) -> None:
        row = self.one({"pkg/a.py": self._HEAD + (
            'def read():\n'
            '    if "b" not in CFG["a"]:\n'
            '        pass\n'
            '    return CFG["a"]["b"]\n')}, key="b")
        self.assertEqual(row["verdict"], self.mod.VERDICT_RED)

    def test_short_circuit_and_guards(self) -> None:
        row = self.one({"pkg/a.py": self._HEAD + (
            'def read():\n'
            '    return "b" in CFG["a"] and CFG["a"]["b"]\n')}, key="b")
        self.assertEqual(row["verdict"], self.mod.VERDICT_GUARDED)

    def test_short_circuit_or_guards_nothing(self) -> None:
        row = self.one({"pkg/a.py": self._HEAD + (
            'def read():\n'
            '    return "b" in CFG["a"] or CFG["a"]["b"]\n')}, key="b")
        self.assertEqual(row["verdict"], self.mod.VERDICT_RED)

    def test_a_read_in_the_else_branch_is_not_guarded_by_the_if(self) -> None:
        row = self.one({"pkg/a.py": self._HEAD + (
            'def read(flag):\n'
            '    if "b" in CFG["a"]:\n'
            '        return 1\n'
            '    else:\n'
            '        return CFG["a"]["b"]\n')}, key="b")
        self.assertEqual(row["verdict"], self.mod.VERDICT_RED)

    def test_a_read_in_the_handler_is_not_guarded_by_its_own_try(self) -> None:
        row = self.one({"pkg/a.py": self._HEAD + (
            'def read():\n'
            '    try:\n'
            '        pass\n'
            '    except KeyError:\n'
            '        return CFG["a"]["b"]\n')}, key="b")
        self.assertEqual(row["verdict"], self.mod.VERDICT_RED)


class TheReaderWhoWritesTheKeyIsItsOwnRod(_Scene):
    """«Ключ дописали рядом» — починка, а не находка; и наоборот."""

    def test_a_key_written_above_the_read_is_self_written(self) -> None:
        row = self.one({"pkg/a.py": (
            'CFG = {"a": {"x": 1}}\n'
            'def read():\n'
            '    CFG["a"]["b"] = 1\n'
            '    return CFG["a"]["b"]\n')}, key="b", line=4)
        self.assertEqual(row["verdict"], self.mod.VERDICT_SELF)

    def test_a_key_written_BELOW_the_read_is_not_self_written(self) -> None:
        row = self.one({"pkg/a.py": (
            'def read():\n'
            '    cfg = {"a": {"x": 1}}\n'
            '    v = cfg["a"]["b"]\n'
            '    cfg["a"]["b"] = 1\n'
            '    return v\n')}, key="b", line=3)
        self.assertNotEqual(row["verdict"], self.mod.VERDICT_SELF,
                            "писать НИЖЕ чтения значит не защищать его")

    def test_self_written_is_neither_subject_nor_unmeasured(self) -> None:
        self.assertNotIn(self.mod.VERDICT_SELF, self.mod.SUBJECT_KINDS)
        self.assertNotIn(self.mod.VERDICT_SELF, self.mod.UNMEASURED_KINDS)


class TheEmptyLiteralIsAMeasuredZero(_Scene):
    """Перемер правила соседа на СВОЁМ предмете (``{}`` ≠ «не разобрано»)."""

    def test_an_empty_literal_without_later_keys_is_the_subject(self) -> None:
        row = self.one({"pkg/a.py": (
            'CFG = {"a": {}}\n'
            'def read():\n'
            '    return CFG["a"]["b"]\n')}, key="b")
        self.assertEqual(row["verdict"], self.mod.VERDICT_RED,
                         "`{}` у соседа даёт None (не разобрано) и прятало бы "
                         "настоящую находку в тихое НЕ ИЗМЕРЕНО")

    def test_a_spread_literal_is_unresolved_not_a_subject(self) -> None:
        row = self.one({"pkg/a.py": (
            'OTHER = {"b": 1}\n'
            'CFG = {"a": {**OTHER}}\n'
            'def read():\n'
            '    return CFG["a"]["b"]\n')}, key="b")
        self.assertEqual(row["verdict"], self.mod.VERDICT_SHAPE,
                         "«ключа не вижу» не есть «ключа нет»")

    def test_the_empty_literal_door_is_the_probers_own(self) -> None:
        """Дверь соседа НЕ ТРОНУТА: у неё ``{}`` по-прежнему ``None``."""
        sibling = _load(_ROW_SIBLING, "_raic_dict")
        empty = ast.parse("{}", mode="eval").body
        self.assertIsNone(sibling._dict_keys(empty))
        self.assertEqual(self.mod.literal_keys(empty), set())

    def test_later_keys_rescue_an_empty_literal(self) -> None:
        row = self.one({"pkg/a.py": (
            'def read():\n'
            '    cfg = {"a": {}}\n'
            '    fill(cfg)\n'
            '    return cfg["a"]["b"]\n'
            'def fill(cfg):\n'
            '    pass\n'
            'CFG = None\n')}, key="b")
        self.assertEqual(row["verdict"], self.mod.VERDICT_RED,
                         "дописывания в ТОЙ ЖЕ области нет — находка стои́т")

    def test_a_variable_index_write_makes_the_shape_unknown(self) -> None:
        row = self.one({"pkg/a.py": (
            'def read(name):\n'
            '    cfg = {"a": {}}\n'
            '    cfg["a"][name] = 1\n'
            '    return cfg["a"]["b"]\n')}, key="b")
        self.assertEqual(row["verdict"], self.mod.VERDICT_SHAPE)

    def test_an_update_call_makes_the_shape_unknown(self) -> None:
        row = self.one({"pkg/a.py": (
            'def read(extra):\n'
            '    cfg = {"a": {}}\n'
            '    cfg["a"].update(extra)\n'
            '    return cfg["a"]["b"]\n')}, key="b")
        self.assertEqual(row["verdict"], self.mod.VERDICT_SHAPE)


class TheBoundariesAreNamedNotZero(_Scene):
    """Каждая неудача разбора НАЗЫВАЕТСЯ своей причиной (инв. #17)."""

    def test_a_variable_index_inside_the_base_is_named(self) -> None:
        row = self.one({"pkg/a.py": (
            'def read(cfg, name):\n'
            '    return cfg[name]["b"]\n')}, key="b")
        self.assertEqual(row["verdict"], self.mod.VERDICT_CHAIN)

    def test_a_call_root_is_named_as_a_root_fault(self) -> None:
        row = self.one({"pkg/a.py": (
            'def read():\n'
            '    return load()["a"]["b"]\n'
            'def load():\n'
            '    return {"a": {"x": 1}}\n')}, key="b")
        self.assertEqual(row["verdict"], self.mod.VERDICT_ROOT)

    def test_the_two_faults_are_told_apart(self) -> None:
        """Склей их — и неизвестно, какая дверь не ответила."""
        self.assertNotEqual(self.mod.VERDICT_CHAIN, self.mod.VERDICT_ROOT)
        self.assertNotEqual(self.mod.WHY_CHAIN, self.mod.WHY_ROOT)

    def test_a_path_that_is_not_a_dict_literal_is_unresolved(self) -> None:
        row = self.one({"pkg/a.py": (
            'CFG = {"a": [1, 2]}\n'
            'def read():\n'
            '    return CFG["a"]["b"]\n')}, key="b")
        self.assertEqual(row["verdict"], self.mod.VERDICT_SHAPE)

    def test_a_root_without_the_path_key_is_unresolved_not_red(self) -> None:
        """«У корня нет ключа пути» — предмет ВНУТРЕННЕГО чтения, не этой оси."""
        row = self.one({"pkg/a.py": (
            'CFG = {"z": {"b": 1}}\n'
            'def read():\n'
            '    return CFG["a"]["b"]\n')}, key="b")
        self.assertEqual(row["verdict"], self.mod.VERDICT_SHAPE)

    def test_an_unbound_root_has_no_producer(self) -> None:
        row = self.one({"pkg/a.py": (
            'def read(cfg):\n'
            '    return cfg["a"]["b"]\n')}, key="b")
        self.assertEqual(row["verdict"], self.mod.VERDICT_NO_PRODUCER)

    def test_no_producer_and_unresolved_shape_are_different(self) -> None:
        self.assertNotEqual(self.mod.VERDICT_NO_PRODUCER, self.mod.VERDICT_SHAPE)
        self.assertNotEqual(self.mod.WHY_NO_PRODUCER, self.mod.WHY_SHAPE)

    def test_a_non_literal_outer_index_is_not_a_candidate(self) -> None:
        rows = self.rows({"pkg/a.py": (
            'def read(cfg, i):\n'
            '    return cfg["a"][i]\n')})
        self.assertEqual(rows, [])

    def test_a_store_context_is_not_a_read(self) -> None:
        rows = self.rows({"pkg/a.py": (
            'def read(cfg):\n'
            '    cfg["a"]["b"] = 1\n')})
        self.assertEqual(rows, [])

    def test_a_single_level_index_is_not_a_candidate(self) -> None:
        rows = self.rows({"pkg/a.py": (
            'def read(cfg):\n'
            '    return cfg["b"]\n')})
        self.assertEqual(rows, [])


class TheProducerIsOneHop(_Scene):
    """ОДИН ХОП, как у всех четырёх соседей, и его предел НАЗВАН."""

    def test_a_root_assigned_from_a_module_function_resolves(self) -> None:
        row = self.one({"pkg/a.py": (
            'def build():\n'
            '    return {"a": {"x": 1}}\n'
            'def read():\n'
            '    cfg = build()\n'
            '    return cfg["a"]["b"]\n')}, key="b")
        self.assertEqual(row["verdict"], self.mod.VERDICT_SHAPE,
                         "корень разрешён, но СПУСК идёт по литералам: "
                         "`build()` отдаёт форму КОРНЯ, не вложенного")

    def test_a_direct_path_assigned_from_a_module_function_resolves(self
                                                                    ) -> None:
        row = self.one({"pkg/a.py": (
            'def build():\n'
            '    return {"x": 1}\n'
            'def read():\n'
            '    cfg = {}\n'
            '    cfg["a"] = build()\n'
            '    return cfg["a"]["b"]\n')}, key="b")
        self.assertEqual(row["verdict"], self.mod.VERDICT_RED)

    def test_the_same_producer_carrying_the_key_is_clean(self) -> None:
        row = self.one({"pkg/a.py": (
            'def build():\n'
            '    return {"b": 1}\n'
            'def read():\n'
            '    cfg = {}\n'
            '    cfg["a"] = build()\n'
            '    return cfg["a"]["b"]\n')}, key="b")
        self.assertEqual(row["verdict"], self.mod.VERDICT_CLEAN)

    def test_a_producer_two_hops_away_is_unresolved(self) -> None:
        row = self.one({"pkg/a.py": (
            'def deeper():\n'
            '    return {"b": 1}\n'
            'def build():\n'
            '    return deeper()\n'
            'def read():\n'
            '    cfg = {}\n'
            '    cfg["a"] = build()\n'
            '    return cfg["a"]["b"]\n')}, key="b")
        self.assertEqual(row["verdict"], self.mod.VERDICT_SHAPE)

    def test_two_module_functions_of_one_name_make_it_ambiguous(self) -> None:
        row = self.one({"pkg/a.py": (
            'def build():\n'
            '    return {"b": 1}\n'
            'def build():\n'
            '    return {"q": 1}\n'
            'def read():\n'
            '    cfg = {}\n'
            '    cfg["a"] = build()\n'
            '    return cfg["a"]["b"]\n')}, key="b")
        self.assertEqual(row["verdict"], self.mod.VERDICT_SHAPE,
                         "побеждает ПОСЛЕДНЕЕ определение — производитель "
                         "был бы ВЫДУМАН")

    def test_a_direct_assignment_outranks_the_root_descent(self) -> None:
        """НАЗВАННЫЙ выбор: иначе ИЗМЕРЕННАЯ форма стала бы НЕ ИЗМЕРЕННОЙ."""
        row = self.one({"pkg/a.py": (
            'def read():\n'
            '    cfg = {}\n'
            '    cfg["a"] = {"x": 1}\n'
            '    return cfg["a"]["b"]\n')}, key="b")
        self.assertEqual(row["verdict"], self.mod.VERDICT_RED)
        self.assertEqual([s["kind"] for s in row["producers"]], ["direct"])

    def test_without_a_direct_assignment_the_root_descent_answers(self
                                                                  ) -> None:
        row = self.one({"pkg/a.py": (
            'def read():\n'
            '    cfg = {"a": {"x": 1}}\n'
            '    return cfg["a"]["b"]\n')}, key="b")
        self.assertEqual([s["kind"] for s in row["producers"]], ["root"])

    def test_an_annotated_producer_is_seen(self) -> None:
        row = self.one({"pkg/a.py": (
            'def read():\n'
            '    cfg: dict = {"a": {"b": 1}}\n'
            '    return cfg["a"]["b"]\n')}, key="b")
        self.assertEqual(row["verdict"], self.mod.VERDICT_CLEAN,
                         "`AnnAssign` — тот самый ложный род, что замер #1492 "
                         "нашёл у соседа по атрибуту")

    def test_a_module_root_is_seen_from_inside_a_function(self) -> None:
        row = self.one({"pkg/a.py": (
            'CFG = {"a": {"b": 1}}\n'
            'def read():\n'
            '    return CFG["a"]["b"]\n')}, key="b")
        self.assertEqual(row["verdict"], self.mod.VERDICT_CLEAN)


class TheFiveSiblingsSeeFiveDifferentForms(_Scene):
    """«НЕ СУДИТ НИ ОДИН» — ЗАМЕР на НАСТОЯЩИХ дверях, а не пересказ заказа.

    Сверка утверждения с САМИМ СОБОЙ ничего не доказывает (урок ADR-1286):
    четыре двери соседей зовутся здесь по-настоящему. Заказ назвал пятую форму
    «не судит НИ ОДИН из четырёх», и о ТРЁХ это верно, а о ЧЕТВЁРТОМ — нет:
    ``axis_reads`` судит базу-ИНДЕКС с корнем-переменной цикла. Опровержение
    заказа — тоже результат, и записано оно замером.
    """

    _NESTED = ('CFG = {"a": {"x": 1}}\n'
               'def read():\n'
               '    return CFG["a"]["b"]\n')
    _NAME = ("def read(census):\n"
             "    return census['leaf_axis']\n")
    _ATTR = ("class R:\n"
             "    def __init__(self):\n"
             "        self.census = {'rows': 1}\n"
             "    def read(self):\n"
             "        return self.census['leaf_axis']\n")
    _CALL = ("def load():\n"
             "    return {'rows': 1}\n"
             "def read():\n"
             "    return load()['leaf_axis']\n")
    _ROW = ("def read(third):\n"
            "    for t in third:\n"
            "        yield t['leaf']['ground']\n")

    def test_the_param_sibling_is_blind_to_a_nested_base(self) -> None:
        sibling = _load(_PARAM_SIBLING, "_paic_sib")
        self.assertEqual(sibling.param_reads(ast.parse(self._NESTED)), [],
                         "сосед по ПАРАМЕТРУ обязан молчать о базе-индексе")
        seen = sibling.param_reads(ast.parse(self._NAME))
        self.assertEqual([r["key"] for r in seen], ["leaf_axis"],
                         "а на СВОЕЙ форме он обязан ответить — иначе сцена "
                         "не различает молчание от поломки")

    def test_the_attr_sibling_is_blind_to_a_nested_base(self) -> None:
        sibling = _load(_ATTR_SIBLING, "_aaic_sib")
        self.assertEqual(sibling.attr_reads(ast.parse(self._NESTED)), [],
                         "сосед по АТРИБУТУ обязан молчать о базе-индексе")
        seen = sibling.attr_reads(ast.parse(self._ATTR))
        self.assertEqual([r["key"] for r in seen], ["leaf_axis"],
                         "а на СВОЕЙ форме он обязан ответить")

    def test_the_call_sibling_is_blind_to_a_nested_base(self) -> None:
        sibling = _load(_CALL_SIBLING, "_caic_sib")
        self.assertEqual(sibling.call_reads(ast.parse(self._NESTED)), [],
                         "сосед по ЗОВУ обязан молчать о базе-индексе")
        seen = sibling.call_reads(ast.parse(self._CALL))
        self.assertEqual([r["key"] for r in seen], ["leaf_axis"],
                         "а на СВОЕЙ форме он обязан ответить")

    def test_the_row_sibling_is_NOT_blind_and_that_is_measured(self) -> None:
        """Заказ сказал «не судит НИ ОДИН из четырёх» — и ошибся об ЭТОМ."""
        sibling = _load(_ROW_SIBLING, "_raic_sib")
        self.assertEqual(sibling.axis_reads(ast.parse(self._NESTED)), [],
                         "о корне-МОДУЛЕ он всё же молчит")
        seen = sibling.axis_reads(ast.parse(self._ROW))
        self.assertEqual([r["field"] for r in seen], ["ground"],
                         "а корень-ПЕРЕМЕННУЮ ЦИКЛА он судит — поэтому у неё "
                         "здесь род `judged_by_row_axis`")

    def test_this_prober_answers_where_the_three_are_silent(self) -> None:
        row = self.one({"pkg/a.py": self._NESTED}, key="b")
        self.assertEqual(row["verdict"], self.mod.VERDICT_RED)

    def test_this_prober_does_not_annex_the_siblings_forms(self) -> None:
        """Поверхность — база-ИНДЕКС, и четыре чужие формы в неё НЕ ВХОДЯТ.

        **Сцена РАЗЛИЧАЮЩАЯ, и это несущая её половина** (урок #1492 M33 и
        #1202): все пять форм поданы РАЗОМ. Подай одну — и мутация,
        расширяющая поверхность на ``ast.Name``, ``ast.Attribute`` либо
        ``ast.Call``, не изменила бы НИ ОДНОЙ строки и ВЫЖИЛА бы при зелёной
        батарее.
        """
        rows = self.rows({"pkg/a.py": (
            'CFG = {"a": {"x": 1}}\n'
            "class R:\n"
            "    def __init__(self):\n"
            "        self.census = {'rows': 1}\n"
            "    def load(self):\n"
            "        return {'rows': 1}\n"
            "    def read(self, census, third):\n"
            '        a = CFG["a"]["b"]\n'
            "        b = census['leaf_axis']\n"
            "        c = self.census['leaf_axis']\n"
            "        d = self.load()['leaf_axis']\n"
            "        for t in third:\n"
            "            e = t['leaf']['ground']\n"
            "        return a, b, c, d, e\n")})
        self.assertEqual(sorted(r["key"] for r in rows), ["b", "ground"],
                         "в поверхность попала ЧУЖАЯ форма семьи")
        handed = [r for r in rows if r["key"] == "ground"]
        self.assertEqual([r["verdict"] for r in handed],
                         [self.mod.VERDICT_ROW],
                         "чтение соседа обязано быть ПЕРЕДАНО, а не измерено")


class TheVerdictCodeKeepsItsOutcomesApart(_Scene):
    """Коды возврата: 0 — ЗАМЕР нуля · 1 — предмет/граница · 2 — НЕ ИЗМЕРЕНО."""

    def test_an_empty_surface_is_not_measured_not_clean(self) -> None:
        census = self.census({"pkg/a.py": "x = 1\n"}, surface="nope")
        code, why = self.mod.verdict_code(census)
        self.assertEqual(code, 2)
        self.assertEqual(why, self.mod.WHY_EMPTY_SURFACE)

    def test_a_clean_surface_is_a_measured_zero(self) -> None:
        census = self.census({"pkg/a.py": (
            'CFG = {"a": {"b": 1}}\n'
            'def read():\n'
            '    return CFG["a"]["b"]\n')})
        code, _why = self.mod.verdict_code(census)
        self.assertEqual(code, 0)

    def test_a_subject_is_code_one(self) -> None:
        census = self.census({"pkg/a.py": (
            'CFG = {"a": {"x": 1}}\n'
            'def read():\n'
            '    return CFG["a"]["b"]\n')})
        code, why = self.mod.verdict_code(census)
        self.assertEqual(code, 1)
        self.assertIn("предмет", why)

    def test_an_unmeasured_remainder_is_code_one_with_a_named_bound(self
                                                                    ) -> None:
        census = self.census({"pkg/a.py": (
            'def read(cfg):\n'
            '    return cfg["a"]["b"]\n')})
        code, why = self.mod.verdict_code(census)
        self.assertEqual(code, 1)
        self.assertIn("НЕ ИЗМЕРЕННОЕ", why)

    def test_a_weak_candidate_is_code_one_and_not_a_subject(self) -> None:
        census = self.census({"pkg/a.py": (
            'CFG = {"a": {"x": 1}}\n'
            'def read():\n'
            '    if CFG["a"]:\n'
            '        return CFG["a"]["b"]\n')})
        code, why = self.mod.verdict_code(census)
        self.assertEqual(code, 1)
        self.assertIn("СЛАБОЙ", why)

    def test_an_unparsed_file_is_not_measured(self) -> None:
        census = self.census({"pkg/a.py": "def (\n"})
        code, why = self.mod.verdict_code(census)
        self.assertEqual(code, 2)
        self.assertIn("не разобрано", why)

    def test_a_subject_outranks_an_unparsed_file(self) -> None:
        census = self.census({"pkg/a.py": "def (\n",
                              "pkg/b.py": ('CFG = {"a": {"x": 1}}\n'
                                           'def read():\n'
                                           '    return CFG["a"]["b"]\n')})
        code, why = self.mod.verdict_code(census)
        self.assertEqual(code, 1)
        self.assertIn("предмет", why)

    def test_a_row_without_a_verdict_does_not_raise(self) -> None:
        """Прибор про класс «вердикт достают индексом» не вправе быть его
        членом — ровно тем падением класс и открылся (ADR-1308)."""
        self.assertEqual(self.mod.verdict_of({}), self.mod.VERDICT_SHAPE)

    def test_a_row_whose_verdict_is_not_a_string_is_absence(self) -> None:
        self.assertEqual(self.mod.verdict_of({"verdict": 7}),
                         self.mod.VERDICT_SHAPE)

    def test_a_present_verdict_is_returned_unchanged(self) -> None:
        self.assertEqual(self.mod.verdict_of({"verdict": "clean"}), "clean")

    def test_the_report_never_raises_on_a_rowless_census(self) -> None:
        self.assertTrue(self.mod.report({"files_seen": 0}))


class TheSurfaceIsAnInputNotAConstant(_Scene):
    """Охват — ВХОД, умолчание ПЕЧАТАЕТСЯ (урок ADR-1219)."""

    def test_a_named_surface_is_reported_as_named(self) -> None:
        census = self.census({"pkg/a.py": "x = 1\n"})
        self.assertEqual(census["surface_source"], "сцена")

    def test_the_default_surface_is_printed_not_silent(self) -> None:
        root = _tree({"scripts/a.py": "x = 1\n"})
        census = self.mod.measure(root)
        self.assertIn("умолчание", census["surface_source"])
        self.assertIn("scripts", census["surface_source"])

    def test_several_surface_roots_are_all_walked(self) -> None:
        root = _tree({"one/a.py": 'C = {"a": {}}\nv = C["a"]["b"]\n',
                      "two/b.py": 'D = {"a": {}}\nw = D["a"]["z"]\n'})
        census = self.mod.measure(root, [root / "one", root / "two"], "две")
        self.assertEqual(sorted(r["key"] for r in census["rows"]), ["b", "z"])


class TheKnownMemberRefusalIsWired(_Scene):
    """Потерять известный член МОЛЧА — худший исход меры."""

    _MEMBER = {"adr": "ADR-TEST", "file": "pkg/a.py",
               "base": 'CFG["a"]', "key": "b"}

    def test_a_known_member_fallen_into_unmeasured_refuses(self) -> None:
        self.mod.KNOWN_MEMBERS = (self._MEMBER,)
        try:
            census = self.census({"pkg/a.py": (
                'def read(CFG):\n'
                '    return CFG["a"]["b"]\n')})
            code, why = self.mod.verdict_code(census)
            self.assertEqual(code, 2)
            self.assertIn("ИЗВЕСТНЫЙ ЧЛЕН", why)
        finally:
            self.mod.KNOWN_MEMBERS = ()

    def test_a_known_member_in_the_surface_does_not_refuse(self) -> None:
        self.mod.KNOWN_MEMBERS = (self._MEMBER,)
        try:
            census = self.census({"pkg/a.py": (
                'CFG = {"a": {"x": 1}}\n'
                'def read():\n'
                '    return CFG["a"]["b"]\n')})
            code, _why = self.mod.verdict_code(census)
            self.assertEqual(code, 1)
        finally:
            self.mod.KNOWN_MEMBERS = ()

    def test_a_member_removed_by_a_door_is_told_from_blindness(self) -> None:
        self.mod.KNOWN_MEMBERS = (self._MEMBER,)
        try:
            census = self.census({"pkg/a.py": 'x = 1\n'})
            state = self.mod.known_member_state(census)[0]
            self.assertEqual(state["state"], "снят дверью")
            code, _why = self.mod.verdict_code(census)
            self.assertEqual(code, 0)
        finally:
            self.mod.KNOWN_MEMBERS = ()

    def test_a_known_member_in_an_unparsed_file_refuses(self) -> None:
        self.mod.KNOWN_MEMBERS = (self._MEMBER,)
        try:
            census = self.census({"pkg/a.py": "def (\n"})
            state = self.mod.known_member_state(census)[0]
            self.assertEqual(state["state"], "НЕ ИЗМЕРЕНО")
            code, why = self.mod.verdict_code(census)
            self.assertEqual(code, 2)
            self.assertIn("ИЗВЕСТНЫЙ ЧЛЕН", why)
        finally:
            self.mod.KNOWN_MEMBERS = ()

    def test_the_registry_is_empty_today_and_that_is_a_measurement(self
                                                                   ) -> None:
        self.assertEqual(self.mod.KNOWN_MEMBERS, ())


class TheDoorsAreImportedNotRecopied(_Scene):
    """Разойдись дверь с соседской — прибор пускал бы через себя свой предмет."""

    #: имя двери → (атрибут прибора, где живёт ввезённый сосед · его файл)
    _SHARED = {
        "_string_key": ("_rowaxis", _ROW_SIBLING),
        "surface_files": ("_rowaxis", _ROW_SIBLING),
        "_rel": ("_rowaxis", _ROW_SIBLING),
        "_scope_nodes": ("_rowaxis", _ROW_SIBLING),
        "axis_reads": ("_rowaxis", _ROW_SIBLING),
        "_is_terminal": ("_paramaxis", _PARAM_SIBLING),
        "_handler_names": ("_paramaxis", _PARAM_SIBLING),
        "returned_shape": ("_paramaxis", _PARAM_SIBLING),
        "_assigned_shape": ("_paramaxis", _PARAM_SIBLING),
        "_KEY_CATCHES": ("_paramaxis", _PARAM_SIBLING),
        "attr_path": ("_attraxis", _ATTR_SIBLING),
        "is_self_rooted": ("_attraxis", _ATTR_SIBLING),
        "_class_body_nodes": ("_attraxis", _ATTR_SIBLING),
        "class_scopes": ("_attraxis", _ATTR_SIBLING),
    }

    def test_the_shared_parse_doors_are_the_siblings_own_objects(self) -> None:
        """«Та же ли дверь» отвечает ТОЛЬКО ``is``, и спрашивается она у
        модуля, ВВЕЗЁННОГО САМИМ прибором: сверка имён (``__qualname__``)
        пережила бы мутанта со своей ``def`` того же имени, а сверка с НАШЕЙ
        копией канона краснела бы на ВЕРНОМ коде (урок ADR-1239 п. 1)."""
        for name, (holder, _path) in self._SHARED.items():
            sibling = getattr(self.mod, holder)
            self.assertIs(getattr(self.mod, name), getattr(sibling, name),
                          f"дверь {name} переписана, а не ввезена")

    def test_the_siblings_really_carry_those_names(self) -> None:
        """Обратная половина: иначе сверка выше утверждала бы о двери,
        которой у соседа НЕТ вовсе — и зеленела бы на двух ``None``."""
        cache: dict[str, object] = {}
        for name, (_holder, path) in self._SHARED.items():
            if str(path) not in cache:
                cache[str(path)] = _load(path, f"_sib2_{len(cache)}")
            self.assertTrue(hasattr(cache[str(path)], name),
                            f"у соседа нет двери {name} — сцена не различает")

    def test_the_prober_defines_no_copy_of_an_imported_door(self) -> None:
        tree = ast.parse(_PROBER.read_text(encoding="utf-8"))
        defined = {node.name for node in ast.iter_child_nodes(tree)
                   if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))}
        clash = defined & set(self._SHARED)  # имена ввезённых дверей
        self.assertEqual(clash, set(), f"своя копия ввезённой двери: {clash}")


class TheProberReadsAndNothingElse(_Scene):
    """Прибор только ЧИТАЕТ: ни карточек (инв. #14), ни data/, ни risk."""

    def test_the_prober_never_writes(self) -> None:
        tree = ast.parse(_PROBER.read_text(encoding="utf-8"))
        bad: list[str] = []
        for node in ast.walk(tree):
            if isinstance(node, ast.Call):
                name = getattr(node.func, "attr", None) or getattr(
                    node.func, "id", None)
                if name in ("write_text", "write_bytes", "atomic_save",
                            "mkdir", "unlink", "rmtree", "replace", "rename"):
                    bad.append(f"{name}:{node.lineno}")
                if name == "open" and len(node.args) > 1:
                    bad.append(f"open(w):{node.lineno}")
        self.assertEqual(bad, [], f"прибор ПИШЕТ: {bad}")

    def test_every_handler_name_resolves(self) -> None:
        """`except <Имя>`, которого нет, превращает отказ в `NameError`.

        Встроенные имена считаются разрешающимися — первая редакция такой
        мерки у соседа назвала `Exception` пропавшим, и дефект был У МЕРКИ.
        """
        import builtins
        src = _PROBER.read_text(encoding="utf-8")
        tree = ast.parse(src)
        known = set(dir(builtins))
        for node in ast.walk(tree):
            if isinstance(node, (ast.Import, ast.ImportFrom)):
                for alias in node.names:
                    known.add(alias.asname or alias.name.split(".")[0])
            if isinstance(node, (ast.Assign, ast.AnnAssign)):
                for target in ([node.target] if isinstance(node, ast.AnnAssign)
                               else node.targets):
                    if isinstance(target, ast.Name):
                        known.add(target.id)
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef,
                                 ast.ClassDef)):
                known.add(node.name)
        missing: list[str] = []
        for node in ast.walk(tree):
            if not isinstance(node, ast.ExceptHandler) or node.type is None:
                continue
            names = (node.type.elts if isinstance(node.type, ast.Tuple)
                     else [node.type])
            for item in names:
                if isinstance(item, ast.Name) and item.id not in known:
                    missing.append(f"{item.id}:{node.lineno}")
        self.assertEqual(missing, [], f"имя обработчика не разрешается: "
                                      f"{missing}")


if __name__ == "__main__":  # pragma: no cover - CLI
    unittest.main()

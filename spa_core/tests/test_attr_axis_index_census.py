# -*- coding: utf-8 -*-
"""ТРЕТЬЯ ОСЬ класса ADR-1308 — приёмка прибора ``attr_axis_index_census``.

Каждая проверка ниже есть ПОЛОЖИТЕЛЬНЫЙ КОНТРОЛЬ: она воспроизводит либо
настоящий дефект мерки, найденный замером #1492 на вершине ``469f5ee89``
(две редакции отвергнуты ЧТЕНИЕМ ГЛАЗАМИ: производитель в ``AnnAssign`` и
производитель в КЛАССОВОЙ ПЕРЕМЕННОЙ — 647 → 534 «производителя нет», чисто
38 → 83), либо обратную половину той же сцены. Контроль без обратной половины
зеленел бы у двери, которая отвечает ОДНО И ТО ЖЕ всегда.

Сцены — одноразовые деревья: живое дерево отвечает на СВОЙ вопрос и меняется
под ногами, а предмет здесь — ПОВЕДЕНИЕ двери, а не сегодняшнее население.
"""
from __future__ import annotations

import ast
import importlib.util
import pathlib
import tempfile
import unittest

_REPO = pathlib.Path(__file__).resolve().parents[2]
_PROBER = _REPO / "scripts" / "attr_axis_index_census.py"
_ROW_SIBLING = _REPO / "scripts" / "row_axis_index_census.py"
_PARAM_SIBLING = _REPO / "scripts" / "param_axis_index_census.py"


def _load(path: pathlib.Path, name: str):
    """Прибор берётся ИЗ ТОГО ЖЕ дерева, что и батарея (ADR-796)."""
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _tree(files: dict[str, str]) -> pathlib.Path:
    root = pathlib.Path(tempfile.mkdtemp(prefix="aaic_"))
    for rel, text in files.items():
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    return root


class _Scene(unittest.TestCase):
    def setUp(self) -> None:
        self.mod = _load(_PROBER, "_aaic_1311")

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

    def test_an_absent_key_at_an_attribute_base_is_the_subject(self) -> None:
        row = self.one({"pkg/a.py": (
            "class R:\n"
            "    def __init__(self):\n"
            "        self.census = {'rows': 1}\n"
            "    def read(self):\n"
            "        return self.census['leaf_axis']\n")}, key="leaf_axis")
        self.assertEqual(row["verdict"], self.mod.VERDICT_RED)
        self.assertEqual(row["base"], "self.census")
        self.assertEqual(row["cls"], "R")

    def test_a_key_the_producer_does_put_is_clean(self) -> None:
        """ОБРАТНАЯ ПОЛОВИНА: та же сцена, ключ у производителя ЕСТЬ."""
        row = self.one({"pkg/a.py": (
            "class R:\n"
            "    def __init__(self):\n"
            "        self.census = {'leaf_axis': 1}\n"
            "    def read(self):\n"
            "        return self.census['leaf_axis']\n")}, key="leaf_axis")
        self.assertEqual(row["verdict"], self.mod.VERDICT_CLEAN)


class TheProducerLivesInAnnAssign(_Scene):
    """Редакция №1, отвергнутая ЧТЕНИЕМ: ``self.x: T = …`` — производитель.

    Замер #1492 на `origin/main`: ``ApyMilestoneTracker`` присваивает
    ``self._data: dict = self._load()`` строкой 63, и мерка, знавшая только
    ``ast.Assign``, объявляла «производителя нет» у класса, где он ЕСТЬ.
    Ошибка шла в сторону НЕ ИЗМЕРЕНО — ТИШЕ находки, и потому опаснее.
    """

    def test_an_annotated_assignment_is_a_producer(self) -> None:
        row = self.one({"pkg/a.py": (
            "class R:\n"
            "    def __init__(self):\n"
            "        self.census: dict = {'rows': 1}\n"
            "    def read(self):\n"
            "        return self.census['leaf_axis']\n")}, key="leaf_axis")
        self.assertEqual(row["verdict"], self.mod.VERDICT_RED)
        self.assertTrue(row["producers"], "производитель обязан быть НАЗВАН")

    def test_an_annotation_without_a_value_is_not_a_producer(self) -> None:
        """ОБРАТНАЯ ПОЛОВИНА: ``self.x: dict`` без значения НИЧЕГО не кладёт."""
        row = self.one({"pkg/a.py": (
            "class R:\n"
            "    def __init__(self):\n"
            "        self.census: dict\n"
            "    def read(self):\n"
            "        return self.census['leaf_axis']\n")}, key="leaf_axis")
        self.assertEqual(row["verdict"], self.mod.VERDICT_NO_PRODUCER)
        self.assertEqual(row["producers"], [])


class TheProducerLivesInAClassVariable(_Scene):
    """Редакция №2, отвергнутая ЧТЕНИЕМ: классовая переменная — производитель.

    ``COMPONENT_QUALITY = {…}`` в теле класса читается как
    ``self.COMPONENT_QUALITY["tbills"]``; мерка, искавшая только
    ``self.<имя> = …``, объявляла такой класс беспроизводительным (замер
    #1492: `defi_stablecoin_reserve_quality_scorer.py`).
    """

    def test_a_class_variable_dict_is_a_producer(self) -> None:
        row = self.one({"pkg/a.py": (
            "class R:\n"
            "    TABLE = {'tbills': 1.0}\n"
            "    def read(self):\n"
            "        return self.TABLE['cash']\n")}, key="cash")
        self.assertEqual(row["verdict"], self.mod.VERDICT_RED)
        self.assertEqual([s["kind"] for s in row["producers"]],
                         ["class_variable"])

    def test_a_class_variable_that_carries_the_key_is_clean(self) -> None:
        """ОБРАТНАЯ ПОЛОВИНА: та же классовая переменная НЕСЁТ ключ."""
        row = self.one({"pkg/a.py": (
            "class R:\n"
            "    TABLE = {'cash': 1.0}\n"
            "    def read(self):\n"
            "        return self.TABLE['cash']\n")}, key="cash")
        self.assertEqual(row["verdict"], self.mod.VERDICT_CLEAN)

    def test_a_deeper_path_is_not_a_class_variable(self) -> None:
        """``self.a.b`` классовой переменной НЕ соответствует: ``a`` — объект.

        Считать её производителем значило бы ВЫДУМАТЬ ключ чужому объекту.

        **Сцена РАЗЛИЧАЮЩАЯ, и первая редакция ею не была.** Мутант, меняющий
        ``len(parts) != 2`` на ``< 2``, берёт ``parts[1]`` — у ``self.a.b`` это
        ``a``. Пока в классе была связана ``b``, связи для ``a`` не находилось
        и вердикт СОВПАДАЛ с верным по совпадению: мутация ВЫЖИЛА при зелёной
        батарее (замер #1492, M06). Здесь связана именно ``a`` — и притом
        НЕСУЩАЯ искомый ключ, чтобы ложное разрешение дало ДРУГОЙ вердикт.
        """
        row = self.one({"pkg/a.py": (
            "class R:\n"
            "    a = {'cash': 1.0}\n"
            "    def read(self):\n"
            "        return self.a.b['cash']\n")}, key="cash")
        self.assertEqual(row["verdict"], self.mod.VERDICT_NO_PRODUCER)
        self.assertEqual(row["producers"], [],
                         "производитель чужого объекта ВЫДУМАН быть не может")


class ThreeGuardStatesStayThree(_Scene):
    """Среднее состояние защиты не схлопывается ни в одно из крайних."""

    def test_a_membership_test_naming_the_key_guards(self) -> None:
        row = self.one({"pkg/a.py": (
            "class R:\n"
            "    def __init__(self):\n"
            "        self.census = {'rows': 1}\n"
            "    def read(self):\n"
            "        if 'leaf_axis' in self.census:\n"
            "            return self.census['leaf_axis']\n"
            "        return None\n")}, key="leaf_axis")
        self.assertEqual(row["verdict"], self.mod.VERDICT_GUARDED)

    def test_a_condition_naming_only_the_attribute_is_weak_not_guarded(self
                                                                      ) -> None:
        row = self.one({"pkg/a.py": (
            "class R:\n"
            "    def __init__(self):\n"
            "        self.census = {'rows': 1}\n"
            "    def read(self):\n"
            "        if self.census:\n"
            "            return self.census['leaf_axis']\n"
            "        return None\n")}, key="leaf_axis")
        self.assertEqual(row["verdict"], self.mod.VERDICT_GUARD_WEAK)

    def test_a_membership_test_about_another_attribute_guards_nothing(self
                                                                      ) -> None:
        """Проверка ключа У ЧУЖОГО атрибута защитой НЕ является.

        **Сцена РАЗЛИЧАЮЩАЯ, и соседняя ею не была.** Сцена с условием
        ``if self.other:`` вообще не содержит ``Compare``/``In``, поэтому
        ветка, которую снимает мутация «путь атрибута в условии не сверяется»,
        в ней НЕ ИСПОЛНЯЛАСЬ — мутация ВЫЖИЛА при зелёной батарее (замер
        #1492, M09). Здесь условие имеет ровно ту форму, которую мерит ветка,
        и названо в нём ДРУГОЕ отображение: без сверки пути мутант объявил бы
        чтение защищённым ПО КЛЮЧУ.
        """
        row = self.one({"pkg/a.py": (
            "class R:\n"
            "    def __init__(self):\n"
            "        self.census = {'rows': 1}\n"
            "        self.other = {}\n"
            "    def read(self):\n"
            "        if 'leaf_axis' in self.other:\n"
            "            return self.census['leaf_axis']\n"
            "        return None\n")}, key="leaf_axis")
        self.assertNotEqual(row["verdict"], self.mod.VERDICT_GUARDED)
        self.assertEqual(row["verdict"], self.mod.VERDICT_RED)

    def test_a_condition_naming_a_different_attribute_guards_nothing(self
                                                                     ) -> None:
        """ОБРАТНАЯ ПОЛОВИНА слабой защиты: условие о ЧУЖОМ атрибуте."""
        row = self.one({"pkg/a.py": (
            "class R:\n"
            "    def __init__(self):\n"
            "        self.census = {'rows': 1}\n"
            "        self.other = {}\n"
            "    def read(self):\n"
            "        if self.other:\n"
            "            return self.census['leaf_axis']\n"
            "        return None\n")}, key="leaf_axis")
        self.assertEqual(row["verdict"], self.mod.VERDICT_RED)

    def test_a_caught_key_error_guards(self) -> None:
        row = self.one({"pkg/a.py": (
            "class R:\n"
            "    def __init__(self):\n"
            "        self.census = {'rows': 1}\n"
            "    def read(self):\n"
            "        try:\n"
            "            return self.census['leaf_axis']\n"
            "        except KeyError:\n"
            "            return None\n")}, key="leaf_axis")
        self.assertEqual(row["verdict"], self.mod.VERDICT_GUARDED)

    def test_a_caught_value_error_guards_nothing(self) -> None:
        """ОБРАТНАЯ ПОЛОВИНА: перехват НЕ того исключения защитой не является."""
        row = self.one({"pkg/a.py": (
            "class R:\n"
            "    def __init__(self):\n"
            "        self.census = {'rows': 1}\n"
            "    def read(self):\n"
            "        try:\n"
            "            return self.census['leaf_axis']\n"
            "        except ValueError:\n"
            "            return None\n")}, key="leaf_axis")
        self.assertEqual(row["verdict"], self.mod.VERDICT_RED)

    def test_an_early_exit_guard_protects_the_rest_of_the_block(self) -> None:
        """Охрана РАННИМ ВЫХОДОМ — защита (у соседа без неё 15 находок из 25
        были ЛОЖНЫ, замер #1491); форма не перемеряется, а наследуется."""
        row = self.one({"pkg/a.py": (
            "class R:\n"
            "    def __init__(self):\n"
            "        self.census = {'rows': 1}\n"
            "    def read(self):\n"
            "        if 'leaf_axis' not in self.census:\n"
            "            return None\n"
            "        return self.census['leaf_axis']\n")}, key="leaf_axis")
        self.assertEqual(row["verdict"], self.mod.VERDICT_GUARDED)

    def test_a_non_terminal_if_does_not_guard_the_rest(self) -> None:
        """ОБРАТНАЯ ПОЛОВИНА: ветка БЕЗ выхода остаток блока не охраняет."""
        row = self.one({"pkg/a.py": (
            "class R:\n"
            "    def __init__(self):\n"
            "        self.census = {'rows': 1}\n"
            "    def read(self):\n"
            "        if 'leaf_axis' not in self.census:\n"
            "            self.note = 1\n"
            "        return self.census['leaf_axis']\n")}, key="leaf_axis")
        self.assertEqual(row["verdict"], self.mod.VERDICT_RED)

    def test_short_circuit_and_guards(self) -> None:
        row = self.one({"pkg/a.py": (
            "class R:\n"
            "    def __init__(self):\n"
            "        self.census = {'rows': 1}\n"
            "    def read(self):\n"
            "        return ('leaf_axis' in self.census\n"
            "                and self.census['leaf_axis'])\n")},
            key="leaf_axis")
        self.assertEqual(row["verdict"], self.mod.VERDICT_GUARDED)

    def test_short_circuit_or_guards_nothing(self) -> None:
        """ОБРАТНАЯ ПОЛОВИНА: ``or`` защитой НЕ является, и это названо вслух."""
        row = self.one({"pkg/a.py": (
            "class R:\n"
            "    def __init__(self):\n"
            "        self.census = {'rows': 1}\n"
            "    def read(self):\n"
            "        return ('leaf_axis' in self.census\n"
            "                or self.census['leaf_axis'])\n")},
            key="leaf_axis")
        self.assertEqual(row["verdict"], self.mod.VERDICT_RED)


class TheReaderThatWritesTheKeyItself(_Scene):
    """Род ``self_written`` и его обратная половина — ПОРЯДОК строк решает."""

    def test_a_key_written_above_the_read_is_the_readers_own(self) -> None:
        row = self.one({"pkg/a.py": (
            "class R:\n"
            "    def __init__(self):\n"
            "        self.census = {'rows': 1}\n"
            "    def read(self):\n"
            "        self.census['fresh'] = 2\n"
            "        return self.census['fresh']\n")}, key="fresh")
        self.assertEqual(row["verdict"], self.mod.VERDICT_SELF)

    def test_a_key_written_below_the_read_is_not(self) -> None:
        """ОБРАТНАЯ ПОЛОВИНА: запись НИЖЕ чтения читателя не спасает.

        Мерка без сравнения номеров строк зеленела бы на падающем коде.
        """
        row = self.one({"pkg/a.py": (
            "class R:\n"
            "    def __init__(self):\n"
            "        self.census = {'rows': 1}\n"
            "    def read(self):\n"
            "        got = self.census['fresh']\n"
            "        self.census['fresh'] = 2\n"
            "        return got\n")}, key="fresh")
        self.assertNotEqual(row["verdict"], self.mod.VERDICT_SELF)

    def test_a_key_written_in_another_method_is_the_producers(self) -> None:
        """Дозапись в ДРУГОМ методе класса — производитель, а не читатель."""
        row = self.one({"pkg/a.py": (
            "class R:\n"
            "    def __init__(self):\n"
            "        self.census = {'rows': 1}\n"
            "    def fill(self):\n"
            "        self.census['fresh'] = 2\n"
            "    def read(self):\n"
            "        return self.census['fresh']\n")}, key="fresh")
        self.assertEqual(row["verdict"], self.mod.VERDICT_CLEAN)


class TheShapeThatCannotBeResolved(_Scene):
    """«Не разобрано» и «ключа нет» РАЗЛИЧИМЫ — иначе мера выдумает находку."""

    def test_an_imported_call_leaves_the_shape_unresolved(self) -> None:
        row = self.one({"pkg/a.py": (
            "from elsewhere import build\n"
            "class R:\n"
            "    def __init__(self):\n"
            "        self.census = build()\n"
            "    def read(self):\n"
            "        return self.census['leaf_axis']\n")}, key="leaf_axis")
        self.assertEqual(row["verdict"], self.mod.VERDICT_SHAPE)

    def test_a_local_function_call_is_one_hop_and_resolves(self) -> None:
        """ОБРАТНАЯ ПОЛОВИНА: функция ТОГО ЖЕ модуля — один хоп, форма известна."""
        row = self.one({"pkg/a.py": (
            "def build():\n"
            "    return {'rows': 1}\n"
            "class R:\n"
            "    def __init__(self):\n"
            "        self.census = build()\n"
            "    def read(self):\n"
            "        return self.census['leaf_axis']\n")}, key="leaf_axis")
        self.assertEqual(row["verdict"], self.mod.VERDICT_RED)

    def test_update_makes_the_shape_unresolved_not_empty(self) -> None:
        row = self.one({"pkg/a.py": (
            "class R:\n"
            "    def __init__(self):\n"
            "        self.census = {'rows': 1}\n"
            "        self.census.update(other())\n"
            "    def read(self):\n"
            "        return self.census['leaf_axis']\n")}, key="leaf_axis")
        self.assertEqual(row["verdict"], self.mod.VERDICT_SHAPE)

    def test_a_spread_literal_makes_the_shape_unresolved(self) -> None:
        row = self.one({"pkg/a.py": (
            "class R:\n"
            "    def __init__(self):\n"
            "        self.census = {**other, 'rows': 1}\n"
            "    def read(self):\n"
            "        return self.census['leaf_axis']\n")}, key="leaf_axis")
        self.assertEqual(row["verdict"], self.mod.VERDICT_SHAPE)

    def test_one_unresolved_producer_poisons_the_union(self) -> None:
        """Словарь, собранный в одной ветке и не собранный в другой, —
        НЕ РАЗОБРАН, а не объединение известного с пустым."""
        row = self.one({"pkg/a.py": (
            "from elsewhere import build\n"
            "class R:\n"
            "    def __init__(self, flag):\n"
            "        if flag:\n"
            "            self.census = {'rows': 1}\n"
            "        else:\n"
            "            self.census = build()\n"
            "    def read(self):\n"
            "        return self.census['leaf_axis']\n")}, key="leaf_axis")
        self.assertEqual(row["verdict"], self.mod.VERDICT_SHAPE)


class TheBoundariesAreNamedNotZero(_Scene):
    """Объявленные границы — НАЗВАННЫЕ роды, а не молчаливый ноль."""

    def test_a_base_not_rooted_in_self_is_named_not_measured(self) -> None:
        row = self.one({"pkg/a.py": (
            "import os\n"
            "class R:\n"
            "    def read(self):\n"
            "        return os.environ['HOME']\n")}, key="HOME")
        self.assertEqual(row["verdict"], self.mod.VERDICT_NOT_SELF)
        self.assertIn(row["verdict"], self.mod.UNMEASURED_KINDS)

    def test_a_read_outside_any_class_is_named_not_measured(self) -> None:
        """Ветка ``outside_class`` ДОСТИЖИМА, и сцена это доказывает.

        На живом дереве её население РАВНО НУЛЮ (замер #1492), и без этой
        сцены «ноль» был бы неотличим от «ветка не срабатывает никогда» —
        ровно урок «ветка третьего исхода может быть НЕДОСТИЖИМА».
        """
        row = self.one({"pkg/a.py": (
            "def read(self):\n"
            "    return self.census['leaf_axis']\n")}, key="leaf_axis")
        self.assertEqual(row["verdict"], self.mod.VERDICT_OUTSIDE)

    def test_two_classes_of_one_name_make_the_scope_ambiguous(self) -> None:
        """Одноимённые классы: область неоднозначна ⇒ НЕ ИЗМЕРЕНО, не выбор."""
        rows = [r for r in self.rows({"pkg/a.py": (
            "class R:\n"
            "    def __init__(self):\n"
            "        self.census = {'leaf_axis': 1}\n"
            "    def read(self):\n"
            "        return self.census['leaf_axis']\n"
            "class R:\n"
            "    def __init__(self):\n"
            "        self.census = {}\n"
            "    def read(self):\n"
            "        return self.census['leaf_axis']\n")})
            if r["key"] == "leaf_axis"]
        self.assertEqual(len(rows), 2)
        self.assertTrue(all(r["verdict"] == self.mod.VERDICT_OUTSIDE
                            for r in rows), rows)

    def test_a_nested_class_does_not_lend_its_self(self) -> None:
        """Вложенный класс свой ``self`` не отдаёт (урок ADR-1298 об ОБЛАСТИ).

        Считать его присваивание производителем значило бы ВЫДУМАТЬ ключ.
        """
        row = self.one({"pkg/a.py": (
            "class Outer:\n"
            "    class Inner:\n"
            "        def __init__(self):\n"
            "            self.census = {'leaf_axis': 1}\n"
            "    def read(self):\n"
            "        return self.census['leaf_axis']\n")},
            cls="Outer", key="leaf_axis")
        self.assertEqual(row["verdict"], self.mod.VERDICT_NO_PRODUCER)


class TheSiblingsAreBlindToThisForm(_Scene):
    """«ПО ПОСТРОЕНИЮ» — ЗАМЕР на НАСТОЯЩИХ соседях, а не пересказ.

    Сверка одного утверждения с САМИМ СОБОЙ ничего не доказывает (урок
    ADR-1286): обе двери соседей зовутся здесь по-настоящему, и у них
    спрашивается ОДНА И ТА ЖЕ сцена в двух написаниях — с базой-АТРИБУТОМ и
    с базой-ИМЕНЕМ. Молчат они только на первой.
    """

    _ATTR = ("class R:\n"
             "    def __init__(self):\n"
             "        self.census = {'rows': 1}\n"
             "    def read(self):\n"
             "        return self.census['leaf_axis']\n")
    _NAME = ("def read(census):\n"
             "    return census['leaf_axis']\n")

    def test_the_param_sibling_sees_a_name_base_and_not_an_attribute(self
                                                                     ) -> None:
        sibling = _load(_PARAM_SIBLING, "_paic_sib")
        self.assertEqual(sibling.param_reads(ast.parse(self._ATTR)), [],
                         "сосед по ПАРАМЕТРУ обязан молчать о базе-атрибуте")
        seen = sibling.param_reads(ast.parse(self._NAME))
        self.assertEqual([r["key"] for r in seen], ["leaf_axis"],
                         "а на базе-ИМЕНИ он обязан ответить — иначе сцена "
                         "ничего не различает")

    def test_the_row_sibling_sees_a_name_base_and_not_an_attribute(self
                                                                   ) -> None:
        sibling = _load(_ROW_SIBLING, "_raic_sib")
        attr_two = ("class R:\n"
                    "    def read(self):\n"
                    "        for t in self.rows:\n"
                    "            yield self.t['leaf']['ground']\n")
        name_two = ("def read(rows):\n"
                    "    for t in rows:\n"
                    "        yield t['leaf']['ground']\n")
        self.assertEqual(sibling.axis_reads(ast.parse(attr_two)), [],
                         "сосед по СТРОКЕ обязан молчать о базе-атрибуте")
        seen = sibling.axis_reads(ast.parse(name_two))
        self.assertEqual([r["field"] for r in seen], ["ground"],
                         "а на базе-ИМЕНИ он обязан ответить")

    def test_this_prober_answers_where_both_siblings_are_silent(self) -> None:
        row = self.one({"pkg/a.py": self._ATTR}, key="leaf_axis")
        self.assertEqual(row["verdict"], self.mod.VERDICT_RED)

    def test_this_prober_does_not_annex_the_siblings_form(self) -> None:
        """Поверхность — база-АТРИБУТ, и база-ИМЯ в неё НЕ ВХОДИТ.

        **Сцена РАЗЛИЧАЮЩАЯ, и соседние ею не были.** Ни одна сцена не
        подавала ОБЕ формы разом, поэтому мутация, добавляющая ``ast.Name`` в
        поверхность, не меняла в них НИ ОДНОЙ строки и ВЫЖИЛА при зелёной
        батарее (замер #1492, M33). Захват чужой формы — не безобидное
        расширение: он сложил бы в одно число два населения с РАЗНЫМИ
        производителями, то есть вернул бы ровно ту ошибку, против которой
        семья ADR-1308 и разделена на оси.
        """
        rows = self.rows({"pkg/a.py": (
            "class R:\n"
            "    def __init__(self):\n"
            "        self.census = {'rows': 1}\n"
            "    def read(self, other):\n"
            "        here = self.census['leaf_axis']\n"
            "        there = other['leaf_axis']\n"
            "        return here, there\n")})
        self.assertEqual([r["base"] for r in rows], ["self.census"],
                         "в поверхность попала чужая форма (база-ИМЯ)")


class TheVerdictCodeKeepsItsOutcomesApart(_Scene):
    """Коды возврата: 0 — ЗАМЕР нуля · 1 — предмет/граница · 2 — НЕ ИЗМЕРЕНО."""

    def test_an_empty_surface_is_not_measured_not_clean(self) -> None:
        root = _tree({"pkg/readme.md": "ни одного *.py"})
        census = self.mod.measure(root, [root / "pkg"], "сцена")
        code, why = self.mod.verdict_code(census)
        self.assertEqual(code, 2)
        self.assertEqual(why, self.mod.WHY_EMPTY_SURFACE)

    def test_a_clean_surface_is_a_measured_zero(self) -> None:
        census = self.census({"pkg/a.py": (
            "class R:\n"
            "    def __init__(self):\n"
            "        self.census = {'rows': 1}\n"
            "    def read(self):\n"
            "        return self.census['rows']\n")})
        code, why = self.mod.verdict_code(census)
        self.assertEqual(code, 0, why)
        self.assertIn("ЗАМЕР нуля", why)

    def test_a_subject_is_code_one(self) -> None:
        census = self.census({"pkg/a.py": (
            "class R:\n"
            "    def __init__(self):\n"
            "        self.census = {'rows': 1}\n"
            "    def read(self):\n"
            "        return self.census['leaf_axis']\n")})
        code, why = self.mod.verdict_code(census)
        self.assertEqual(code, 1, why)
        self.assertEqual(why, "предмет НАЗВАН")

    def test_an_unmeasured_remainder_is_code_one_with_a_named_bound(self
                                                                   ) -> None:
        census = self.census({"pkg/a.py": (
            "from elsewhere import build\n"
            "class R:\n"
            "    def __init__(self):\n"
            "        self.census = build()\n"
            "    def read(self):\n"
            "        return self.census['leaf_axis']\n")})
        code, why = self.mod.verdict_code(census)
        self.assertEqual(code, 1, why)
        self.assertIn("верхняя граница названа", why)

    def test_a_row_without_a_verdict_does_not_raise(self) -> None:
        """Прибор про класс ADR-1308 не вправе быть его же членом.

        Строка без поля ``verdict`` обязана дать НАЗВАННОЕ отсутствие, а не
        ``KeyError`` — ровно предмет ADR-1308, от которого вся семья и пошла.
        """
        self.assertEqual(self.mod.verdict_of({}), self.mod.VERDICT_SHAPE)
        self.assertEqual(self.mod.verdict_of({"verdict": 7}),
                         self.mod.VERDICT_SHAPE)
        self.assertEqual(self.mod.verdict_of({"verdict": "clean"}),
                         self.mod.VERDICT_CLEAN)

    def test_an_unparsed_file_is_not_measured(self) -> None:
        census = self.census({"pkg/broken.py": "class R(:\n"})
        code, why = self.mod.verdict_code(census)
        self.assertEqual(code, 2)
        self.assertIn("не разобрано файлов", why)
        self.assertEqual(len(census["unparsed"]), 1)


class TheSurfaceIsAnInputNotAConstant(_Scene):
    """Охват — ВХОД, и умолчание ПЕЧАТАЕТСЯ (урок ADR-1219)."""

    def test_a_named_surface_is_reported_as_named(self) -> None:
        root = _tree({"other/a.py": "class R:\n    pass\n"})
        census = self.mod.measure(root, [root / "other"], "названо входом")
        self.assertEqual(census["surface_source"], "названо входом")

    def test_the_default_surface_is_printed_not_silent(self) -> None:
        root = _tree({"scripts/a.py": "class R:\n    pass\n"})
        census = self.mod.measure(root)
        self.assertIn("умолчание", census["surface_source"])
        for part in self.mod.DEFAULT_SURFACE:
            self.assertIn(part, census["surface_source"])


class TheKnownMemberRefusalIsWired(_Scene):
    """Известный член в НЕ ИЗМЕРЕНО — ОТКАЗ (код 2), а не тихий ноль.

    Двадцать второй урок о приёмке (ADR-1310 п. 4). Сегодня реестр
    ``KNOWN_MEMBERS`` ПУСТ, и это ЗАМЕР: обе половины ADR-1308 лежат на формах
    СОСЕДЕЙ (строка и параметр), а не на атрибуте. Пустой реестр сделал бы
    проводку отказа недостижимой, поэтому она проверяется ПОДМЕНОЙ члена —
    подменяется НАХОДКА, а не поведение двери.
    """

    def _with_member(self, member: dict):
        saved = self.mod.KNOWN_MEMBERS
        self.mod.KNOWN_MEMBERS = (member,)
        self.addCleanup(setattr, self.mod, "KNOWN_MEMBERS", saved)

    def test_a_known_member_fallen_into_unmeasured_refuses(self) -> None:
        self._with_member({"file": "pkg/a.py", "cls": "R",
                           "attr": "self.census", "key": "leaf_axis",
                           "adr": "сцена"})
        census = self.census({"pkg/a.py": (
            "from elsewhere import build\n"
            "class R:\n"
            "    def __init__(self):\n"
            "        self.census = build()\n"
            "    def read(self):\n"
            "        return self.census['leaf_axis']\n")})
        code, why = self.mod.verdict_code(census)
        self.assertEqual(code, 2, why)
        self.assertIn("ИЗВЕСТНЫЙ ЧЛЕН", why)

    def test_a_known_member_in_the_surface_does_not_refuse(self) -> None:
        """ОБРАТНАЯ ПОЛОВИНА: член ИЗМЕРЕН ⇒ отказа нет, вердикт по существу."""
        self._with_member({"file": "pkg/a.py", "cls": "R",
                           "attr": "self.census", "key": "leaf_axis",
                           "adr": "сцена"})
        census = self.census({"pkg/a.py": (
            "class R:\n"
            "    def __init__(self):\n"
            "        self.census = {'rows': 1}\n"
            "    def read(self):\n"
            "        return self.census['leaf_axis']\n")})
        code, why = self.mod.verdict_code(census)
        self.assertEqual(code, 1, why)
        self.assertEqual(why, "предмет НАЗВАН")
        state = self.mod.known_member_state(census)[0]
        self.assertEqual(state["state"], "в поверхности")

    def test_a_known_member_removed_by_a_door_is_told_apart_from_blindness(
            self) -> None:
        """«Починено» и «мерка ослепла» обязаны быть РАЗЛИЧИМЫ."""
        self._with_member({"file": "pkg/a.py", "cls": "R",
                           "attr": "self.census", "key": "leaf_axis",
                           "adr": "сцена"})
        census = self.census({"pkg/a.py": (
            "class R:\n"
            "    def __init__(self):\n"
            "        self.census = {'rows': 1}\n"
            "    def read(self):\n"
            "        return self.census.get('leaf_axis')\n")})
        state = self.mod.known_member_state(census)[0]
        self.assertEqual(state["state"], "снят дверью")
        self.assertEqual(self.mod.verdict_code(census)[0], 0)

    def test_a_known_member_in_an_unparsed_file_refuses(self) -> None:
        self._with_member({"file": "pkg/a.py", "cls": "R",
                           "attr": "self.census", "key": "leaf_axis",
                           "adr": "сцена"})
        census = self.census({"pkg/a.py": "class R(:\n"})
        code, why = self.mod.verdict_code(census)
        self.assertEqual(code, 2, why)
        self.assertIn("ИЗВЕСТНЫЙ ЧЛЕН", why)


class TheDoorsAreImportedNotRecopied(_Scene):
    """Двери разбора — ВВЕЗЁННЫЕ, и «та же ли» отвечает ТОЛЬКО ``is``.

    Сверка имён (``__qualname__``) пережила бы мутанта со своей ``def`` того
    же имени (урок ADR-1239 п. 1).
    """

    def test_the_shared_parse_doors_are_the_siblings_own_objects(self) -> None:
        row_sib = _load(_ROW_SIBLING, "_raic_same")
        param_sib = _load(_PARAM_SIBLING, "_paic_same")
        # Ввоз даёт РАЗНЫЕ объекты модуля, поэтому сверяется путь двери внутри
        # прибора: он обязан указывать на модуль соседа, а не на свою копию.
        self.assertIs(self.mod._string_key, self.mod._rowaxis._string_key)
        self.assertIs(self.mod._dict_keys, self.mod._rowaxis._dict_keys)
        self.assertIs(self.mod.surface_files, self.mod._rowaxis.surface_files)
        self.assertIs(self.mod._is_terminal, self.mod._paramaxis._is_terminal)
        self.assertIs(self.mod.returned_shape,
                      self.mod._paramaxis.returned_shape)
        self.assertIs(self.mod._handler_names,
                      self.mod._paramaxis._handler_names)
        # и у соседей эти имена действительно ЕСТЬ — иначе сверка выше
        # утверждала бы о двери, которой нет
        for name in ("_string_key", "_dict_keys", "surface_files"):
            self.assertTrue(hasattr(row_sib, name), name)
        for name in ("_is_terminal", "returned_shape", "_handler_names"):
            self.assertTrue(hasattr(param_sib, name), name)

    def test_the_prober_defines_no_copy_of_an_imported_door(self) -> None:
        """Своя ``def`` с именем ввезённой двери = разошедшаяся копия."""
        tree = ast.parse(_PROBER.read_text(encoding="utf-8"))
        defined = {n.name for n in ast.walk(tree)
                   if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))}
        for door in ("_string_key", "_dict_keys", "surface_files",
                     "_is_terminal", "returned_shape", "_handler_names",
                     "module_functions", "_rel"):
            self.assertNotIn(door, defined,
                             f"дверь {door} ВВОЗИТСЯ, своей копии быть не должно")


class TheProberReadsAndNothingElse(_Scene):
    """Прибор только ЧИТАЕТ: ни карточек (инв. #14), ни ``data/``, ни risk."""

    def test_the_prober_never_writes(self) -> None:
        tree = ast.parse(_PROBER.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and isinstance(node.func,
                                                         ast.Attribute):
                self.assertNotIn(node.func.attr,
                                 ("write_text", "write_bytes", "unlink",
                                  "mkdir", "rename", "replace", "rmtree"),
                                 f"прибор пишет в строке {node.lineno}")
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
                self.assertNotEqual(node.func.id, "open",
                                    f"прибор открывает файл на запись: "
                                    f"{node.lineno}")


if __name__ == "__main__":  # pragma: no cover - CLI
    unittest.main()

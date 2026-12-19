# -*- coding: utf-8 -*-
"""ЧЕТВЁРТАЯ ОСЬ класса ADR-1308 — приёмка прибора ``call_axis_index_census``.

Каждая проверка ниже есть ПОЛОЖИТЕЛЬНЫЙ КОНТРОЛЬ: она воспроизводит либо
настоящий отказ мерки, либо ОБРАТНУЮ ПОЛОВИНУ той же сцены. Контроль без
обратной половины зеленел бы у двери, которая отвечает ОДНО И ТО ЖЕ всегда, —
а «обратная половина, ничего не увидевшая, половиной не является».

Сцены — одноразовые деревья: живое дерево отвечает на СВОЙ вопрос и меняется
под ногами, а предмет здесь — ПОВЕДЕНИЕ двери, а не сегодняшнее население.

**Сцены РАЗЛИЧАЮЩИЕ.** Урок #1492 (M33) и #1202: мутация, расширяющая
поверхность на чужую форму, не меняет НИ ОДНОЙ строки в сцене, где чужой формы
нет, и ВЫЖИВАЕТ при зелёной батарее. Поэтому сцены захвата подают ВСЕ ЧЕТЫРЕ
формы семьи РАЗОМ, а не по одной.
"""
from __future__ import annotations

import ast
import importlib.util
import pathlib
import tempfile
import unittest

_REPO = pathlib.Path(__file__).resolve().parents[2]
_PROBER = _REPO / "scripts" / "call_axis_index_census.py"
_ROW_SIBLING = _REPO / "scripts" / "row_axis_index_census.py"
_PARAM_SIBLING = _REPO / "scripts" / "param_axis_index_census.py"
_ATTR_SIBLING = _REPO / "scripts" / "attr_axis_index_census.py"


def _load(path: pathlib.Path, name: str):
    """Прибор берётся ИЗ ТОГО ЖЕ дерева, что и батарея (ADR-796)."""
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _tree(files: dict[str, str]) -> pathlib.Path:
    root = pathlib.Path(tempfile.mkdtemp(prefix="caic_"))
    for rel, text in files.items():
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    return root


class _Scene(unittest.TestCase):
    def setUp(self) -> None:
        self.mod = _load(_PROBER, "_caic_1312")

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

    def test_an_absent_key_at_a_module_call_base_is_the_subject(self) -> None:
        row = self.one({"pkg/a.py": (
            "def build():\n"
            "    return {'rows': 1}\n"
            "def read():\n"
            "    return build()['leaf_axis']\n")}, key="leaf_axis")
        self.assertEqual(row["verdict"], self.mod.VERDICT_RED)
        self.assertEqual(row["base"], "build()")
        self.assertEqual(row["scope"], "module")

    def test_a_key_the_callee_does_return_is_clean(self) -> None:
        """ОБРАТНАЯ ПОЛОВИНА: та же сцена, ключ у званого ЕСТЬ."""
        row = self.one({"pkg/a.py": (
            "def build():\n"
            "    return {'leaf_axis': 1}\n"
            "def read():\n"
            "    return build()['leaf_axis']\n")}, key="leaf_axis")
        self.assertEqual(row["verdict"], self.mod.VERDICT_CLEAN)

    def test_an_absent_key_at_a_method_call_base_is_the_subject(self) -> None:
        row = self.one({"pkg/a.py": (
            "class R:\n"
            "    def load(self):\n"
            "        return {'rows': 1}\n"
            "    def read(self):\n"
            "        return self.load()['leaf_axis']\n")}, key="leaf_axis")
        self.assertEqual(row["verdict"], self.mod.VERDICT_RED)
        self.assertEqual(row["base"], "self.load()")
        self.assertEqual(row["scope"], "class")
        self.assertEqual(row["cls"], "R")

    def test_a_method_callee_that_returns_the_key_is_clean(self) -> None:
        """ОБРАТНАЯ ПОЛОВИНА для формы метода."""
        row = self.one({"pkg/a.py": (
            "class R:\n"
            "    def load(self):\n"
            "        return {'leaf_axis': 1}\n"
            "    def read(self):\n"
            "        return self.load()['leaf_axis']\n")}, key="leaf_axis")
        self.assertEqual(row["verdict"], self.mod.VERDICT_CLEAN)


class TheCalleeScopeIsNotOneScope(_Scene):
    """Метод ищется в КЛАССЕ, функция — в МОДУЛЕ, и спутать их нельзя.

    Это НЕ избыточный гейт: спроси у метода область модуля — и производитель
    не найдётся никогда (``no_producer`` вместо вердикта); спроси у функции
    область класса — и найдётся ЧУЖОЙ одноимённый метод. Обе ошибки здесь
    предъявлены РАЗНЫМИ сценами, иначе одна мутация убила бы обе.
    """

    def test_a_module_function_is_not_found_in_the_class_scope(self) -> None:
        """Одно имя, ДВА разных званых: вердикты обязаны РАЗОЙТИСЬ.

        В сцене есть и метод ``load`` (ключ ЕСТЬ), и функция модуля ``load``
        (ключа НЕТ). Мерка, перепутавшая области, назвала бы голый ``load()``
        чистым по методу — то есть выдумала бы производителя.
        """
        rows = self.rows({"pkg/a.py": (
            "def load():\n"
            "    return {'rows': 1}\n"
            "class R:\n"
            "    def load(self):\n"
            "        return {'leaf_axis': 1}\n"
            "    def read_module(self):\n"
            "        return load()['leaf_axis']\n"
            "    def read_method(self):\n"
            "        return self.load()['leaf_axis']\n")})
        got = {r["base"]: r["verdict"] for r in rows}
        self.assertEqual(got["load()"], self.mod.VERDICT_RED,
                         "голый зов обязан судиться функцией МОДУЛЯ")
        self.assertEqual(got["self.load()"], self.mod.VERDICT_CLEAN,
                         "`self.` обязан судиться методом КЛАССА")

    def test_a_method_is_not_found_in_the_module_scope(self) -> None:
        """ОБРАТНАЯ СТОРОНА: метода в модуле нет — и это НЕ находка.

        Мерка, искавшая метод среди функций модуля, объявила бы
        ``no_producer`` там, где производитель ЕСТЬ, — ошибка в сторону НЕ
        ИЗМЕРЕНО, то есть ТИШЕ находки.
        """
        row = self.one({"pkg/a.py": (
            "class R:\n"
            "    def load(self):\n"
            "        return {'rows': 1}\n"
            "    def read(self):\n"
            "        return self.load()['leaf_axis']\n")}, key="leaf_axis")
        self.assertNotEqual(row["verdict"], self.mod.VERDICT_NO_PRODUCER)
        self.assertEqual(row["verdict"], self.mod.VERDICT_RED)
        self.assertIsNotNone(row["producer_line"])

    def test_a_dotted_callee_is_foreign_not_resolved_by_its_tail(self) -> None:
        """Точка перед именем = ЧУЖОЙ объект (урок ADR-1310 о форме зова).

        Сцена РАЗЛИЧАЮЩАЯ: одноимённая функция модуля в ней ЕСТЬ, и мерка,
        берущая у ``ast.Attribute`` одно хвостовое имя, разрешила бы
        ``other.build()`` против СВОЕГО ``build`` и назвала бы строку чистой.
        """
        row = self.one({"pkg/a.py": (
            "import other\n"
            "def build():\n"
            "    return {'leaf_axis': 1}\n"
            "def read():\n"
            "    return other.build()['leaf_axis']\n")}, key="leaf_axis")
        self.assertEqual(row["verdict"], self.mod.VERDICT_FOREIGN)
        self.assertEqual(row["base"], "other.build()")


class TheScopeAnswerIsReportedOutput(_Scene):
    """Ответ ``callee_scope`` — ОТЧЁТНОЕ поле строки, и его никто не проверял.

    **Это ДЫРА СЦЕНЫ, а не эквивалентный мутант, и различил их ЗАМЕР** (цикл
    #1457, мутация M06 «чужой объект объявлен своим»). Мутант, возвращавший у
    базы-атрибута ``"module"`` вместо ``"foreign"``, ПЕРЕЖИЛ всю батарею, и
    первым побуждением было счесть гейт избыточным. Отпечатки на живой
    поверхности (5735 строк) сказали иначе:

    * отпечаток **ВЕРДИКТОВ** совпал (``135a1b86…``) — по вердикту плечо
      ``scope == "foreign"`` в ``_judge`` действительно избыточно, и оно
      СНЯТО;
    * отпечаток **ОБЛАСТИ** РАЗОШЁЛСЯ (``a5701f3d…`` против ``d4174144…``) —
      значит мутация меняет наблюдаемый выход, и лечится она СЦЕНОЙ.

    Эквивалентному мутанту снимают гейт, дыре сцены ставят сцену; выглядят они
    одинаково, и спутать их значит послать починку не туда.
    """

    def test_a_bare_call_is_module_scope(self) -> None:
        row = self.one({"pkg/a.py": (
            "def build():\n"
            "    return {'rows': 1}\n"
            "def read():\n"
            "    return build()['leaf_axis']\n")}, key="leaf_axis")
        self.assertEqual(row["scope"], "module")
        self.assertEqual(row["callee"], "build")

    def test_a_self_call_is_class_scope(self) -> None:
        row = self.one({"pkg/a.py": (
            "class R:\n"
            "    def load(self):\n"
            "        return {'rows': 1}\n"
            "    def read(self):\n"
            "        return self.load()['leaf_axis']\n")}, key="leaf_axis")
        self.assertEqual(row["scope"], "class")
        self.assertEqual(row["callee"], "load")

    def test_a_dotted_call_is_foreign_scope(self) -> None:
        """Плечо, пережившее M06: ЧУЖОЙ объект обязан называться чужим."""
        row = self.one({"pkg/a.py": (
            "import other\n"
            "def read():\n"
            "    return other.build()['leaf_axis']\n")}, key="leaf_axis")
        self.assertEqual(row["scope"], "foreign")
        self.assertIsNone(row["callee"],
                          "`callee_of` у чужого объекта обязан молчать — на "
                          "этом стои́т ЕДИНСТВЕННАЯ дверь рода `foreign`")

    def test_a_deep_self_path_call_is_foreign_scope(self) -> None:
        """``self.a.b()`` — тоже ЧУЖОЙ объект: `self.a` уже не `self`."""
        row = self.one({"pkg/a.py": (
            "class R:\n"
            "    def read(self):\n"
            "        return self.inner.load()['leaf_axis']\n")},
            key="leaf_axis")
        self.assertEqual(row["scope"], "foreign")
        self.assertEqual(row["verdict"], self.mod.VERDICT_FOREIGN)

    def test_all_three_scope_answers_are_distinct(self) -> None:
        """ОДНА сцена, ТРИ формы: иначе мутация, слившая два ответа, выживает.

        Проверки выше по одной не различают слияние ``class``→``module``:
        каждая видит только свою форму. Здесь все три поданы РАЗОМ, и
        утверждается НАБОР ответов.
        """
        rows = self.rows({"pkg/a.py": (
            "import other\n"
            "def build():\n"
            "    return {'rows': 1}\n"
            "class R:\n"
            "    def load(self):\n"
            "        return {'rows': 1}\n"
            "    def read(self):\n"
            "        a = self.load()['k']\n"
            "        b = build()['k']\n"
            "        c = other.build()['k']\n"
            "        return a, b, c\n")})
        self.assertEqual({r["base"]: r["scope"] for r in rows},
                         {"self.load()": "class", "build()": "module",
                          "other.build()": "foreign"})


class ThreeGuardStatesStayThree(_Scene):
    """Защита ПО КЛЮЧУ · СЛАБАЯ · нет — средний род не схлопывается."""

    def test_a_membership_test_naming_the_key_guards(self) -> None:
        row = self.one({"pkg/a.py": (
            "def build():\n"
            "    return {'rows': 1}\n"
            "def read():\n"
            "    if 'leaf_axis' in build():\n"
            "        return build()['leaf_axis']\n")}, key="leaf_axis",
            guard="key")
        self.assertEqual(row["verdict"], self.mod.VERDICT_GUARDED)

    def test_a_condition_naming_only_the_call_is_weak_not_guarded(self) -> None:
        row = self.one({"pkg/a.py": (
            "def build():\n"
            "    return {'rows': 1}\n"
            "def read():\n"
            "    if build():\n"
            "        return build()['leaf_axis']\n")}, key="leaf_axis")
        self.assertEqual(row["guard"], self.mod.GUARD_WEAK)
        self.assertEqual(row["verdict"], self.mod.VERDICT_GUARD_WEAK)

    def test_a_weak_guard_does_not_hide_a_clean_row(self) -> None:
        """ОБРАТНАЯ ПОЛОВИНА: слабая защита при ПРИСУТСТВУЮЩЕМ ключе — чисто.

        Без неё дверь, объявляющая ``guard_weak`` всегда, прошла бы проверку
        выше и погасила бы весь род «чисто».
        """
        row = self.one({"pkg/a.py": (
            "def build():\n"
            "    return {'leaf_axis': 1}\n"
            "def read():\n"
            "    if build():\n"
            "        return build()['leaf_axis']\n")}, key="leaf_axis")
        self.assertEqual(row["guard"], self.mod.GUARD_WEAK)
        self.assertEqual(row["verdict"], self.mod.VERDICT_CLEAN)

    def test_a_membership_test_about_another_call_guards_nothing(self) -> None:
        row = self.one({"pkg/a.py": (
            "def build():\n"
            "    return {'rows': 1}\n"
            "def other():\n"
            "    return {'rows': 1}\n"
            "def read():\n"
            "    if 'leaf_axis' in other():\n"
            "        return build()['leaf_axis']\n")}, key="leaf_axis",
            base="build()")
        self.assertEqual(row["guard"], self.mod.GUARD_NONE)
        self.assertEqual(row["verdict"], self.mod.VERDICT_RED)

    def test_a_membership_test_about_another_key_is_weak_not_guarded(self
                                                                     ) -> None:
        """Тот же зов, ДРУГОЙ ключ: это верхняя граница, а не защита."""
        row = self.one({"pkg/a.py": (
            "def build():\n"
            "    return {'rows': 1}\n"
            "def read():\n"
            "    if 'rows' in build():\n"
            "        return build()['leaf_axis']\n")}, key="leaf_axis")
        self.assertEqual(row["guard"], self.mod.GUARD_WEAK)

    def test_a_get_with_the_key_guards(self) -> None:
        row = self.one({"pkg/a.py": (
            "def build():\n"
            "    return {'rows': 1}\n"
            "def read():\n"
            "    if build().get('leaf_axis'):\n"
            "        return build()['leaf_axis']\n")}, key="leaf_axis")
        self.assertEqual(row["guard"], self.mod.GUARD_KEY)

    def test_a_get_with_another_key_does_not_guard(self) -> None:
        """ОБРАТНАЯ ПОЛОВИНА к ``.get``: ключ ДРУГОЙ ⇒ защиты по ключу нет."""
        row = self.one({"pkg/a.py": (
            "def build():\n"
            "    return {'rows': 1}\n"
            "def read():\n"
            "    if build().get('rows'):\n"
            "        return build()['leaf_axis']\n")}, key="leaf_axis")
        self.assertNotEqual(row["guard"], self.mod.GUARD_KEY)
        self.assertEqual(row["guard"], self.mod.GUARD_WEAK)

    def test_a_caught_key_error_guards(self) -> None:
        row = self.one({"pkg/a.py": (
            "def build():\n"
            "    return {'rows': 1}\n"
            "def read():\n"
            "    try:\n"
            "        return build()['leaf_axis']\n"
            "    except KeyError:\n"
            "        return None\n")}, key="leaf_axis")
        self.assertEqual(row["guard"], self.mod.GUARD_KEY)
        self.assertEqual(row["verdict"], self.mod.VERDICT_GUARDED)

    def test_a_caught_value_error_guards_nothing(self) -> None:
        """ОБРАТНАЯ ПОЛОВИНА: ловят НЕ тот род ⇒ падение возможно."""
        row = self.one({"pkg/a.py": (
            "def build():\n"
            "    return {'rows': 1}\n"
            "def read():\n"
            "    try:\n"
            "        return build()['leaf_axis']\n"
            "    except ValueError:\n"
            "        return None\n")}, key="leaf_axis")
        self.assertEqual(row["guard"], self.mod.GUARD_NONE)
        self.assertEqual(row["verdict"], self.mod.VERDICT_RED)

    def test_a_read_in_the_handler_is_not_guarded_by_its_own_try(self) -> None:
        """Чтение В ОБРАБОТЧИКЕ объемлющим ``try`` НЕ защищено."""
        row = self.one({"pkg/a.py": (
            "def build():\n"
            "    return {'rows': 1}\n"
            "def read():\n"
            "    try:\n"
            "        return 1\n"
            "    except KeyError:\n"
            "        return build()['leaf_axis']\n")}, key="leaf_axis")
        self.assertEqual(row["guard"], self.mod.GUARD_NONE)

    def test_an_early_exit_guard_protects_the_rest_of_the_block(self) -> None:
        row = self.one({"pkg/a.py": (
            "def build():\n"
            "    return {'rows': 1}\n"
            "def read():\n"
            "    if 'leaf_axis' not in build():\n"
            "        return None\n"
            "    return build()['leaf_axis']\n")}, key="leaf_axis")
        self.assertEqual(row["guard"], self.mod.GUARD_KEY)

    def test_a_non_terminal_if_does_not_guard_the_rest(self) -> None:
        """ОБРАТНАЯ ПОЛОВИНА: ветка НЕ завершает ⇒ ниже защиты нет."""
        row = self.one({"pkg/a.py": (
            "def build():\n"
            "    return {'rows': 1}\n"
            "def read():\n"
            "    if 'leaf_axis' not in build():\n"
            "        pass\n"
            "    return build()['leaf_axis']\n")}, key="leaf_axis")
        self.assertEqual(row["guard"], self.mod.GUARD_NONE)

    def test_short_circuit_and_guards(self) -> None:
        row = self.one({"pkg/a.py": (
            "def build():\n"
            "    return {'rows': 1}\n"
            "def read():\n"
            "    return 'leaf_axis' in build() and build()['leaf_axis']\n")},
            key="leaf_axis")
        self.assertEqual(row["guard"], self.mod.GUARD_KEY)

    def test_a_read_in_the_else_branch_is_not_guarded_by_the_if_test(self
                                                                      ) -> None:
        """ДЫРА СЦЕНЫ, найденная мутацией M20 (цикл #1457).

        Ни одна сцена не читала в ветке ``else``, поэтому мутант, отдававший
        ветке ``else`` УСЛОВИЕ ветки ``if``, не менял ни одной строки и
        ВЫЖИЛ при зелёной батарее. Ошибка его не косметическая: в ``else``
        условие ЛОЖНО, то есть ключа как раз НЕТ, и «защищено» здесь значит
        ровно наоборот.
        """
        row = self.one({"pkg/a.py": (
            "def build():\n"
            "    return {'rows': 1}\n"
            "def read():\n"
            "    if 'leaf_axis' in build():\n"
            "        pass\n"
            "    else:\n"
            "        return build()['leaf_axis']\n")}, key="leaf_axis")
        self.assertEqual(row["guard"], self.mod.GUARD_NONE)
        self.assertEqual(row["verdict"], self.mod.VERDICT_RED)

    def test_a_read_in_the_if_branch_is_guarded_by_its_test(self) -> None:
        """ОБРАТНАЯ ПОЛОВИНА: в ветке ``if`` то же условие ЗАЩИЩАЕТ."""
        row = self.one({"pkg/a.py": (
            "def build():\n"
            "    return {'rows': 1}\n"
            "def read():\n"
            "    if 'leaf_axis' in build():\n"
            "        return build()['leaf_axis']\n"
            "    return None\n")}, key="leaf_axis")
        self.assertEqual(row["guard"], self.mod.GUARD_KEY)

    def test_short_circuit_or_guards_nothing(self) -> None:
        """ОБРАТНАЯ ПОЛОВИНА: ``or`` защитой не считается — ошибка в сторону
        НАХОДКИ, и она названа."""
        row = self.one({"pkg/a.py": (
            "def build():\n"
            "    return {'rows': 1}\n"
            "def read():\n"
            "    return 'leaf_axis' in build() or build()['leaf_axis']\n")},
            key="leaf_axis")
        self.assertEqual(row["guard"], self.mod.GUARD_NONE)


class TheShapeIsOneHopAndItsLimitIsNamed(_Scene):
    """ОДИН ХОП у ``return`` званого — ровно как у трёх соседей."""

    def test_a_returned_literal_resolves(self) -> None:
        row = self.one({"pkg/a.py": (
            "def build():\n"
            "    out = {'rows': 1}\n"
            "    out['extra'] = 2\n"
            "    return out\n"
            "def read():\n"
            "    return build()['extra']\n")}, key="extra")
        self.assertEqual(row["verdict"], self.mod.VERDICT_CLEAN,
                         "ключ, дописанный В ЗВАНОМ, присутствует")

    def test_a_callee_returning_another_call_is_unresolved_not_empty(self
                                                                     ) -> None:
        row = self.one({"pkg/a.py": (
            "from elsewhere import deeper\n"
            "def build():\n"
            "    return deeper()\n"
            "def read():\n"
            "    return build()['leaf_axis']\n")}, key="leaf_axis")
        self.assertEqual(row["verdict"], self.mod.VERDICT_SHAPE)

    def test_one_unresolved_return_poisons_the_union(self) -> None:
        """Словарь в одной ветке и не словарь в другой = НЕ РАЗОБРАНО."""
        row = self.one({"pkg/a.py": (
            "def build(flag):\n"
            "    if flag:\n"
            "        return {'leaf_axis': 1}\n"
            "    return flag\n"
            "def read():\n"
            "    return build(1)['leaf_axis']\n")}, key="leaf_axis")
        self.assertEqual(row["verdict"], self.mod.VERDICT_SHAPE)

    def test_two_returns_of_literals_unite(self) -> None:
        """ОБРАТНАЯ ПОЛОВИНА: ОБА ``return`` — словари ⇒ разбирается."""
        row = self.one({"pkg/a.py": (
            "def build(flag):\n"
            "    if flag:\n"
            "        return {'leaf_axis': 1}\n"
            "    return {'rows': 2}\n"
            "def read():\n"
            "    return build(1)['leaf_axis']\n")}, key="leaf_axis")
        self.assertEqual(row["verdict"], self.mod.VERDICT_CLEAN)

    def test_an_imported_bare_name_has_no_producer_here(self) -> None:
        row = self.one({"pkg/a.py": (
            "from elsewhere import build\n"
            "def read():\n"
            "    return build()['leaf_axis']\n")}, key="leaf_axis")
        self.assertEqual(row["verdict"], self.mod.VERDICT_NO_PRODUCER)

    def test_a_callee_in_a_base_class_has_no_producer_here(self) -> None:
        """Званый из БАЗОВОГО класса: «не нашёл» ≠ «нет ключа»."""
        row = self.one({"pkg/a.py": (
            "from elsewhere import Base\n"
            "class R(Base):\n"
            "    def read(self):\n"
            "        return self.load()['leaf_axis']\n")}, key="leaf_axis")
        self.assertEqual(row["verdict"], self.mod.VERDICT_NO_PRODUCER)


class TheBoundariesAreNamedNotZero(_Scene):
    """Каждый предел — СВОЙ род с причиной, а не ноль (инв. #17)."""

    def test_a_call_of_a_call_has_no_address(self) -> None:
        row = self.one({"pkg/a.py": (
            "def read(factory):\n"
            "    return factory()()['leaf_axis']\n")}, key="leaf_axis")
        self.assertEqual(row["verdict"], self.mod.VERDICT_UNKNOWN_CALL)
        self.assertIsNone(row["base"])

    def test_a_plain_call_does_have_an_address(self) -> None:
        """ОБРАТНАЯ ПОЛОВИНА: у голого зова адрес ЕСТЬ."""
        row = self.one({"pkg/a.py": (
            "def build():\n"
            "    return {'rows': 1}\n"
            "def read():\n"
            "    return build()['leaf_axis']\n")}, key="leaf_axis")
        self.assertEqual(row["base"], "build()")

    def test_a_self_call_outside_any_class_is_named_not_measured(self) -> None:
        row = self.one({"pkg/a.py": (
            "def read(self):\n"
            "    return self.load()['leaf_axis']\n")}, key="leaf_axis")
        self.assertEqual(row["verdict"], self.mod.VERDICT_OUTSIDE)

    def test_two_classes_of_one_name_make_the_scope_ambiguous(self) -> None:
        """Одноимённых классов два ⇒ область неоднозначна, выдумывать нельзя."""
        row = self.one({"pkg/a.py": (
            "class R:\n"
            "    def load(self):\n"
            "        return {'leaf_axis': 1}\n"
            "class R:\n"
            "    def read(self):\n"
            "        return self.load()['leaf_axis']\n")}, key="leaf_axis")
        self.assertEqual(row["verdict"], self.mod.VERDICT_OUTSIDE)

    def test_an_ambiguous_scope_does_not_fall_back_to_some_other_class(self
                                                                        ) -> None:
        """ДЫРА СЦЕНЫ, найденная мутацией M29 (цикл #1457).

        Прежняя сцена держала ТОЛЬКО одноимённые классы, поэтому словарь
        областей выходил ПУСТЫМ, и мутант «взять любой класс, если своего не
        нашлось» возвращал из пустого словаря то же ``None``: вердикт
        совпадал ПО СОВПАДЕНИЮ, и мутация ВЫЖИЛА. Здесь рядом стои́т ТРЕТИЙ
        класс, у которого званый ЕСТЬ и ключ он кладёт, — подстановка чужой
        области назвала бы строку чистой, то есть ВЫДУМАЛА бы производителя.
        """
        row = self.one({"pkg/a.py": (
            "class Other:\n"
            "    def load(self):\n"
            "        return {'leaf_axis': 1}\n"
            "class R:\n"
            "    def load(self):\n"
            "        return {'leaf_axis': 1}\n"
            "class R:\n"
            "    def read(self):\n"
            "        return self.load()['leaf_axis']\n")}, key="leaf_axis")
        self.assertEqual(row["verdict"], self.mod.VERDICT_OUTSIDE)

    def test_a_single_class_of_that_name_resolves_normally(self) -> None:
        """ОБРАТНАЯ ПОЛОВИНА: один класс этого имени ⇒ область разрешается."""
        row = self.one({"pkg/a.py": (
            "class Other:\n"
            "    def load(self):\n"
            "        return {'rows': 1}\n"
            "class R:\n"
            "    def load(self):\n"
            "        return {'leaf_axis': 1}\n"
            "    def read(self):\n"
            "        return self.load()['leaf_axis']\n")}, key="leaf_axis",
            cls="R")
        self.assertEqual(row["verdict"], self.mod.VERDICT_CLEAN)

    def test_two_module_functions_of_one_name_make_the_callee_ambiguous(self
                                                                         ) -> None:
        """ДЫРА СЦЕНЫ, найденная мутацией M30 (цикл #1457).

        Ни одна сцена не держала ДВУХ одноимённых функций модуля, поэтому
        мутант, снявший отсев одноимённых, не менял НИ ОДНОЙ строки и ВЫЖИЛ.
        Вред его в том, что побеждает ПОСЛЕДНЕЕ определение: вердикт
        становится ответом о функции, которой зов мог и не иметь в виду, —
        то есть производитель ВЫДУМАН, а не найден.
        """
        row = self.one({"pkg/a.py": (
            "def build():\n"
            "    return {'leaf_axis': 1}\n"
            "def build():\n"
            "    return {'rows': 1}\n"
            "def read():\n"
            "    return build()['leaf_axis']\n")}, key="leaf_axis")
        self.assertEqual(row["verdict"], self.mod.VERDICT_NO_PRODUCER)

    def test_a_single_module_function_of_that_name_resolves(self) -> None:
        """ОБРАТНАЯ ПОЛОВИНА: одно определение ⇒ званый разрешается."""
        row = self.one({"pkg/a.py": (
            "def other():\n"
            "    return {'rows': 1}\n"
            "def build():\n"
            "    return {'leaf_axis': 1}\n"
            "def read():\n"
            "    return build()['leaf_axis']\n")}, key="leaf_axis")
        self.assertEqual(row["verdict"], self.mod.VERDICT_CLEAN)

    def test_a_nested_function_is_not_a_module_function(self) -> None:
        """Функция ВНУТРИ функции адресом модуля не является.

        `module_function_nodes` обходит ТОЛЬКО верхний уровень
        (`ast.iter_child_nodes`), и это не придирка: вложенная `build`
        видна лишь в своей области, а засчитать её значило бы ответить о
        чужом званом.
        """
        row = self.one({"pkg/a.py": (
            "def outer():\n"
            "    def build():\n"
            "        return {'leaf_axis': 1}\n"
            "    return build\n"
            "def read():\n"
            "    return build()['leaf_axis']\n")}, key="leaf_axis")
        self.assertEqual(row["verdict"], self.mod.VERDICT_NO_PRODUCER)

    def test_a_nested_class_does_not_lend_its_callee(self) -> None:
        """Вложенный класс свой ``self`` не отдаёт (урок ADR-1298).

        Сцена РАЗЛИЧАЮЩАЯ: ключ есть ТОЛЬКО у метода вложенного класса.
        Мерка, заходящая внутрь, назвала бы строку чистой — то есть ВЫДУМАЛА
        бы производителя.
        """
        row = self.one({"pkg/a.py": (
            "class R:\n"
            "    class Inner:\n"
            "        def load(self):\n"
            "            return {'leaf_axis': 1}\n"
            "    def read(self):\n"
            "        return self.load()['leaf_axis']\n")}, key="leaf_axis",
            cls="R")
        self.assertEqual(row["verdict"], self.mod.VERDICT_NO_PRODUCER)

    def test_a_method_of_the_outer_class_is_a_producer(self) -> None:
        """ОБРАТНАЯ ПОЛОВИНА: метод СВОЕГО класса производителем ЯВЛЯЕТСЯ."""
        row = self.one({"pkg/a.py": (
            "class R:\n"
            "    class Inner:\n"
            "        pass\n"
            "    def load(self):\n"
            "        return {'leaf_axis': 1}\n"
            "    def read(self):\n"
            "        return self.load()['leaf_axis']\n")}, key="leaf_axis",
            cls="R")
        self.assertEqual(row["verdict"], self.mod.VERDICT_CLEAN)

    def test_a_non_literal_index_is_not_a_candidate(self) -> None:
        """Индекс не строковый литерал ⇒ формы нет вовсе."""
        self.assertEqual(self.rows({"pkg/a.py": (
            "def build():\n"
            "    return {'rows': 1}\n"
            "def read(k):\n"
            "    return build()[k]\n")}), [])

    def test_a_store_context_is_not_a_read(self) -> None:
        """``build()['k'] = …`` — запись, а не чтение вердикта."""
        self.assertEqual(self.rows({"pkg/a.py": (
            "def build():\n"
            "    return {'rows': 1}\n"
            "def read():\n"
            "    build()['leaf_axis'] = 1\n")}), [])


class TheFourSiblingsSeeFourDifferentForms(_Scene):
    """«НЕ СУДИТ НИ ОДИН» — ЗАМЕР на НАСТОЯЩИХ дверях, а не пересказ заказа.

    Сверка утверждения с САМИМ СОБОЙ ничего не доказывает (урок ADR-1286):
    три двери соседей зовутся здесь по-настоящему, и каждой подаётся ОДНА
    сцена в ЧЕТЫРЁХ написаниях. Нули на базе-ЗОВЕ и есть «по построению»;
    единицы по диагонали — обратная половина, без которой «молчат все» было
    бы неотличимо от «двери сломаны».
    """

    _CALL = ("class R:\n"
             "    def load(self):\n"
             "        return {'rows': 1}\n"
             "    def read(self):\n"
             "        return self.load()['leaf_axis']\n")
    _NAME = ("def read(census):\n"
             "    return census['leaf_axis']\n")
    _ATTR = ("class R:\n"
             "    def __init__(self):\n"
             "        self.census = {'rows': 1}\n"
             "    def read(self):\n"
             "        return self.census['leaf_axis']\n")
    _ROW = ("def read(third):\n"
            "    for t in third:\n"
            "        yield t['leaf']['ground']\n")

    def test_the_param_sibling_is_blind_to_a_call_base(self) -> None:
        sibling = _load(_PARAM_SIBLING, "_paic_sib")
        self.assertEqual(sibling.param_reads(ast.parse(self._CALL)), [],
                         "сосед по ПАРАМЕТРУ обязан молчать о базе-зове")
        seen = sibling.param_reads(ast.parse(self._NAME))
        self.assertEqual([r["key"] for r in seen], ["leaf_axis"],
                         "а на СВОЕЙ форме он обязан ответить — иначе сцена "
                         "не различает молчание от поломки")

    def test_the_row_sibling_is_blind_to_a_call_base(self) -> None:
        sibling = _load(_ROW_SIBLING, "_raic_sib")
        self.assertEqual(sibling.axis_reads(ast.parse(self._CALL)), [],
                         "сосед по СТРОКЕ обязан молчать о базе-зове")
        seen = sibling.axis_reads(ast.parse(self._ROW))
        self.assertEqual([r["field"] for r in seen], ["ground"],
                         "а на СВОЕЙ форме он обязан ответить")

    def test_the_attr_sibling_is_blind_to_a_call_base(self) -> None:
        sibling = _load(_ATTR_SIBLING, "_aaic_sib")
        self.assertEqual(sibling.attr_reads(ast.parse(self._CALL)), [],
                         "сосед по АТРИБУТУ обязан молчать о базе-зове")
        seen = sibling.attr_reads(ast.parse(self._ATTR))
        self.assertEqual([r["key"] for r in seen], ["leaf_axis"],
                         "а на СВОЕЙ форме он обязан ответить")

    def test_this_prober_answers_where_all_three_are_silent(self) -> None:
        row = self.one({"pkg/a.py": self._CALL}, key="leaf_axis")
        self.assertEqual(row["verdict"], self.mod.VERDICT_RED)

    def test_this_prober_does_not_annex_the_siblings_forms(self) -> None:
        """Поверхность — база-ЗОВ, и три чужие формы в неё НЕ ВХОДЯТ.

        **Сцена РАЗЛИЧАЮЩАЯ, и это несущая её половина** (урок #1492 M33 и
        #1202): все четыре формы поданы РАЗОМ. Подай одну — и мутация,
        расширяющая поверхность на ``ast.Name`` или ``ast.Attribute``, не
        изменила бы НИ ОДНОЙ строки и ВЫЖИЛА бы при зелёной батарее. Захват
        чужой формы не безобиден: он сложил бы в одно число населения с
        РАЗНЫМИ производителями, то есть вернул бы ту самую ошибку, против
        которой семья ADR-1308 и разделена на оси.
        """
        rows = self.rows({"pkg/a.py": (
            "class R:\n"
            "    def __init__(self):\n"
            "        self.census = {'rows': 1}\n"
            "    def load(self):\n"
            "        return {'rows': 1}\n"
            "    def read(self, census, third):\n"
            "        a = self.load()['leaf_axis']\n"
            "        b = census['leaf_axis']\n"
            "        c = self.census['leaf_axis']\n"
            "        for t in third:\n"
            "            d = t['leaf']['ground']\n"
            "        return a, b, c, d\n")})
        self.assertEqual([r["base"] for r in rows], ["self.load()"],
                         "в поверхность попала ЧУЖАЯ форма семьи")


class TheVerdictCodeKeepsItsOutcomesApart(_Scene):
    """Коды возврата: 0 — ЗАМЕР нуля · 1 — предмет/граница · 2 — НЕ ИЗМЕРЕНО."""

    def test_an_empty_surface_is_not_measured_not_clean(self) -> None:
        root = _tree({"pkg/readme.md": "ни одного *.py"})
        census = self.mod.measure(root, [root / "pkg"], "сцена")
        code, why = self.mod.verdict_code(census)
        self.assertEqual(code, 2, why)
        self.assertEqual(why, self.mod.WHY_EMPTY_SURFACE)

    def test_a_clean_surface_is_a_measured_zero(self) -> None:
        census = self.census({"pkg/a.py": (
            "def build():\n"
            "    return {'leaf_axis': 1}\n"
            "def read():\n"
            "    return build()['leaf_axis']\n")})
        code, why = self.mod.verdict_code(census)
        self.assertEqual(code, 0, why)
        self.assertIn("ЗАМЕР нуля", why)

    def test_a_subject_is_code_one(self) -> None:
        census = self.census({"pkg/a.py": (
            "def build():\n"
            "    return {'rows': 1}\n"
            "def read():\n"
            "    return build()['leaf_axis']\n")})
        code, why = self.mod.verdict_code(census)
        self.assertEqual(code, 1, why)
        self.assertEqual(why, "предмет НАЗВАН")

    def test_an_unmeasured_remainder_is_code_one_with_a_named_bound(self
                                                                    ) -> None:
        census = self.census({"pkg/a.py": (
            "import other\n"
            "def read():\n"
            "    return other.build()['leaf_axis']\n")})
        code, why = self.mod.verdict_code(census)
        self.assertEqual(code, 1, why)
        self.assertIn("верхняя граница", why)
        line = [l for l in self.mod.report(census) if "ВИЛКА" in l][0]
        self.assertIn("0 … 1", line, "вилка обязана назвать ОБА конца")

    def test_a_weak_candidate_is_code_one_and_not_a_subject(self) -> None:
        census = self.census({"pkg/a.py": (
            "def build():\n"
            "    return {'rows': 1}\n"
            "def read():\n"
            "    if build():\n"
            "        return build()['leaf_axis']\n")})
        code, why = self.mod.verdict_code(census)
        self.assertEqual(code, 1, why)
        self.assertIn("СЛАБОЙ", why)

    def test_a_row_without_a_verdict_does_not_raise(self) -> None:
        """Прибор про этот класс не вправе быть его же членом (ADR-1308).

        Ровно этим падением класс и открылся: читатель доставал вердикт
        индексом, и строка без него роняла отчёт ЦЕЛИКОМ.
        """
        census = {"files_seen": 1, "files_parsed": 1, "unparsed": [],
                  "rows": [{"file": "a.py", "line": 1, "cls": "", "func": "",
                            "base": "build()", "key": "k",
                            "producer_line": None}]}
        self.assertEqual(self.mod.verdict_of(census["rows"][0]),
                         self.mod.VERDICT_SHAPE)
        self.assertEqual(self.mod.verdict_code(census)[0], 1)
        self.assertTrue(self.mod.report(census))

    def test_a_row_whose_verdict_is_not_a_string_is_absence(self) -> None:
        """Мусор в поле есть ОТСУТСТВИЕ, а не вердикт."""
        self.assertEqual(self.mod.verdict_of({"verdict": {"ground": 1}}),
                         self.mod.VERDICT_SHAPE)

    def test_a_present_verdict_is_returned_unchanged(self) -> None:
        """ОБРАТНАЯ ПОЛОВИНА: без неё дверь, всегда отвечающая «нет вердикта»,
        прошла бы обе проверки выше и ось замолчала бы о дереве целиком."""
        self.assertEqual(self.mod.verdict_of({"verdict": self.mod.VERDICT_RED}),
                         self.mod.VERDICT_RED)

    def test_an_unparsed_file_is_not_measured(self) -> None:
        census = self.census({"pkg/a.py": "def read(:\n"})
        code, why = self.mod.verdict_code(census)
        self.assertEqual(code, 2, why)
        self.assertIn("не разобрано", why)

    def test_a_subject_outranks_an_unparsed_file(self) -> None:
        """Предмет НАЗВАН даже рядом с неразобранным файлом: иначе находка
        утонула бы в «не измерено»."""
        census = self.census({
            "pkg/a.py": ("def build():\n"
                         "    return {'rows': 1}\n"
                         "def read():\n"
                         "    return build()['leaf_axis']\n"),
            "pkg/b.py": "def read(:\n"})
        self.assertEqual(self.mod.verdict_code(census)[0], 1)


class TheSurfaceIsAnInputNotAConstant(_Scene):
    """Охват — ВХОД, умолчание ПЕЧАТАЕТСЯ (урок ADR-1219)."""

    def test_a_named_surface_is_reported_as_named(self) -> None:
        census = self.census({"pkg/a.py": "x = 1\n"})
        self.assertEqual(census["surface_source"], "сцена")
        self.assertIn("сцена", self.mod.report(census)[0])

    def test_the_default_surface_is_printed_not_silent(self) -> None:
        root = _tree({"scripts/a.py": "x = 1\n"})
        census = self.mod.measure(root)
        self.assertIn("умолчание", census["surface_source"])
        for part in self.mod.DEFAULT_SURFACE:
            self.assertIn(part, census["surface_source"])

    def test_several_surface_roots_are_all_walked(self) -> None:
        root = _tree({"one/a.py": ("def build():\n"
                                   "    return {'rows': 1}\n"
                                   "def read():\n"
                                   "    return build()['k1']\n"),
                      "two/b.py": ("def build():\n"
                                   "    return {'rows': 1}\n"
                                   "def read():\n"
                                   "    return build()['k2']\n")})
        census = self.mod.measure(root, [root / "one", root / "two"], "две")
        self.assertEqual(sorted(r["key"] for r in census["rows"]),
                         ["k1", "k2"])


class TheKnownMemberRefusalIsWired(_Scene):
    """Известный член в НЕ ИЗМЕРЕНО — ОТКАЗ (код 2), а не тихий ноль.

    Двадцать второй урок о приёмке (ADR-1310 п. 4). Сегодня ``KNOWN_MEMBERS``
    ПУСТ, и это ЗАМЕР цикла #1457: предмет этой оси на живом дереве равен
    НУЛЮ, то есть называть поимённо нечего. Пустой реестр сделал бы проводку
    отказа недостижимой, поэтому она проверяется ПОДМЕНОЙ ЧЛЕНА — подменяется
    НАХОДКА, а не поведение двери.
    """

    def _with_member(self, member: dict):
        saved = self.mod.KNOWN_MEMBERS
        self.mod.KNOWN_MEMBERS = (member,)
        self.addCleanup(setattr, self.mod, "KNOWN_MEMBERS", saved)

    _MEMBER = {"file": "pkg/a.py", "base": "build()", "key": "leaf_axis",
               "adr": "сцена"}

    def test_a_known_member_fallen_into_unmeasured_refuses(self) -> None:
        self._with_member(dict(self._MEMBER))
        census = self.census({"pkg/a.py": (
            "from elsewhere import build\n"
            "def read():\n"
            "    return build()['leaf_axis']\n")})
        code, why = self.mod.verdict_code(census)
        self.assertEqual(code, 2, why)
        self.assertIn("ИЗВЕСТНЫЙ ЧЛЕН", why)

    def test_a_known_member_in_the_surface_does_not_refuse(self) -> None:
        """ОБРАТНАЯ ПОЛОВИНА: член ИЗМЕРЕН ⇒ отказа нет, вердикт по существу."""
        self._with_member(dict(self._MEMBER))
        census = self.census({"pkg/a.py": (
            "def build():\n"
            "    return {'rows': 1}\n"
            "def read():\n"
            "    return build()['leaf_axis']\n")})
        code, why = self.mod.verdict_code(census)
        self.assertEqual(code, 1, why)
        self.assertEqual(why, "предмет НАЗВАН")
        self.assertEqual(self.mod.known_member_state(census)[0]["state"],
                         "в поверхности")

    def test_a_known_member_removed_by_a_door_is_told_apart_from_blindness(
            self) -> None:
        """«Починено» и «мерка ослепла» обязаны быть РАЗЛИЧИМЫ."""
        self._with_member(dict(self._MEMBER))
        census = self.census({"pkg/a.py": (
            "def build():\n"
            "    return {'rows': 1}\n"
            "def read():\n"
            "    return build().get('leaf_axis')\n")})
        self.assertEqual(self.mod.known_member_state(census)[0]["state"],
                         "снят дверью")
        self.assertEqual(self.mod.verdict_code(census)[0], 0)

    def test_a_known_member_in_an_unparsed_file_refuses(self) -> None:
        self._with_member(dict(self._MEMBER))
        census = self.census({"pkg/a.py": "def read(:\n"})
        code, why = self.mod.verdict_code(census)
        self.assertEqual(code, 2, why)
        self.assertIn("ИЗВЕСТНЫЙ ЧЛЕН", why)

    def test_the_registry_is_empty_today_and_that_is_a_measurement(self
                                                                   ) -> None:
        """Пустой реестр — ЗАМЕР, и он назван вслух, а не умолчан."""
        self.assertEqual(self.mod.KNOWN_MEMBERS, ())


class TheDoorsAreImportedNotRecopied(_Scene):
    """Двери разбора — ВВЕЗЁННЫЕ, и «та же ли» отвечает ТОЛЬКО ``is``.

    Сверка имён (``__qualname__``/``__module__``) пережила бы мутанта со
    своей ``def`` того же имени (урок ADR-1239 п. 1), а сверка с НАШЕЙ копией
    канона краснела бы на ВЕРНОМ коде: два независимых ввоза одного файла
    дают РАЗНЫЕ объекты.
    """

    def test_the_shared_parse_doors_are_the_siblings_own_objects(self) -> None:
        self.assertIs(self.mod._string_key, self.mod._rowaxis._string_key)
        self.assertIs(self.mod.surface_files, self.mod._rowaxis.surface_files)
        self.assertIs(self.mod._rel, self.mod._rowaxis._rel)
        self.assertIs(self.mod._is_terminal, self.mod._paramaxis._is_terminal)
        self.assertIs(self.mod.returned_shape,
                      self.mod._paramaxis.returned_shape)
        self.assertIs(self.mod.callee_of, self.mod._paramaxis.callee_of)
        self.assertIs(self.mod._handler_names,
                      self.mod._paramaxis._handler_names)
        self.assertIs(self.mod._KEY_CATCHES, self.mod._paramaxis._KEY_CATCHES)
        self.assertIs(self.mod.attr_path, self.mod._attraxis.attr_path)
        self.assertIs(self.mod.class_scopes, self.mod._attraxis.class_scopes)
        self.assertIs(self.mod._class_body_nodes,
                      self.mod._attraxis._class_body_nodes)

    def test_the_siblings_really_carry_those_names(self) -> None:
        """Обратная половина: иначе сверка выше утверждала бы о двери,
        которой у соседа НЕТ вовсе."""
        row_sib = _load(_ROW_SIBLING, "_raic_same")
        param_sib = _load(_PARAM_SIBLING, "_paic_same")
        attr_sib = _load(_ATTR_SIBLING, "_aaic_same")
        for name in ("_string_key", "surface_files", "_rel"):
            self.assertTrue(hasattr(row_sib, name), name)
        for name in ("_is_terminal", "returned_shape", "callee_of",
                     "_handler_names", "_KEY_CATCHES"):
            self.assertTrue(hasattr(param_sib, name), name)
        for name in ("attr_path", "class_scopes", "_class_body_nodes"):
            self.assertTrue(hasattr(attr_sib, name), name)

    def test_the_prober_defines_no_copy_of_an_imported_door(self) -> None:
        """Своя ``def`` с именем ввезённой двери = разошедшаяся копия."""
        tree = ast.parse(_PROBER.read_text(encoding="utf-8"))
        defined = {n.name for n in ast.walk(tree)
                   if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))}
        for door in ("_string_key", "surface_files", "_rel", "_is_terminal",
                     "returned_shape", "callee_of", "_handler_names",
                     "attr_path", "class_scopes", "_class_body_nodes"):
            self.assertNotIn(door, defined,
                             f"дверь {door} ВВОЗИТСЯ, своей копии быть не "
                             f"должно")

    def test_every_imported_door_is_actually_called(self) -> None:
        """Ввезённая и НИ РАЗУ не званая дверь — ложная претензия о ввозе.

        Претензия «двери ВВОЗЯТСЯ» меряется только вместе с этим: модуль,
        ввёзший имя и не позвавший его, выглядит сверенным и не сверяет
        ничего.
        """
        src = _PROBER.read_text(encoding="utf-8")
        tree = ast.parse(src)
        called = {n.func.id for n in ast.walk(tree)
                  if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)}
        used = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name)}
        for door in ("_string_key", "surface_files", "_rel", "_is_terminal",
                     "returned_shape", "callee_of", "attr_path",
                     "class_scopes", "_class_body_nodes"):
            self.assertIn(door, called, f"дверь {door} ввезена и НЕ ЗВАНА")
        self.assertIn("_KEY_CATCHES", used, "_KEY_CATCHES ввезён и не читан")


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
                                    f"прибор открывает файл: {node.lineno}")

    def test_every_handler_name_resolves(self) -> None:
        """``except <Имя>``, которого в модуле нет, превращает отказ в
        ``NameError`` (находка цикла #1217). Встроенные имена считаются
        разрешающимися — иначе дефект был бы У МЕРКИ."""
        import builtins
        src = _PROBER.read_text(encoding="utf-8")
        tree = ast.parse(src)
        bound = {n.id for n in ast.walk(tree)
                 if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store)}
        bound |= {n.name for n in ast.walk(tree)
                  if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef,
                                    ast.ClassDef))}
        for node in ast.walk(tree):
            if isinstance(node, ast.alias):
                bound.add((node.asname or node.name).split(".")[0])
        for node in ast.walk(tree):
            if not isinstance(node, ast.ExceptHandler) or node.type is None:
                continue
            names = [n.id for n in ast.walk(node.type)
                     if isinstance(n, ast.Name)]
            for name in names:
                self.assertTrue(hasattr(builtins, name) or name in bound,
                                f"обработчик зовёт неразрешимое имя {name}")


if __name__ == "__main__":  # pragma: no cover - CLI
    unittest.main()

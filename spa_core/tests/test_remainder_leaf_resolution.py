"""ADR-1307 — ЛИСТ ОСТАТКА: разрешает ЗНАЧЕНИЕ, а не мощность набора.

# LLM_FORBIDDEN

`remainder_prefix` (ADR-1306) назвал литеральное НАЧАЛО точечного имени и сузил
им кандидатский набор СВЕРХУ. **Сузить — не значит разрешить**, и это уже
закреплено пробой: «под префиксом ровно один кандидат» привязкой НЕ является.
Разрешить зов способно только ЗНАЧЕНИЕ ЛИСТА — того НЕлитерального звена,
которое стои́т после начала, — и до ADR-1307 его не доставал ни один читатель.

Что батарея обязана удержать — ТРИ утверждения, и первые два противоположны:

1. лист ИЗМЕРЯЕТСЯ (узел читается дверью, значения — ОДНИМ ХОПОМ до источника
   итерации, полное имя собирается из `префикс + значение + хвост`);
2. лист РАЗРЕШАЕТ, то есть попадание в прибор поверхности даёт НАСТОЯЩУЮ пару —
   в отличие от сужения, которое не даёт её ни при каком числе кандидатов;
3. НЕПОЛНЫЙ набор значений не даёт даже ИСКЛЮЧЕНИЯ: один нелитеральный элемент
   перечня означает, что невидимое имя может денотировать именно прибор, и
   объявить такой зов «не способным скрыть пару» значило бы снять привязку
   вердиктом, которого никто не мерил (урок ADR-1299).

Каждая проверка несёт обратную половину: контроль, который краснеет, если мера
начнёт отвечать «чисто» на предмет либо «находка» на верном состоянии.

FROZEN-DATE-OK: дат в батарее нет — предмет её есть ФОРМА УЗЛА и ОБЛАСТЬ ИМЕНИ,
а не календарь.
"""

from __future__ import annotations

import ast
import importlib.util
import pathlib
import tempfile
import types
import unittest

from spa_core.monitoring import known_member_probe_census as kmp

_REPO = pathlib.Path(__file__).resolve().parents[2]


def _reader():
    """Читатель берётся ИЗ ТОГО ЖЕ дерева, что и батарея (ADR-796)."""
    path = _REPO / "scripts" / "dynamic_import_battery_census.py"
    spec = importlib.util.spec_from_file_location("_dibc_1307", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _first_arg(expr: str) -> ast.expr:
    return ast.parse(expr, mode="eval").body


def _sites(src: str) -> list:
    """Зовы из ЦЕЛОГО модуля: значения листа — свойство ОБЛАСТИ, не выражения."""
    return kmp.dynamic_import_sites(ast.parse(src))


def _one_call(call: str) -> list:
    return _sites("import importlib\nimportlib.import_module(%s)\n" % call)


class RemainderLeafDoor(unittest.TestCase):
    """Дверь ЛИСТА: какое звено она считает листом и какой хвост ему оставляет."""

    def test_an_fstring_whose_hole_is_last_names_the_leaf_and_an_empty_tail(self):
        leaf, tail, why = kmp.remainder_leaf(_first_arg('f"pkg.sub.{n}"'))
        self.assertIsInstance(leaf, ast.Name)
        self.assertEqual(leaf.id, "n")
        self.assertEqual(tail, "")
        self.assertEqual(why, "", "лист НАЗВАН ⇒ причины быть не должно")

    def test_a_literal_tail_after_the_hole_is_carried(self):
        """Хвост — часть ИМЕНИ: забыть его значило бы искать чужого кандидата."""
        leaf, tail, why = kmp.remainder_leaf(_first_arg('f"pkg.{n}_probe"'))
        self.assertIsInstance(leaf, ast.Name)
        self.assertEqual(tail, "_probe")
        self.assertEqual(why, "")

    def test_an_fstring_that_starts_with_a_substitution_has_no_leaf(self):
        leaf, tail, why = kmp.remainder_leaf(_first_arg('f"{n}.sub"'))
        self.assertIsNone(leaf)
        self.assertEqual(tail, "")
        self.assertEqual(why, kmp.LEAF_NONE_WHY["lead_is_a_substitution"])

    def test_two_holes_are_a_third_outcome_not_the_first_hole(self):
        """fail-CLOSED: разрешив `a`, про `b` мы не знаем НИЧЕГО, а собранное
        имя выглядело бы полным — ошибка в сторону ВЫДУМАННОЙ находки."""
        leaf, _tail, why = kmp.remainder_leaf(_first_arg('f"pkg.{a}.{b}"'))
        self.assertIsNone(leaf)
        self.assertEqual(why, kmp.LEAF_NONE_WHY["more_than_one_hole"])

    def test_a_concatenation_names_its_right_operand(self):
        leaf, tail, why = kmp.remainder_leaf(_first_arg('"pkg.sub." + n'))
        self.assertIsInstance(leaf, ast.Name)
        self.assertEqual(leaf.id, "n")
        self.assertEqual((tail, why), ("", ""))

    def test_a_concatenation_whose_left_is_computed_has_no_single_leaf(self):
        leaf, _tail, why = kmp.remainder_leaf(_first_arg('a + "." + b'))
        self.assertIsNone(leaf)
        self.assertEqual(why, kmp.LEAF_NONE_WHY["more_than_one_hole"])

    def test_a_percent_template_is_not_a_leaf(self):
        """Дословно урок ADR-1306: подстановка живёт ВНУТРИ литерала."""
        leaf, _tail, why = kmp.remainder_leaf(_first_arg('"pkg.%s" % n'))
        self.assertIsNone(leaf)
        self.assertEqual(why, kmp.LEAF_NONE_WHY["binop_not_concat"])

    def test_a_whole_literal_has_no_leaf_at_all(self):
        leaf, _tail, why = kmp.remainder_leaf(_first_arg('"pkg.sub.mod"'))
        self.assertIsNone(leaf)
        self.assertEqual(why, kmp.LEAF_NONE_WHY["whole_name_is_literal"])

    def test_a_concatenation_of_two_literals_has_no_leaf(self):
        leaf, _tail, why = kmp.remainder_leaf(_first_arg('"pkg." + "mod"'))
        self.assertIsNone(leaf)
        self.assertEqual(why, kmp.LEAF_NONE_WHY["whole_name_is_literal"])

    def test_an_unknown_node_form_is_named_not_guessed(self):
        leaf, _tail, why = kmp.remainder_leaf(_first_arg('names[0]'))
        self.assertIsNone(leaf)
        self.assertEqual(why, kmp.LEAF_NONE_WHY["node_form_unknown"])

    def test_every_refusal_names_a_cause(self):
        """Молчание сделало бы «листа нет» неотличимым от «не спрашивали»."""
        for expr in ('f"{n}.sub"', 'f"pkg.{a}.{b}"', '"pkg.%s" % n',
                     '"pkg.sub.mod"', 'names[0]'):
            with self.subTest(expr=expr):
                leaf, _tail, why = kmp.remainder_leaf(_first_arg(expr))
                self.assertIsNone(leaf)
                self.assertIn(why, kmp.LEAF_NONE_WHY.values())

    def test_the_leaf_is_a_field_of_the_site_not_prose(self):
        site, = _one_call('f"pkg.sub.{n}_probe"')
        self.assertEqual(site.leaf_tail, "_probe")
        self.assertEqual(site.leaf_why, "")
        self.assertEqual(site.outcome, kmp.DYN_UNMEASURED,
                         "лист НАЗВАН, а имени в зове по-прежнему нет")


class LeafValueFlow(unittest.TestCase):
    """ОДИН ХОП до источника итерации: что дверь вправе назвать значением."""

    def _values(self, src: str):
        site, = _sites(src)
        return site.leaf_values, site.leaf_src, site.leaf_values_why

    def test_a_for_over_a_literal_tuple_names_its_values(self):
        values, src, why = self._values(
            'import importlib\n'
            'def t():\n'
            '    for n in ("alpha", "beta"):\n'
            '        importlib.import_module(f"pkg.{n}")\n')
        self.assertEqual(values, frozenset({"alpha", "beta"}))
        self.assertEqual(src, kmp.LEAF_SRC_FOR)
        self.assertEqual(why, "")

    def test_a_parametrize_naming_the_leaf_names_its_values(self):
        values, src, why = self._values(
            'import importlib, pytest\n'
            '@pytest.mark.parametrize("n,cls", [("alpha", "A"), ("beta", "B")])\n'
            'def test_x(n, cls):\n'
            '    importlib.import_module(f"pkg.{n}")\n')
        self.assertEqual(values, frozenset({"alpha", "beta"}))
        self.assertEqual(src, kmp.LEAF_SRC_PARAMETRIZE)
        self.assertEqual(why, "")

    def test_one_module_level_hop_to_a_literal_sequence_is_followed(self):
        values, src, _why = self._values(
            'import importlib\n'
            'NAMES = ("alpha", "beta")\n'
            'def t():\n'
            '    for n in NAMES:\n'
            '        importlib.import_module(f"pkg.{n}")\n')
        self.assertEqual(values, frozenset({"alpha", "beta"}))
        self.assertEqual(src, kmp.LEAF_SRC_FOR)

    def test_a_second_hop_is_not_followed_and_says_so(self):
        """Предел ОБЪЯВЛЕН: исчерпание есть третий исход, а не данное."""
        values, _src, why = self._values(
            'import importlib\n'
            'FIRST = ("alpha",)\n'
            'SECOND = FIRST\n'
            'def t():\n'
            '    for n in SECOND:\n'
            '        importlib.import_module(f"pkg.{n}")\n')
        self.assertIsNone(values)
        self.assertEqual(
            why, kmp.LEAF_VALUES_WHY["iterable_is_not_a_literal_sequence"])

    def test_a_for_over_a_call_is_unmeasured_not_empty(self):
        values, src, why = self._values(
            'import importlib\n'
            'def t():\n'
            '    for n in subjects():\n'
            '        importlib.import_module(f"pkg.{n}")\n')
        self.assertIsNone(values)
        self.assertEqual(src, kmp.LEAF_SRC_FOR, "источник НАЗВАН, значений нет")
        self.assertEqual(
            why, kmp.LEAF_VALUES_WHY["iterable_is_not_a_literal_sequence"])

    def test_one_non_literal_element_voids_the_whole_set(self):
        """НЕСУЩАЯ ПОЛОВИНА: неполный набор не даёт даже исключения."""
        values, _src, why = self._values(
            'import importlib\n'
            'def t():\n'
            '    for n in ("alpha", other):\n'
            '        importlib.import_module(f"pkg.{n}")\n')
        self.assertIsNone(values)
        self.assertEqual(
            why, kmp.LEAF_VALUES_WHY["sequence_has_a_non_literal_element"])

    def test_no_iteration_source_is_its_own_cause(self):
        values, src, why = self._values(
            'import importlib\n'
            'def t(n):\n'
            '    importlib.import_module(f"pkg.{n}")\n')
        self.assertIsNone(values)
        self.assertEqual(src, "")
        self.assertEqual(why, kmp.LEAF_VALUES_WHY["no_iteration_source"])

    def test_a_name_bound_twice_in_the_same_scope_is_unmeasured(self):
        """Единственность связывания — УСЛОВИЕ: иначе найденный `for` отвечает
        о ДРУГОМ зове, и ошибка идёт в сторону ВЫДУМАННОЙ находки."""
        values, _src, why = self._values(
            'import importlib\n'
            'def t():\n'
            '    for n in ("alpha",):\n'
            '        pass\n'
            '    n = "beta"\n'
            '    for n in ("gamma",):\n'
            '        importlib.import_module(f"pkg.{n}")\n')
        self.assertIsNone(values)
        self.assertEqual(
            why, kmp.LEAF_VALUES_WHY["name_is_bound_elsewhere_too"])

    def test_a_comprehension_binding_the_same_word_is_NOT_a_second_binder(self):
        """Положительный контроль починки: включение есть СВОЯ область.

        Первая редакция двери считала связывания по ВСЕМУ модулю и отвечала
        «имя связано ещё где-то» про зов, у которого в его области связывание
        РОВНО ОДНО. На живом дереве это молчало правдоподобно: значений НАЗВАНО
        было 0 из 15. Ошибка шла в сторону «НЕ ИЗМЕРЕНО» — тише красного теста,
        и потому опаснее.
        """
        values, _src, why = self._values(
            'import importlib\n'
            'def t(detail):\n'
            '    for n in ("alpha", "beta"):\n'
            '        importlib.import_module(f"pkg.{n}")\n'
            '    assert any(n in detail for n in ("alpha",))\n')
        self.assertEqual(values, frozenset({"alpha", "beta"}),
                         f"включение зачтено вторым связыванием: {why}")

    def test_a_binding_in_a_neighbour_function_is_NOT_a_second_binder(self):
        """Обратная половина того же: ОБЛАСТЬ, а не модуль (урок ADR-1299)."""
        values, _src, why = self._values(
            'import importlib\n'
            'def other(n):\n'
            '    return n\n'
            'def t():\n'
            '    for n in ("alpha",):\n'
            '        importlib.import_module(f"pkg.{n}")\n')
        self.assertEqual(values, frozenset({"alpha"}),
                         f"соседняя функция зачтена вторым связыванием: {why}")

    def test_a_leaf_that_is_not_a_name_is_its_own_cause(self):
        values, _src, why = kmp.remainder_leaf_values(
            ast.parse("x = 1\n"), _first_arg("f(1)"), 1)
        self.assertIsNone(values)
        self.assertEqual(why, kmp.LEAF_VALUES_WHY["leaf_is_not_a_name"])

    def test_every_refusal_names_a_cause(self):
        for src in (
            'import importlib\ndef t(n):\n    importlib.import_module(f"pkg.{n}")\n',
            'import importlib\ndef t():\n    for n in subjects():\n'
            '        importlib.import_module(f"pkg.{n}")\n',
            'import importlib\ndef t():\n    for n in ("a", other):\n'
            '        importlib.import_module(f"pkg.{n}")\n',
        ):
            with self.subTest(src=src.splitlines()[-1]):
                values, _s, why = self._values(src)
                self.assertIsNone(values)
                self.assertIn(why, kmp.LEAF_VALUES_WHY.values())


class LeafAxisAtTheReader(unittest.TestCase):
    """Читатель: что он собирает из значений и чего не вправе утверждать."""

    def setUp(self):
        self.mod = _reader()
        self.keymap = {
            "pkg.alpha": {"spa_core/monitoring/alpha_census.py"},
            "pkg.beta": {"spa_core/monitoring/beta_census.py"},
        }

    def _leaf(self, src: str) -> dict:
        site, = _sites(src)
        return self.mod._leafing(site, self.keymap)

    def test_a_resolved_leaf_that_hits_a_prober_is_a_REAL_pair(self):
        got = self._leaf(
            'import importlib\n'
            'def t():\n'
            '    for n in ("alpha",):\n'
            '        importlib.import_module(f"pkg.{n}")\n')
        self.assertEqual(got["ground"], self.mod.LEAF_RESOLVED)
        self.assertEqual(got["names"], ["pkg.alpha"])
        self.assertEqual(got["probers"], ["spa_core/monitoring/alpha_census.py"])
        rows = [{"leaf": got, "battery": "b", "line": 1}]
        self.assertEqual(len(self.mod.resolved_by_leaf(rows)), 1)
        self.assertEqual(self.mod.excluded_by_leaf(rows), [],
                         "зов, попавший в прибор, объявлен исключённым — "
                         "исключение перестало различать")

    def test_a_resolved_leaf_that_misses_excludes_the_call(self):
        """Обратная половина: исключение обязано РАЗЛИЧАТЬ, а не отвечать всегда."""
        got = self._leaf(
            'import importlib\n'
            'def t():\n'
            '    for n in ("gamma",):\n'
            '        importlib.import_module(f"pkg.{n}")\n')
        self.assertEqual(got["ground"], self.mod.LEAF_RESOLVED)
        self.assertEqual(got["probers"], [])
        self.assertEqual(
            [i["battery"] for i in self.mod.excluded_by_leaf(
                [{"leaf": got, "battery": "b", "line": 1}])], ["b"])

    def test_a_PARTIAL_value_set_gives_neither_pair_nor_exclusion(self):
        """ГЛАВНЫЙ контроль ADR-1307: неполнота не выдаётся за полноту."""
        got = self._leaf(
            'import importlib\n'
            'def t():\n'
            '    for n in ("alpha", other):\n'
            '        importlib.import_module(f"pkg.{n}")\n')
        self.assertEqual(got["ground"], self.mod.LEAF_UNMEASURED)
        self.assertEqual(got["probers"], [],
                         "частичный набор привязки не даёт")
        rows = [{"leaf": got, "battery": "b", "line": 1}]
        self.assertEqual(self.mod.excluded_by_leaf(rows), [],
                         "частичный набор ИСКЛЮЧЕНИЯ не даёт")
        self.assertEqual(self.mod.resolved_by_leaf(rows), [])

    def test_the_literal_tail_is_part_of_the_assembled_name(self):
        got = self._leaf(
            'import importlib\n'
            'def t():\n'
            '    for n in ("al",):\n'
            '        importlib.import_module(f"pkg.{n}pha")\n')
        self.assertEqual(got["names"], ["pkg.alpha"])
        self.assertEqual(got["probers"], ["spa_core/monitoring/alpha_census.py"])

    def test_a_site_without_the_field_is_unmeasured_not_unresolved(self):
        """У двери нет поля — ТРЕТИЙ исход ЧИТАТЕЛЯ, а не «листа нет»."""
        class _NoField:
            lineno = 1
        got = self.mod._leafing(_NoField(), self.keymap)
        self.assertEqual(got["ground"], self.mod.LEAF_NO_FIELD)
        self.assertNotEqual(got["ground"], self.mod.LEAF_NO_LEAF)
        self.assertEqual(got["names"], [])

    def test_a_site_with_no_leaf_is_distinct_from_unmeasured_values(self):
        got = self._leaf(
            'import importlib\n'
            'def t(n):\n'
            '    importlib.import_module(f"{n}.pkg")\n')
        self.assertEqual(got["ground"], self.mod.LEAF_NO_LEAF)
        self.assertEqual(got["why"], kmp.LEAF_NONE_WHY["lead_is_a_substitution"])

    def test_the_grounds_are_read_as_a_field_not_matched_in_prose(self):
        """Предмет ADR-1305/1306 на шаг выше: основание — ПОЛЕ, не подстрока.

        Контроль ЗЛОЙ: формулировку причины переписываем, оставляя значения.
        """
        site, = _sites('import importlib\n'
                       'def t():\n'
                       '    for n in ("alpha",):\n'
                       '        importlib.import_module(f"pkg.{n}")\n')
        reworded = kmp.DynImport(
            site.dotted, site.outcome, site.lineno,
            "ПЕРЕПИСАННАЯ ПРОЗА без единого прежнего слова",
            via=site.via, form=site.form, prefix=site.prefix,
            prefix_why="тоже переписано", leaf_tail=site.leaf_tail,
            leaf_why=site.leaf_why, leaf_values=site.leaf_values,
            leaf_src=site.leaf_src, leaf_values_why="и это переписано")
        got = self.mod._leafing(reworded, self.keymap)
        self.assertEqual(got["ground"], self.mod.LEAF_RESOLVED)
        self.assertEqual(got["names"], ["pkg.alpha"])

    def test_the_axis_names_its_own_blindness(self):
        class _NoField:
            lineno = 1
        third = [{"leaf": self.mod._leafing(_NoField(), self.keymap),
                  "battery": "b", "line": 1}]
        self.assertIn("нет поля", self.mod._leaf_axis(third))
        self.assertNotIn("нет поля", self.mod._leaf_axis([]))

    def test_an_unparsed_file_is_unmeasured_not_a_measured_exclusion(self):
        got = self.mod.no_call_leafing()
        self.assertEqual(got["ground"], self.mod.LEAF_NO_LEAF)
        self.assertEqual(
            self.mod.excluded_by_leaf([{"leaf": got, "battery": "b",
                                        "line": 0}]), [],
            "файл без зова снят из класса как ИЗМЕРЕННОЕ исключение")

    def test_removals_by_prefix_and_by_leaf_are_not_double_counted(self):
        """Зов, снятый префиксом, снят и листом: сложи их — и работа завышена."""
        src = ('import importlib\n'
               'def t():\n'
               '    for n in ("gamma",):\n'
               '        importlib.import_module(f"other.{n}")\n')
        site, = _sites(src)
        item = {"battery": "b", "line": site.lineno,
                "narrowing": self.mod._narrowing(site, self.keymap),
                "leaf": self.mod._leafing(site, self.keymap),
                "form": "x", "why": ""}
        census = {"third": [item], "leaf_axis": "x"}
        self.assertEqual(item["narrowing"]["candidates"], [],
                         "сцена предпосылки: префикс обязан снимать этот зов")
        self.assertEqual(len(self.mod.excluded_by_leaf([item])), 1)
        line = next(ln for ln in self.mod._leaf_report(census)
                    if "ВЕРХНЯЯ ГРАНИЦА" in ln)
        self.assertIn("1 → 0", line, line)
        self.assertIn("ЛИСТОМ ещё 0", line, line)


class LeafAtTheProducer(unittest.TestCase):
    """Сцена ПРОИЗВОДИТЕЛЯ: площадка зова листа внутри самого `measure`.

    Без неё утверждение «собранное имя даёт НАСТОЯЩУЮ пару» держалось бы только
    на прямом зове читателя, а площадка в `measure` осталась бы незакрытой:
    убери там строку, кладущую строку в `rows`, — и разрешённая пара тихо
    осталась бы только в отчёте. В живом дереве собранных имён, попадающих в
    прибор, НОЛЬ (замер 19.12), поэтому сцена синтетическая: подменяются ДВЕРИ
    ОХВАТА, а предмет — сам `measure` — не трогается ни байтом.
    """

    def _measure(self, battery_src: str, subject_rel: str):
        mod = _reader()
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            battery = root / "spa_core" / "tests" / "test_leafy.py"
            battery.parent.mkdir(parents=True)
            battery.write_text(battery_src, encoding="utf-8")
            (root / subject_rel).parent.mkdir(parents=True, exist_ok=True)
            (root / subject_rel).write_text("X = 1\n", encoding="utf-8")
            surface = types.SimpleNamespace(
                subjects=[types.SimpleNamespace(rel=subject_rel,
                                                outcome="in_form")])
            orig = (mod.pvs.measure, mod.pvs.IN_FORM, mod.kmp.battery_files,
                    mod.kmp.batteries_of)
            try:
                mod.pvs.measure = lambda _root: surface
                mod.pvs.IN_FORM = "in_form"
                mod.kmp.battery_files = lambda _root: [
                    "spa_core/tests/test_leafy.py"]
                mod.kmp.batteries_of = lambda _root, _subjects: ({}, {})
                return mod, mod.measure(root)
            finally:
                (mod.pvs.measure, mod.pvs.IN_FORM, mod.kmp.battery_files,
                 mod.kmp.batteries_of) = orig

    def test_a_resolved_leaf_becomes_a_row_inside_measure(self):
        mod, census = self._measure(
            'import importlib\n'
            'def t():\n'
            '    for n in ("alpha_census",):\n'
            '        importlib.import_module(f"spa_core.monitoring.{n}")\n',
            "spa_core/monitoring/alpha_census.py")
        self.assertEqual(len(census["third"]), 1,
                         "сцена предпосылки не обеспечила зова остатка")
        self.assertEqual(census["third"][0]["leaf"]["ground"],
                         mod.LEAF_RESOLVED)
        self.assertEqual(len(census["rows"]), 1,
                         "собранное имя парой внутри measure не стало")
        self.assertEqual(census["rows"][0]["via"], kmp.VIA_LEAF)
        self.assertEqual(census["rows"][0]["door_today"], "НЕ ПРИВЯЗАНА")
        self.assertEqual(len(census["pairs"]), 1)

    def test_a_resolved_leaf_that_misses_adds_no_row(self):
        """Обратная половина внутри measure: пара не рождается всегда."""
        mod, census = self._measure(
            'import importlib\n'
            'def t():\n'
            '    for n in ("nobody",):\n'
            '        importlib.import_module(f"spa_core.monitoring.{n}")\n',
            "spa_core/monitoring/alpha_census.py")
        self.assertEqual(census["rows"], [])
        self.assertEqual(len(mod.excluded_by_leaf(census["third"])), 1)

    def test_a_partial_set_inside_measure_adds_neither_row_nor_exclusion(self):
        mod, census = self._measure(
            'import importlib\n'
            'def t():\n'
            '    for n in ("alpha_census", other):\n'
            '        importlib.import_module(f"spa_core.monitoring.{n}")\n',
            "spa_core/monitoring/alpha_census.py")
        self.assertEqual(census["rows"], [])
        self.assertEqual(mod.excluded_by_leaf(census["third"]), [])
        self.assertTrue(census["leaf_axis_measured"])


class LeafOnTheLiveTree(unittest.TestCase):
    """Живое дерево: ось обязана СУЖАТЬ вилку и называть ноль ЗАМЕРОМ."""

    def test_the_axis_is_measured_and_lowers_the_fork(self):
        mod = _reader()
        census = mod.measure(_REPO)
        self.assertTrue(census["leaf_axis_measured"],
                        "у двери пропало поле `leaf_values`")
        by_prefix = {(t["battery"], t["line"])
                     for t in mod.excluded_by_prefix(census["third"])}
        by_leaf = {(t["battery"], t["line"])
                   for t in mod.excluded_by_leaf(census["third"])}
        self.assertGreater(len(by_prefix | by_leaf), len(by_prefix),
                           "лист не снял НИ ОДНОГО зова сверх префикса")

    def test_a_pair_at_a_remainder_position_can_only_come_from_the_leaf(self):
        """⚠️ ПРАВКА НАМЕРЕННАЯ (инв. #16) — она УСИЛИВАЕТ, а не снимает.

        Соседняя батарея ADR-1306 утверждала «позиция остатка парой не
        становится НИКОГДА», и это было верно, пока разрешать было нечем.
        ADR-1307 даёт ОДНУ законную дорогу — собранное из ЗНАЧЕНИЙ ЛИСТА имя, —
        и проверка теперь называет её поимённо: пара на позиции остатка законна
        ТОЛЬКО через `VIA_LEAF`. Прежняя формулировка на верном состоянии
        краснела бы, а снять её вовсе значило бы открыть дорогу и сужению.
        """
        mod = _reader()
        census = mod.measure(_REPO)
        remainder_at = {(t["battery"], t["line"]) for t in census["third"]}
        for row in census["rows"]:
            if (row["battery"], row["line"]) in remainder_at:
                self.assertEqual(
                    row.get("via"), kmp.VIA_LEAF,
                    f"пара на позиции остатка пришла не от листа: {row}")


class RowWithoutALeafVerdict(unittest.TestCase):
    """ADR-1308 — СТРОКА БЕЗ ВЕРДИКТА ЛИСТА: отсутствие есть ЗНАЧЕНИЕ, не падение.

    **Замер цикла #1489, и он нашёлся не прогоном оси, а прогоном СОСЕДА.**
    Читатель отчёта доставал вердикт индексом (`row["leaf"]`, `census["leaf_axis"]`),
    и у строки, которую произвёл зовущий без оси листа, это не третий исход, а
    `KeyError`: отчёт умирает целиком и уносит с собой ось ADR-1306, к листу
    отношения не имеющую. Живая улика —
    `test_remainder_prefix_narrowing.py::test_the_fork_line_prints_both_ends`,
    строящий сцену СВОЕЙ оси: поле `narrowing` есть, поля `leaf` нет. Батарея
    ADR-1307 этого не видела ПО ПОСТРОЕНИЮ — все её сцены производит `measure`,
    а он вердикт проставляет всегда; проба приёмки не видела тоже: дороги через
    отчёт у неё нет ни одной.

    Падение не есть ни «измерено», ни «измерено и равно нулю», ни «не измерено с
    названной причиной» — причины у него нет вовсе (инв. #17).
    """

    def test_a_row_carrying_only_the_neighbour_axis_does_not_kill_the_report(self):
        """ПРЯМАЯ половина: дословная сцена соседа — та, что краснела."""
        mod = _reader()
        third = [{"battery": "b.py", "line": 7,
                  "narrowing": {"ground": mod.GROUND_NAMED, "prefix": "spa_core.",
                                "candidates": ["x.py"], "why": ""}}]
        text = "\n".join(mod._narrowing_report({"third": third}))
        self.assertIn("ось СУЖЕНИЯ (ADR-1306)", text,
                      "ось СОСЕДА обязана быть напечатана — её уронил лист")
        self.assertIn(mod.LEAF_NO_ROW, text,
                      "род отсутствия вердикта у СТРОКИ обязан быть НАЗВАН")

    def test_the_missing_axis_key_is_named_too_not_just_the_row(self):
        """Половин у предмета ДВЕ, и починка одной оставила бы отчёт красным.

        Сцена соседа не несёт НИ вердикта у строк, НИ ключа `leaf_axis`. Проверь
        только строку — и `census["leaf_axis"]` падал бы следующей же строкой
        отчёта; проверь только ключ — падала бы первая.
        """
        mod = _reader()
        self.assertIn("НЕ ИЗМЕРЕНА", mod._axis_of({"third": []}),
                      "отсутствие ключа оси обязано быть НАЗВАНО")
        self.assertEqual(mod._axis_of({"leaf_axis": "вот вердикт"}), "вот вердикт",
                         "присутствующий вердикт оси переписываться НЕ должен")

    def test_no_row_verdict_is_NOT_the_same_as_the_door_having_no_field(self):
        """ОБРАТНАЯ половина: два отсутствия НЕ схлопываются.

        «У двери нет поля» — дверь спрошена и ответить не смогла. «У строки нет
        вердикта» — дверь не спрашивал НИКТО. Починки РАЗНЫЕ (научить дверь
        против научить производителя строки), и склей их — починка пошла бы не
        туда. Ровно тот довод, которым ADR-1307 держит свои четыре рода порознь.
        """
        mod = _reader()
        self.assertNotEqual(mod.LEAF_NO_ROW, mod.LEAF_NO_FIELD)
        empty = types.SimpleNamespace()        # у двери поля НЕТ
        self.assertEqual(mod._leafing(empty, {})["ground"], mod.LEAF_NO_FIELD)
        self.assertEqual(mod.leaf_of({})["ground"], mod.LEAF_NO_ROW)

    def test_a_present_verdict_is_returned_unchanged(self):
        """ОБРАТНАЯ половина: дверь не выдумывает отсутствие там, где его нет.

        Без этой половины дверь, всегда отвечающая `LEAF_NO_ROW`, прошла бы обе
        проверки выше — и ось замолчала бы о ЖИВОМ дереве целиком.
        """
        mod = _reader()
        verdict = {"ground": mod.LEAF_RESOLVED, "names": ["a"], "probers": [],
                   "src": kmp.LEAF_SRC_FOR, "why": ""}
        self.assertIs(mod.leaf_of({"leaf": verdict}), verdict)

    def test_garbage_in_the_field_is_absence_not_a_verdict(self):
        """Значение не того РОДА — тоже отсутствие наблюдения, а не замер.

        Канонической дверью (`observed`) это держится само; своя проверка
        `"leaf" in row` зачла бы `None` и строку за вердикт и упала бы уже
        внутри, индексом по `["ground"]` — то есть вернула бы ровно предмет.
        """
        mod = _reader()
        for junk in (None, "", "leaf_resolved", 0, []):
            with self.subTest(junk=junk):
                self.assertEqual(mod.leaf_of({"leaf": junk})["ground"],
                                 mod.LEAF_NO_ROW)

    def test_the_reader_asks_the_single_door_and_keeps_no_hard_index(self):
        """Дверь ОДНА, и это меряется AST, а не обещанием.

        Своя копия чтения у любого из одиннадцати мест вернула бы предмет на
        новом месте — и вернула бы его МОЛЧА, потому что падает только тот
        путь, по которому прошла сцена. Подстрокой мерить нельзя: слово `leaf`
        стои́т и в прозе этого же файла.
        """
        path = _REPO / "scripts" / "dynamic_import_battery_census.py"
        tree = ast.parse(path.read_text(encoding="utf-8"))
        hard = [
            node.lineno for node in ast.walk(tree)
            if isinstance(node, ast.Subscript)
            and isinstance(node.slice, ast.Constant)
            and node.slice.value in ("leaf", "leaf_axis")
            and not (isinstance(node.value, ast.Name) and node.value.id == "row")
        ]
        self.assertEqual(hard, [], f"жёсткое чтение вердикта листа: строки {hard}")
        doors = [n.name for n in ast.walk(tree)
                 if isinstance(n, ast.FunctionDef) and n.name == "leaf_of"]
        self.assertEqual(len(doors), 1, "дверь вердикта строки обязана быть ОДНА")


if __name__ == "__main__":  # pragma: no cover
    unittest.main()

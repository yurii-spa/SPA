"""ADR-1306 — СУЖЕНИЕ ОСТАТКА ПРЕФИКСОМ: сузить ≠ разрешить.

# LLM_FORBIDDEN

Род остатка (ADR-1305) называет, ЧТО стои́т в зове вместо литерала, и два его
значения прямо говорят «префикс литерал, лист (хвост) — нет». Этот префикс до
ADR-1306 не доставал НИ ОДИН читатель: он лежал в дереве разбора и в вердикт не
входил ничем. Замер 19.12 на `e3db9ab80`: таких зовов **16 из 42**.

Что батарея обязана удержать — ДВА утверждения, и они противоположны:

1. сужение ИЗМЕРЯЕТСЯ (префикс читается у двери ЗНАЧЕНИЕМ, кандидаты названы,
   ноль кандидатов есть ИЗМЕРЕННОЕ исключение);
2. сужение НЕ ПРИВЯЗЫВАЕТ (даже один кандидат под префиксом парой не
   становится — урок ADR-1299: ложное имя СНИМАЕТ настоящую привязку, а
   выдуманное её ПРИДУМЫВАЕТ).

Каждая проверка несёт обратную половину: контроль, который краснеет, если
мера начнёт отвечать «чисто» на предмет либо «находка» на верном состоянии.

FROZEN-DATE-OK: дат в батарее нет — предмет её есть ФОРМА УЗЛА, не календарь.
"""

from __future__ import annotations

import ast
import importlib.util
import pathlib
import unittest

from spa_core.monitoring import known_member_probe_census as kmp

_REPO = pathlib.Path(__file__).resolve().parents[2]


def _reader():
    """Читатель берётся ИЗ ТОГО ЖЕ дерева, что и батарея (ADR-796)."""
    path = _REPO / "scripts" / "dynamic_import_battery_census.py"
    spec = importlib.util.spec_from_file_location("_dibc_1306", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _first_arg(expr: str) -> ast.expr:
    return ast.parse(expr, mode="eval").body


def _sites(call: str) -> list:
    tree = ast.parse("import importlib\nimportlib.import_module(%s)\n" % call)
    return kmp.dynamic_import_sites(tree)


class RemainderPrefixDoor(unittest.TestCase):
    """Дверь ПРЕФИКСА: что именно она считает литеральным НАЧАЛОМ имени."""

    def test_an_fstring_with_a_literal_lead_names_its_prefix(self):
        prefix, why = kmp.remainder_prefix(_first_arg('f"spa_core.monitoring.{n}"'))
        self.assertEqual(prefix, "spa_core.monitoring.")
        self.assertEqual(why, "", "префикс НАЗВАН ⇒ причины быть не должно")

    def test_an_fstring_that_starts_with_a_substitution_has_no_prefix(self):
        """Обратная половина предыдущей: пустой префикс допускал бы ВСЕХ."""
        prefix, why = kmp.remainder_prefix(_first_arg('f"{pkg}.monitoring.x"'))
        self.assertIsNone(prefix)
        self.assertEqual(why, kmp.PREFIX_NONE_WHY["fstring_starts_with_substitution"])
        self.assertNotEqual(prefix, "", "«префикс пуст» и «префикса нет» — РАЗНОЕ")

    def test_a_concatenation_names_the_literal_left_operand(self):
        prefix, why = kmp.remainder_prefix(_first_arg('"spa_core.analytics." + name'))
        self.assertEqual(prefix, "spa_core.analytics.")
        self.assertEqual(why, "")

    def test_a_concatenation_whose_left_is_computed_has_no_prefix(self):
        """Обратная половина: литерал СПРАВА началом имени не является."""
        prefix, why = kmp.remainder_prefix(_first_arg('name + ".analytics"'))
        self.assertIsNone(prefix)
        self.assertEqual(why, kmp.PREFIX_NONE_WHY["no_literal_at_all"])

    def test_a_nested_concatenation_walks_left_to_the_literal(self):
        prefix, _ = kmp.remainder_prefix(_first_arg('"spa_core." + "analytics." + n'))
        self.assertEqual(prefix, "spa_core.")

    def test_a_percent_template_is_not_a_prefix(self):
        """Положительный контроль ЛОВУШКИ: слева литерал, а внутри подстановка.

        `"spa_core.%s" % name` несёт строковый литерал слева, и наивная дверь
        отдала бы его префиксом — то есть искала бы кандидатов под
        `spa_core.%s`, которых нет ни одного НИКОГДА. Такой «ноль кандидатов»
        был бы ЛОЖНЫМ исключением: зов исключили бы из класса за форму мерки.
        """
        prefix, why = kmp.remainder_prefix(_first_arg('"spa_core.%s" % name'))
        self.assertIsNone(prefix, "%-шаблон префиксом быть не вправе")
        self.assertEqual(why, kmp.PREFIX_NONE_WHY["binop_not_concat"])

    def test_every_refusal_names_a_cause(self):
        """Ни один `None` не выходит молча — на этом стои́т снятие мёртвой ветки."""
        for expr in ('f"{p}.x"', 'n + ".x"', '"a.%s" % n', "NAME", "mod.ATTR",
                     'd["k"]', "fn()", "[a, b]"):
            with self.subTest(expr=expr):
                prefix, why = kmp.remainder_prefix(_first_arg(expr))
                self.assertIsNone(prefix)
                self.assertTrue(why.strip(), f"{expr}: причина ОБЯЗАТЕЛЬНА")

    def test_a_whole_literal_is_its_own_prefix(self):
        prefix, why = kmp.remainder_prefix(_first_arg('"spa_core.monitoring.x"'))
        self.assertEqual(prefix, "spa_core.monitoring.x")
        self.assertEqual(why, "")

    def test_the_prefix_is_a_field_of_the_site_not_prose(self):
        """Читатель ЧИТАЕТ значение — пересказ был бы предметом ADR-1305."""
        site, = _sites('f"spa_core.monitoring.{n}"')
        self.assertEqual(site.outcome, kmp.DYN_UNMEASURED)
        self.assertEqual(site.prefix, "spa_core.monitoring.")
        self.assertEqual(site.form, kmp.FORM_FSTRING)

    def test_the_door_names_the_prefix_without_naming_a_module(self):
        """НЕСУЩАЯ половина: префикс есть, а имени модуля НЕТ по-прежнему."""
        site, = _sites('f"spa_core.monitoring.{n}"')
        self.assertIsNone(site.dotted, "сузить — НЕ значит разрешить")
        self.assertEqual(site.via, kmp.VIA_UNRESOLVED)


class NarrowingAxis(unittest.TestCase):
    """Читатель: кандидаты под префиксом, и чего он НЕ вправе утверждать."""

    def setUp(self):
        self.mod = _reader()
        self.keymap = {
            "spa_core.monitoring.alpha": {"spa_core/monitoring/alpha.py"},
            "spa_core.monitoring.beta": {"spa_core/monitoring/beta.py"},
            "spa_core.analytics.solo": {"spa_core/analytics/solo.py"},
        }

    def _narrow(self, call: str) -> dict:
        site, = _sites(call)
        return self.mod._narrowing(site, self.keymap)

    def test_a_prefix_with_no_prober_under_it_excludes_the_call(self):
        got = self._narrow('f"spa_core.adapters.{n}"')
        self.assertEqual(got["ground"], self.mod.GROUND_NAMED)
        self.assertEqual(got["candidates"], [],
                         "под префиксом приборов нет ⇒ пару скрыть нечем")

    def test_a_prefix_with_probers_under_it_does_not_exclude(self):
        """Обратная половина: исключение обязано РАЗЛИЧАТЬ, а не отвечать всегда."""
        got = self._narrow('f"spa_core.monitoring.{n}"')
        self.assertEqual(sorted(got["candidates"]),
                         ["spa_core/monitoring/alpha.py",
                          "spa_core/monitoring/beta.py"])

    def test_one_candidate_under_a_prefix_is_not_a_binding(self):
        """ГЛАВНЫЙ контроль: «ровно один» есть КАНДИДАТ, а не имя (ADR-1299)."""
        got = self._narrow('f"spa_core.analytics.{n}"')
        self.assertEqual(got["candidates"], ["spa_core/analytics/solo.py"])
        site, = _sites('f"spa_core.analytics.{n}"')
        self.assertIsNone(site.dotted,
                          "сужение до одного кандидата имени НЕ называет")
        self.assertNotIn(got["ground"],
                         (kmp.DYN_BINDS, kmp.DYN_EXECUTES),
                         "основание сужения исходом ввоза быть не может")

    def test_a_site_without_the_field_is_unmeasured_not_unnarrowed(self):
        """У двери нет поля — это ТРЕТИЙ исход ЧИТАТЕЛЯ, а не «начала нет»."""
        class _NoField:
            lineno = 1
        got = self.mod._narrowing(_NoField(), self.keymap)
        self.assertEqual(got["ground"], self.mod.GROUND_NO_FIELD)
        self.assertIs(got["candidates"], self.mod.NARROW_UNMEASURED)
        self.assertNotEqual(got["ground"], self.mod.GROUND_NO_LITERAL)

    def test_a_site_whose_door_named_no_literal_carries_the_doors_cause(self):
        got = self._narrow('n + ".x"')
        self.assertEqual(got["ground"], self.mod.GROUND_NO_LITERAL)
        self.assertEqual(got["why"], kmp.PREFIX_NONE_WHY["no_literal_at_all"])

    def test_the_grounds_are_read_as_a_field_not_matched_in_prose(self):
        """Предмет ADR-1305 на шаг выше: основание — ПОЛЕ, не подстрока.

        Контроль ЗЛОЙ: формулировку причины переписываем, оставляя значение.
        Мера, достающая основание подстрокой, после этого замолчит.
        """
        got = self._narrow('n + ".x"')
        got["why"] = "СОВЕРШЕННО ДРУГАЯ ФОРМУЛИРОВКА"
        third = [{"battery": "b.py", "line": 1, "narrowing": got}]
        self.assertEqual(self.mod.excluded_by_prefix(third), [])
        self.assertIn("ADR-1306", self.mod._prefix_axis(third))

    def test_the_axis_names_its_own_blindness(self):
        blind = {"prefix": None, "candidates": None,
                 "ground": self.mod.GROUND_NO_FIELD, "why": "x"}
        axis = self.mod._prefix_axis([{"battery": "b.py", "line": 1,
                                       "narrowing": blind}])
        self.assertIn("НЕ ИЗМЕРЕНО", axis)
        self.assertNotIn("ЧИТАЕТСЯ у двери", axis)

    def test_the_prefix_is_matched_at_the_START_of_the_key(self):
        """Префикс есть НАЧАЛО имени, а не подстрока где угодно.

        Обратная половина `test_a_prefix_with_no_prober_under_it_excludes_the_call`:
        мерка «префикс встречается в ключе» нашла бы прибор под чужим верхним
        пакетом и исключение отменила бы — то есть зов остался бы в верхней
        границе класса ни за что.
        """
        keymap = {"vendor.spa_core.adapters.aave": {"vendor/spa_core/adapters/aave.py"}}
        site, = _sites('f"spa_core.adapters.{n}"')
        got = self.mod._narrowing(site, keymap)
        self.assertEqual(got["candidates"], [],
                         "ключ, где префикс стои́т НЕ в начале, кандидатом не является")

    def test_the_fork_line_prints_both_ends(self):
        """Вилка печатает ОБА конца: одно число неотличимо от «ось молчит»."""
        third = [
            {"battery": "a.py", "line": 1,
             "narrowing": {"prefix": "x.", "candidates": [],
                           "ground": self.mod.GROUND_NAMED, "why": ""}},
            {"battery": "b.py", "line": 2,
             "narrowing": {"prefix": "y.", "candidates": ["z.py"],
                           "ground": self.mod.GROUND_NAMED, "why": ""}},
        ]
        text = "\n".join(self.mod._narrowing_report({"third": third}))
        self.assertIn("2 → 1", text, "оба конца вилки обязаны быть НАПЕЧАТАНЫ")

    def test_an_unparsed_file_is_unmeasured_not_a_measured_exclusion(self):
        """Зова нет вовсе ⇒ ноль кандидатов был бы ЛОЖНЫМ исключением."""
        # Словарь берётся у ТОЙ ЖЕ двери, что и в приборе: собери его руками —
        # и мутация рода у производителя пережила бы сцену (урок #1202/#1217).
        stub = self.mod.no_call_narrowing()
        self.assertEqual(stub["ground"], self.mod.GROUND_NO_CALL)
        self.assertIs(stub["candidates"], self.mod.NARROW_UNMEASURED)
        third = [{"battery": "b.py", "line": 0, "narrowing": stub}]
        self.assertEqual(self.mod.excluded_by_prefix(third), [],
                         "неразобранный файл из класса НЕ снимается")


class NarrowingAtTheProducer(unittest.TestCase):
    """Сцена ПРОИЗВОДИТЕЛЯ: неразобранная батарея внутри самого `measure`.

    Без неё утверждение «неразобранный файл получает основание «зова нет вовсе»»
    держалось бы только на прямом зове двери, а ПЛОЩАДКА зова в `measure`
    оставалась бы незакрытой: подмени там дверь обычным сужением — и файл, у
    которого зова нет вовсе, получил бы ИЗМЕРЕННОЕ основание с нулём кандидатов,
    то есть ЛОЖНОЕ исключение. В живом дереве неразобранных батарей НОЛЬ (замер
    19.12), поэтому сцена синтетическая: подменяются ДВЕРИ ОХВАТА (поверхность и
    перечень батарей), а предмет — сам `measure` — не трогается ни байтом.
    """

    def test_an_unparsed_battery_gets_the_no_call_ground_inside_measure(self):
        import tempfile
        import types
        mod = _reader()
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            broken = root / "spa_core" / "tests" / "test_broken.py"
            broken.parent.mkdir(parents=True)
            broken.write_text('def f(:\n', encoding="utf-8")
            subject = "spa_core/monitoring/thing_census.py"
            (root / "spa_core" / "monitoring").mkdir(parents=True)
            (root / subject).write_text("X = 1\n", encoding="utf-8")

            surface = types.SimpleNamespace(
                subjects=[types.SimpleNamespace(rel=subject, outcome="in_form")])
            orig_measure = mod.pvs.measure
            orig_in_form = mod.pvs.IN_FORM
            orig_batteries = mod.kmp.battery_files
            orig_batteries_of = mod.kmp.batteries_of
            try:
                mod.pvs.measure = lambda _root: surface
                mod.pvs.IN_FORM = "in_form"
                mod.kmp.battery_files = lambda _root: ["spa_core/tests/test_broken.py"]
                mod.kmp.batteries_of = lambda _root, _subjects: ({}, {})
                census = mod.measure(root)
            finally:
                mod.pvs.measure = orig_measure
                mod.pvs.IN_FORM = orig_in_form
                mod.kmp.battery_files = orig_batteries
                mod.kmp.batteries_of = orig_batteries_of

        self.assertEqual(len(census["third"]), 1, "сцена предпосылки не обеспечила")
        got = census["third"][0]["narrowing"]
        self.assertEqual(got["ground"], mod.GROUND_NO_CALL)
        self.assertIs(got["candidates"], mod.NARROW_UNMEASURED)
        self.assertEqual(mod.excluded_by_prefix(census["third"]), [],
                         "неразобранный файл снят из класса как исключение")


class NarrowingOnTheLiveTree(unittest.TestCase):
    """Живое дерево: ось обязана СУЖАТЬ вилку и НЕ добавлять ни одной пары."""

    def test_the_axis_adds_no_pairs_to_the_class(self):
        mod = _reader()
        census = mod.measure(_REPO)
        # Зов, у которого мерили СУЖЕНИЕ, парой не стал ни разу: множества
        # позиций не пересекаются. Это и есть «сузить ≠ разрешить», снятое на
        # живом дереве, а не обещанное прозой.
        #
        # ⚠️ ПРАВКА НАМЕРЕННАЯ (инв. #16, цикл #1488, ADR-1307), и она СУЖАЕТ
        # предмет до своего, а не снимает проверку. ADR-1307 дал ОДНУ законную
        # дорогу от позиции остатка к паре — имя, СОБРАННОЕ из значений ЛИСТА, —
        # и эта батарея про СУЖЕНИЕ, а не про разрешение. Оставь перечень
        # целым — и в день, когда собранное имя попадёт в прибор поверхности,
        # проверка покраснела бы на ВЕРНОМ состоянии (сегодня таких попаданий
        # ноль, то есть бомба была бы тихой). Законность самой дороги держит
        # `test_remainder_leaf_resolution.py`.
        narrowed = {(t["battery"], t["line"]) for t in census["third"]
                    if t["leaf"]["ground"] != mod.LEAF_RESOLVED}
        pairs_at = {(r["battery"], r["line"]) for r in census["rows"]}
        self.assertEqual(narrowed & pairs_at, set(),
                         "привязка не вправе рождаться из сужения")
        self.assertTrue(census["prefix_axis_measured"])
        named = [t for t in census["third"]
                 if t["narrowing"]["ground"] == mod.GROUND_NAMED]
        self.assertTrue(named, "в живом дереве префикс обязан найтись")
        excluded = mod.excluded_by_prefix(census["third"])
        self.assertLessEqual(len(excluded), len(named))
        report = "\n".join(mod.report(census))
        self.assertIn("ВЕРХНЯЯ ГРАНИЦА скрытых пар", report)
        self.assertIn("СУЗИТЬ — НЕ ЗНАЧИТ РАЗРЕШИТЬ", report)


if __name__ == "__main__":
    unittest.main()

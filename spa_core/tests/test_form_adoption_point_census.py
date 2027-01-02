# -*- coding: utf-8 -*-
"""Приёмка прибора населения ТОЧЕК ПРИНЯТИЯ ФОРМЫ (ADR-1388).

Каждая проба — либо ОДНОРАЗОВАЯ СЦЕНА (дерево в `tempfile`), либо замер на
НАСТОЯЩЕМ дереве, и у несущих осей есть обратная половина: сцена, где та же
ось отвечает ПРОТИВОПОЛОЖНОЕ. Проба, у которой обратной половины нет, меряет
присутствие кода, а не его поведение.
"""

from __future__ import annotations

import ast
import importlib.util
import os
import re
import shutil
import sys
import tempfile
import textwrap
import unittest

_TESTS = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.dirname(os.path.dirname(_TESTS))
_SCRIPTS = os.path.join(_ROOT, "scripts")
_SRC = os.path.join(_SCRIPTS, "form_adoption_point_census.py")


def _load(name, path):
    if _SCRIPTS not in sys.path:
        sys.path.insert(0, _SCRIPTS)
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


M = _load("form_adoption_point_census_under_test", _SRC)


def _tree(files):
    """Одноразовое дерево: {относительный путь: текст}."""
    root = tempfile.mkdtemp(prefix="spa_adoption_scene_")
    for rel, text in files.items():
        full = os.path.join(root, rel)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "w", encoding="utf-8") as fh:
            fh.write(textwrap.dedent(text))
    return root


#: Сцена рода `form_kind`: член объявления РАЗРЕШАЕТСЯ в род, названный дверью.
_KIND_SCENE = '''
    FORM_REGISTRY = "registry"
    FORM_MOMENT = "moment"
    ADOPTED = (FORM_REGISTRY, FORM_MOMENT)


    def classify(head, heads):
        if head in heads:
            return ADOPTED
        return ()
'''

#: Сцена рода `pattern`: член несёт ОБРАЗЕЦ, а читатель зовёт регексп-дверь.
_PATTERN_SCENE = '''
    import re

    TABLE = (("Заказ", r"\\bЗаказ\\s+G(\\d+)\\b", "G"),)


    def names(head):
        out = set()
        for label, rx, pre in TABLE:
            for hit in re.findall(rx, head):
                out.add(label + pre + hit)
        return out
'''


class FormKindRod(unittest.TestCase):
    """Род `form_kind` — и обратная половина: без двери он НЕ возникает."""

    def test_a_member_resolving_to_a_declared_kind_is_an_adoption_point(self):
        root = _tree({"scripts/axis.py": _KIND_SCENE})
        self.addCleanup(shutil.rmtree, root, True)
        rep = M.measure(root)
        names = {(p["name"], p["form"]) for p in rep["points"]}
        self.assertIn(("ADOPTED", M.FORM_BY_KIND), names,
                      "член, разрешающийся в РОД формы, точкой принятия не стал")

    def test_a_member_that_is_no_declared_kind_is_not_a_form(self):
        """ОБРАТНАЯ ПОЛОВИНА: тот же кортеж, но слова ЧУЖИЕ."""
        scene = _KIND_SCENE.replace('"registry"', '"kettle"')
        scene = scene.replace('"moment"', '"teapot"')
        root = _tree({"scripts/axis.py": scene})
        self.addCleanup(shutil.rmtree, root, True)
        rep = M.measure(root)
        self.assertEqual(rep["points"], [],
                         "чужие слова объявлены формой — дверь родов не спрошена")
        self.assertGreater(rep["by_rod"][M.ROD_NOT_A_FORM], 0,
                           "род `not_a_form` не назван ни разу")

    def test_the_kinds_door_is_imported_and_not_copied(self):
        """Перечня родов у прибора своего НЕТ НИ ОДНОГО."""
        kinds, why = M.form_kinds_door()
        self.assertIsNone(why)
        import heading_form_census as canon
        self.assertEqual(kinds, frozenset(canon.FORM_ORDER))
        src = open(_SRC, encoding="utf-8").read()
        for kind in canon.FORM_ORDER:
            if kind in ("path", "unmeasured", "date"):
                continue      # служебные слова самого прибора, не перечень
            self.assertNotIn(f'"{kind}"', src,
                             f"род {kind!r} набран литералом — это ВТОРОЙ "
                             f"перечень, расходящийся с дверью молча")


class PatternRod(unittest.TestCase):
    """Род `pattern` — и обратная половина: без регексп-двери он слабая ось."""

    def test_a_pattern_applied_by_a_regex_door_is_an_adoption_point(self):
        root = _tree({"scripts/axis.py": _PATTERN_SCENE})
        self.addCleanup(shutil.rmtree, root, True)
        rep = M.measure(root)
        names = {(p["name"], p["form"]) for p in rep["points"]}
        self.assertIn(("TABLE", M.FORM_BY_PATTERN), names)

    def test_a_pattern_never_applied_stays_on_the_weak_axis(self):
        """ОБРАТНАЯ ПОЛОВИНА: образец есть, регексп-двери НЕТ ⇒ ВЕРХНЯЯ граница.

        Замер, ради которого ось и введена: без этого требования предмет рос с
        10 до 17, и семь лишних были таблицами порогов.
        """
        scene = _PATTERN_SCENE.replace("for hit in re.findall(rx, head):",
                                       "for hit in (label,):")
        root = _tree({"scripts/axis.py": scene})
        self.addCleanup(shutil.rmtree, root, True)
        rep = M.measure(root)
        self.assertEqual([p["name"] for p in rep["points"]], [])
        self.assertIn("TABLE", [w["name"] for w in rep["weak"]])
        low, high = M.fork(rep)
        self.assertEqual(low, 0)
        self.assertGreater(high, low, "слабая ось не подняла ВЕРХ вилки")

    def test_a_label_without_a_metacharacter_is_not_a_pattern(self):
        self.assertFalse(M.is_pattern("Заказ"))
        self.assertTrue(M.is_pattern(r"\bЗаказ\s+G(\d+)\b"))
        self.assertFalse(M.is_pattern("(неза"),
                         "строку, которую re.compile НЕ принимает, прибор "
                         "объявил образцом")


class HeadingAxis(unittest.TestCase):
    """Читатель-ось: без заголовка объявление есть ВЕРХНЯЯ граница, не предмет."""

    def test_a_declaration_whose_reader_never_sees_a_heading_is_weak(self):
        scene = _KIND_SCENE.replace("def classify(head, heads):",
                                    "def classify(row, rows):")
        scene = scene.replace("if head in heads:", "if row in rows:")
        root = _tree({"scripts/axis.py": scene})
        self.addCleanup(shutil.rmtree, root, True)
        rep = M.measure(root)
        self.assertEqual(rep["points"], [])
        self.assertIn("ADOPTED", [w["name"] for w in rep["weak"]])

    def test_a_declaration_with_no_reader_at_all_is_weak(self):
        root = _tree({"scripts/axis.py": 'FORM = "registry"\nADOPTED = (FORM,)\n'})
        self.addCleanup(shutil.rmtree, root, True)
        rep = M.measure(root)
        self.assertEqual(rep["points"], [])
        self.assertIn("ADOPTED", [w["name"] for w in rep["weak"]])

    def test_the_word_heads_is_load_bearing_on_the_real_tree(self):
        """ЗАМЕР, а не вкус: снятие `heads` ТЕРЯЕТ известную точку.

        Проба стои́т здесь, чтобы следующий цикл не «почистил» словарь по
        вкусу: у `ADOPTED_UNIT_FORMS` единственный читатель зовёт голову
        `heads`, и без этого слова положительный контроль ОТКАЗЫВАЕТ.
        """
        words = tuple(w for w in M.DEFAULT_HEADING_WORDS if w != "heads")
        rep = M.measure(_ROOT, heading_words=words)
        self.assertTrue(rep["control"]["lost"],
                        "снятие `heads` известную точку НЕ потеряло — замер "
                        "шапки устарел, и словарь надо перемерить, а не "
                        "сокращать")
        self.assertEqual(M.verdict(rep)[0], M.EXIT_UNMEASURED)

    def test_the_full_vocabulary_keeps_every_known_point(self):
        """ОБРАТНАЯ ПОЛОВИНА того же замера."""
        rep = M.measure(_ROOT)
        self.assertEqual(rep["control"]["lost"], [])
        self.assertEqual(len(rep["control"]["found"]),
                         len(M.KNOWN_ADOPTION_POINTS))


class GateQuestion(unittest.TestCase):
    """Вопрос «спрашивает ли гейт» — ПОИМЁННО и ПО ФУНКЦИИ, не по файлу."""

    #: Два объявления в ОДНОМ файле; гейт спрашивает РОВНО про одно.
    _SCENE = '''
        FORM_REGISTRY = "registry"
        FORM_MOMENT = "moment"
        GUARDED = (FORM_REGISTRY,)
        LOOSE = (FORM_MOMENT,)


        def classify(head, heads):
            return (GUARDED, LOOSE, head, heads)


        def guard(registry):
            return registry.entry_for(GUARDED[0])
    '''

    def test_only_the_declaration_the_gate_names_is_asked(self):
        root = _tree({"scripts/axis.py": self._SCENE})
        self.addCleanup(shutil.rmtree, root, True)
        rep = M.measure(root)
        rods = {p["name"]: p["rod"] for p in rep["points"]}
        self.assertEqual(rods.get("GUARDED"), M.ROD_GATED)
        self.assertEqual(rods.get("LOOSE"), M.ROD_UNGATED,
                         "мерка по ФАЙЛУ объявила спрошенным соседа — тогда "
                         "гейт молчал бы о предмете, ради которого написан")

    def test_a_file_that_never_calls_a_door_has_nothing_gated(self):
        """ОБРАТНАЯ ПОЛОВИНА: та же сцена без зова двери."""
        scene = self._SCENE.replace("return registry.entry_for(GUARDED[0])",
                                    "return registry.lookup(GUARDED[0])")
        root = _tree({"scripts/axis.py": scene})
        self.addCleanup(shutil.rmtree, root, True)
        rep = M.measure(root)
        self.assertEqual({p["rod"] for p in rep["points"]}, {M.ROD_UNGATED})

    def test_door_names_are_derived_and_ambiguous_ones_are_refused(self):
        """Имён дверей прибор не перечисляет: он их ВЫВОДИТ.

        Неоднозначное имя дверью НЕ становится — ошибка идёт в сторону
        НАХОДКИ, а не молчания (fail-CLOSED).
        """
        doors, ambiguous, why = M.gate_doors({"verdict": {"a.py", "b.py"},
                                              "measure": {"c.py"}})
        self.assertIsNone(why)
        self.assertIn("entry_for", doors)
        self.assertNotIn("verdict", doors)
        self.assertNotIn("measure", doors)
        self.assertEqual(ambiguous.get("verdict"), 2)

    def test_with_no_other_definers_every_public_name_becomes_a_door(self):
        """ОБРАТНАЯ ПОЛОВИНА: пустая поверхность ⇒ отсева нет."""
        doors, ambiguous, why = M.gate_doors({})
        self.assertIsNone(why)
        self.assertEqual(ambiguous, {})
        self.assertIn("verdict", doors)

    def test_the_real_tree_has_the_gate_only_where_it_was_wired(self):
        rep = M.measure(_ROOT)
        asked = {p["name"] for p in rep["points"] if p["rod"] == M.ROD_GATED}
        self.assertIn("ADOPTED_UNIT_FORMS", asked,
                      "гейт ADR-1386 до своей же точки не достаёт")
        loose = {p["name"] for p in rep["points"] if p["rod"] == M.ROD_UNGATED}
        self.assertIn("MARKUP_REGISTRIES", loose,
                      "названный заказом ДРУГОЙ акт принятия числится "
                      "спрошенным — тогда находки нет вовсе")


class PositiveControl(unittest.TestCase):
    """Потеря известного члена — ОТКАЗ кодом 2, а не «предмета стало меньше»."""

    def test_losing_a_known_point_refuses(self):
        root = _tree({"scripts/axis.py": _KIND_SCENE})
        self.addCleanup(shutil.rmtree, root, True)
        rep = M.measure(root)
        self.assertEqual(len(rep["control"]["lost"]),
                         len(M.KNOWN_ADOPTION_POINTS))
        code, line = M.verdict(rep)
        self.assertEqual(code, M.EXIT_UNMEASURED)
        self.assertIn("ПОТЕРЯЛА", line)

    def test_a_finding_is_not_reported_as_a_refusal(self):
        """ОБРАТНАЯ ПОЛОВИНА: контроль цел ⇒ код про НАХОДКУ, а не про отказ."""
        rep = M.measure(_ROOT)
        code, line = M.verdict(rep)
        self.assertEqual(code, M.EXIT_UNGATED_NAMED)
        self.assertIn("БЕЗ ГЕЙТА", line)

    def test_the_registry_names_both_known_acts(self):
        """Реестр известных точек несёт ОБА акта, и имена их ТОЧНЫЕ.

        Потеряй он один — положительный контроль перестал бы его искать, и
        мера молча ослепла бы на известном члене (урок ADR-1074).
        """
        self.assertEqual(
            {(k["path"], k["name"]) for k in M.KNOWN_ADOPTION_POINTS},
            {("scripts/heading_form_census.py", "ADOPTED_UNIT_FORMS"),
             ("scripts/edit_subject_provenance_census.py",
              "MARKUP_REGISTRIES")})

    def test_every_known_point_is_named_with_a_reason(self):
        for known in M.KNOWN_ADOPTION_POINTS:
            self.assertTrue((known.get("why") or "").strip(),
                            f"известная точка {known} названа без ПРИЧИНЫ")


class ThirdOutcome(unittest.TestCase):
    """НЕ ИЗМЕРЕНО — с названной причиной, и нулём оно не считается."""

    def test_unparsable_bytes_are_named_not_counted_as_clean(self):
        root = _tree({"scripts/axis.py": _KIND_SCENE,
                      "scripts/broken.py": "FORMS = (\n"})
        self.addCleanup(shutil.rmtree, root, True)
        rep = M.measure(root)
        self.assertEqual(rep["by_rod"][M.ROD_UNMEASURED], 1)
        self.assertTrue(any("НЕ РАЗОБРАНЫ" in w for w in rep["unmeasured"]))
        self.assertIn("broken.py", " ".join(rep["unmeasured"]))

    def test_an_empty_surface_input_is_refused_not_defaulted(self):
        self.assertEqual(M.main(["--surface", " , "]), M.EXIT_UNMEASURED)

    def test_an_empty_vocabulary_input_is_refused_not_defaulted(self):
        self.assertEqual(M.main(["--heading-words", " , "]),
                         M.EXIT_UNMEASURED)

    def test_the_surface_choice_is_printed_either_way(self):
        rep = M.measure(_ROOT, surface=("scripts/heading_form_census.py",),
                        surface_source="ВХОД --surface")
        self.assertIn("ВХОД", rep["surface_source"])
        self.assertIn("умолчание", M.measure(
            _ROOT, surface=("scripts/heading_form_census.py",)
        )["surface_source"])

    def test_a_dead_kinds_door_is_a_third_outcome_not_a_crash(self):
        saved = M.form_kinds_door
        M.form_kinds_door = lambda: (None, "дверь родов не ввезена (сцена)")
        try:
            rep = M.measure(_ROOT)
        finally:
            M.form_kinds_door = saved
        self.assertEqual(rep["points"], [])
        self.assertEqual(M.verdict(rep)[0], M.EXIT_UNMEASURED)
        self.assertIn("сцена", " ".join(rep["unmeasured"]))


class Shape(unittest.TestCase):
    """Свойства самого прибора."""

    def test_the_prober_is_not_its_own_subject(self):
        """ПРИБОР НЕ ВПРАВЕ НАБИРАТЬ СЛОВО СЛОВАРЯ ИДЕНТИФИКАТОРОМ.

        Замер #1577: локальная переменная `heading` делала `measure` самого
        прибора читателем-осью, и два его собственных объявления попадали в
        предмет. Это артефакт МЕРЫ, найденный чтением найденного.
        """
        tree = ast.parse(open(_SRC, encoding="utf-8").read())
        hits = sorted({
            f"{n.id}:{n.lineno}" for n in ast.walk(tree)
            if isinstance(n, ast.Name) and n.id in M.DEFAULT_HEADING_WORDS})
        args = sorted({
            f"{n.arg}:{n.lineno}" for n in ast.walk(tree)
            if isinstance(n, ast.arg) and n.arg in M.DEFAULT_HEADING_WORDS})
        self.assertEqual(hits + args, [],
                         "слово словаря набрано ИДЕНТИФИКАТОРОМ в самом "
                         "приборе — мера ослепла бы на себе")

    def test_the_prober_is_absent_from_its_own_subject_on_the_real_tree(self):
        rep = M.measure(_ROOT)
        self.assertNotIn("form_adoption_point_census.py",
                         {p["path"] for p in rep["points"]})

    def test_the_prober_only_reads(self):
        src = open(_SRC, encoding="utf-8").read()
        for forbidden in ("atomic_save", "os.remove", "shutil.rmtree",
                          "subprocess"):
            self.assertNotIn(forbidden, src,
                             f"прибор только ЧИТАЕТ, а в нём {forbidden}")
        tree = ast.parse(src)
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) \
                    and node.func.id == "open":
                mode = [a for a in node.args[1:2]]
                self.assertTrue(
                    mode and isinstance(mode[0], ast.Constant)
                    and mode[0].value == "r",
                    "open() без режима 'r' — прибор обязан только читать")

    def test_a_lowercase_declaration_is_no_candidate(self):
        """Акт принятия объявляется ЗАГЛАВНЫМ именем: локальная таблица в
        нижнем регистре кандидатом не является, иначе предмет вобрал бы
        каждый словарь дерева."""
        scene = _KIND_SCENE.replace("ADOPTED = (", "adopted = (")
        scene = scene.replace("return ADOPTED", "return adopted")
        root = _tree({"scripts/axis.py": scene})
        self.addCleanup(shutil.rmtree, root, True)
        rep = M.measure(root)
        self.assertEqual(rep["candidates"], 0)
        self.assertEqual(rep["points"], [])
        self.assertTrue(M._is_set_name("ADOPTED"))
        self.assertFalse(M._is_set_name("adopted"))

    def test_a_non_collection_declaration_is_no_candidate(self):
        """Акт принятия объявляется НАБОРОМ: строка, число или вызов
        кандидатом не являются, иначе предмет вобрал бы каждую константу."""
        root = _tree({"scripts/axis.py":
                      'FORMS = "registry"\n\n\ndef classify(head):\n'
                      '    return FORMS, head\n'})
        self.addCleanup(shutil.rmtree, root, True)
        rep = M.measure(root)
        self.assertEqual(rep["candidates"], 0)
        self.assertEqual(rep["points"], [])

    def test_the_collection_door_is_single(self):
        """ДВЕРЬ НАБОРА ОДНА, и это измерено мутацией M24.

        Пока тот же `isinstance` стоял ДВАЖДЫ (у рода формы и у счётчика
        кандидатов), мутация любого из двух ВЫЖИВАЛА: соседний рычаг держал
        ответ. Два объявления одного утверждения суть ДВА правила.
        """
        tree = ast.parse(open(_SRC, encoding="utf-8").read())
        hits = []
        for node in ast.walk(tree):
            if not (isinstance(node, ast.Call)
                    and isinstance(node.func, ast.Name)
                    and node.func.id == "isinstance"):
                continue
            named = {a.attr for a in ast.walk(node)
                     if isinstance(a, ast.Attribute)}
            if {"Tuple", "List", "Set", "Dict"} & named:
                hits.append(node.lineno)
        self.assertEqual(len(hits), 1,
                         f"дверей набора {len(hits)} (строки {hits}) — при двух "
                         f"рычагах на одно утверждение мутация любого выживает")

    def test_the_rods_are_five_and_named(self):
        self.assertEqual(len(M.ROD_ORDER), 5)
        self.assertEqual(len(set(M.ROD_ORDER)), 5)
        self.assertNotEqual(M.FORM_BY_KIND, M.FORM_BY_PATTERN)

    def test_the_fork_low_end_is_the_subject_and_the_high_end_adds_weak(self):
        rep = {"by_rod": {M.ROD_GATED: 2, M.ROD_UNGATED: 3, M.ROD_WEAK: 7,
                          M.ROD_NOT_A_FORM: 0, M.ROD_UNMEASURED: 0}}
        self.assertEqual(M.fork(rep), (5, 12))

    def test_the_render_names_the_fork_and_the_control(self):
        text = M.render(M.measure(_ROOT))
        self.assertIn("ВИЛКА населения", text)
        self.assertIn("ПОЛОЖИТЕЛЬНЫЙ КОНТРОЛЬ", text)
        self.assertIn("охват", text)
        self.assertRegex(text, r"цена: \d")

    def test_the_cli_returns_the_verdict_code(self):
        self.assertEqual(
            M.main(["--repo-root", _ROOT, "--json"]), M.EXIT_UNGATED_NAMED)


if __name__ == "__main__":
    unittest.main()

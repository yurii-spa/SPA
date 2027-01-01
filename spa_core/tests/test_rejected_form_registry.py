#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Батарея ТРЕТЬЕГО ГЕЙТА на принятие формы — реестра отвергнутого (ADR-1385).

Каждая проба — утверждение О ПРЕДМЕТЕ, а не о форме кода. Предмет: принятие
формы заголовка в ось субъекта проходило через ДВА механизированных гейта
(население ADR-1382, цена единицы ADR-1381) и ОДИН, который не спрашивал никто,
кроме человеческой памяти, — «а не отвергнута ли эта форма уже». Прибор
населения называет крупнейшим кандидатом `invariant` (258), а ADR-1378 ровно эту
форму измерил и ОТВЕРГ; запись об отказе жила ПРОЗОЙ.

Положительные контроли идут В ОБЕ СТОРОНЫ у каждой несущей двери: претензия
реестра подтверждается на НАСТОЯЩЕМ дереве И уходит в НЕ ИЗМЕРЕНО на дереве,
где названного решения нет либо его байты якоря не несут; «не спрашивали»
считается ОТДЕЛЬНО И не схлопывается в «принимать можно»; проводка в прибор
населения НАЗЫВАЕТ отказ И не двигает ни одного числа потолка.

Часов прибор не спрашивает ни одной дверью, и литеральных дат в батарее нет:
предмет есть ОТВЕРГНУТОСТЬ формы, а не свежесть чего-либо, поэтому претензия
`injected-clock` здесь была бы ЛОЖНОЙ — инъектировать нечего.
"""

from __future__ import annotations

import ast
import importlib.util
import os
import shutil
import sys
import tempfile
import unittest

_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
_SCRIPTS = os.path.join(_ROOT, "scripts")
_SRC = os.path.join(_SCRIPTS, "rejected_form_registry.py")
_POP_SRC = os.path.join(_SCRIPTS, "unclassified_form_population_census.py")
if _SCRIPTS not in sys.path:
    sys.path.insert(0, _SCRIPTS)


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


M = _load("rejected_form_registry", _SRC)


class _Census:
    """Заглушка переписи: отвечает ТОЛЬКО на вопрос о проведённых родах."""

    def __init__(self, forms=()):
        self.FORM_ORDER = tuple(forms)


def _tree_with_adr(number, body):
    """Одноразовое дерево с ОДНОЙ страницей решения. Чистит вызывающий."""
    root = tempfile.mkdtemp(prefix="c1574gate_")
    path = os.path.join(root, "docs", "decisions", f"ADR-{number}-scene.md")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(body)
    return root


def _entry(**kw):
    e = {"form": "scene_form", "adr": 9001, "reason": "причина сцены",
         "anchors": ("ЯКОРЬ-ФОРМЫ", "ОТВЕРГНУТ")}
    e.update(kw)
    return (e,)


class RegistryShape(unittest.TestCase):
    """Запись реестра обязана назвать ТРИ вещи и дать их ПРОВЕРИТЬ."""

    def test_every_entry_names_form_adr_reason_and_anchors(self):
        self.assertTrue(M.REJECTED_FORMS, "реестр пуст — гейту нечего спросить")
        for e in M.REJECTED_FORMS:
            self.assertTrue(e.get("form"), f"запись без формы: {e}")
            self.assertTrue(e.get("adr"), f"{e['form']}: без ADR")
            self.assertTrue((e.get("reason") or "").strip(),
                            f"{e['form']}: без ПРИЧИНЫ — отказ на слово")
            self.assertTrue(e.get("anchors"),
                            f"{e['form']}: без ЯКОРЕЙ — претензия непроверяема")

    def test_each_entry_carries_two_anchors_one_for_the_form_one_for_refusal(self):
        # Один якорь доказывал бы, что ADR форму УПОМИНАЕТ, а не что он её
        # ОТВЕРГ; это разные утверждения, и второй якорь есть второе из них.
        for e in M.REJECTED_FORMS:
            self.assertGreaterEqual(
                len(e["anchors"]), 2,
                f"{e['form']}: якорь один — «упомянута» неотличимо от "
                f"«отвергнута»")


class RealTree(unittest.TestCase):
    """Положительный контроль на НАСТОЯЩЕМ дереве, а не на сцене."""

    def test_the_invariant_form_is_rejected_and_the_adr_is_named(self):
        kind, entry, why = M.rejection_verdict("invariant", root=_ROOT)
        self.assertEqual(kind, M.KIND_REJECTED, why)
        self.assertEqual(entry["adr"], 1378)
        self.assertIn("1378", why)
        self.assertIn("РОЛЬ правила", why)

    def test_a_form_the_registry_does_not_name_is_not_asked_not_allowed(self):
        kind, entry, why = M.rejection_verdict("step", root=_ROOT)
        self.assertEqual(kind, M.KIND_NOT_ASKED, why)
        self.assertIsNone(entry)
        # Обратная половина: ответ обязан СКАЗАТЬ, что это не разрешение.
        self.assertIn("НЕ СПРАШИВАЛИ", why)
        self.assertIn("принимать можно", why)

    def test_the_default_form_list_comes_from_the_population_prober(self):
        report = M.measure(_ROOT)
        self.assertIn("CANDIDATE_SHAPES", report["forms_source"])
        pop = _load("unclassified_form_population_census", _POP_SRC)
        self.assertEqual(report["forms"],
                         [n for n, _p, _w in pop.CANDIDATE_SHAPES])


class UnmeasuredScenes(unittest.TestCase):
    """Шесть причин НЕ ИЗМЕРЕНО — у каждой СВОЯ сцена, и ни одна не «отвергнута»."""

    def setUp(self):
        self.roots = []

    def tearDown(self):
        for r in self.roots:
            shutil.rmtree(r, ignore_errors=True)

    def _root(self, body="ЯКОРЬ-ФОРМЫ и ОТВЕРГНУТ", number=9001):
        root = _tree_with_adr(number, body)
        self.roots.append(root)
        return root

    def test_an_entry_without_a_reason_is_unmeasured(self):
        kind, _e, why = M.rejection_verdict(
            "scene_form", root=self._root(), registry=_entry(reason="  "),
            census=_Census())
        self.assertEqual(kind, M.KIND_UNMEASURED, why)
        self.assertIn("ПРИЧИНУ", why)

    def test_an_entry_without_an_adr_blames_the_entry_not_the_tree(self):
        # ⚠️ ПРОБА О ПРИЧИНЕ, А НЕ ТОЛЬКО О РОДЕ. Без собственного вопроса
        # «ADR назван?» пустой номер уходит в поиск, образец `ADR-None-*.md`
        # ничего не находит, и род выходит ТОТ ЖЕ — а причина ВИНИТ ДЕРЕВО в
        # том, чего не сделала ЗАПИСЬ. Чинить по такой причине стали бы не тот
        # конец, и мутация «вопрос снят» пережила бы проверку рода.
        kind, _e, why = M.rejection_verdict(
            "scene_form", root=self._root(), registry=_entry(adr=None),
            census=_Census())
        self.assertEqual(kind, M.KIND_UNMEASURED, why)
        self.assertIn("не назвала ADR", why)
        self.assertNotIn("в дереве НЕТ", why)

    def test_a_named_adr_absent_from_the_tree_is_unmeasured(self):
        kind, _e, why = M.rejection_verdict(
            "scene_form", root=self._root(number=9002),
            registry=_entry(adr=9001), census=_Census())
        self.assertEqual(kind, M.KIND_UNMEASURED, why)
        self.assertIn("9001", why)
        self.assertIn("НЕТ", why)

    def test_an_entry_without_anchors_is_unmeasured(self):
        kind, _e, why = M.rejection_verdict(
            "scene_form", root=self._root(), registry=_entry(anchors=()),
            census=_Census())
        self.assertEqual(kind, M.KIND_UNMEASURED, why)
        self.assertIn("ЯКОР", why)

    def test_an_anchor_absent_from_the_adr_bytes_is_unmeasured_and_named(self):
        root = self._root(body="страница решения без единого якоря сцены")
        kind, _e, why = M.rejection_verdict(
            "scene_form", root=root, registry=_entry(), census=_Census())
        self.assertEqual(kind, M.KIND_UNMEASURED, why)
        self.assertIn("ЯКОРЬ-ФОРМЫ", why)
        self.assertIn("ОТВЕРГНУТ", why)

    def test_only_the_missing_anchor_is_named_not_both(self):
        # Обратная половина предыдущей: совпавший якорь в причину НЕ попадает,
        # иначе читатель чинил бы не тот конец.
        root = self._root(body="тут есть ЯКОРЬ-ФОРМЫ и больше ничего")
        kind, _e, why = M.rejection_verdict(
            "scene_form", root=root, registry=_entry(), census=_Census())
        self.assertEqual(kind, M.KIND_UNMEASURED, why)
        self.assertIn("ОТВЕРГНУТ", why)
        self.assertNotIn("'ЯКОРЬ-ФОРМЫ'", why)

    def test_unreadable_adr_bytes_are_unmeasured(self):
        root = tempfile.mkdtemp(prefix="c1574gate_")
        self.roots.append(root)
        # Каталог С ТЕМ ЖЕ ИМЕНЕМ: образец его находит, чтение — падает.
        os.makedirs(os.path.join(root, "docs", "decisions",
                                 "ADR-9001-scene.md"), exist_ok=True)
        kind, _e, why = M.rejection_verdict(
            "scene_form", root=root, registry=_entry(), census=_Census())
        self.assertEqual(kind, M.KIND_UNMEASURED, why)
        self.assertIn("не прочитаны", why)

    def test_a_form_that_is_also_a_wired_census_род_is_unmeasured(self):
        kind, _e, why = M.rejection_verdict(
            "scene_form", root=self._root(), registry=_entry(),
            census=_Census(("scene_form", "rubric")))
        self.assertEqual(kind, M.KIND_UNMEASURED, why)
        self.assertIn("противоречит проводке", why)

    def test_the_same_scene_with_an_unwired_form_IS_rejected(self):
        # Обратная половина: без противоречия та же сцена обязана ОТВЕРГАТЬ,
        # иначе проба выше зеленела бы и на гейте, который не отвергает никогда.
        kind, _e, why = M.rejection_verdict(
            "scene_form", root=self._root(), registry=_entry(),
            census=_Census(("rubric",)))
        self.assertEqual(kind, M.KIND_REJECTED, why)
        self.assertIn("9001", why)


class VerdictCodes(unittest.TestCase):
    """Коды возврата: находки и НЕ ИЗМЕРЕНО НЕ СЛИВАЮТСЯ (инв. #17)."""

    def setUp(self):
        self.root = _tree_with_adr(9001, "ЯКОРЬ-ФОРМЫ и ОТВЕРГНУТ")

    def tearDown(self):
        shutil.rmtree(self.root, ignore_errors=True)

    def test_a_rejected_form_gives_code_one_and_names_it(self):
        report = M.measure(self.root, ["scene_form"], registry=_entry(),
                           census=_Census())
        code, line = M.verdict(report)
        self.assertEqual(code, M.EXIT_REJECTED_NAMED, line)
        self.assertIn("scene_form", line)
        self.assertIn("ADR-9001", line)

    def test_all_not_asked_gives_code_zero_and_says_it_is_not_permission(self):
        report = M.measure(self.root, ["other_form"], registry=_entry(),
                           census=_Census())
        code, line = M.verdict(report)
        self.assertEqual(code, M.EXIT_MEASURED, line)
        self.assertIn("НЕ СПРАШИВАЛИ", line)
        self.assertIn("принимать можно", line)

    def test_zero_forms_asked_is_a_measured_zero_with_its_own_words(self):
        report = M.measure(self.root, [], registry=_entry(), census=_Census())
        code, line = M.verdict(report)
        self.assertEqual(code, M.EXIT_MEASURED, line)
        self.assertIn("ЗАМЕР НУЛЯ", line)
        # «спрашивать было не о чем» ≠ «реестр чист»: разные утверждения.
        self.assertIn("не о чем", line)

    def test_the_exit_codes_are_the_declared_literals(self):
        # ⚠️ ПРОБА О ЛИТЕРАЛАХ, А НЕ О ТОЖДЕСТВЕ. Сверка `code ==
        # M.EXIT_UNMEASURED` слепа к подмене САМОЙ константы: сдвинь её в 0 — и
        # каждая проба выше осталась бы зелёной, а читатель кода возврата
        # получил бы «чисто» на неизмеренном.
        self.assertEqual(
            (M.EXIT_MEASURED, M.EXIT_REJECTED_NAMED, M.EXIT_UNMEASURED),
            (0, 1, 2))

    def test_an_explicit_form_list_is_named_as_the_input(self):
        report = M.measure(self.root, ["scene_form"], registry=_entry(),
                           census=_Census())
        self.assertIn("ВХОД", report["forms_source"])

    def test_unmeasured_alone_gives_code_two(self):
        report = M.measure(self.root, ["scene_form"],
                           registry=_entry(reason=""), census=_Census())
        code, line = M.verdict(report)
        self.assertEqual(code, M.EXIT_UNMEASURED, line)
        self.assertIn("НЕ ИЗМЕРЕНО", line)

    def test_rejected_and_unmeasured_together_name_both(self):
        registry = _entry() + ({"form": "broken", "adr": 9001, "reason": "",
                                "anchors": ("ЯКОРЬ-ФОРМЫ",)},)
        report = M.measure(self.root, ["scene_form", "broken", "third"],
                           registry=registry, census=_Census())
        code, line = M.verdict(report)
        self.assertEqual(code, M.EXIT_REJECTED_NAMED, line)
        self.assertIn("НЕ ИЗМЕРЕНО 1", line)
        self.assertIn("НЕ СПРАШИВАЛИ про 1", line)

    def test_the_registry_names_forms_nobody_asked_about(self):
        report = M.measure(self.root, ["third"], registry=_entry(),
                           census=_Census())
        self.assertEqual(report["registry_unasked"], ["scene_form"])
        self.assertIn("НЕ СПРАШИВАЛИ в этом", M.render(report))


class Doors(unittest.TestCase):
    """Дверей СВОИХ нет ни одной, и каждая спрашивается ПОИМЁННО."""

    def test_the_population_door_returns_the_very_module_not_a_copy(self):
        mod, why = M.population_door()
        self.assertIsNone(why)
        import unclassified_form_population_census as direct
        self.assertIs(mod, direct)

    def test_the_wired_forms_door_returns_the_very_census_module(self):
        mod, why = M.wired_forms_door()
        self.assertIsNone(why)
        import heading_form_census as direct
        self.assertIs(mod, direct)

    def test_an_injected_census_is_asked_instead_of_the_door(self):
        # Сцена подменяет ИМЕННО дверь проведённых родов: на настоящем дереве
        # `invariant` отвергнут, и пустой FORM_ORDER этого не меняет — значит
        # подменённая дверь и есть та, которую спрашивают.
        kind, _e, why = M.rejection_verdict(
            "invariant", root=_ROOT, census=_Census())
        self.assertEqual(kind, M.KIND_REJECTED, why)
        kind2, _e2, why2 = M.rejection_verdict(
            "invariant", root=_ROOT, census=_Census(("invariant",)))
        self.assertEqual(kind2, M.KIND_UNMEASURED, why2)

    def test_a_population_module_without_the_list_is_a_named_cause(self):
        # Дверь спрашивается ПОИМЁННО: ввезённый модуль БЕЗ перечня форм — это
        # причина, а не пустой перечень, выданный за замер.
        import types
        stub = types.ModuleType("unclassified_form_population_census")
        saved = sys.modules.get("unclassified_form_population_census")
        sys.modules["unclassified_form_population_census"] = stub
        try:
            mod, why = M.population_door()
        finally:
            if saved is None:
                del sys.modules["unclassified_form_population_census"]
            else:
                sys.modules["unclassified_form_population_census"] = saved
        self.assertIsNone(mod)
        self.assertIn("CANDIDATE_SHAPES", why)

    def test_a_census_module_without_FORM_ORDER_is_a_named_cause(self):
        import types
        stub = types.ModuleType("heading_form_census")
        saved = sys.modules.get("heading_form_census")
        sys.modules["heading_form_census"] = stub
        try:
            mod, why = M.wired_forms_door()
        finally:
            if saved is None:
                del sys.modules["heading_form_census"]
            else:
                sys.modules["heading_form_census"] = saved
        self.assertIsNone(mod)
        self.assertIn("FORM_ORDER", why)

    def test_the_gate_keeps_no_copy_of_either_foreign_list(self):
        tree = ast.parse(open(_SRC, encoding="utf-8").read())
        assigned = {t.id for n in ast.walk(tree)
                    if isinstance(n, ast.Assign)
                    for t in n.targets if isinstance(t, ast.Name)}
        for name in ("CANDIDATE_SHAPES", "FORM_ORDER"):
            self.assertNotIn(
                name, assigned,
                f"{name} объявлен ВТОРОЙ раз — два перечня под одним именем "
                f"расходятся молча")

    def test_the_gates_import_of_the_population_prober_is_lazy(self):
        # ⚠️ ПРЕТЕНЗИЯ О ЛЕНИ БЕЗ МЕРЫ — ПРОСТО ЗАПИСКА. Оба прибора ввозят
        # друг друга, и верхнеуровневый ввоз ХОТЬ С ОДНОЙ стороны делает
        # кольцо возможным: пока другая сторона ленива, падения нет, и
        # регрессия ждёт своего часа МОЛЧА.
        tree = ast.parse(open(_SRC, encoding="utf-8").read())
        for node in tree.body:
            if isinstance(node, (ast.Import, ast.ImportFrom)):
                names = [a.name for a in getattr(node, "names", [])]
                mod = getattr(node, "module", None)
                self.assertNotIn("unclassified_form_population_census",
                                 names + [mod],
                                 "ввоз соседа поднят на верхний уровень")
                self.assertNotIn("heading_form_census", names + [mod],
                                 "ввоз переписи поднят на верхний уровень")

    def test_the_gate_writes_nothing(self):
        src = open(_SRC, encoding="utf-8").read()
        tree = ast.parse(src)
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            fn = node.func
            name = getattr(fn, "id", None) or getattr(fn, "attr", None)
            if name in {"atomic_save", "remove", "unlink", "rmtree", "write"}:
                self.fail(f"прибор ПИШЕТ: {name}")
            if name == "open":
                mode = ""
                if len(node.args) > 1 and isinstance(node.args[1], ast.Constant):
                    mode = str(node.args[1].value)
                for kw in node.keywords:
                    if kw.arg == "mode" and isinstance(kw.value, ast.Constant):
                        mode = str(kw.value.value)
                self.assertNotIn("w", mode, "прибор открывает файл НА ЗАПИСЬ")
                self.assertNotIn("a", mode, "прибор открывает файл НА ДОПИСКУ")


class WiredIntoThePopulationProber(unittest.TestCase):
    """Проводка НАЗЫВАЕТ отказ и НЕ ДВИГАЕТ ни одного числа потолка."""

    @classmethod
    def setUpClass(cls):
        cls.P = _load("unclassified_form_population_census", _POP_SRC)

    def _report(self):
        return {
            "shapes": [("alpha", "зачем alpha"), ("beta", "зачем beta")],
            "by_shape": {"alpha": 10, "beta": 7},
        }

    def test_the_census_asks_the_gate_about_every_named_candidate(self):
        asked = []

        class _Gate:
            KIND_REJECTED = "rejected"
            KIND_NOT_ASKED = "not_asked"
            KIND_UNMEASURED = "unmeasured"

            @staticmethod
            def rejection_verdict(form, *, root):
                asked.append(form)
                return "not_asked", None, "сцена"

        out = self.P.rejection_gate(self._report(), "/nowhere", gate=_Gate())
        self.assertEqual(asked, ["alpha", "beta"])
        self.assertEqual(out["asked"], 2)

    def test_the_largest_unrejected_excludes_rejected(self):
        class _Gate:
            KIND_REJECTED = "rejected"
            KIND_NOT_ASKED = "not_asked"
            KIND_UNMEASURED = "unmeasured"

            @staticmethod
            def rejection_verdict(form, *, root):
                if form == "alpha":
                    return "rejected", {"adr": 1378}, "форма 'alpha' ОТВЕРГНУТА"
                return "not_asked", None, "сцена"

        out = self.P.rejection_gate(self._report(), "/nowhere", gate=_Gate())
        self.assertEqual(out["rejected"], ["alpha"])
        self.assertEqual(out["largest_unrejected"], ("beta", 7))

    def test_an_unmeasured_form_stays_among_the_unrejected(self):
        # НЕ ИЗМЕРЕНО не есть отказ: вычти его — и прибор соврал бы в сторону
        # «кандидатов меньше, чем есть».
        class _Gate:
            KIND_REJECTED = "rejected"
            KIND_NOT_ASKED = "not_asked"
            KIND_UNMEASURED = "unmeasured"

            @staticmethod
            def rejection_verdict(form, *, root):
                return "unmeasured", None, f"{form}: причина сцены"

        out = self.P.rejection_gate(self._report(), "/nowhere", gate=_Gate())
        self.assertEqual(out["rejected"], [])
        self.assertEqual(out["largest_unrejected"], ("alpha", 10))
        self.assertEqual(len(out["unmeasured"]), 2)

    def test_a_gate_that_cannot_be_imported_is_a_named_third_outcome(self):
        # «Гейта нет» обязано дойти до читателя ПРИЧИНОЙ, а не исключением и
        # не молчанием: молчание сделало бы «не спрашивали» неотличимым от
        # «спросили и чисто».
        original = self.P.rejection_door
        try:
            self.P.rejection_door = lambda: (None, "причина сцены: дверь нема")
            out = self.P.rejection_gate(self._report(), "/nowhere")
        finally:
            self.P.rejection_door = original
        self.assertEqual(out["asked"], 0)
        self.assertEqual(out["unmeasured"], ["причина сцены: дверь нема"])
        self.assertIsNone(out["largest_unrejected"])

    def test_the_same_scene_with_a_live_door_DOES_ask(self):
        # Обратная половина: проба выше зеленела бы и на гейте, который не
        # спрашивает НИКОГДА.
        out = self.P.rejection_gate(self._report(), _ROOT)
        self.assertEqual(out["asked"], 2)
        self.assertEqual(out["unmeasured"], [])

    def test_measure_does_not_ask_the_gate(self):
        # ⚠️ ЦЕНА, А НЕ СТИЛЬ (урок ADR-1384): `measure()` зовёт перепись, а
        # перепись зовёт ЭТОТ прибор — спроси гейт оттуда, и каждый чужой
        # читатель замера платил бы чтением чужих страниц решений.
        tree = ast.parse(open(_POP_SRC, encoding="utf-8").read())
        fn = next(n for n in ast.walk(tree)
                  if isinstance(n, ast.FunctionDef) and n.name == "measure")
        called = {getattr(c.func, "id", None) or getattr(c.func, "attr", None)
                  for c in ast.walk(fn) if isinstance(c, ast.Call)}
        self.assertNotIn("rejection_gate", called)
        self.assertNotIn("rejection_door", called)

    def test_main_does_ask_the_gate(self):
        # Обратная половина: «не в measure()» без «а где-то есть» означало бы
        # гейт, который не спрашивается НИКОГДА.
        tree = ast.parse(open(_POP_SRC, encoding="utf-8").read())
        fn = next(n for n in ast.walk(tree)
                  if isinstance(n, ast.FunctionDef) and n.name == "main")
        called = {getattr(c.func, "id", None) or getattr(c.func, "attr", None)
                  for c in ast.walk(fn) if isinstance(c, ast.Call)}
        self.assertIn("rejection_gate", called)

    def test_the_gate_moves_no_number_of_the_ceiling(self):
        report = {
            "tally": {self.P.BEARING_NONE: 9000,
                      self.P.BEARING_CANDIDATE: 700,
                      self.P.BEARING_UNNAMED: 300},
        }
        before = self.P.ceiling(report)
        report["rejection_gate"] = {"asked": 2, "by_form": {}, "rejected": [],
                                    "unmeasured": [], "largest_unrejected": None}
        self.assertEqual(self.P.ceiling(report), before)

    def test_the_census_keeps_no_copy_of_the_registry(self):
        tree = ast.parse(open(_POP_SRC, encoding="utf-8").read())
        assigned = {t.id for n in ast.walk(tree)
                    if isinstance(n, ast.Assign)
                    for t in n.targets if isinstance(t, ast.Name)}
        self.assertNotIn("REJECTED_FORMS", assigned)

    def _rendered(self, kind="rejected"):
        """Отчёт НАСТОЯЩЕГО замера на одноразовом дереве + ответ гейта-сцены."""
        root = tempfile.mkdtemp(prefix="c1574scene_")
        try:
            page = os.path.join(root, "page.md")
            with open(page, "w", encoding="utf-8") as fh:
                fh.write("## Всё про инв. #17 и про него же\n\nтело\n")
            report = self.P.measure(root, ("**/*.md",))

            class _Gate:
                KIND_REJECTED = "rejected"
                KIND_NOT_ASKED = "not_asked"
                KIND_UNMEASURED = "unmeasured"

                @staticmethod
                def rejection_verdict(form, *, root):
                    if form != "invariant":
                        return "not_asked", None, "сцена: не названа"
                    if kind == "rejected":
                        return ("rejected", {"adr": 1378},
                                "форма 'invariant' ОТВЕРГНУТА ADR-1378: "
                                "причина сцены")
                    return "unmeasured", None, "сцена: причина НЕ ИЗМЕРЕНО"

            report["rejection_gate"] = self.P.rejection_gate(
                report, root, gate=_Gate())
            return self.P.render(report)
        finally:
            shutil.rmtree(root, ignore_errors=True)

    def test_the_report_names_the_refusal_NEXT_TO_the_population(self):
        text = self._rendered()
        lines = text.splitlines()
        idx = next(i for i, l in enumerate(lines) if "invariant" in l and
                   "номер инварианта" in l)
        # Отказ обязан попасться читателю ТАМ ЖЕ, где он смотрит на число, —
        # строкой НИЖЕ, а не абзацем в конце отчёта.
        self.assertIn("ОТВЕРГНУТА ADR-1378", lines[idx + 1])

    def test_the_report_names_the_refusal_UNDER_the_verdict_too(self):
        text = self._rendered()
        lines = text.splitlines()
        vi = next(i for i, l in enumerate(lines) if l.strip().startswith(
            "вердикт:"))
        tail = "\n".join(lines[vi:])
        # Строка вердикта называет КРУПНЕЙШЕГО кандидата; прочитавший её ОДНУ
        # унёс бы отсюда ровно ту ошибку, против которой написан ADR-1385.
        self.assertIn("ТРЕТИЙ ГЕЙТ", tail)
        self.assertIn("крупнейший НЕ ОТВЕРГНУТЫЙ", tail)

    def test_an_unmeasured_gate_reaches_the_reader_with_its_cause(self):
        # ⚠️ ПОЗИЦИЯ ЕСТЬ ЧАСТЬ УТВЕРЖДЕНИЯ. Причина печатается ДВАЖДЫ — рядом
        # с населением формы и ПОД ВЕРДИКТОМ, — и проверка «встречается
        # где-нибудь в тексте» не различает их: снятие второй печати пережило
        # такую проверку, потому что первая цела.
        text = self._rendered(kind="unmeasured")
        lines = text.splitlines()
        idx = next(i for i, l in enumerate(lines) if "invariant" in l and
                   "номер инварианта" in l)
        self.assertIn("ОТВЕРГНУТОСТЬ НЕ ИЗМЕРЕНА", lines[idx + 1])
        vi = next(i for i, l in enumerate(lines)
                  if l.strip().startswith("вердикт:"))
        tail = "\n".join(lines[vi:])
        self.assertIn("ТРЕТИЙ ГЕЙТ НЕ ИЗМЕРЕН", tail)
        self.assertIn("причина НЕ ИЗМЕРЕНО", tail)

    def test_a_clean_gate_says_not_asked_is_not_permission(self):
        # Обратная половина: когда отвергнутых нет, читатель обязан получить
        # «НЕ СПРАШИВАЛИ у всех», а не молчание.
        report = {"shapes": [("alpha", "зачем")], "by_shape": {"alpha": 3}}

        class _Gate:
            KIND_REJECTED = "rejected"
            KIND_NOT_ASKED = "not_asked"
            KIND_UNMEASURED = "unmeasured"

            @staticmethod
            def rejection_verdict(form, *, root):
                return "not_asked", None, "сцена"

        out = self.P.rejection_gate(report, "/nowhere", gate=_Gate())
        self.assertEqual(out["rejected"], [])
        self.assertEqual(out["asked"], 1)

    def test_the_censuss_import_of_the_gate_is_lazy(self):
        # Обратная сторона той же пары: ленив обязан быть КАЖДЫЙ из двух
        # ввозов, и проверять это надо у каждого отдельно.
        tree = ast.parse(open(_POP_SRC, encoding="utf-8").read())
        for node in tree.body:
            if isinstance(node, (ast.Import, ast.ImportFrom)):
                names = [a.name for a in getattr(node, "names", [])]
                mod = getattr(node, "module", None)
                self.assertNotIn("rejected_form_registry", names + [mod],
                                 "ввоз гейта поднят на верхний уровень")

    def test_the_rejection_door_asks_its_names(self):
        import types
        stub = types.ModuleType("rejected_form_registry")
        saved = sys.modules.get("rejected_form_registry")
        sys.modules["rejected_form_registry"] = stub
        try:
            mod, why = self.P.rejection_door()
        finally:
            if saved is None:
                del sys.modules["rejected_form_registry"]
            else:
                sys.modules["rejected_form_registry"] = saved
        self.assertIsNone(mod)
        self.assertIn("rejection_verdict", why)

    def test_the_rejection_door_returns_the_very_gate_module(self):
        mod, why = self.P.rejection_door()
        self.assertIsNone(why)
        import rejected_form_registry as direct
        # «Та же ли дверь» отвечает ТОЛЬКО `is`: сверка имён (`__qualname__`,
        # `__module__`) пережила бы чужую `def` с тем же именем.
        self.assertIs(mod, direct)
        self.assertIs(mod.rejection_verdict, direct.rejection_verdict)


if __name__ == "__main__":
    unittest.main()

#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Батарея ТРЕТЬЕГО ГЕЙТА В ТОЧКЕ ПРИНЯТИЯ формы заголовка (ADR-1386).

Каждая проба — утверждение О ПРЕДМЕТЕ, а не о форме кода. Предмет: гейт
«а не отвергнута ли эта форма уже» (реестр отвергнутого, ADR-1385) спрашивался
ТОЛЬКО из прибора населения — то есть из того, кто форму ПРЕДЛАГАЕТ. Принятие
же происходит РОВНО ОДНОЙ строкой в переписи форм — `ADOPTED_UNIT_FORMS`, —
и у этой строки вопрос не задавал НИ ОДИН прибор.

Несущее различие, вокруг которого собрана половина проб: **род находки у двух
читателей реестра РАЗНЫЙ**. Соседу «форма отвергнута И проведена» есть
`unmeasured` (противоречие ЗАПИСИ), а точке принятия ровно это сочетание есть
НАХОДКА (мы судим заголовки ложной единицей). Поэтому точка принятия зовёт
ДВЕ ЧИСТЫЕ двери гейта, а не его `rejection_verdict`, у которого род
`rejected` про проведённую форму НЕДОСТИЖИМ по построению.

Положительные контроли идут В ОБЕ СТОРОНЫ у каждой несущей двери: находка
воспроизводится на НАСТОЯЩЕМ дереве с настоящим решением И исчезает, когда
байты решения якоря не несут; «не спрашивали» считается ОТДЕЛЬНО и не
схлопывается ни в находку, ни в разрешение; проводка НЕ ДВИГАЕТ ни одного
числа переписи.

Часов прибор не спрашивает ни одной дверью, и литеральных дат в батарее нет:
предмет есть ОТВЕРГНУТОСТЬ принятой формы, а не свежесть чего-либо, — поэтому
претензия `injected-clock` здесь была бы ЛОЖНОЙ: инъектировать нечего.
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
_CENSUS_SRC = os.path.join(_SCRIPTS, "heading_form_census.py")
_GATE_SRC = os.path.join(_SCRIPTS, "rejected_form_registry.py")
if _SCRIPTS not in sys.path:
    sys.path.insert(0, _SCRIPTS)


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


C = _load("heading_form_census_under_test", _CENSUS_SRC)
G = _load("rejected_form_registry_under_test", _GATE_SRC)

#: Якоря записи-образца. Набраны ЗДЕСЬ, потому что сцена сама пишет решение и
#: обязана положить в него ровно то, что запись потребует.
_A1 = "форма `moment`"
_A2 = "ОТВЕРГНУТА"


def _entry(form="moment", adr=1378, reason="причина названа",
           anchors=(_A1, _A2)):
    return {"form": form, "adr": adr, "reason": reason,
            "anchors": tuple(anchors)}


def _tree_with_adr(number, body):
    """Одноразовое дерево с ОДНОЙ страницей решения. Чистит вызывающий."""
    root = tempfile.mkdtemp(prefix="c1575adopt_")
    dec = os.path.join(root, "docs", "decisions")
    os.makedirs(dec)
    with open(os.path.join(dec, f"ADR-{number}-scene.md"), "w",
              encoding="utf-8") as fh:
        fh.write(body)
    return root


class _GateStub:
    """Заглушка реестра: ОБЕ чистые двери и свой перечень записей.

    ⚠️ Заглушка несёт ИМЕННО те двери, которые спрашивает `rejection_door`, —
    иначе проба краснела бы НЕ НА СВОЁМ предмете (урок: заглушка без чужих
    дверей обрывает зов раньше предмета).
    """

    REJECTED_FORMS = ()

    def __init__(self, entries=(), evidenced=True, why=None):
        self._entries = tuple(entries)
        self._evidenced = evidenced
        self._why = why or "сцена объявила претензию непроверяемой"

    def entry_for(self, form, registry=None):
        for e in self._entries:
            if e.get("form") == form:
                return e
        return None

    def entry_is_evidenced(self, entry, *, root):
        if self._evidenced:
            return True, None
        return False, self._why


# ═══════════════════════════════════════════════════════════════════════════
# 1. ПРЕДМЕТ: вопрос задаётся У ТОЙ САМОЙ СТРОКИ, которой форма принимается
# ═══════════════════════════════════════════════════════════════════════════

class TheGateAsksTheAcceptanceLine(unittest.TestCase):

    def test_default_forms_are_the_adopted_line_and_the_choice_is_printed(self):
        """Умолчание — РОВНО `ADOPTED_UNIT_FORMS`, и выбор НАПЕЧАТАН."""
        out = C.adoption_gate(_ROOT, gate=_GateStub())
        self.assertEqual(tuple(out["forms"]), tuple(C.ADOPTED_UNIT_FORMS))
        self.assertIn("ADOPTED_UNIT_FORMS", out["forms_source"])

    def test_the_form_list_is_an_input_and_the_input_choice_is_printed_too(self):
        """Перечень — ВХОД, и подменённый выбор печатается ИНАЧЕ."""
        out = C.adoption_gate(_ROOT, forms=("moment",), gate=_GateStub())
        self.assertEqual(out["forms"], ["moment"])
        self.assertEqual(out["forms_source"], "ВХОД")
        self.assertNotIn("ADOPTED_UNIT_FORMS", out["forms_source"])

    def test_each_adopted_form_gets_its_own_answer_not_a_summary_yes_no(self):
        """Формы опрашиваются ПО ОДНОЙ: ответ ПОИМЁННЫЙ у каждой."""
        out = C.adoption_gate(_ROOT, forms=("registry", "moment"),
                              gate=_GateStub([_entry("moment")]))
        self.assertEqual(out["asked"], 2)
        self.assertEqual(sorted(out["by_form"]), ["moment", "registry"])
        self.assertEqual(out["by_form"]["registry"]["kind"], C.ADOPTION_CLEAN)
        self.assertEqual(out["by_form"]["moment"]["kind"], C.ADOPTION_REJECTED)

    def test_the_adopted_line_is_really_the_acceptance_act(self):
        """`ADOPTED_UNIT_FORMS` и `CANDIDATE_UNIT_NAMES` НЕ ПЕРЕСЕКАЮТСЯ.

        Если бы форма числилась разом принятой и кандидатской, «та самая
        строка» называла бы два состояния сразу, и гейт спрашивал бы не о
        принятии.
        """
        self.assertEqual(
            set(C.ADOPTED_UNIT_FORMS) & set(C.CANDIDATE_UNIT_NAMES), set(),
            "принятая форма не может оставаться кандидатской")


# ═══════════════════════════════════════════════════════════════════════════
# 2. ТРИ РОДА, И ТРЕТИЙ ВО ВТОРОЙ НЕ СХЛОПЫВАЕТСЯ (инв. #17)
# ═══════════════════════════════════════════════════════════════════════════

class ThreeKindsStayApart(unittest.TestCase):

    def test_registry_silent_about_an_adopted_form_is_not_a_permission(self):
        """«Не спрашивали» — НЕ «принимать было можно»."""
        out = C.adoption_gate(_ROOT, forms=("moment",), gate=_GateStub())
        row = out["by_form"]["moment"]
        self.assertEqual(row["kind"], C.ADOPTION_CLEAN)
        self.assertNotEqual(row["kind"], C.ADOPTION_REJECTED)
        self.assertIn("НЕ СПРАШИВАЛИ", row["why"])
        self.assertEqual(out["rejected"], [])
        self.assertEqual(out["unmeasured"], [])

    def test_named_but_unverifiable_claim_is_unmeasured_not_a_finding(self):
        """Претензию сверить нечем ⇒ НЕ ИЗМЕРЕНО с причиной, а НЕ находка."""
        out = C.adoption_gate(
            _ROOT, forms=("moment",),
            gate=_GateStub([_entry("moment")], evidenced=False,
                           why="байты ADR якоря НЕ НЕСУТ"))
        row = out["by_form"]["moment"]
        self.assertEqual(row["kind"], C.ADOPTION_UNMEASURED)
        self.assertEqual(out["rejected"], [])
        self.assertEqual(len(out["unmeasured"]), 1)
        self.assertIn("якоря НЕ НЕСУТ", out["unmeasured"][0])

    def test_named_and_evidenced_is_the_finding(self):
        """Назван И СВЕРЕНО ⇒ НАХОДКА, и она называет ADR и причину."""
        out = C.adoption_gate(
            _ROOT, forms=("moment",),
            gate=_GateStub([_entry("moment", adr=1378,
                                   reason="единица была бы ролью, не предметом")]))
        row = out["by_form"]["moment"]
        self.assertEqual(row["kind"], C.ADOPTION_REJECTED)
        self.assertEqual(out["rejected"], ["moment"])
        self.assertEqual(row["adr"], 1378)
        self.assertIn("1378", row["why"])
        self.assertIn("единица была бы ролью", row["why"])

    def test_the_kinds_tuple_names_every_kind_the_gate_can_return(self):
        """Перечень родов ЗАМКНУТ: род вне него читателю не объявлен."""
        seen = set()
        seen.add(C.adoption_gate(_ROOT, forms=("moment",),
                                 gate=_GateStub())["by_form"]["moment"]["kind"])
        seen.add(C.adoption_gate(
            _ROOT, forms=("moment",),
            gate=_GateStub([_entry("moment")]))["by_form"]["moment"]["kind"])
        seen.add(C.adoption_gate(
            _ROOT, forms=("moment",),
            gate=_GateStub([_entry("moment")], evidenced=False),
        )["by_form"]["moment"]["kind"])
        self.assertEqual(seen, set(C.ADOPTION_KINDS))
        self.assertEqual(len(set(C.ADOPTION_KINDS)), 3)


# ═══════════════════════════════════════════════════════════════════════════
# 3. ПОЧЕМУ НЕ `rejection_verdict`: род находки у двух читателей РАЗНЫЙ
# ═══════════════════════════════════════════════════════════════════════════

class TheTwoReadersAnswerDifferentlyOnPurpose(unittest.TestCase):

    def test_the_neighbour_calls_the_same_case_unmeasured(self):
        """У соседа «отвергнута И проведена» = `unmeasured`, не `rejected`.

        Это и есть причина, по которой точка принятия зовёт чистые двери:
        позови она `rejection_verdict` — род находки был бы НЕДОСТИЖИМ, и
        гейт молчал бы о предмете, ради которого поставлен.
        """
        body = f"{_A1} {_A2} по существу\n"
        root = _tree_with_adr(1378, body)
        try:
            kind, _entry_, why = G.rejection_verdict(
                "moment", root=root, registry=(_entry("moment"),), census=C)
            self.assertEqual(kind, G.KIND_UNMEASURED)
            self.assertIn("FORM_ORDER", why)
        finally:
            shutil.rmtree(root, ignore_errors=True)

    def test_the_acceptance_point_calls_the_same_case_a_finding(self):
        """Та же запись, то же дерево — у точки принятия это НАХОДКА."""
        body = f"{_A1} {_A2} по существу\n"
        root = _tree_with_adr(1378, body)
        try:
            out = C.adoption_gate(root, forms=("moment",), gate=G)
            self.assertEqual(out["by_form"]["moment"]["kind"],
                             C.ADOPTION_CLEAN,
                             "боевой реестр формы `moment` не называет")
            # А теперь та же дверь с записью сцены — противоположный ответ.
            class _WithEntry:
                REJECTED_FORMS = (_entry("moment"),)
                entry_for = staticmethod(
                    lambda form, registry=None: G.entry_for(
                        form, (_entry("moment"),)))
                entry_is_evidenced = staticmethod(G.entry_is_evidenced)
            out2 = C.adoption_gate(root, forms=("moment",), gate=_WithEntry())
            self.assertEqual(out2["by_form"]["moment"]["kind"],
                             C.ADOPTION_REJECTED)
            self.assertEqual(out2["rejected"], ["moment"])
        finally:
            shutil.rmtree(root, ignore_errors=True)

    def test_the_finding_disappears_when_the_decision_lacks_the_anchor(self):
        """Обратная половина НА НАСТОЯЩЕМ ДЕРЕВЕ: нет якоря ⇒ НЕ ИЗМЕРЕНО."""
        root = _tree_with_adr(1378, f"{_A1} тут про другое\n")
        try:
            class _WithEntry:
                REJECTED_FORMS = (_entry("moment"),)
                entry_for = staticmethod(
                    lambda form, registry=None: G.entry_for(
                        form, (_entry("moment"),)))
                entry_is_evidenced = staticmethod(G.entry_is_evidenced)
            out = C.adoption_gate(root, forms=("moment",), gate=_WithEntry())
            self.assertEqual(out["by_form"]["moment"]["kind"],
                             C.ADOPTION_UNMEASURED)
            self.assertEqual(out["rejected"], [])
            self.assertTrue(out["unmeasured"])
            self.assertIn("НЕ НЕСУТ", out["unmeasured"][0])
        finally:
            shutil.rmtree(root, ignore_errors=True)

    def test_the_finding_disappears_when_the_decision_is_absent(self):
        """Вторая обратная половина: названного ADR в дереве НЕТ."""
        root = tempfile.mkdtemp(prefix="c1575empty_")
        try:
            class _WithEntry:
                REJECTED_FORMS = (_entry("moment"),)
                entry_for = staticmethod(
                    lambda form, registry=None: G.entry_for(
                        form, (_entry("moment"),)))
                entry_is_evidenced = staticmethod(G.entry_is_evidenced)
            out = C.adoption_gate(root, forms=("moment",), gate=_WithEntry())
            self.assertEqual(out["by_form"]["moment"]["kind"],
                             C.ADOPTION_UNMEASURED)
            self.assertIn("НЕТ", out["unmeasured"][0])
        finally:
            shutil.rmtree(root, ignore_errors=True)


# ═══════════════════════════════════════════════════════════════════════════
# 4. ВЕРДИКТ: находка о МЕРКЕ старше ответа о ДЕРЕВЕ, НЕ ИЗМЕРЕНО не держит
# ═══════════════════════════════════════════════════════════════════════════

def _report(lo_headings=5, unmeasured=()):
    """Минимальный отчёт переписи с НЕПУСТЫМ предметом (вердикт был бы 1)."""
    tally = {name: 0 for name in C.FORM_ORDER}
    for form in C.SUBJECT_FORMS:
        tally[form] = 1
    return {
        "root": _ROOT,
        "surface": ["**/*.md"],
        "rubric_pages": C.DEFAULT_RUBRIC_PAGES,
        "form_order": list(C.FORM_ORDER),
        "tree_heads": ["docs"],
        "samples": {name: [] for name in C.FORM_ORDER},
        "tally": tally, "headings": lo_headings, "pages": 1,
        "unmeasured": list(unmeasured),
    }


class TheVerdictNamesTheInstrumentBeforeTheTree(unittest.TestCase):

    def test_a_rejected_adopted_form_sets_its_own_exit_code(self):
        rep = _report()
        rep["adoption_gate"] = C.adoption_gate(
            _ROOT, forms=("moment",), gate=_GateStub([_entry("moment")]))
        code, line = C.verdict(rep)
        self.assertEqual(code, C.EXIT_ADOPTED_FORM_REJECTED)
        self.assertEqual(code, 3)
        self.assertIn("МЕРКЕ", line)
        self.assertIn("moment", line)
        self.assertIn("1378", line)

    def test_the_instrument_finding_outranks_the_subject_answer(self):
        """Код 3 старше кода 1: иначе мерку выдали бы за целую."""
        rep = _report()
        clean = C.verdict(dict(rep))
        self.assertEqual(clean[0], 1, "без гейта предмет даёт код 1")
        rep["adoption_gate"] = C.adoption_gate(
            _ROOT, forms=("moment",), gate=_GateStub([_entry("moment")]))
        self.assertEqual(C.verdict(rep)[0], 3)

    def test_gate_unmeasured_does_not_hold_the_verdict_but_is_printed(self):
        """НЕ ИЗМЕРЕНО гейта вердикта НЕ держит — и причина ПЕЧАТАЕТСЯ."""
        rep = _report()
        rep["adoption_gate"] = C.adoption_gate(
            _ROOT, forms=("moment",),
            gate=_GateStub([_entry("moment")], evidenced=False,
                           why="сцена: ADR не прочитан"))
        code, _line = C.verdict(rep)
        self.assertEqual(code, 1, "сбой ввоза не вправе гасить верный ответ")
        text = C.render(rep)
        self.assertIn("ТОЧКА ПРИНЯТИЯ НЕ ИЗМЕРЕНА", text)
        self.assertIn("ADR не прочитан", text)

    def test_a_report_without_the_gate_keeps_the_old_verdict(self):
        """Отчёт БЕЗ оси судится как прежде: проводка не ломает соседей."""
        rep = _report()
        self.assertNotIn("adoption_gate", rep)
        self.assertEqual(C.verdict(rep)[0], 1)
        rep2 = _report(unmeasured=("причина",))
        rep2["tally"] = {name: 0 for name in C.FORM_ORDER}
        self.assertEqual(C.verdict(rep2)[0], 2)


class TheFindingIsReadableWhereTheReaderLooks(unittest.TestCase):

    def test_the_rejected_form_is_named_in_the_head_of_the_verdict_line(self):
        """Имя отвергнутой формы стои́т В ГОЛОВЕ строки вердикта.

        Урок #1407: «токен есть где-нибудь в тексте» не различает ПОЗИЦИЮ, а
        читатель видит первую строку.
        """
        rep = _report()
        rep["adoption_gate"] = C.adoption_gate(
            _ROOT, forms=("moment",), gate=_GateStub([_entry("moment")]))
        _code, line = C.verdict(rep)
        head = line[:120]
        self.assertIn("moment", head)
        self.assertIn("ОТВЕРГНУТОЙ", head)

    def test_render_prints_every_asked_form_and_the_printed_choice(self):
        rep = _report()
        # ⚠️ ФОРМЫ НЕ ПОДМЕНЯЮТСЯ: предмет пробы — НАПЕЧАТАННЫЙ выбор
        # УМОЛЧАНИЯ, а вход печатается ИНАЧЕ и сцену бы подменил.
        rep["adoption_gate"] = C.adoption_gate(
            _ROOT, gate=_GateStub([_entry("moment")]))
        text = C.render(rep)
        self.assertIn("ТОЧКЕ ПРИНЯТИЯ", text)
        self.assertIn("ADOPTED_UNIT_FORMS", text)
        for form in ("registry", "moment"):
            self.assertIn(f"ПРИНЯТА {form}", text)


# ═══════════════════════════════════════════════════════════════════════════
# 5. ДВЕРИ: ОДНА реализация, ленивый ввоз, отсутствие двери = НЕ ИЗМЕРЕНО
# ═══════════════════════════════════════════════════════════════════════════

class TheDoorsAreSingleAndBorrowed(unittest.TestCase):

    def test_the_census_borrows_the_very_same_functions_by_identity(self):
        """«Та же ли реализация» отвечает ТОЛЬКО `is`, а не имя.

        Сверка `__qualname__` пережила бы мутанта, заведшего свою `def` с тем
        же именем (урок #1385).
        """
        gate, why = C.rejection_door()
        self.assertIsNone(why, why)
        import rejected_form_registry as canon
        self.assertIs(gate.entry_for, canon.entry_for)
        self.assertIs(gate.entry_is_evidenced, canon.entry_is_evidenced)

    def test_the_gate_calls_both_borrowed_doors(self):
        """Обе двери РЕАЛЬНО зовутся — меряется AST, а не докстрингом.

        Урок #1217: мерка подстрокой зачла бы упоминание имени в комментарии
        за зов.
        """
        tree = ast.parse(open(_CENSUS_SRC, encoding="utf-8").read())
        for node in ast.walk(tree):
            if isinstance(node, ast.FunctionDef) and node.name == "adoption_gate":
                attrs = {sub.func.attr for sub in ast.walk(node)
                         if isinstance(sub, ast.Call)
                         and isinstance(sub.func, ast.Attribute)}
                self.assertIn("entry_for", attrs)
                self.assertIn("entry_is_evidenced", attrs)
                return
        self.fail("функции adoption_gate в переписи нет")

    def test_the_neighbour_routes_through_the_same_evidence_door(self):
        """`rejection_verdict` тоже ЗОВЁТ дверь, а не несёт вторую копию.

        Разойдись они — гейт и точка принятия приняли бы претензию по РАЗНЫМ
        правилам, и «сверено» значило бы разное у двух читателей одного
        реестра.
        """
        tree = ast.parse(open(_GATE_SRC, encoding="utf-8").read())
        for node in ast.walk(tree):
            if isinstance(node, ast.FunctionDef) and node.name == "rejection_verdict":
                names = {sub.func.id for sub in ast.walk(node)
                         if isinstance(sub, ast.Call)
                         and isinstance(sub.func, ast.Name)}
                self.assertIn("entry_is_evidenced", names)
                self.assertNotIn("adr_path", names,
                                 "своя копия сверки вернулась бы в вердикт")
                return
        self.fail("функции rejection_verdict в реестре нет")

    def test_the_census_has_no_copy_of_the_anchor_check(self):
        """Своей сверки якорей у переписи НЕТ — меряется AST, не глазами."""
        tree = ast.parse(open(_CENSUS_SRC, encoding="utf-8").read())
        names = {n.name for n in ast.walk(tree)
                 if isinstance(n, ast.FunctionDef)}
        self.assertNotIn("entry_is_evidenced", names)
        self.assertNotIn("entry_for", names)
        self.assertNotIn("adr_path", names)

    def test_the_import_of_the_registry_is_lazy(self):
        """Верхнеуровневого ввоза реестра НЕТ: кольцо уронило бы ОБА прибора."""
        tree = ast.parse(open(_CENSUS_SRC, encoding="utf-8").read())
        top = []
        for node in tree.body:
            if isinstance(node, ast.Import):
                top += [a.name for a in node.names]
            elif isinstance(node, ast.ImportFrom):
                top.append(node.module or "")
        self.assertNotIn("rejected_form_registry", top)

    def test_the_lazy_import_really_closes_the_ring(self):
        """Контроль кольца: сосед ввозит перепись, перепись — соседа.

        Оба ввоза ленивы, поэтому оба прибора обязаны подниматься СВЕЖИМИ в
        любом порядке. Сломай ленивость — эта проба краснеет импортом.
        """
        for first, second in (("heading_form_census", "rejected_form_registry"),
                              ("rejected_form_registry", "heading_form_census")):
            saved = {k: sys.modules.pop(k, None)
                     for k in (first, second,
                               "unclassified_form_population_census")}
            try:
                __import__(first)
                __import__(second)
            finally:
                for k, v in saved.items():
                    if v is not None:
                        sys.modules[k] = v
                    else:
                        sys.modules.pop(k, None)

    def test_a_missing_door_is_unmeasured_with_a_named_cause(self):
        """Заглушка БЕЗ двери ⇒ НЕ ИЗМЕРЕНО с НАЗВАННОЙ дверью в причине."""
        import types
        for missing in ("entry_for", "entry_is_evidenced", "REJECTED_FORMS"):
            stub = types.ModuleType("rejected_form_registry")
            for name in ("entry_for", "entry_is_evidenced"):
                if name != missing:
                    setattr(stub, name, lambda *a, **k: None)
            if missing != "REJECTED_FORMS":
                stub.REJECTED_FORMS = ()
            saved = sys.modules.get("rejected_form_registry")
            sys.modules["rejected_form_registry"] = stub
            try:
                _mod, why = C.rejection_door()
            finally:
                if saved is not None:
                    sys.modules["rejected_form_registry"] = saved
                else:
                    sys.modules.pop("rejected_form_registry", None)
            self.assertIsNotNone(why, f"дверь {missing!r} пропала молча")
            self.assertIn(missing, why)

    def test_an_unimportable_registry_reaches_the_reader_as_a_third_outcome(self):
        """Гейт не ввезён ⇒ причина доходит до отчёта, а не падение."""
        class _Broken:
            pass
        out = C.adoption_gate(_ROOT, forms=("moment",), gate=None)
        self.assertIn("by_form", out)
        # Сцена «не ввезён» — через подмену модуля на объект без дверей.
        import types
        stub = types.ModuleType("rejected_form_registry")
        saved = sys.modules.get("rejected_form_registry")
        sys.modules["rejected_form_registry"] = stub
        try:
            out2 = C.adoption_gate(_ROOT, forms=("moment",))
        finally:
            if saved is not None:
                sys.modules["rejected_form_registry"] = saved
            else:
                sys.modules.pop("rejected_form_registry", None)
        self.assertEqual(out2["by_form"], {})
        self.assertTrue(out2["unmeasured"])


# ═══════════════════════════════════════════════════════════════════════════
# 6. ЦЕНА И МЕСТО ЗОВА: гейт не обходит дерево и зовётся в main(), не в census()
# ═══════════════════════════════════════════════════════════════════════════

class TheGateIsCheapAndStandsWhereItWasPut(unittest.TestCase):

    def _calls_inside(self, func_name):
        tree = ast.parse(open(_CENSUS_SRC, encoding="utf-8").read())
        for node in ast.walk(tree):
            if isinstance(node, ast.FunctionDef) and node.name == func_name:
                out = set()
                for sub in ast.walk(node):
                    if isinstance(sub, ast.Call):
                        fn = sub.func
                        if isinstance(fn, ast.Name):
                            out.add(fn.id)
                        elif isinstance(fn, ast.Attribute):
                            out.add(fn.attr)
                return out
        self.fail(f"функции {func_name!r} в переписи нет")

    def test_the_gate_is_called_from_main(self):
        self.assertIn("adoption_gate", self._calls_inside("main"))

    def test_the_gate_is_not_called_from_census(self):
        """Урок ADR-1384: соседи зовут `census()` ради ЧИСЕЛ."""
        self.assertNotIn("adoption_gate", self._calls_inside("census"))

    def test_the_gate_never_walks_the_tree(self):
        """Дерево гейтом не обходится НИ РАЗУ — ни `_walk`, ни `os.walk`."""
        calls = self._calls_inside("adoption_gate")
        for banned in ("_walk", "walk", "listdir", "glob"):
            self.assertNotIn(banned, calls)

    def test_the_gate_writes_nothing_and_asks_no_clock(self):
        tree = ast.parse(open(_CENSUS_SRC, encoding="utf-8").read())
        for node in ast.walk(tree):
            if isinstance(node, ast.FunctionDef) and node.name == "adoption_gate":
                src = ast.dump(node)
                for banned in ("'now'", "'utcnow'", "'time'", "'write'",
                               "'Popen'", "'run'", "'system'"):
                    self.assertNotIn(banned, src, banned)
                return
        self.fail("функции adoption_gate в переписи нет")


if __name__ == "__main__":
    unittest.main()

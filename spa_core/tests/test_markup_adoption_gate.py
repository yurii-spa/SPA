#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Батарея ГЕЙТА В ТОЧКЕ ПРИНЯТИЯ ФОРМЫ №2 — таблица `MARKUP_REGISTRIES`
(ADR-1390).

Каждая проба — утверждение О ПРЕДМЕТЕ, а не о форме кода. Предмет: перепись
точек принятия формы (ADR-1388/1389) насчитала на умолчании охвата ДЕСЯТЬ
строк-актов, которыми форма заголовка входит в ось, и НАЗВАЛА СЕМЬ, у которых
вопроса «а не отвергнута ли она» нет НИ ОДНОГО. `MARKUP_REGISTRIES` — вторая по
счёту и ПЕРВАЯ по смыслу: это ровно «ДРУГОЙ акт принятия», названный заказом
G1339 п. 1 (2).

Несущие различия, вокруг которых собрана батарея, — ТРИ, и каждое измерено:

1. **ИМЕНЕМ этот гейт спросить нельзя.** Словарь таблицы — ярлыки реестров
   по-русски, словарь реестра отвергнутого — имена кандидатских форм:
   `entry_for` на собственных ярлыках отвечает `None` у ПЯТИ строк из ПЯТИ,
   при том что форму `Цикл` перечень кандидатов НАЗЫВАЕТ — `cycle`. Гейт по
   имени не может сработать НИКОГДА.
2. **Совпадение на одном заголовке мерой не является.** Ось «обе формы
   сработали на одной строке» даёт 23 пересечения на 337 свидетелях, и ложны
   ВСЕ: в `Цикл #1237 … инв. #3 … (ADR-1092)` принятая строка срабатывает на
   НАСТОЯЩЕМ номере цикла. Единица — ОТРЕЗОК.
3. **Корпус без свидетеля ответом не является.** Дерево, где отвергнутая форма
   не срабатывает вовсе, оставляет гейт без работы, и «чисто» сказано ВАКУУМОМ.

Положительные контроли идут В ОБЕ СТОРОНЫ у каждой несущей двери: находка
воспроизводится на пересекающихся отрезках И ИСЧЕЗАЕТ на соседних; вакуум
считается ОТДЕЛЬНО и не схлопывается ни в находку, ни в разрешение; проводка
НЕ ДВИГАЕТ ни одного числа оси.

Часов прибор не спрашивает ни одной дверью, и литеральных дат в батарее нет:
предмет есть ОТВЕРГНУТОСТЬ принятой формы, а не свежесть чего-либо, — поэтому
претензия `injected-clock` здесь была бы ЛОЖНОЙ: инъектировать нечего.
"""

from __future__ import annotations

import ast
import importlib.util
import os
import re
import shutil
import sys
import tempfile
import unittest

_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
_SCRIPTS = os.path.join(_ROOT, "scripts")
_AXIS_SRC = os.path.join(_SCRIPTS, "edit_subject_provenance_census.py")
if _SCRIPTS not in sys.path:
    sys.path.insert(0, _SCRIPTS)


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


E = _load("edit_subject_provenance_census_under_test", _AXIS_SRC)

#: Имя кандидатской формы, отвергнутой живым реестром. Берётся НЕ литералом из
#: головы: сцены подают его заглушке, а проба на НАСТОЯЩЕМ реестре спрашивает
#: его у самого реестра.
_REJECTED_SHAPE = "invariant"

#: Образец-щуп и пара заголовков. Отрезки подобраны так, что ПЕРВЫЙ заголовок
#: даёт ПЕРЕСЕЧЕНИЕ (принятая строка забирает те же байты), а ВТОРОЙ —
#: СОСЕДСТВО (обе формы сработали, отрезки не пересеклись). Без второго
#: заголовка мутация «считать совпадение на строке» ВЫЖИЛА БЫ.
_SHAPE_PATTERN = r"\bинв\.\s*#\d+"
_OVERLAP_HEAD = "## инв. #17 — заголовок, где принятая строка берёт ТЕ ЖЕ байты"
_NEIGHBOUR_HEAD = "## Цикл #1237 — сторож инв. #3 принял строку сцены"


class _Population:
    """Заглушка перечня кандидатских форм. Несёт РОВНО ту дверь, которую
    спрашивает гейт (`CANDIDATE_SHAPES`), — заглушка без чужой двери оборвала
    бы зов РАНЬШЕ предмета.
    """

    def __init__(self, shapes=((_REJECTED_SHAPE, _SHAPE_PATTERN, "щуп"),)):
        self.CANDIDATE_SHAPES = tuple(shapes)


class _GateStub:
    """Заглушка реестра отвергнутого: ОБЕ чистые двери плюс дверь перечня."""

    def __init__(self, entries=((_REJECTED_SHAPE, 1378),), evidenced=True,
                 why=None, population=None, population_why=None):
        self._entries = tuple(entries)
        self._evidenced = evidenced
        self._why = why or "сцена объявила претензию непроверяемой"
        self._population = _Population() if population is None else population
        self._population_why = population_why

    def entry_for(self, form, registry=None):
        for name, adr in self._entries:
            if name == form:
                return {"form": name, "adr": adr, "reason": "сцена",
                        "anchors": ()}
        return None

    def entry_is_evidenced(self, entry, *, root):
        if self._evidenced:
            return True, None
        return False, self._why

    def population_door(self):
        if self._population is None:
            return None, self._population_why or "сцена: перечня нет"
        return self._population, None


def _rows(*labels):
    """Строки таблицы в форме самой таблицы: (ярлык, образец, приставка).

    Образец у всех один — `#(\\d{3,5})` из живой строки `Цикл`: предмет пробы
    есть ОТРЕЗОК, а не текст образца.
    """
    return tuple((label, r"#(\d{3,5})\b", "#") for label in labels)


#: Строка, чей отрезок ЗАХВАТЫВАЕТ номер инварианта: две цифры вместо трёх —
#: ровно тот кандидат, который ADR-1378 ОТВЕРГ замером (287 ложных).
_GREEDY_ROW = (("Цикл", r"#(\d{2,5})\b", "#"),)


# ═══════════════════════════════════════════════════════════════════════════
# 1. ПРЕДМЕТ: вопрос задаётся У ТОЙ САМОЙ ТАБЛИЦЫ, которой форма принимается
# ═══════════════════════════════════════════════════════════════════════════

class TheGateAsksTheAcceptanceTable(unittest.TestCase):

    def test_default_registries_are_the_live_table_and_the_choice_is_printed(self):
        """Умолчание — РОВНО `MARKUP_REGISTRIES`, и выбор НАПЕЧАТАН."""
        out = E.markup_adoption_gate(_ROOT, heads=[], gate=_GateStub())
        self.assertEqual([r["label"] for r in out["rows"]],
                         [r[0] for r in E.MARKUP_REGISTRIES])
        self.assertIn("MARKUP_REGISTRIES", out["registries_source"])

    def test_the_table_is_an_input_and_the_input_choice_is_printed_too(self):
        """Таблица — ВХОД, и подменённый выбор печатается ИНАЧЕ."""
        out = E.markup_adoption_gate(_ROOT, registries=_rows("Цикл"),
                                     heads=[], gate=_GateStub())
        self.assertEqual([r["label"] for r in out["rows"]], ["Цикл"])
        self.assertNotIn("умолчание", out["registries_source"])
        self.assertIn("ВХОД", out["registries_source"])

    def test_the_corpus_is_an_input_and_its_source_is_printed(self):
        """Корпус — ВХОД, и его происхождение НАЗВАНО."""
        out = E.markup_adoption_gate(_ROOT, registries=_rows("Цикл"),
                                     heads=[_NEIGHBOUR_HEAD],
                                     gate=_GateStub())
        self.assertEqual(out["heads"], 1)
        self.assertEqual(out["heads_source"], "ВХОД")


# ═══════════════════════════════════════════════════════════════════════════
# 2. НЕСУЩЕЕ: ЕДИНИЦА — ОТРЕЗОК, А НЕ ЗАГОЛОВОК. Обе половины.
# ═══════════════════════════════════════════════════════════════════════════

class TheUnitIsTheSpan(unittest.TestCase):

    def test_an_overlapping_span_is_a_finding(self):
        """ПРЯМАЯ половина: принятая строка забрала ТЕ ЖЕ байты ⇒ НАХОДКА."""
        out = E.markup_adoption_gate(_ROOT, registries=_GREEDY_ROW,
                                     heads=[_OVERLAP_HEAD], gate=_GateStub())
        self.assertEqual(out["rejected"], ["0"])
        self.assertEqual(out["by_row"]["0"]["kind"], "rejected_and_adopted")
        self.assertEqual(out["by_row"]["0"]["adr"], 1378)

    def test_a_neighbouring_span_on_the_same_heading_is_NOT_a_finding(self):
        """ОБРАТНАЯ половина — та самая, на которой первая редакция меры дала
        23 ложных: обе формы сработали на ОДНОМ заголовке, отрезки РАЗНЫЕ.
        """
        out = E.markup_adoption_gate(_ROOT, registries=_rows("Цикл"),
                                     heads=[_NEIGHBOUR_HEAD], gate=_GateStub())
        self.assertEqual(out["rejected"], [])
        self.assertEqual(out["by_row"]["0"]["kind"], "not_named")
        self.assertEqual(out["witnesses"], 1,
                         "свидетель БЫЛ — значит «чисто» сказано замером")

    def test_the_two_halves_disagree_on_the_very_same_corpus(self):
        """Обе половины на ОДНОМ корпусе дают ПРОТИВОПОЛОЖНЫЕ ответы —
        различает их РОВНО образец принятой строки, то есть её отрезок.
        """
        corpus = [_OVERLAP_HEAD, _NEIGHBOUR_HEAD]
        greedy = E.markup_adoption_gate(_ROOT, registries=_GREEDY_ROW,
                                        heads=corpus, gate=_GateStub())
        narrow = E.markup_adoption_gate(_ROOT, registries=_rows("Цикл"),
                                        heads=corpus, gate=_GateStub())
        self.assertTrue(greedy["rejected"])
        self.assertFalse(narrow["rejected"])
        self.assertEqual(greedy["witnesses"], narrow["witnesses"])


# ═══════════════════════════════════════════════════════════════════════════
# 3. НЕСУЩЕЕ: ИМЕНЕМ ЭТОТ ГЕЙТ СПРОСИТЬ НЕЛЬЗЯ
# ═══════════════════════════════════════════════════════════════════════════

class TheVocabularyIsNotTheLabel(unittest.TestCase):

    def test_rejecting_the_row_label_does_NOT_fire(self):
        """Реестр, отвергший ЯРЛЫК строки, гейт не трогает: словарь другой."""
        gate = _GateStub(entries=(("Цикл", 9999),),
                         population=_Population(
                             shapes=(("Цикл", _SHAPE_PATTERN, "щуп"),)))
        # Перечень кандидатов в сцене НАЗЫВАЕТ ярлык — и даже тогда находка
        # приходит только от ОТРЕЗКА, а не от совпадения имени.
        out = E.markup_adoption_gate(_ROOT, registries=_rows("Цикл"),
                                     heads=[_NEIGHBOUR_HEAD], gate=gate)
        self.assertEqual(out["rejected"], [])

    def test_on_the_live_registry_no_row_label_is_a_known_shape(self):
        """ЗАМЕР на НАСТОЯЩЕМ реестре: ни один ярлык таблицы не является
        именем кандидатской формы — гейт по имени не сработал бы НИКОГДА.
        """
        registry, why = E._rejection_door()
        self.assertIsNone(why, why)
        population, why_pop = registry.population_door()
        self.assertIsNone(why_pop, why_pop)
        shapes = {name for name, *_ in population.CANDIDATE_SHAPES}
        labels = {r[0] for r in E.MARKUP_REGISTRIES}
        self.assertEqual(labels & shapes, set())
        # И при этом ту же самую форму перечень кандидатов НАЗЫВАЕТ:
        self.assertIn("cycle", shapes)


# ═══════════════════════════════════════════════════════════════════════════
# 4. ТРЕТИЙ ИСХОД: ВАКУУМ, «СПРАШИВАТЬ НЕЧЕГО», НЕПРОВЕРЯЕМАЯ ПРЕТЕНЗИЯ
# ═══════════════════════════════════════════════════════════════════════════

class TheThirdOutcomes(unittest.TestCase):

    def test_a_corpus_without_a_witness_is_unmeasured_not_clean(self):
        """ВАКУУМ: свидетеля нет ⇒ род `unmeasured` у КАЖДОЙ строки, и
        «чисто» не сказано ни об одной.
        """
        out = E.markup_adoption_gate(_ROOT, registries=_rows("Цикл", "ADR"),
                                     heads=["## заголовок без инвариантов"],
                                     gate=_GateStub())
        self.assertTrue(out["vacuous"])
        self.assertEqual(out["witnesses"], 0)
        self.assertEqual(out["rejected"], [])
        for key in ("0", "1"):
            self.assertEqual(out["by_row"][key]["kind"], "unmeasured")
        self.assertTrue(any("ВАКУУМ" in w for w in out["unmeasured"]))

    def test_the_vacuum_reason_names_the_corpus_size(self):
        """Причина вакуума НАЗЫВАЕТ, скольких заголовков он касается."""
        out = E.markup_adoption_gate(_ROOT, registries=_rows("Цикл"),
                                     heads=["## раз", "## два"],
                                     gate=_GateStub())
        self.assertTrue(any("2 заголовк" in w for w in out["unmeasured"]))

    def test_an_empty_rejection_registry_is_measured_not_clean(self):
        """Реестр не называет НИ ОДНОЙ отвергнутой формы — спрашивать нечего,
        и роды строк НЕ объявляются: «не спрашивали» это не «чисто».
        """
        out = E.markup_adoption_gate(_ROOT, registries=_rows("Цикл"),
                                     heads=[_OVERLAP_HEAD],
                                     gate=_GateStub(entries=()))
        self.assertTrue(out["no_rejected_forms"])
        self.assertEqual(out["by_row"], {})
        self.assertEqual(out["rejected"], [])

    def test_an_unverifiable_claim_is_unmeasured_and_NOT_a_finding(self):
        """Реестр называет форму отвергнутой, а претензию сверить НЕЧЕМ ⇒
        НЕ ИЗМЕРЕНО с названной причиной, а не находка.
        """
        out = E.markup_adoption_gate(
            _ROOT, registries=_GREEDY_ROW, heads=[_OVERLAP_HEAD],
            gate=_GateStub(evidenced=False, why="якорь в байтах решения не найден"))
        self.assertEqual(out["rejected"], [])
        self.assertTrue(any("якорь в байтах решения не найден" in w
                            for w in out["unmeasured"]))

    def test_a_missing_registry_door_is_unmeasured_not_a_crash(self):
        """Дверь реестра не ввезена ⇒ причина НАЗВАНА, прибор не падает."""
        class _NoDoors:
            def population_door(self):
                return None, "сцена: прибор населения не ввезён"

            def entry_for(self, form, registry=None):
                return None

            def entry_is_evidenced(self, entry, *, root):
                return True, None

        out = E.markup_adoption_gate(_ROOT, registries=_rows("Цикл"),
                                     heads=[_OVERLAP_HEAD], gate=_NoDoors())
        self.assertTrue(any("прибор населения не ввезён" in w
                            for w in out["unmeasured"]))
        self.assertEqual(out["rejected"], [])

    def test_a_malformed_shape_row_is_named_not_skipped(self):
        """Строка перечня не той формы ⇒ НЕ ИЗМЕРЕНО с причиной, не молчание."""
        out = E.markup_adoption_gate(
            _ROOT, registries=_rows("Цикл"), heads=[_OVERLAP_HEAD],
            gate=_GateStub(population=_Population(shapes=("не кортеж",))))
        self.assertTrue(any("имени и образца в ней не названо" in w
                            for w in out["unmeasured"]))


# ═══════════════════════════════════════════════════════════════════════════
# 5. ТОЖДЕСТВО СТРОКИ — НОМЕР, А НЕ ЯРЛЫК
# ═══════════════════════════════════════════════════════════════════════════

class TheRowIdentityIsItsIndex(unittest.TestCase):

    def test_two_rows_with_the_same_label_both_get_an_answer(self):
        """Ключ-ярлык схлопнул бы две РАЗНЫЕ строки в одну."""
        out = E.markup_adoption_gate(_ROOT, registries=_rows("Цикл", "Цикл"),
                                     heads=[_NEIGHBOUR_HEAD], gate=_GateStub())
        self.assertEqual(sorted(out["by_row"]), ["0", "1"])
        self.assertEqual(out["asked"], 2)

    def test_a_row_without_a_label_gets_its_own_answer(self):
        """Ярлык бывает `None` (приставка приходит ИЗ ЗАГОЛОВКА) — и строка
        всё равно спрошена ПОИМЁННО.
        """
        rows = ((None, r"#(\d{3,5})\b", "#"),)
        out = E.markup_adoption_gate(_ROOT, registries=rows,
                                     heads=[_NEIGHBOUR_HEAD], gate=_GateStub())
        self.assertEqual(out["asked"], 1)
        self.assertIsNone(out["by_row"]["0"]["label"])
        lines = E.render_markup_adoption_gate(out)
        self.assertTrue(any("<приставка ИЗ ЗАГОЛОВКА>" in ln for ln in lines))


# ═══════════════════════════════════════════════════════════════════════════
# 6. ОТЧЁТ: род КАЖДОЙ строки назван, находка — в ГОЛОВЕ своей строки
# ═══════════════════════════════════════════════════════════════════════════

class TheReportNamesEveryRow(unittest.TestCase):

    def test_a_finding_line_carries_the_mark_and_the_rejecting_adr(self):
        out = E.markup_adoption_gate(_ROOT, registries=_GREEDY_ROW,
                                     heads=[_OVERLAP_HEAD], gate=_GateStub())
        lines = E.render_markup_adoption_gate(out)
        hit = [ln for ln in lines if "🚨" in ln]
        self.assertEqual(len(hit), 1, lines)
        self.assertIn("ADR-1378", hit[0])

    def test_the_witness_count_is_printed_not_only_stored(self):
        """Число свидетелей читатель видит СТРОКОЙ: спрячь его в ключ — и
        вакуум читался бы как целый ответ.
        """
        out = E.markup_adoption_gate(_ROOT, registries=_rows("Цикл"),
                                     heads=[_NEIGHBOUR_HEAD], gate=_GateStub())
        lines = E.render_markup_adoption_gate(out)
        self.assertTrue(any("свидетелей" in ln and "1" in ln for ln in lines))

    def test_the_number_of_registry_records_is_printed(self):
        """⚠️ Находка мутации M26 (#1579): ADR-1390 обещает, что число записей
        реестра ПЕЧАТАЕТСЯ — гейт, опрашивающий реестр из одной записи,
        ручается ровно за одну форму, и спрятать это число значило бы дать
        читателю прочесть ответ ШИРЕ, чем он есть. Объявленного убийцы у этой
        мутации не было ВОВСЕ: заявленный (`..._is_not_vacuous`) отчёта не
        читает.
        """
        out = E.markup_adoption_gate(_ROOT, registries=_rows("Цикл"),
                                     heads=[_NEIGHBOUR_HEAD], gate=_GateStub())
        lines = E.render_markup_adoption_gate(out)
        said = [ln for ln in lines if "ОТВЕРГНУТЫМИ" in ln]
        self.assertEqual(len(said), 1, lines)
        # ⚠️ ПОДСТРОКОЙ ЭТО НЕ СПРАШИВАЕТСЯ — находка мутации M26 во ВТОРОМ
        # прогоне (#1579). `assertIn("1", строка)` подтверждалась ЧУЖОЙ
        # подстрокой: в строке стои́т `ADR-1378`, и единица в ней есть всегда.
        # Спрашивается ПОЗИЦИЯ: число сразу после двоеточия ярлыка.
        found = re.search(r"ОТВЕРГНУТЫМИ[^:]*:\s*(\d+)\b", said[0])
        self.assertIsNotNone(found, said[0])
        self.assertEqual(int(found.group(1)), len(out["rejected_shapes"]))

    def test_nothing_to_ask_is_rendered_as_measured_not_as_clean(self):
        out = E.markup_adoption_gate(_ROOT, registries=_rows("Цикл"),
                                     heads=[_OVERLAP_HEAD],
                                     gate=_GateStub(entries=()))
        lines = E.render_markup_adoption_gate(out)
        said = [ln for ln in lines if "спрашивать НЕЧЕГО" in ln]
        self.assertEqual(len(said), 1, lines)
        # ⚠️ «СО СВЕРЕННОЙ ПРЕТЕНЗИЕЙ» — НЕСУЩАЯ ЧАСТЬ СТРОКИ, а не вежливость
        # (находка мутации M24, #1579). Реестр МОЖЕТ называть формы, чью
        # претензию сверить с деревом нечем: такие в предмет не входят, и
        # строка без этой оговорки обещала бы читателю пустой реестр там, где
        # реестр непуст, а непроверяем.
        self.assertIn("со сверенной претензией", said[0])
        self.assertFalse(any("🚨" in ln for ln in lines))


# ═══════════════════════════════════════════════════════════════════════════
# 7. ФОРМА КОДА, КОТОРАЯ ЕСТЬ ПРЕДМЕТ: одна дверь, одна функция, один словарь
# ═══════════════════════════════════════════════════════════════════════════

def _tree():
    return ast.parse(open(_AXIS_SRC, encoding="utf-8").read())


def _func(name):
    for node in ast.walk(_tree()):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) \
                and node.name == name:
            return node
    raise AssertionError(f"функции {name!r} в приборе нет")


class TheCodeShapeIsTheSubject(unittest.TestCase):

    def test_the_gate_reads_the_table_AND_calls_the_registry_in_ONE_function(self):
        """⚠️ ПРЕДМЕТ ADR-1388: перепись считает точку спрошенной по ФУНКЦИИ.
        Вынеси приговор в помощника — и точка СНОВА станет «без гейта», молча
        и при зелёной батарее.
        """
        node = _func("markup_adoption_gate")
        names = {n.id for n in ast.walk(node) if isinstance(n, ast.Name)}
        self.assertIn("MARKUP_REGISTRIES", names)
        called = {a.attr for a in ast.walk(node)
                  if isinstance(a, ast.Attribute)}
        self.assertIn("entry_for", called)
        self.assertIn("entry_is_evidenced", called)

    def test_the_gate_has_no_own_copy_of_heading_extraction(self):
        """Корпус гейта обязан идти ЕДИНСТВЕННОЙ дверью `markup_heads`: своя
        копия означала бы, что гейт ручается за строки, которых ось не видела.
        """
        node = _func("markup_adoption_gate")
        called = {f.func.id for f in ast.walk(node)
                  if isinstance(f, ast.Call) and isinstance(f.func, ast.Name)}
        self.assertIn("markup_heads", called)
        const = {c.value for c in ast.walk(node)
                 if isinstance(c, ast.Constant) and isinstance(c.value, str)}
        self.assertNotIn(E.MARKUP_HEADING, const)
        self.assertNotIn(E.MARKUP_FENCE, const)

    def test_both_readers_share_the_same_heading_door(self):
        """Ось и гейт читают заголовки ОДНОЙ дверью — иначе «чисто» гейта
        было бы ответом о другом корпусе.
        """
        for name in ("declared_markup_names", "markup_adoption_gate"):
            called = {f.func.id for f in ast.walk(_func(name))
                      if isinstance(f, ast.Call)
                      and isinstance(f.func, ast.Name)}
            self.assertIn("markup_heads", called, name)

    def test_the_kinds_dictionary_is_imported_not_declared_here(self):
        """Роды ответа объявлены соседом (ADR-1386): второе объявление
        разошлось бы с первым МОЛЧА.
        """
        assigned = set()
        for node in ast.walk(_tree()):
            if isinstance(node, ast.Assign):
                for target in node.targets:
                    if isinstance(target, ast.Name):
                        assigned.add(target.id)
        for forbidden in ("ADOPTION_CLEAN", "ADOPTION_REJECTED",
                          "ADOPTION_UNMEASURED", "ADOPTION_KINDS"):
            self.assertNotIn(forbidden, assigned)
        kinds, why = E._adoption_kinds_door()
        self.assertIsNone(why, why)
        self.assertEqual(len(set(kinds.values())), 3)

    def test_the_gate_carries_no_second_copy_of_the_kinds_in_its_body(self):
        """⚠️ НАХОДКА МУТАЦИИ M17 (#1579), и она была дефектом КОДА, а не пробы.

        Соседняя проба искала объявление родов на УРОВНЕ МОДУЛЯ — и мутация
        «объявить словарь ВТОРОЙ копией» ПЕРЕЖИЛА её, потому что первая
        редакция гейта держала запасные литералы В ТЕЛЕ
        (`"not_named" if kinds is None else …`). Запасной словарь есть ровно та
        вторая копия, против которой дверь и заведена: дверь не ответила ⇒
        назвать роды НЕЧЕМ, и это ТРЕТИЙ ИСХОД с причиной.
        """
        kinds, why = E._adoption_kinds_door()
        self.assertIsNone(why, why)
        node = _func("markup_adoption_gate")

        # ⚠️ ВОПРОС ЗАДАЁТСЯ ПОЗИЦИИ, А НЕ ВСЕМУ ТЕЛУ, и это замер, а не вкус:
        # первая редакция пробы искала ЛЮБОЙ строковый литерал, равный роду, и
        # покраснела на КЛЮЧЕ отчёта `out["unmeasured"]` — имя ключа совпадает
        # с родом ПО БАЙТАМ и второй копией словаря не является. Спрашивается
        # ровно то место, где род НАЗНАЧАЕТСЯ: значение при ключе `"kind"`.
        assigned_rods = []
        for dct in ast.walk(node):
            if not isinstance(dct, ast.Dict):
                continue
            for key, value in zip(dct.keys, dct.values):
                if isinstance(key, ast.Constant) and key.value == "kind":
                    assigned_rods.append(value)
        self.assertTrue(assigned_rods, "гейт ни разу не назначает род")
        rod_names = set()
        for value in assigned_rods:
            self.assertIsInstance(
                value, ast.Name,
                "род назван ЛИТЕРАЛОМ в месте назначения — это вторая копия "
                "чужого словаря под видом запасного пути")
            rod_names.add(value.id)

        # ⚠️ «ЛЕЖИТ В ПЕРЕМЕННОЙ» НЕ ЕСТЬ «ПРОИСХОДИТ ОТ ДВЕРИ» — находка
        # мутации M17 во ВТОРОМ прогоне (#1579). Подмена `clean =
        # kinds["ADOPTION_CLEAN"]` на `clean = "not_named"` оставляет место
        # назначения НЕТРОНУТЫМ (это по-прежнему `ast.Name`) и ПЕРЕЖИВАЛА
        # проверку позиции. Спрашивается ПРОИСХОЖДЕНИЕ: значение каждой такой
        # переменной обязано быть взято ИНДЕКСОМ у возврата двери.
        derived = set()
        for assign in ast.walk(node):
            if not isinstance(assign, ast.Assign) or len(assign.targets) != 1:
                continue
            target = assign.targets[0]
            if not isinstance(target, ast.Name) or target.id not in rod_names:
                continue
            value = assign.value
            self.assertIsInstance(
                value, ast.Subscript,
                f"род {target.id!r} не взят индексом у возврата двери — "
                f"значит он назван ВТОРОЙ КОПИЕЙ")
            base = value.value
            self.assertTrue(isinstance(base, ast.Name) and base.id == "kinds",
                            f"род {target.id!r} взят не у двери родов")
            derived.add(target.id)
        self.assertEqual(derived, rod_names,
                         f"род(а) {sorted(rod_names - derived)} присваивается "
                         f"не из возврата двери")

        called = {f.func.id for f in ast.walk(node)
                  if isinstance(f, ast.Call) and isinstance(f.func, ast.Name)}
        self.assertIn("_adoption_kinds_door", called)

    def test_a_silent_kinds_door_is_unmeasured_not_a_fallback(self):
        """Обратная половина: дверь родов молчит ⇒ НЕ ИЗМЕРЕНО с причиной, и
        роды строк НЕ объявляются ни одной.
        """
        saved = E._adoption_kinds_door
        E._adoption_kinds_door = lambda: (None, "сцена: дверь родов молчит")
        try:
            out = E.markup_adoption_gate(_ROOT, registries=_GREEDY_ROW,
                                         heads=[_OVERLAP_HEAD],
                                         gate=_GateStub())
        finally:
            E._adoption_kinds_door = saved
        self.assertEqual(out["by_row"], {})
        self.assertEqual(out["rejected"], [])
        self.assertIn("сцена: дверь родов молчит", out["unmeasured"])

    def test_the_exit_code_matches_the_neighbour_number_and_meaning(self):
        """Тот же номер, что у соседа: один вопрос — один код."""
        census = _load("hfc_for_exit_code",
                       os.path.join(_SCRIPTS, "heading_form_census.py"))
        self.assertEqual(E.EXIT_ADOPTED_FORM_REJECTED,
                         census.EXIT_ADOPTED_FORM_REJECTED)

    def test_the_axis_reader_keeps_a_heading_word_in_its_body(self):
        """⚠️ НАХОДКА О СВОЕЙ ЖЕ ПРАВКЕ (ADR-1390 §5). Перепись точек опознаёт
        читателя-оси ПО СЛОВУ ЗАГОЛОВКА в теле функции и видит ОДИН хоп. Вынос
        разбора в дверь `markup_heads` унёс слово с собой, и перепись МОЛЧА
        перестала числить `declared_markup_names` читателем таблицы — точка
        упала бы в род `weak`, то есть предмет был бы ЗАНИЖЕН, и не находкой, а
        «улучшением». Словарь спрашивается У САМОЙ ПЕРЕПИСИ, а не набирается
        литералом: своя копия разошлась бы с ним молча.
        """
        prober = _load("form_adoption_point_census_for_words",
                       os.path.join(_SCRIPTS, "form_adoption_point_census.py"))
        words = set(prober.DEFAULT_HEADING_WORDS)
        self.assertTrue(words, "у переписи нет словаря заголовка")
        node = _func("declared_markup_names")
        names = {n.id for n in ast.walk(node) if isinstance(n, ast.Name)}
        self.assertTrue(names & words,
                        f"ни одно слово заголовка {sorted(words)} не осталось "
                        f"в теле читателя — перепись перестанет числить его "
                        f"читателем таблицы МОЛЧА")

    def test_the_measure_verdict_precedes_the_tree_verdict(self):
        """Находка О МЕРКЕ возвращается РАНЬШЕ находки О ДЕРЕВЕ: скажи
        «предмет назван» первым — и мерка была бы выдана за целую.
        """
        node = _func("main")
        measure_line = tree_line = None
        for ret in ast.walk(node):
            if not isinstance(ret, ast.Return):
                continue
            text = ast.dump(ret)
            if "EXIT_ADOPTED_FORM_REJECTED" in text and measure_line is None:
                measure_line = ret.lineno
            if "Constant(value=1)" in text and tree_line is None:
                tree_line = ret.lineno
        self.assertIsNotNone(measure_line, "кода о мерке в `main` нет")
        self.assertIsNotNone(tree_line, "кода о дереве в `main` нет")
        self.assertLess(measure_line, tree_line)

    def test_the_measure_verdict_is_conditioned_on_the_gate_and_nothing_else(self):
        """⚠️ Находка мутации M21 (#1579): соседняя проба сверяет ПОРЯДОК двух
        возвратов и слепа к тому, ДОСТИЖИМ ли первый. `if False and
        gate_report.get("rejected"):` сохраняет и порядок, и сам возврат, а
        вердикт о мерке снимает МОЛЧА. Второе условие в этой позиции есть
        рычаг, которым вердикт выключается, — поэтому условие обязано быть
        ОДНО и спрашивать РОВНО отчёт гейта.
        """
        node = _func("main")
        guards = []
        for branch in ast.walk(node):
            if not isinstance(branch, ast.If):
                continue
            returns = [r for r in ast.walk(branch)
                       if isinstance(r, ast.Return)
                       and "EXIT_ADOPTED_FORM_REJECTED" in ast.dump(r)]
            if returns:
                guards.append(branch.test)
        self.assertEqual(len(guards), 1, "вердикт о мерке охраняет не одна ветка")
        test = guards[0]
        self.assertNotIsInstance(
            test, ast.BoolOp,
            "у вердикта о мерке ВТОРОЕ условие — им его можно выключить молча")
        names = {n.id for n in ast.walk(test) if isinstance(n, ast.Name)}
        self.assertEqual(names, {"gate_report"},
                         "условие вердикта спрашивает не только отчёт гейта")

    def test_the_gate_is_asked_before_the_history_doors(self):
        """Гейт отвечает о МЕРКЕ, а отказы истории — о дереве: спроси его
        последним, и на каждом таком отказе ответ о мерке пропадал бы молча.
        """
        node = _func("main")
        order = []
        for call in ast.walk(node):
            if isinstance(call, ast.Call) and isinstance(call.func, ast.Name):
                if call.func.id in ("markup_adoption_gate", "_import_step_0a",
                                    "_import_tip_door"):
                    order.append((call.lineno, call.func.id))
        order.sort()
        self.assertEqual(order[0][1], "markup_adoption_gate", order)


# ═══════════════════════════════════════════════════════════════════════════
# 8. ЗАМЕР НА НАСТОЯЩЕМ ДЕРЕВЕ: корпус НЕСЁТ свидетелей
# ═══════════════════════════════════════════════════════════════════════════

class TheLiveTreeCarriesWitnesses(unittest.TestCase):

    def test_the_live_corpus_is_not_vacuous(self):
        """Положительный контроль САМОГО корпуса: на этом дереве отвергнутая
        форма СРАБАТЫВАЕТ, то есть «чисто» у живых строк сказано ЗАМЕРОМ, а не
        отсутствием свидетеля. Проба — про НЕПУСТОТУ, а не про число: число
        растёт с каждой страницей.
        """
        out = E.markup_adoption_gate(_ROOT)
        self.assertTrue(out["rejected_shapes"],
                        "реестр не назвал ни одной отвергнутой формы")
        self.assertGreater(out["heads"], 0)
        self.assertGreater(out["witnesses"], 0)
        self.assertFalse(out["vacuous"])

    def test_the_live_table_is_clean_today_and_that_is_a_measurement(self):
        """Сегодняшнее состояние: ни одна живая строка не судит идентичность
        отвергнутой формой. Это ЗАМЕР, и проба краснеет, когда он изменится.
        """
        out = E.markup_adoption_gate(_ROOT)
        self.assertEqual(out["rejected"], [], out.get("by_row"))
        self.assertEqual(len(out["by_row"]), len(E.MARKUP_REGISTRIES))

    def test_the_corpus_default_names_the_axis_own_surface(self):
        """Умолчание корпуса — поверхность САМОЙ ОСИ, и выбор ПЕЧАТАЕТСЯ."""
        out = E.markup_adoption_gate(_ROOT)
        self.assertIn("поверхностью САМОЙ ОСИ", out["heads_source"])


if __name__ == "__main__":  # pragma: no cover
    unittest.main()

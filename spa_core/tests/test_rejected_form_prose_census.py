"""Батарея переписи НАСЕЛЕНИЯ ДОЛГА реестра отвергнутых форм (ADR-1387).

Каждая ось меряется В ОБЕ СТОРОНЫ: сцена, где ось находку ДАЁТ, и сцена, где
она её НЕ даёт. Сцена с ОДНИМ якорем не различает `in` от `not in` — урок
перенесён из приёмки #1575 дословно.
"""

import ast
import builtins
import io
import os
import re
import sys
import unittest
from contextlib import redirect_stdout

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SCRIPTS = os.path.join(REPO, "scripts")
if SCRIPTS not in sys.path:
    sys.path.insert(0, SCRIPTS)

import rejected_form_prose_census as C  # noqa: E402
import rejected_form_registry as REG  # noqa: E402
import unclassified_form_population_census as POP  # noqa: E402

SOURCE = os.path.join(SCRIPTS, "rejected_form_prose_census.py")


def _write(tmp, rel, text):
    path = os.path.join(tmp, rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text)
    return path


class FakeRegistry:
    """Реестр-сцена. Дверь ``entry_for`` — НАСТОЯЩАЯ, подменяется только состав."""

    def __init__(self, forms):
        self.REJECTED_FORMS = tuple(forms)

    def entry_for(self, form):
        return REG.entry_for(form, self.REJECTED_FORMS)


class FakePopulation:
    def __init__(self, shapes):
        self.CANDIDATE_SHAPES = tuple(shapes)


ONE_SHAPE = (("cycle", r"\bцикл\w*\s+#\d+", "номер цикла оркестратора"),)


class SubjectStemIsDerivedNotDeclared(unittest.TestCase):
    """ПРЕДМЕТНОЕ СЛОВО выводится из описания двери, а не объявляется здесь."""

    def test_the_stem_comes_from_the_doors_own_description(self):
        for name, _pattern, description in POP.CANDIDATE_SHAPES:
            stem, why = C.subject_stem(description)
            self.assertIsNotNone(stem, f"{name}: {why}")
            self.assertIn(stem.lower(), description.lower(),
                          "стем обязан быть ЧАСТЬЮ описания двери, иначе он "
                          "объявлен здесь, а не выведен оттуда")

    def test_a_description_without_the_declared_shape_is_unmeasured(self):
        stem, why = C.subject_stem("произвольное описание без ключевого слова")
        self.assertIsNone(stem)
        self.assertIn("НЕ ВЫВЕДЕНО", why)

    def test_a_too_short_stem_is_refused_rather_than_matched(self):
        stem, why = C.subject_stem("номер яи")
        self.assertIsNone(stem)
        self.assertIn("короче трёх букв", why)

    def test_a_form_whose_stem_is_not_derivable_is_unmeasured_not_skipped(self):
        """ОБРАТНАЯ ПОЛОВИНА: форма без стема НЕ исчезает, она НЕ ИЗМЕРЕНА."""
        tmp = self.enterContext(_tempdir())
        _write(tmp, "docs/decisions/ADR-1-x.md", "проза про форму отвергнута\n")
        report = C.measure(
            tmp,
            population=FakePopulation((("broken", r"\bX\b", "без слова"),)),
            registry=FakeRegistry(()))
        kinds = [a["kind"] for a in report["answers"]]
        self.assertEqual(kinds, [C.KIND_UNMEASURED])
        self.assertTrue(report["unmeasured"])


class BlockShapeIsNamedNotDropped(unittest.TestCase):
    """Пять родов блока, и ни один не молчит."""

    def test_a_table_row_block_is_a_table_row(self):
        self.assertEqual(C.block_shape("| ADR-1 | отвергнут |\n| ADR-2 | x |"),
                         C.BLOCK_TABLE_ROW)

    def test_prose_is_prose(self):
        self.assertEqual(C.block_shape("Обычный абзац прозы про форму."),
                         C.BLOCK_PROSE)

    def test_frontmatter_survives_indented_continuation_lines(self):
        """ИЗМЕРЕННЫЙ ДЕФЕКТ: продолжение пункта шапки идёт С ОТСТУПОМ.

        Первая редакция рода требовала, чтобы КАЖДАЯ строка была маркером
        списка, и из ЧЕТЫРНАДЦАТИ настоящих шапок узнала ОДНУ.
        """
        block = ("* **Дата:** 2026-11-25 (цикл #1247)\n"
                 "* **Статус:** принято (ключ GitHub отвергнут)\n"
                 "* **Связано:** ADR-398 (дисциплина пина) ·\n"
                 "  ADR-053 (пол TVL) · ADR-126")
        self.assertEqual(C.block_shape(block), C.BLOCK_FRONTMATTER)

    def test_a_keyed_bullet_block_with_a_top_level_prose_line_is_prose(self):
        """ОБРАТНАЯ ПОЛОВИНА: строка с КОЛОНКИ НОЛЬ делает блок прозой."""
        block = ("* **Дата:** 2026-11-25 (цикл #1247)\n"
                 "Это обычная строка прозы, а не продолжение пункта.")
        self.assertEqual(C.block_shape(block), C.BLOCK_PROSE)

    def test_a_fenced_block_is_a_citation_and_is_not_lost(self):
        body = ("Проза вне ограды.\n\n"
                "```\nцикл #1 форма отвергнута\n```\n\n"
                "Ещё проза.\n")
        shapes = [shape for _b, shape in C.blocks_of(body)]
        self.assertIn(C.BLOCK_CITATION, shapes)
        self.assertEqual(shapes.count(C.BLOCK_CITATION), 1)

    def test_fencing_removes_the_text_from_prose_but_keeps_it_measured(self):
        """ОБРАТНАЯ ПОЛОВИНА ограды: тот же текст БЕЗ ограды есть проза."""
        plain = C.blocks_of("цикл #1 форма отвергнута\n")
        self.assertEqual([s for _b, s in plain], [C.BLOCK_PROSE])


class SentenceBoundaryIsNewlineToo(unittest.TestCase):
    """ИЗМЕРЕННАЯ ПОПРАВКА: предложение кончается и ПЕРЕВОДОМ СТРОКИ."""

    def test_a_segment_that_ends_at_a_newline_is_still_a_sentence(self):
        block = "Отвергнутый кандидат записан в прибор затем, чтобы\nдальше"
        found = C.sentences(block)
        self.assertTrue(any("Отвергнутый" in s and "кандидат" in s
                            for s in found),
                        "отрезок, кончающийся переводом строки, обязан быть "
                        "предложением: на этом ось теряла известный член")

    def test_a_punctuated_segment_is_also_a_sentence(self):
        self.assertEqual(len(C.sentences("Раз. Два. Три")), 3)

    def test_a_marker_and_a_form_noun_on_different_lines_are_not_one_sentence(self):
        """РАЗЛИЧАЮЩАЯ СЦЕНА: граница есть И перевод строки.

        Резак, знающий только знак конца, склеил бы эти три строки в ОДНО
        предложение, и блок получил бы род «проза» — то есть мера объявила бы
        отказом соседство, разнесённое по разным строкам абзаца. На настоящем
        дереве такая подмена переносит 21 блок из рода в род; вердикт при этом
        совпадает, поэтому ось держит СЦЕНА, а не дерево.

        Выбор НАЗВАН: узкая сторона блок НЕ ТЕРЯЕТ — она даёт ему другой
        НАЗВАННЫЙ род, и он печатается своим числом.
        """
        block = ("Кандидат этот ОТВЕРГНУТ замером, а не вкусом\n"
                 "и речь там шла совсем о другом\n"
                 "хотя слово форма в абзаце есть")
        found = C.sentences(block)
        self.assertFalse(
            any(re.search("отверг", s, re.I) and re.search("форма", s, re.I)
                for s in found),
            "маркер и слово о форме с РАЗНЫХ строк не составляют одного "
            "предложения: склей их — и соседство стало бы отказом")

    def test_a_marker_and_a_form_noun_on_one_line_are_one_sentence(self):
        """ОБРАТНАЯ ПОЛОВИНА: на ОДНОЙ строке — одно предложение."""
        found = C.sentences("Эта форма ОТВЕРГНУТА замером\nдальше проза")
        self.assertTrue(
            any(re.search("отверг", s, re.I) and re.search("форма", s, re.I)
                for s in found))


class WhatWasRejectedIsAskedNotAssumed(unittest.TestCase):
    """Ось «отвергнуто ИМЕННО ФОРМОЙ» — в ОБЕ стороны, на настоящем приборе."""

    def setUp(self):
        self.tmp = self.enterContext(_tempdir())

    def _measure(self, text, registry=()):
        _write(self.tmp, "docs/decisions/ADR-1-scene.md", text)
        return C.measure(self.tmp,
                         population=FakePopulation(ONE_SHAPE),
                         registry=FakeRegistry(registry))

    def test_a_rejection_of_the_form_itself_is_prose(self):
        report = self._measure(
            "Разбор показал: цикл #1247 формой номера цикла не является, и\n"
            "кандидат этот ОТВЕРГНУТ замером.\n")
        answer = report["answers"][0]
        self.assertEqual(answer["kind"], C.KIND_DEBT)
        self.assertEqual(answer["prose"], 1)
        self.assertEqual(answer["other_subject"], 0)

    def test_a_rejection_of_something_else_is_not_the_form(self):
        """ОБРАТНАЯ ПОЛОВИНА: отвергнут КРИТЕРИЙ, а не форма — не находка.

        Сцена списана с ADR-487 дословно: там отвергнут критерий
        `Pre-trade safety`, а слова «цикл #705» стоят рядом.
        """
        report = self._measure(
            "ADR-486 (цикл #705) рассмотрел этот же критерий и отверг его\n"
            "как неизмеримый.\n")
        answer = report["answers"][0]
        self.assertEqual(answer["kind"], C.KIND_NOT_ASKED)
        self.assertEqual(answer["prose"], 0)
        self.assertEqual(answer["other_subject"], 1)

    def test_a_rejection_split_across_lines_is_not_a_rejection_of_the_form(self):
        """РАЗЛИЧАЮЩАЯ СЦЕНА на НАСТОЯЩЕМ приборе (пара к предыдущей).

        Слово о форме стои́т в абзаце, но НЕ в предложении маркера.
        """
        report = self._measure(
            "Цикл #1247 разобран, и вариант ОТВЕРГНУТ по существу\n"
            "а про форму здесь сказано отдельной строкой\n")
        answer = report["answers"][0]
        self.assertEqual(answer["kind"], C.KIND_NOT_ASKED)
        self.assertEqual(answer["prose"], 0)
        self.assertEqual(answer["other_subject"], 1)

    def test_the_shape_is_matched_by_its_own_doors_rule(self):
        """Дверь ищет образец БЕЗ УЧЁТА РЕГИСТРА — и мера обязана так же.

        Регистрозависимая копия мерила бы ДРУГОЕ население, чем то, по
        которому формы предлагаются: «Цикл #1247» с прописной не совпал бы.
        """
        report = self._measure(
            "Цикл #1247 формой не является, кандидат ОТВЕРГНУТ замером.\n")
        self.assertEqual(report["answers"][0]["prose"], 1)

    def test_no_marker_at_all_means_the_block_is_not_counted(self):
        report = self._measure("Просто абзац про цикл #705 без всякого.\n")
        answer = report["answers"][0]
        self.assertEqual(answer["kind"], C.KIND_NOT_ASKED)
        self.assertEqual(answer["prose"] + answer["other_subject"], 0)


class TheVerdictKeepsTheFourKindsApart(unittest.TestCase):
    def setUp(self):
        self.tmp = self.enterContext(_tempdir())

    def _report(self, text, registry=()):
        _write(self.tmp, "docs/decisions/ADR-1-scene.md", text)
        return C.measure(self.tmp,
                         population=FakePopulation(ONE_SHAPE),
                         registry=FakeRegistry(registry))

    DEBT_TEXT = ("Разбор: цикл #1247 формой не является, кандидат ОТВЕРГНУТ.\n")

    def test_debt_named_gives_code_one(self):
        code, line = C.verdict(self._report(self.DEBT_TEXT))
        self.assertEqual(code, C.EXIT_DEBT_NAMED)
        self.assertIn("ДОЛГ РЕЕСТРА НАЗВАН", line)

    def test_the_same_text_with_the_registry_naming_it_is_not_debt(self):
        """ОБРАТНАЯ ПОЛОВИНА: те же байты, реестр форму НАЗЫВАЕТ ⇒ не долг."""
        report = self._report(self.DEBT_TEXT, registry=(
            {"form": "cycle", "adr": 1, "reason": "r", "anchors": ("a",)},))
        code, line = C.verdict(report)
        self.assertEqual(code, C.EXIT_MEASURED)
        self.assertEqual(report["answers"][0]["kind"], C.KIND_NAMED)
        self.assertIn("ЗАМЕР НУЛЯ", line)

    def test_zero_is_a_measurement_of_zero_not_clean_by_default(self):
        code, line = C.verdict(self._report("Абзац без отказа про цикл #1.\n"))
        self.assertEqual(code, C.EXIT_MEASURED)
        self.assertIn("ЗАМЕР НУЛЯ", line)

    def test_a_lost_positive_control_refuses_rather_than_reports_zero(self):
        """НЕСУЩЕЕ: реестр форму назвал, мера в прозе её НЕ нашла ⇒ код 2."""
        report = self._report("Абзац без отказа про цикл #1.\n", registry=(
            {"form": "cycle", "adr": 1, "reason": "r", "anchors": ("a",)},))
        code, line = C.verdict(report)
        self.assertEqual(code, C.EXIT_UNMEASURED)
        self.assertIn("контроль ПОТЕРЯН", line)
        self.assertEqual(report["control"]["lost"], ["cycle"])

    def test_a_kept_positive_control_does_not_refuse(self):
        """ОБРАТНАЯ ПОЛОВИНА контроля: найдена ⇒ отказа НЕТ."""
        report = self._report(self.DEBT_TEXT, registry=(
            {"form": "cycle", "adr": 1, "reason": "r", "anchors": ("a",)},))
        self.assertEqual(report["control"]["lost"], [])
        self.assertEqual(report["control"]["found"], ["cycle"])
        self.assertNotEqual(C.verdict(report)[0], C.EXIT_UNMEASURED)


class SurfaceAndMarkerAreInputs(unittest.TestCase):
    def test_the_default_surface_is_printed(self):
        tmp = self.enterContext(_tempdir())
        _write(tmp, "docs/decisions/ADR-1-x.md", "цикл #1\n")
        report = C.measure(tmp, population=FakePopulation(ONE_SHAPE),
                           registry=FakeRegistry(()))
        self.assertIn("умолчание", report["surface_source"])
        self.assertIn("умолчание", report["marker_source"])
        self.assertIn("docs/decisions/*.md", render_of(report))

    def test_a_named_surface_is_printed_as_an_input(self):
        tmp = self.enterContext(_tempdir())
        _write(tmp, "docs/other/ADR-1-x.md", "цикл #1\n")
        report = C.measure(tmp, surface=("docs/other/*.md",),
                           population=FakePopulation(ONE_SHAPE),
                           registry=FakeRegistry(()))
        self.assertEqual(report["surface_source"], "ВХОД --surface")
        self.assertEqual(report["pages_read"], 1)

    def test_an_empty_surface_is_unmeasured_not_a_return_to_the_default(self):
        out = io.StringIO()
        with redirect_stdout(out):
            code = C.main(["--repo-root", REPO, "--surface", " , "])
        self.assertEqual(code, C.EXIT_UNMEASURED)
        #: ПРИЧИНА, а не только код: «вход пуст» и «охват ничего не нашёл» —
        #: РАЗНЫЕ причины одного кода, и проба, спросившая только код, мутацию
        #: «пустой вход = умолчание» пропускает (измерено мутацией M13).
        self.assertIn("не назвал НИ ОДНОГО образца", out.getvalue())

    def test_a_surface_that_matches_nothing_is_unmeasured_not_zero(self):
        tmp = self.enterContext(_tempdir())
        report = C.measure(tmp, population=FakePopulation(ONE_SHAPE),
                           registry=FakeRegistry(()))
        code, line = C.verdict(report)
        self.assertEqual(code, C.EXIT_UNMEASURED)
        self.assertIn("судить нечем", line)

    def test_a_marker_that_does_not_compile_is_unmeasured(self):
        tmp = self.enterContext(_tempdir())
        _write(tmp, "docs/decisions/ADR-1-x.md", "цикл #1\n")
        report = C.measure(tmp, marker="(", population=FakePopulation(ONE_SHAPE),
                           registry=FakeRegistry(()))
        self.assertEqual(C.verdict(report)[0], C.EXIT_UNMEASURED)
        self.assertIn("не компилируется", report["unmeasured"][0])

    def test_an_unreadable_page_is_named_not_silently_zero(self):
        tmp = self.enterContext(_tempdir())
        _write(tmp, "docs/decisions/ADR-1-x.md", "цикл #1 отвергнут форма\n")
        bad = _write(tmp, "docs/decisions/ADR-2-y.md", "x")
        with open(bad, "wb") as fh:
            fh.write(b"\xff\xfe\x00bad")
        report = C.measure(tmp, population=FakePopulation(ONE_SHAPE),
                           registry=FakeRegistry(()))
        self.assertTrue(any("не прочитана" in w for w in report["unmeasured"]))
        self.assertEqual(report["pages_read"], 1)


class TheDoorsAreImportedNeverCopied(unittest.TestCase):
    """Меряется AST: своя копия перечня форм или реестра = красный тест."""

    def setUp(self):
        with open(SOURCE, "r", encoding="utf-8") as fh:
            self.source = fh.read()
        self.tree = ast.parse(self.source)

    def test_the_module_declares_no_candidate_shapes_of_its_own(self):
        for node in ast.walk(self.tree):
            if isinstance(node, ast.Assign):
                for target in node.targets:
                    if isinstance(target, ast.Name):
                        self.assertNotIn(
                            target.id,
                            ("CANDIDATE_SHAPES", "REJECTED_FORMS",
                             "FORM_ORDER", "ADOPTED_UNIT_FORMS"),
                            "перечень ввозится ЕДИНСТВЕННОЙ дверью, своя копия "
                            "означала бы ДВА перечня, расходящихся молча")

    def test_both_doors_import_and_report_a_reason_instead_of_raising(self):
        population, why = C.population_door()
        self.assertIsNotNone(population, why)
        self.assertIsNone(why)
        registry, why = C.registry_door()
        self.assertIsNotNone(registry, why)
        self.assertIsNone(why)

    def test_an_injected_registry_without_the_door_is_unmeasured(self):
        """ОБРАТНАЯ ПОЛОВИНА: ВВЕДЁННЫЙ реестр БЕЗ двери ⇒ НЕ ИЗМЕРЕНО."""
        tmp = self.enterContext(_tempdir())
        _write(tmp, "docs/decisions/ADR-1-x.md", "цикл #1\n")

        class NoDoor:
            pass

        report = C.measure(tmp, population=None, registry=FakeRegistry(()))
        self.assertTrue(report["answers"], "настоящая дверь обязана ответить")
        report2 = C.measure(tmp, population=FakePopulation(ONE_SHAPE),
                            registry=NoDoor())
        self.assertEqual(C.verdict(report2)[0], C.EXIT_UNMEASURED)
        self.assertTrue(any("не несёт двер" in w
                            for w in report2["unmeasured"]))

    def test_an_injected_population_without_the_list_is_unmeasured(self):
        """ДЫРА СЦЕН, найденная мутацией M17: НИ ОДНА сцена не подавала прибор
        НАСЕЛЕНИЯ без двери — сверялся только ВВЕЗЁННЫЙ. Дословно находка
        приёмок #1202 и #1217.
        """
        tmp = self.enterContext(_tempdir())
        _write(tmp, "docs/decisions/ADR-1-x.md", "цикл #1\n")

        class NoShapes:
            pass

        report = C.measure(tmp, population=NoShapes(),
                           registry=FakeRegistry(()))
        self.assertEqual(report["answers"], [])
        self.assertEqual(C.verdict(report)[0], C.EXIT_UNMEASURED)
        self.assertTrue(any("CANDIDATE_SHAPES" in w
                            for w in report["unmeasured"]))

    def test_the_census_never_writes(self):
        banned = {"open"}
        for node in ast.walk(self.tree):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) \
                    and node.func.id in banned:
                mode = [a for a in node.args[1:2]]
                if mode and isinstance(mode[0], ast.Constant):
                    self.assertNotIn("w", str(mode[0].value),
                                     "прибор только ЧИТАЕТ")

    def test_every_exception_name_in_a_handler_resolves(self):
        """Имя в `except`, которого нет, превращает отказ в NameError."""
        names = set(dir(C)) | set(dir(builtins))
        for node in ast.walk(self.tree):
            if isinstance(node, ast.ExceptHandler) and node.type is not None:
                for sub in ast.walk(node.type):
                    if isinstance(sub, ast.Name):
                        self.assertIn(sub.id, names,
                                      f"имя {sub.id!r} обработчика не "
                                      f"разрешается — отказ стал бы NameError")


class TheLiveTreeAnswers(unittest.TestCase):
    """Положительный контроль на НАСТОЯЩЕМ дереве, а не на сцене."""

    def test_the_registrys_known_member_is_found_by_the_measure(self):
        report = C.measure(REPO)
        if not report["answers"]:
            self.skipTest(f"поверхность не прочитана: {report['unmeasured']}")
        self.assertEqual(report["control"]["lost"], [],
                         "известный член реестра обязан находиться мерой — "
                         "иначе число долга есть ответ о поверхности, "
                         "которой мера не видела")
        self.assertGreater(len(report["control"]["expected"]), 0)

    def test_the_fork_is_printed_and_the_weak_axis_is_the_upper_bound(self):
        report = C.measure(REPO)
        if not report["answers"]:
            self.skipTest("поверхность не прочитана")
        low = sum(a["prose"] for a in report["answers"])
        high = sum(a["weak_pages"] for a in report["answers"])
        self.assertLessEqual(low, high,
                             "слабая ось обязана быть ВЕРХНЕЙ границей")
        self.assertIn("ВИЛКА населения", render_of(report))


def render_of(report):
    return C.render(report)


def _tempdir():
    import tempfile
    return tempfile.TemporaryDirectory()


if __name__ == "__main__":
    unittest.main()

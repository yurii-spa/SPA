#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Батарея переписи ФОРМ ЗАГОЛОВКА (ADR-1377).

Каждая проба — утверждение О ПРЕДМЕТЕ, а не о форме кода. Положительные
контроли воспроизводят настоящие состояния дерева, а не выдуманные сцены:
дефект арности двери (`names_by_grammar` отдаёт ТРОЙКУ, а первая редакция
проверяла кортеж на истинность ЦЕЛИКОМ и получила `registry` у всех 40 168
заголовков) закреплён ОТДЕЛЬНОЙ пробой в обе стороны.

# FROZEN-DATE-OK: дата ЕСТЬ предмет — приём №3 правила
`.claude/rules/deployment.md`. Литеральные даты ниже суть ВХОД сцены: строка
заголовка, которую форма `date` обязана опознать. Часов эта перепись не
спрашивает НИ ОДНОЙ дверью — предмет её есть ФОРМА заголовка, а не свежесть
чего-либо, поэтому причины `injected-clock` здесь быть НЕ МОЖЕТ: инъектировать
нечего, и претензия на инъекцию была бы ложной (первая редакция этого файла её
и несла — сторож претензии её не судил, потому что маркер стоял без `#`, то
есть ложное освобождение лежало бы в файле МОЛЧА).
"""

from __future__ import annotations

import importlib.util
import os
import subprocess
import sys
import tempfile
import unittest

_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
_SCRIPTS = os.path.join(_ROOT, "scripts")
if _SCRIPTS not in sys.path:
    sys.path.insert(0, _SCRIPTS)


def _load():
    spec = importlib.util.spec_from_file_location(
        "heading_form_census", os.path.join(_SCRIPTS, "heading_form_census.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


M = _load()
import edit_subject_provenance_census as AXIS  # noqa: E402


class TheDoorIsTheAxisOwn(unittest.TestCase):
    """Номер реестра спрашивается ДВЕРЬЮ ОСИ, а не копией её образцов."""

    def test_the_registry_question_goes_through_the_axis_module(self):
        axis, why = M.axis_door()
        self.assertIsNone(why, why)
        self.assertIs(axis, sys.modules["edit_subject_provenance_census"])

    def test_a_missing_axis_door_is_unmeasured_not_a_clean_zero(self):
        """Прибора оси нет ⇒ НЕ ИЗМЕРЕНО с причиной, а не «форм нет»."""
        saved = sys.modules.pop("edit_subject_provenance_census", None)
        saved_path = list(sys.path)
        try:
            sys.path[:] = [p for p in sys.path if p != _SCRIPTS]
            sys.modules["edit_subject_provenance_census"] = None  # ввоз упадёт
            axis, why = M.axis_door()
        finally:
            sys.path[:] = saved_path
            if saved is not None:
                sys.modules["edit_subject_provenance_census"] = saved
            else:
                sys.modules.pop("edit_subject_provenance_census", None)
        self.assertIsNone(axis)
        self.assertIsNotNone(why)
        self.assertIn("не ввезён", why)

    def test_an_axis_without_the_name_door_is_unmeasured_not_a_clean_zero(self):
        """Прибор оси ввёзся, а двери имён у него нет ⇒ НЕ ИЗМЕРЕНО с
        причиной: перепись мерила бы СВОЮ грамматику вместо грамматики оси."""
        class Crippled:
            MARKUP_HEADING = AXIS.MARKUP_HEADING
            MARKUP_FENCE = AXIS.MARKUP_FENCE
            GRAMMAR_MARKUP = AXIS.GRAMMAR_MARKUP
            # `names_by_grammar` НЕТ намеренно

        saved = sys.modules["edit_subject_provenance_census"]
        try:
            sys.modules["edit_subject_provenance_census"] = Crippled
            axis, why = M.axis_door()
        finally:
            sys.modules["edit_subject_provenance_census"] = saved
        self.assertIsNone(axis)
        self.assertIsNotNone(why)
        self.assertIn("names_by_grammar", why)

    def test_the_census_does_not_keep_its_own_copy_of_the_registry_patterns(self):
        """Своей копии образцов реестра у переписи НЕТ — иначе она мерила бы
        население НЕ ТОЙ оси."""
        src = open(os.path.join(_SCRIPTS, "heading_form_census.py"),
                   encoding="utf-8").read()
        for label, pattern, _pre in AXIS.MARKUP_REGISTRIES:
            self.assertNotIn(pattern, src,
                             f"образец реестра {label} скопирован в перепись")


class ReturnArityIsAsked(unittest.TestCase):
    """⚠️ ФОРМА ВОЗВРАТА ДВЕРИ СПРАШИВАЕТСЯ, А НЕ УГАДЫВАЕТСЯ."""

    def test_the_real_door_returns_exactly_the_declared_arity(self):
        got = AXIS.names_by_grammar(AXIS.GRAMMAR_MARKUP, "# x", where="t")
        self.assertIsInstance(got, tuple)
        self.assertEqual(len(got), M.AXIS_DOOR_ARITY)

    def test_a_door_of_another_arity_is_unmeasured_not_a_registry_hit(self):
        """Положительный контроль НАСТОЯЩЕЙ аварии: непустой кортеж истинен
        ВСЕГДА, и первая редакция получила `registry` у ВСЕХ заголовков."""
        class Fake:
            GRAMMAR_MARKUP = AXIS.GRAMMAR_MARKUP
            MARKUP_HEADING = AXIS.MARKUP_HEADING
            MARKUP_FENCE = AXIS.MARKUP_FENCE

            @staticmethod
            def names_by_grammar(grammar, source, *, where):
                return (frozenset(), {})      # ДВА значения вместо трёх

        names, why = M._registry_names(Fake, "Три правила")
        self.assertEqual(names, frozenset())
        self.assertIsNotNone(why)
        self.assertIn("РАЗОШЛАСЬ", why)
        kind, kwhy = M.classify("Три правила", axis=Fake, heads=(),
                                rubric_pages=2, pages_seen=1)
        self.assertEqual(kind, M.FORM_UNMEASURED)
        self.assertIsNotNone(kwhy)

    def test_the_real_door_classifies_a_plain_rubric_as_not_registry(self):
        """Обратная половина: с НАСТОЯЩЕЙ дверью та же строка реестром не
        становится. Без неё проба выше зеленела бы на сломанном классификаторе."""
        kind, why = M.classify("Три правила", axis=AXIS, heads=(),
                               rubric_pages=2, pages_seen=1)
        self.assertIsNone(why)
        self.assertNotEqual(kind, M.FORM_REGISTRY)
        self.assertNotEqual(kind, M.FORM_UNMEASURED)


class FormsAreTold(unittest.TestCase):
    """Каждая объявленная форма опознаётся, и порядок вопросов — объявленный."""

    def _kind(self, text, heads=("scripts", "spa_core", "docs"), pages=1):
        kind, why = M.classify(text, axis=AXIS, heads=heads, rubric_pages=2,
                               pages_seen=pages)
        self.assertIsNone(why, why)
        return kind

    def test_registry_number_wins_first(self):
        self.assertEqual(self._kind("Заказ G1328 — В АРХИВЕ"), M.FORM_REGISTRY)
        self.assertEqual(self._kind("Цикл #1565 — ADR-1376"), M.FORM_REGISTRY)

    def test_a_tree_path_is_an_identity(self):
        self.assertEqual(self._kind("Rule · Adapters (`spa_core/adapters/`)"),
                         M.FORM_PATH)

    def test_a_code_identifier_is_an_identity(self):
        self.assertEqual(self._kind("`ADAPTER_REGISTRY: dict[str, type]`"),
                         M.FORM_CODE)
        self.assertEqual(self._kind("Что делает `_move_cost_usd`"),
                         M.FORM_CODE)

    def test_a_calendar_mark_is_an_identity(self):
        self.assertEqual(self._kind("SPA v0.4 — 2026-05-01"), M.FORM_DATE)
        self.assertEqual(self._kind("Журнал 2026-W53"), M.FORM_DATE)

    def test_a_numbered_document_is_an_identity(self):
        self.assertEqual(self._kind("13_Operations_Runbook"), M.FORM_DOC)

    def test_an_ordinal_is_a_position_not_an_identity(self):
        self.assertEqual(self._kind("6. Disclosure rules"), M.FORM_ORDINAL)
        self.assertEqual(self._kind("§8 Persistent idempotency"),
                         M.FORM_ORDINAL)
        self.assertNotIn(M.FORM_ORDINAL, M.IDENTITY_FORMS)

    def test_a_repeated_heading_is_a_rubric_measured_by_repetition(self):
        """Рубрика опознаётся ПОВТОРЯЕМОСТЬЮ, а не словарём: тот же текст на
        одной странице — ещё не рубрика, на двух — уже."""
        self.assertEqual(self._kind("Как понять, что готово", pages=1),
                         M.FORM_NONE)
        self.assertEqual(self._kind("Как понять, что готово", pages=2),
                         M.FORM_RUBRIC)
        self.assertNotIn(M.FORM_RUBRIC, M.IDENTITY_FORMS)

    def test_an_identity_beats_a_position_when_both_are_declared(self):
        """Порядок объявлен: «4.2 Модель стоимости хода (`_move_cost_usd`)»
        несёт и позицию, и символ — предметом является символ."""
        self.assertEqual(
            self._kind("4.2 Модель стоимости хода (`_move_cost_usd`, `:154`)"),
            M.FORM_CODE)

    def test_the_declared_order_matches_the_body_of_classify(self):
        """Порядок ПЕЧАТАЕТСЯ кортежем — разойдись он с телом, читатель судил
        бы о мерке, которой нет."""
        self.assertEqual(M.FORM_ORDER[0], M.FORM_REGISTRY)
        self.assertEqual(M.FORM_ORDER[-1], M.FORM_UNMEASURED)
        self.assertEqual(M.FORM_ORDER[-2], M.FORM_NONE)
        for form in M.SUBJECT_FORMS:
            self.assertIn(form, M.IDENTITY_FORMS)
            self.assertNotEqual(form, M.FORM_REGISTRY)

    def test_a_single_digit_pair_is_a_position_not_a_date(self):
        """`4.2` датой НЕ является — иначе позиция читалась бы идентичностью."""
        self.assertEqual(self._kind("4.2 Сводная таблица"), M.FORM_ORDINAL)

    def test_the_subject_is_identity_minus_what_the_axis_knows(self):
        self.assertEqual(tuple(f for f in M.IDENTITY_FORMS
                               if f != M.FORM_REGISTRY), M.SUBJECT_FORMS)


class TheForeignRegistryFormIsWiredIntoTheAxis(unittest.TestCase):
    """НОМЕР ЧУЖОГО РЕЕСТРА — форма, ИЗМЕРЕННАЯ ADR-1378 и ПРОВЕДЁННАЯ в ось
    ADR-1379. Собственного рода у переписи для неё больше НЕТ, и это не потеря
    меры, а её исполнение.

    ⚠️ Утверждения о САМОЙ ФОРМЕ (приставка заглавная, две цифры, имя несёт
    приставку, единица — НОМЕР, а не строка) никуда не делись — они
    ПЕРЕНАВЕДЕНЫ на новый дом образца и живут в батарее оси
    (`test_edit_subject_provenance_census.TheForeignRegistryFormIsWired`). Тут
    остаётся то, что есть вопрос ПЕРЕПИСИ: знает ли ось форму, и куда уехало
    её население.
    """

    def _kind(self, text, heads=("scripts", "spa_core", "docs"), pages=1):
        kind, why = M.classify(text, axis=AXIS, heads=heads, rubric_pages=2,
                               pages_seen=pages)
        self.assertIsNone(why, why)
        return kind

    def test_a_wired_foreign_number_is_now_the_axis_registry(self):
        """Те же пять заголовков ИЗ ЗАМЕРА охвата, что и у ADR-1378, — и род у
        них теперь `registry`: ось форму ЗНАЕТ, и спрашивается она ПЕРВОЙ."""
        for head in ("❌ AP-001: Встраивать PAT в файлы",
                     "INT-04 · Broad indicator research",
                     "Spread over the floor (ADR-YL-008)",
                     "KI-004: Duplicate modules в spa_core/analytics/",
                     "RFC-054 — Implementation Plan (Kill-Switch Authority)"):
            self.assertEqual(self._kind(head), M.FORM_REGISTRY, head)

    def test_the_axis_own_registry_is_unchanged_by_the_wiring(self):
        """Проводка ДОБАВЛЯЕТ имена и не переписывает ни одного прежнего."""
        self.assertEqual(self._kind("ADR-1325 · ярлык рода"), M.FORM_REGISTRY)
        self.assertEqual(self._kind("Заказ G1330 (следующему циклу)"),
                         M.FORM_REGISTRY)

    def test_no_rod_is_kept_for_a_wired_form(self):
        """Ветка третьего исхода, которой нечего вернуть, мерой НЕ ЯВЛЯЕТСЯ:
        `classify` спрашивает ось ПЕРВОЙ, поэтому собственная ветка чужого
        реестра стала бы НЕДОСТИЖИМОЙ, и зеленела бы на нуле вечно."""
        self.assertNotIn("foreign_registry", M.FORM_ORDER)
        self.assertFalse(hasattr(M, "FORM_FOREIGN"))
        self.assertFalse(hasattr(M, "foreign_registry_names"))

    def test_an_invariant_reference_is_still_not_an_identity(self):
        """ОТВЕРГНУТЫЙ ЗАМЕРОМ кандидат обязан оставаться отвергнутым и ПОСЛЕ
        проводки: 287 заголовков с решёткой и двумя цифрами — это `инв.
        #14/#16/#17`, ссылка на РОЛЬ правила, а не предмет страницы."""
        for head in ("Три исхода различимы (инв. #17)",
                     "НАМЕРЕННОЕ изменение проверок (инв. #16)",
                     "Почему это не ослабление инварианта #14"):
            self.assertNotEqual(self._kind(head), M.FORM_REGISTRY, head)

    def test_an_axis_that_lost_the_form_is_unmeasured_not_a_narrower_fork(self):
        """НЕСУЩАЯ половина проводки со стороны переписи: потеряй ось образец —
        304 заголовка молча вернулись бы в `unclassified`, и вилка
        «разошлась» бы обратно без единого слова. Вопрос задаётся
        ПРЕДПОСЫЛКОЙ замера, а не его результатом."""
        class LostTheForm:
            MARKUP_HEADING = AXIS.MARKUP_HEADING
            MARKUP_FENCE = AXIS.MARKUP_FENCE
            GRAMMAR_MARKUP = AXIS.GRAMMAR_MARKUP
            names_by_grammar = staticmethod(AXIS.names_by_grammar)
            # `FOREIGN_REGISTRY_PATTERN` НЕТ намеренно

        saved = sys.modules["edit_subject_provenance_census"]
        try:
            sys.modules["edit_subject_provenance_census"] = LostTheForm
            axis, why = M.axis_door()
        finally:
            sys.modules["edit_subject_provenance_census"] = saved
        self.assertIsNone(axis)
        self.assertIn("FOREIGN_REGISTRY_PATTERN", why)

    def test_the_wired_population_left_the_unclassified_side(self):
        """Сужение шло ИМЕННО со стороны `unclassified`, и после проводки
        заголовок формы не опирается уже и на ПРЕДМЕТ: он ушёл в `registry`,
        то есть нижний конец вилки упал на проведённое население."""
        with tempfile.TemporaryDirectory() as tmp:
            open(os.path.join(tmp, "a.md"), "w", encoding="utf-8").write(
                "# AP-001: Встраивать PAT в файлы\n# Просто заголовок\n")
            rep = M.census(tmp, ["**/*.md"])
            self.assertEqual(rep["tally"][M.FORM_REGISTRY], 1)
            self.assertEqual(rep["tally"][M.FORM_NONE], 1)
            lo, hi = M.fork(rep)
            self.assertEqual((lo, hi), (0, 1))

    def test_the_control_unit_is_still_the_number_not_the_heading_string(self):
        """НЕСУЩАЯ половина ADR-1378, ПЕРЕЖИВШАЯ проводку: сцена
        воспроизводит НАСТОЯЩУЮ ротацию — у раздела сменился СТАТУС, номер тот
        же. Единица-строка дала бы «новое имя» (ложная находка), единица-номер
        молчит; имя у рода `registry` спрашивается ДВЕРЬЮ ОСИ."""
        with tempfile.TemporaryDirectory() as tmp:
            before = "### INT-04 · Broad indicator research\nтело\n"
            after = "### INT-04 · Broad indicator research (закрыт)\nтело\n"
            path, shas = RotationControl._repo(tmp, before, after)
            ctl = M.rotation_control(tmp, shas[0], shas[1], path)
            self.assertEqual(ctl["unmeasured"], [])
            row = ctl["forms"][M.FORM_REGISTRY]
            self.assertEqual(row["seen"], 1, "сцена ВАКУУМНА — форма не видна")
            self.assertEqual(row["subject_verdict"], "same_subject",
                             f"единицей сравнения взята СТРОКА: "
                             f"{row['new_names']}")

    def test_a_real_new_foreign_number_is_other_subject(self):
        """Обратная половина: без неё проба выше зеленела бы на мере, которая
        молчит ВСЕГДА. Имя НАЗЫВАЕТСЯ поимённо, и приставку оно несёт."""
        with tempfile.TemporaryDirectory() as tmp:
            before = "### INT-04 · Broad indicator research\nтело\n"
            after = ("### INT-04 · Broad indicator research\nтело\n\n"
                     "### INT-05 · Forward-paper time\nновое\n")
            path, shas = RotationControl._repo(tmp, before, after)
            ctl = M.rotation_control(tmp, shas[0], shas[1], path)
            row = ctl["forms"][M.FORM_REGISTRY]
            self.assertEqual(row["subject_verdict"], "other_subject")
            self.assertIn("INT:05", row["new_names"])


class PathHeadsComeFromTheTree(unittest.TestCase):
    """ГОЛОВА ПУТИ СВЕРЯЕТСЯ С ДЕРЕВОМ, а не со списком из головы."""

    def test_heads_are_measured_and_a_foreign_head_is_not_a_path(self):
        with tempfile.TemporaryDirectory() as tmp:
            os.mkdir(os.path.join(tmp, "spa_core"))
            heads, why = M.tree_heads(tmp)
            self.assertIsNone(why)
            self.assertEqual(heads, ("spa_core",))
            kind, _ = M.classify("о `spa_core/risk/policy.py`", axis=AXIS,
                                 heads=heads, rubric_pages=2, pages_seen=1)
            self.assertEqual(kind, M.FORM_PATH)
            # ⚠️ РАЗЛИЧАЮЩАЯ сцена: голова ЛАТИНСКАЯ (иначе токен не
            # набирается ВОВСЕ и проба зеленеет при любой мерке — первый
            # прогон так дал ВЫЖИВШУЮ мутацию «голову у дерева не
            # спрашивать»), в дереве её НЕТ, суффикса кода тоже нет.
            kind2, _ = M.classify("про `vendor/thing`", axis=AXIS, heads=heads,
                                  rubric_pages=2, pages_seen=1)
            self.assertNotEqual(kind2, M.FORM_PATH)
            # обратная половина той же сцены: та же форма с ИЗВЕСТНОЙ головой
            kind3, _ = M.classify("про `spa_core/thing`", axis=AXIS,
                                  heads=heads, rubric_pages=2, pages_seen=1)
            self.assertEqual(kind3, M.FORM_PATH)

    def test_an_unreadable_tree_is_unmeasured(self):
        heads, why = M.tree_heads("/nope/this/does/not/exist")
        self.assertEqual(heads, ())
        self.assertIsNotNone(why)
        self.assertIn("НЕ ИЗМЕРЕНО", why)


class SurfaceIsAnInput(unittest.TestCase):
    """ОХВАТ — ВХОД, умолчание ПЕЧАТАЕТСЯ, пустой охват = НЕ ИЗМЕРЕНО."""

    def _tree(self, tmp, pages):
        for rel, text in pages.items():
            full = os.path.join(tmp, rel)
            os.makedirs(os.path.dirname(full), exist_ok=True)
            open(full, "w", encoding="utf-8").write(text)

    def test_the_default_surface_is_printed_in_the_report(self):
        with tempfile.TemporaryDirectory() as tmp:
            self._tree(tmp, {"docs/a.md": "# Заказ G1\n"})
            rep = M.census(tmp, list(M.DEFAULT_SURFACE))
            self.assertEqual(rep["surface"], list(M.DEFAULT_SURFACE))
            self.assertIn("ВЫБОР НАПЕЧАТАН", M.render(rep))
            self.assertIn("**/*.md", M.render(rep))

    def test_a_page_at_the_tree_root_is_inside_the_default_surface(self):
        """Положительный контроль НАСТОЯЩЕЙ потери: `fnmatch` не знает про
        `**`, и первая редакция теряла ВСЕ страницы верхнего уровня молча —
        «страниц 3879» выглядело замером охвата."""
        with tempfile.TemporaryDirectory() as tmp:
            self._tree(tmp, {"CLAUDE.md": "# Решение\n",
                             "docs/a.md": "# Решение\n"})
            rep = M.census(tmp, list(M.DEFAULT_SURFACE))
            self.assertEqual(rep["pages"], 2)
            self.assertEqual(rep["unmeasured"], [])

    def test_a_surface_that_names_no_page_is_unmeasured_not_a_zero(self):
        with tempfile.TemporaryDirectory() as tmp:
            self._tree(tmp, {"docs/a.md": "# Заказ G1\n"})
            rep = M.census(tmp, ["**/*.rst"])
            self.assertEqual(rep["pages"], 0)
            self.assertTrue(rep["unmeasured"])
            self.assertEqual(M.verdict(rep)[0], 2)

    def test_a_narrower_surface_changes_the_answer(self):
        with tempfile.TemporaryDirectory() as tmp:
            self._tree(tmp, {"docs/a.md": "# `spa_core/risk/policy.py`\n",
                             "other/b.md": "# `spa_core/risk/policy.py`\n"})
            os.mkdir(os.path.join(tmp, "spa_core"))
            wide = M.census(tmp, ["**/*.md"])
            narrow = M.census(tmp, ["docs/*.md"])
            self.assertEqual(wide["pages"], 2)
            self.assertEqual(narrow["pages"], 1)
            self.assertGreater(wide["tally"][M.FORM_PATH],
                               narrow["tally"][M.FORM_PATH])


class ThreeOutcomesAreDistinguishable(unittest.TestCase):
    """Инв. #17: измерено · измерено и равно нулю · НЕ ИЗМЕРЕНО."""

    def test_a_tree_of_rubrics_only_is_a_measured_zero(self):
        with tempfile.TemporaryDirectory() as tmp:
            for name in ("a.md", "b.md"):
                open(os.path.join(tmp, name), "w", encoding="utf-8").write(
                    "# Решение\n\nтекст\n")
            rep = M.census(tmp, ["**/*.md"])
            code, why = M.verdict(rep)
            self.assertEqual(code, 0)
            self.assertIn("ЗАМЕР НУЛЯ", why)
            self.assertEqual(rep["tally"][M.FORM_RUBRIC], 2)

    def test_an_identity_form_the_axis_misses_is_a_finding(self):
        with tempfile.TemporaryDirectory() as tmp:
            os.mkdir(os.path.join(tmp, "spa_core"))
            open(os.path.join(tmp, "a.md"), "w", encoding="utf-8").write(
                "# `spa_core/risk/policy.py`\n")
            rep = M.census(tmp, ["**/*.md"])
            code, why = M.verdict(rep)
            self.assertEqual(code, 1)
            self.assertIn("ПРЕДМЕТ НАЗВАН", why)

    def test_unmeasured_alone_is_code_two_and_never_a_clean_zero(self):
        rep = {"tally": {f: 0 for f in M.FORM_ORDER},
               "unmeasured": ["причина"], "headings": 0}
        self.assertEqual(M.verdict(rep)[0], 2)

    def test_a_finding_with_unmeasured_says_it_is_a_lower_bound(self):
        rep = {"tally": {f: 0 for f in M.FORM_ORDER},
               "unmeasured": ["причина"], "headings": 1}
        rep["tally"][M.FORM_PATH] = 3
        code, why = M.verdict(rep)
        self.assertEqual(code, 1)
        self.assertIn("НИЖНЯЯ граница", why)

    def test_an_undecodable_page_is_unmeasured_not_skipped_silently(self):
        with tempfile.TemporaryDirectory() as tmp:
            open(os.path.join(tmp, "bad.md"), "wb").write(b"# \xff\xfe\n")
            rep = M.census(tmp, ["**/*.md"])
            self.assertTrue(any("не декодируются" in c
                                for c in rep["unmeasured"]))

    def test_a_rubric_threshold_below_one_is_unmeasured(self):
        self.assertEqual(M.main(["--repo-root", ".", "--rubric-pages", "0"]), 2)


class TheForkIsNamed(unittest.TestCase):
    """ВИЛКА, а не число: за НЕ РАЗОБРАННЫМ может стоять ещё одна форма."""

    def test_the_fork_upper_end_includes_the_unclassified(self):
        rep = {"tally": {f: 0 for f in M.FORM_ORDER}}
        rep["tally"][M.FORM_PATH] = 2
        rep["tally"][M.FORM_NONE] = 5
        self.assertEqual(M.fork(rep), (2, 7))

    def test_the_fork_does_not_count_rubric_or_ordinal(self):
        rep = {"tally": {f: 0 for f in M.FORM_ORDER}}
        rep["tally"][M.FORM_RUBRIC] = 100
        rep["tally"][M.FORM_ORDINAL] = 100
        self.assertEqual(M.fork(rep), (0, 0))

    def test_the_fork_is_rendered(self):
        rep = {"tally": {f: 0 for f in M.FORM_ORDER}, "root": "/x",
               "surface": ["**/*.md"], "rubric_pages": 2,
               "form_order": list(M.FORM_ORDER), "tree_heads": [],
               "pages": 0, "headings": 0,
               "samples": {f: [] for f in M.FORM_ORDER}, "unmeasured": []}
        self.assertIn("ВИЛКА населения", M.render(rep))


class RotationControl(unittest.TestCase):
    """ПОЛОЖИТЕЛЬНЫЙ КОНТРОЛЬ, которого требует заказ: форма, которую ось
    когда-нибудь выучит, на ШТАТНОЙ ротации обязана дать `same_subject`."""

    @staticmethod
    def _repo(tmp, before, after):
        env = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t",
                   GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@t")
        # ⚠️ `git init -b` ЯВНО: `init.defaultBranch` хоста НЕ объявлен
        # (.claude/rules/deployment.md § GIT-ОКРУЖЕНИЕ).
        subprocess.run(["git", "init", "-b", "main", tmp], cwd=tmp, env=env,
                       capture_output=True, check=True)
        path = "card.md"
        shas = []
        for text in (before, after):
            open(os.path.join(tmp, path), "w", encoding="utf-8").write(text)
            subprocess.run(["git", "add", path], cwd=tmp, env=env,
                           capture_output=True, check=True)
            subprocess.run(["git", "commit", "-m", "x"], cwd=tmp, env=env,
                           capture_output=True, check=True)
            shas.append(subprocess.run(["git", "rev-parse", "HEAD"], cwd=tmp,
                                       env=env, capture_output=True,
                                       text=True).stdout.strip())
        return path, shas

    def test_a_status_only_rotation_is_same_subject_for_every_form_it_saw(self):
        """ШТАТНАЯ ротация меняет один лишь СТАТУС заголовка. Мера, краснеющая
        на ней, учит себя игнорировать — это урок ADR-1376 про грамматику
        СТРОКИ, и он воспроизведён здесь НАСТОЯЩЕЙ дверью.

        ⚠️ ОСОЗНАННАЯ ПРАВКА ПРОБЫ (инв. #16, ADR-1378): прежняя редакция
        требовала `same_subject` у КАЖДОЙ формы, и это было УСИЛЕНИЕМ лишь на
        вид. Форма, которой на ротации нет ВОВСЕ, молчит не потому, что
        безопасна, а потому, что её не спрашивали — «ничего не увидел» и
        «увидел и смолчал» суть РАЗНЫЕ утверждения. На ЖИВОЙ ротации карточки
        приказа (`cf7ffa491` → `286b87d01`) так зеленели ШЕСТЬ форм из девяти
        при НУЛЕ виденных имён. Проба поэтому требует БОЛЬШЕГО: у виденных форм
        вердикт `same_subject`, у невиденных — `vacuous` (а не зелёный), и хотя
        бы одна форма на сцене обязана быть виденной, иначе сцена сама
        вакуумна."""
        with tempfile.TemporaryDirectory() as tmp:
            before = "### Заказ G10 (следующему циклу)\nтело\n"
            after = "### Заказ G10 — В АРХИВЕ\nтело\n"
            path, shas = self._repo(tmp, before, after)
            ctl = M.rotation_control(tmp, shas[0], shas[1], path)
            self.assertEqual(ctl["unmeasured"], [])
            seen_forms = [f for f, r in ctl["forms"].items() if r["seen"]]
            self.assertTrue(seen_forms, "сцена ВАКУУМНА: ни одна форма не "
                                        "видела ни одного имени")
            for form, row in ctl["forms"].items():
                if row["seen"]:
                    self.assertEqual(row["subject_verdict"], "same_subject",
                                     f"форма {form} краснеет на ЧИСТОЙ смене "
                                     f"статуса: {row['new_names']}")
                else:
                    self.assertEqual(row["subject_verdict"], "vacuous",
                                     f"форма {form} зеленеет, НИЧЕГО не "
                                     f"увидев — вакуум выдан за контроль")

    def test_a_form_never_seen_is_vacuous_and_never_reads_as_green(self):
        """Обратная половина предыдущей пробы, и она про ОТЧЁТ: вакуум обязан
        быть ВИДЕН читателю, а не слит с `same_subject`."""
        with tempfile.TemporaryDirectory() as tmp:
            path, shas = self._repo(tmp, "### Заказ G10 (следующему циклу)\n",
                                    "### Заказ G10 — В АРХИВЕ\n")
            ctl = M.rotation_control(tmp, shas[0], shas[1], path)
            # Форма, которой в сцене нет ВОВСЕ: заголовок несёт номер заказа и
            # ни одной календарной отметки. (До ADR-1379 эту роль играл род
            # чужого реестра; он ПРОВЕДЁН в ось, и рода для него больше нет.)
            row = ctl["forms"][M.FORM_DATE]
            self.assertEqual(row["seen"], 0)
            self.assertEqual(row["subject_verdict"], "vacuous")
            rep = M.census(tmp, ["**/*.md"])
            text = M.render(rep, ctl)
            self.assertIn("vacuous", text)
            self.assertIn("имён ВИДЕЛ", text)

    def test_a_real_rotation_is_other_subject_for_the_registry(self):
        """Обратная половина: НАСТОЯЩАЯ ротация (пришёл новый заказ) обязана
        дать `other_subject`. Без неё проба выше зеленела бы на мере, которая
        молчит ВСЕГДА."""
        with tempfile.TemporaryDirectory() as tmp:
            before = "### Заказ G10 (следующему циклу)\nтело\n"
            after = ("### Заказ G10 — В АРХИВЕ\nтело\n\n"
                     "### Заказ G11 (следующему циклу)\nновое\n")
            path, shas = self._repo(tmp, before, after)
            ctl = M.rotation_control(tmp, shas[0], shas[1], path)
            self.assertEqual(ctl["forms"][M.FORM_REGISTRY]["subject_verdict"],
                             "other_subject")
            self.assertIn("Заказ:G11",
                          ctl["forms"][M.FORM_REGISTRY]["new_names"])

    def test_the_history_question_goes_through_the_axis_own_git_door(self):
        """К git перепись СВОЕЙ двери не заводит: вторая личность, читающая
        историю, и есть рост долга провенанса ссылок (ADR-362/1112)."""
        import ast as _ast
        src = open(os.path.join(_SCRIPTS, "heading_form_census.py"),
                   encoding="utf-8").read()
        for node in _ast.walk(_ast.parse(src)):
            if isinstance(node, _ast.Call):
                name = getattr(node.func, "attr", None) or \
                    getattr(node.func, "id", None)
                if name in ("run", "Popen", "check_output", "call"):
                    self.fail(f"перепись завела СВОЮ дверь к подпроцессу: "
                              f"{name} на строке {node.lineno}")
        self.assertIn("axis._git(", src)

    def test_a_crippled_axis_without_a_git_door_is_unmeasured(self):
        class NoGit:
            MARKUP_HEADING = AXIS.MARKUP_HEADING
            MARKUP_FENCE = AXIS.MARKUP_FENCE
            GRAMMAR_MARKUP = AXIS.GRAMMAR_MARKUP
            names_by_grammar = staticmethod(AXIS.names_by_grammar)
            FOREIGN_REGISTRY_PATTERN = AXIS.FOREIGN_REGISTRY_PATTERN
            # `_git` НЕТ намеренно

        saved = sys.modules["edit_subject_provenance_census"]
        try:
            sys.modules["edit_subject_provenance_census"] = NoGit
            out = M.rotation_control(".", "a", "b", "card.md")
        finally:
            sys.modules["edit_subject_provenance_census"] = saved
        self.assertTrue(out["unmeasured"])
        self.assertIn("_git", " ".join(out["unmeasured"]))

    def test_a_missing_revision_is_unmeasured_not_a_clean_control(self):
        with tempfile.TemporaryDirectory() as tmp:
            path, shas = self._repo(tmp, "# a\n", "# b\n")
            ctl = M.rotation_control(tmp, "0" * 40, shas[1], path)
            self.assertTrue(ctl["unmeasured"])
            self.assertIn("НЕ ИЗМЕРЕНО", " ".join(ctl["unmeasured"]))

    def test_the_control_does_not_change_the_census_verdict(self):
        """Контроль — ОТДЕЛЬНОЕ наблюдение: вердикта переписи он не трогает."""
        with tempfile.TemporaryDirectory() as tmp:
            open(os.path.join(tmp, "a.md"), "w", encoding="utf-8").write(
                "# Решение\n")
            rep = M.census(tmp, ["**/*.md"])
            before = M.verdict(rep)
            rep["rotation_control"] = {"forms": {}, "unmeasured": []}
            self.assertEqual(M.verdict(rep), before)


class TheProberOnlyReads(unittest.TestCase):
    """Прибор ничего не пишет и уезжающих байтов НЕ ИСПОЛНЯЕТ."""

    def test_the_prober_does_not_compile_or_exec_what_it_judges(self):
        src = open(os.path.join(_SCRIPTS, "heading_form_census.py"),
                   encoding="utf-8").read()
        import ast
        tree = ast.parse(src)
        banned = {"exec", "eval", "compile", "__import__"}
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
                self.assertNotIn(node.func.id, banned,
                                 f"прибор ИСПОЛНЯЕТ байты: {node.func.id}")

    def test_the_prober_opens_nothing_for_writing(self):
        import ast
        src = open(os.path.join(_SCRIPTS, "heading_form_census.py"),
                   encoding="utf-8").read()
        for node in ast.walk(ast.parse(src)):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) \
                    and node.func.id == "open":
                mode = None
                for kw in node.keywords:
                    if kw.arg == "mode" and isinstance(kw.value, ast.Constant):
                        mode = kw.value.value
                if len(node.args) > 1 and isinstance(node.args[1], ast.Constant):
                    mode = node.args[1].value
                if mode:
                    self.assertNotIn("w", mode)
                    self.assertNotIn("a", mode)


class TheCliAnswers(unittest.TestCase):
    """CLI отвечает СВОИМИ флагами и кодом, принадлежащим прибору."""

    def test_json_carries_the_fork_and_the_exit_code(self):
        import io, json, contextlib
        with tempfile.TemporaryDirectory() as tmp:
            os.mkdir(os.path.join(tmp, "spa_core"))
            open(os.path.join(tmp, "a.md"), "w", encoding="utf-8").write(
                "# `spa_core/risk/policy.py`\n")
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                code = M.main(["--repo-root", tmp, "--json"])
            doc = json.loads(buf.getvalue())
            self.assertEqual(code, 1)
            self.assertEqual(doc["exit_code"], 1)
            self.assertEqual(doc["fork"], [1, 1])
            self.assertEqual(doc["rubric_pages"], M.DEFAULT_RUBRIC_PAGES)


class TheMomentFormIsItsOwnIdentity(unittest.TestCase):
    """ФОРМА ОТМЕТКИ ВРЕМЕНИ (ADR-1380). Каждая проба — утверждение О ПРЕДМЕТЕ:
    почему момент лежал в `unclassified`, почему он НЕ день и почему единицей
    его сравнения служит МОМЕНТ, а не строка заголовка."""

    INSTANT = "2026-08-19T21:42:45.140022+00:00"

    def test_an_iso_instant_is_an_identity_not_unclassified(self):
        self.assertEqual(self._kind(self.INSTANT), M.FORM_MOMENT)

    def test_the_moment_is_a_subject_form_the_axis_does_not_know(self):
        """Ось знает РОВНО реестр: момент обязан попасть в ПРЕДМЕТ, иначе
        находка о слепоте оси не попала бы в нижнюю границу вилки."""
        self.assertIn(M.FORM_MOMENT, M.IDENTITY_FORMS)
        self.assertIn(M.FORM_MOMENT, M.SUBJECT_FORMS)
        names, _detail, why = AXIS.names_by_grammar(
            AXIS.GRAMMAR_MARKUP, f"## {self.INSTANT}\n", where="x.md")
        self.assertIsNone(why)
        self.assertEqual(names, frozenset(),
                         "ось объявила момент ИЗВЕСТНЫМ — тогда он не предмет")

    def test_the_declared_date_pattern_cannot_see_an_instant(self):
        """ПОЛОЖИТЕЛЬНЫЙ КОНТРОЛЬ НАСТОЯЩЕЙ ПРИЧИНЫ, а не пересказ правки:
        правый `\b` образца дня требует за днём НЕсловный символ, а в ISO-8601
        там стои́т `T`. Сними эту пробу — и причина стала бы преданием."""
        import re
        for pat in M.DATE_PATTERNS:
            self.assertIsNone(re.search(pat, self.INSTANT),
                              f"образец дня {pat!r} момент ВИДИТ — тогда "
                              f"причина 104 заголовков в `unclassified` другая")
        self.assertIsNotNone(re.search(M.MOMENT_PATTERN, self.INSTANT))

    def test_the_day_pattern_is_not_weakened_by_the_new_form(self):
        """ОБРАТНАЯ ПОЛОВИНА: граница у дня ОСТАЛАСЬ. Сними её ради момента — и
        `2026-08-1912` читалось бы датой, то есть починка вышла бы ослаблением
        (инв. #16)."""
        self.assertEqual(self._kind("2026-08-19"), M.FORM_DATE)
        self.assertEqual(self._kind("Смета 2026-08-1912 рублей"), M.FORM_NONE)

    def test_the_more_specific_form_is_asked_first(self):
        """Момент спрашивается РАНЬШЕ дня: иначе его население утонуло бы в
        более общей форме. Проверяется ОБЪЯВЛЕННЫЙ порядок, а не сегодняшняя
        случайность образцов."""
        order = list(M.FORM_ORDER)
        self.assertLess(order.index(M.FORM_MOMENT), order.index(M.FORM_DATE))

    def test_a_heading_carrying_both_a_day_and_an_instant_is_a_moment(self):
        """Настоящая строка дерева (`ADR-364`), несущая И день, И момент: до
        ADR-1380 она числилась днём, то есть мера называла предмет КРУПНЕЕ, чем
        он есть."""
        self.assertEqual(
            self._kind("Замер (2026-09-13, снимок книги 2026-09-12T14:46:40Z)"),
            M.FORM_MOMENT)

    def test_an_approximate_time_is_named_not_swallowed(self):
        """ЧЕГО ОБРАЗЕЦ НЕ ПОКРЫВАЕТ — ИЗМЕРЕНО, а не забыто: из 104 он
        опознаёт 103, и один (`T~09:30Z`) остаётся НЕ РАЗОБРАН. Растяни образец
        на один случай — и мера подгонялась бы под выборку."""
        self.assertEqual(self._kind("Ответ владельца (2026-09-02T~09:30Z)"),
                         M.FORM_NONE)

    def test_two_instants_inside_one_minute_are_two_names(self):
        """ЕДИНИЦА — ВЕСЬ отрезок, а не его минутная голова. Обрежь хвост — и
        два РАЗНЫХ момента стали бы одним именем: ровно тот дефект, ради
        которого форма отделена от дня."""
        a = M.unit_names(M.FORM_MOMENT, "## 2026-08-19T21:42:45.140022+00:00",
                         AXIS)
        b = M.unit_names(M.FORM_MOMENT, "## 2026-08-19T21:42:59.999999+00:00",
                         AXIS)
        self.assertEqual(len(a), 1)
        self.assertEqual(len(b), 1)
        self.assertNotEqual(a, b)

    def test_the_unit_of_a_moment_is_the_moment_not_the_heading_string(self):
        """Несущая половина: у формы, которая ИМЯ объявляет, единицей обязано
        быть ИМЯ. Оставь ей строку заголовка — и ШТАТНАЯ смена статуса читалась
        бы новым субъектом."""
        head = f"## {self.INSTANT} — В АРХИВЕ"
        self.assertEqual(M.unit_names(M.FORM_MOMENT, head, AXIS),
                         {self.INSTANT})

    def test_a_form_without_its_own_name_still_compares_by_the_heading(self):
        """ОБРАТНАЯ ПОЛОВИНА той же двери: форме, у которой своего имени нет,
        другой единицы не бывает, и выдумать её значило бы судить о мерке,
        которой нет."""
        self.assertEqual(M.unit_names(M.FORM_RUBRIC, "Три правила", AXIS),
                         {"Три правила"})

    def test_a_status_only_rotation_of_a_moment_is_same_subject(self):
        """ПОЛОЖИТЕЛЬНЫЙ КОНТРОЛЬ НЕ ВАКУУМНО, как требует заказ: форма обязана
        ВИДЕТЬ имя и СМОЛЧАТЬ. «Ничего не увидел» контролем не является."""
        with tempfile.TemporaryDirectory() as tmp:
            before = f"## {self.INSTANT}\nтело\n"
            after = f"## {self.INSTANT} — В АРХИВЕ\nтело\n"
            path, shas = RotationControl._repo(tmp, before, after)
            ctl = M.rotation_control(tmp, shas[0], shas[1], path)
            self.assertEqual(ctl["unmeasured"], [])
            row = ctl["forms"][M.FORM_MOMENT]
            self.assertEqual(row["seen"], 1, "сцена ВАКУУМНА: форма не видела "
                                             "ни одного имени")
            self.assertEqual(row["subject_verdict"], "same_subject")

    def test_a_real_new_moment_is_other_subject(self):
        """Обратная половина: ПРИШЁЛ НОВЫЙ момент — это НАСТОЯЩИЙ новый
        предмет, и молчать о нём мера не вправе."""
        with tempfile.TemporaryDirectory() as tmp:
            before = f"## {self.INSTANT}\nтело\n"
            after = (f"## {self.INSTANT}\nтело\n"
                     f"## 2026-08-19T23:26:31.171134+00:00\nтело\n")
            path, shas = RotationControl._repo(tmp, before, after)
            ctl = M.rotation_control(tmp, shas[0], shas[1], path)
            row = ctl["forms"][M.FORM_MOMENT]
            self.assertEqual(row["new_count"], 1)
            self.assertEqual(row["subject_verdict"], "other_subject")

    def test_the_population_left_the_unclassified_side(self):
        """Проводка формы обязана СУЖАТЬ вилку со стороны НЕ РАЗОБРАНО, а не
        просто заводить род: заголовок момента в `unclassified` больше не
        числится."""
        with tempfile.TemporaryDirectory() as tmp:
            open(os.path.join(tmp, "a.md"), "w", encoding="utf-8").write(
                f"## {self.INSTANT}\n")
            rep = M.census(tmp, ["**/*.md"])
            self.assertEqual(rep["tally"][M.FORM_MOMENT], 1)
            self.assertEqual(rep["tally"][M.FORM_NONE], 0)
            self.assertEqual(M.fork(rep), (1, 1))

    def test_the_unit_door_is_the_only_one(self):
        """Второй копии правила единицы быть не должно: разойдись она с дверью —
        «до» и «после» сравнивали бы РАЗНЫЕ единицы, и вердикт был бы о мерке,
        а не о ротации. Меряется AST, а не подстрокой."""
        import ast
        with open(os.path.join(_SCRIPTS, "heading_form_census.py"),
                  encoding="utf-8") as fh:
            tree = ast.parse(fh.read())
        callers = [n for n in ast.walk(tree)
                   if isinstance(n, ast.Call)
                   and (getattr(n.func, "id", None) == "unit_names"
                        or getattr(n.func, "attr", None) == "unit_names")]
        self.assertTrue(callers,
                        "дверь единицы не зовёт НИКТО — тогда она не дверь")
        inside = [n for n in ast.walk(tree)
                  if isinstance(n, ast.FunctionDef) and n.name == "unit_names"]
        self.assertEqual(len(inside), 1, "дверь единицы объявлена ДВАЖДЫ")
        # `_registry_names` больше не зовётся из `rotation_control` напрямую:
        # иначе у единицы реестра стало бы ДВА объявления.
        rot = [n for n in ast.walk(tree)
               if isinstance(n, ast.FunctionDef) and n.name == "rotation_control"]
        self.assertEqual(len(rot), 1)
        direct = [n for n in ast.walk(rot[0])
                  if isinstance(n, ast.Call)
                  and (getattr(n.func, "id", None) == "_registry_names")]
        self.assertEqual(direct, [], "контроль ротации зовёт образцы реестра "
                                     "МИМО двери единицы — правило в двух местах")

    @staticmethod
    def _kind(text):
        kind, why = M.classify(text, axis=AXIS, heads=("spa_core", "docs"),
                               rubric_pages=M.DEFAULT_RUBRIC_PAGES,
                               pages_seen=1)
        assert why is None, why
        return kind


if __name__ == "__main__":
    unittest.main()

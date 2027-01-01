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


class TheForeignRegistryForm(unittest.TestCase):
    """НОМЕР ЧУЖОГО РЕЕСТРА (ADR-1378) — форма, которой сужена вилка ADR-1377
    со стороны `unclassified`."""

    def _kind(self, text, heads=("scripts", "spa_core", "docs"), pages=1):
        kind, why = M.classify(text, axis=AXIS, heads=heads, rubric_pages=2,
                               pages_seen=pages)
        self.assertIsNone(why, why)
        return kind

    def test_a_foreign_registry_number_is_an_identity(self):
        """Каждая приставка — настоящий реестр дерева, и все пять взяты из
        ЗАМЕРА охвата, а не придуманы."""
        for head in ("❌ AP-001: Встраивать PAT в файлы",
                     "INT-04 · Broad indicator research",
                     "Spread over the floor (ADR-YL-008)",
                     "KI-004: Duplicate modules в spa_core/analytics/",
                     "RFC-054 — Implementation Plan (Kill-Switch Authority)"):
            self.assertEqual(self._kind(head), M.FORM_FOREIGN, head)
        self.assertIn(M.FORM_FOREIGN, M.IDENTITY_FORMS)
        self.assertIn(M.FORM_FOREIGN, M.SUBJECT_FORMS)

    def test_the_axis_own_registry_still_wins_over_the_generic_shape(self):
        """НЕСУЩАЯ половина порядка: обобщённая форма включает номера САМОЙ оси
        (`ADR-1325` подходит под неё дословно). Спроси её первой — и 3981
        заголовок уехал бы из `registry` в «ось этого не знает», то есть мера
        соврала бы в ОПАСНУЮ сторону."""
        self.assertEqual(self._kind("ADR-1325 · ярлык рода"), M.FORM_REGISTRY)
        self.assertEqual(self._kind("Заказ G1330 (следующему циклу)"),
                         M.FORM_REGISTRY)
        self.assertEqual(M.FORM_ORDER.index(M.FORM_FOREIGN),
                         M.FORM_ORDER.index(M.FORM_REGISTRY) + 1)

    def test_an_invariant_reference_is_not_a_foreign_registry(self):
        """ОТВЕРГНУТЫЙ ЗАМЕРОМ кандидат: внутри `unclassified` 287 заголовков
        несут решётку и две цифры, и номером цикла не является НИ ОДИН — это
        `инв. #14/#16/#17`, то есть ссылка на РОЛЬ правила. Выучи ось такой
        форме — и каждая страница, сославшаяся на инвариант, объявила бы себя
        одним субъектом с каждой другой."""
        for head in ("Три исхода различимы (инв. #17)",
                     "НАМЕРЕННОЕ изменение проверок (инв. #16)",
                     "Почему это не ослабление инварианта #14"):
            self.assertNotEqual(self._kind(head), M.FORM_FOREIGN, head)
        self.assertEqual(M.foreign_registry_names("Три исхода (инв. #17)"),
                         frozenset())

    def test_a_single_digit_tail_is_not_a_foreign_registry(self):
        """ДВЕ цифры — ГРАНИЦА ФОРМЫ, а не круглое число: одна впустила бы
        подписи шкал и диапазоны, у которых номера реестра нет вовсе."""
        self.assertEqual(M.foreign_registry_names("инварианты B-5 и B-6"),
                         frozenset())
        self.assertEqual(M.foreign_registry_names("уровни L0–L6"), frozenset())
        self.assertEqual(M.foreign_registry_names("AP-001"),
                         frozenset({"AP:001"}))

    def test_the_name_carries_the_prefix_because_numbers_collide(self):
        """`AUDIT-002` и `MON-002` — РАЗНЫЕ предметы. Склей их — и субъект
        читался бы известным вершине там, где вершина знает другое (дословно
        правило `MARKUP_REGISTRIES` у оси)."""
        self.assertEqual(
            M.foreign_registry_names("AUDIT-002 закрыт, MON-002 открыт"),
            frozenset({"AUDIT:002", "MON:002"}))
        self.assertEqual(M.foreign_registry_names("INT-12 · RM-TRUTH-01"),
                         frozenset({"INT:12", "RM-TRUTH:01"}))

    def test_a_heading_declaring_two_numbers_yields_two_names(self):
        """Единица — НОМЕР, а не СТРОКА: заголовок, объявивший два номера,
        отдаёт ДВА имени. Строка схлопнула бы их в одно, и второй предмет
        пропал бы молча (замер на живой книге намерений: `INT-16 ·
        STUDIO-AUTONOMY-01`)."""
        names = M.foreign_registry_names(
            "INT-16 · STUDIO-AUTONOMY-01 — владелец управляет студией")
        self.assertEqual(len(names), 2)

    def test_the_foreign_number_beats_a_date_and_a_code_name(self):
        """Порядок ИЗМЕРЕН, а не выбран: номер реестра есть идентичность
        РАЗДЕЛА, а дата и символ в таком заголовке — его содержание."""
        self.assertEqual(
            self._kind("🛡️ Site Custodian — 2026-07-03 (ADR-YL-011)"),
            M.FORM_FOREIGN)
        self.assertEqual(
            self._kind("AUDIT-001: 254 local `_atomic_write` implementations"),
            M.FORM_FOREIGN)

    def test_the_fork_narrows_from_the_unclassified_side(self):
        """Сужение идёт ИМЕННО со стороны `unclassified`: заголовок, опознанный
        новой формой, из неразобранного УХОДИТ, и верхний конец вилки на эту
        страницу больше не опирается."""
        with tempfile.TemporaryDirectory() as tmp:
            open(os.path.join(tmp, "a.md"), "w", encoding="utf-8").write(
                "# AP-001: Встраивать PAT в файлы\n# Просто заголовок\n")
            rep = M.census(tmp, ["**/*.md"])
            self.assertEqual(rep["tally"][M.FORM_FOREIGN], 1)
            self.assertEqual(rep["tally"][M.FORM_NONE], 1)
            lo, hi = M.fork(rep)
            self.assertEqual((lo, hi), (1, 2))

    def test_the_control_unit_is_the_number_not_the_heading_string(self):
        """НЕСУЩАЯ половина ADR-1378, и сцена воспроизводит НАСТОЯЩУЮ ротацию:
        у раздела сменился СТАТУС, номер тот же. Единица-строка дала бы
        «новое имя» (ложная находка), единица-номер молчит. На живой истории
        носителей формы таких пар ИЗМЕРЕНО 4 из 422."""
        with tempfile.TemporaryDirectory() as tmp:
            before = "### INT-04 · Broad indicator research\nтело\n"
            after = "### INT-04 · Broad indicator research (закрыт)\nтело\n"
            path, shas = RotationControl._repo(tmp, before, after)
            ctl = M.rotation_control(tmp, shas[0], shas[1], path)
            self.assertEqual(ctl["unmeasured"], [])
            row = ctl["forms"][M.FORM_FOREIGN]
            self.assertEqual(row["seen"], 1, "сцена ВАКУУМНА — форма не видна")
            self.assertEqual(row["subject_verdict"], "same_subject",
                             f"единицей сравнения взята СТРОКА: "
                             f"{row['new_names']}")

    def test_a_real_new_foreign_number_is_other_subject(self):
        """Обратная половина: без неё проба выше зеленела бы на мере, которая
        молчит ВСЕГДА. Имя НАЗЫВАЕТСЯ поимённо."""
        with tempfile.TemporaryDirectory() as tmp:
            before = "### INT-04 · Broad indicator research\nтело\n"
            after = ("### INT-04 · Broad indicator research\nтело\n\n"
                     "### INT-05 · Forward-paper time\nновое\n")
            path, shas = RotationControl._repo(tmp, before, after)
            ctl = M.rotation_control(tmp, shas[0], shas[1], path)
            row = ctl["forms"][M.FORM_FOREIGN]
            self.assertEqual(row["subject_verdict"], "other_subject")
            self.assertIn("INT:05", row["new_names"])

    def test_a_lowercase_prefix_is_not_a_foreign_registry(self):
        """ПРИСТАВКА ЗАГЛАВНАЯ — тоже ГРАНИЦА ФОРМЫ, и она ИЗМЕРЕНА: строчный
        вариант образца добавил бы на охвате **26** заголовков, и номером
        реестра там не является почти ничто — это ИМЕНА ФАЙЛОВ карточек
        (`own-34-kill-switch-active-13h-unnoticed`,
        `inbox-tier-c-171-iz-180-modulei-ne-otvechayut`), у которых своя форма
        (`path`), и английские слова с числом (`Day-30`, `Oct-2025`,
        `backlog-01`). Примеры взяты из ЗАМЕРА дерева, а не придуманы."""
        for head in ("Day-30 Review — SPA go-live track",
                     "§9 Exit-liquidity validation (Oct-2025 stress)",
                     "ARB: приёмка поставки backlog-01, 27 октября 2026",
                     "`own-34-kill-switch-active-13h-unnoticed` → вариант 1",
                     "Задача цикла — `inbox-tier-c-171-iz-180-modulei`"):
            self.assertEqual(M.foreign_registry_names(head), frozenset(), head)

    def test_the_form_has_exactly_one_name_and_one_door(self):
        """Образец формы живёт в ОДНОМ месте, и имя добывается ОДНОЙ дверью:
        второе ИМЯ того же образца — это «одно имя — один объект» наизнанку
        (дефект `ADAPTER_REGISTRY`, `.claude/rules/adapters.md`), и читатель
        кода не смог бы сказать, КАКОЕ из двух судит перепись.

        ⚠️ Меряется **AST, а не подстрока**: первая редакция пробы считала
        вхождения `"FOREIGN_REGISTRY_PATTERN = "`, и мутация, заведшая
        ПСЕВДОНИМ (`_FOREIGN2 = FOREIGN_REGISTRY_PATTERN`), ПЕРЕЖИЛА её —
        подстроки с пробелом и равенством в псевдониме нет вовсе. Это была
        настоящая ДЫРА ПОКРЫТИЯ, а не эквивалентный мутант."""
        import ast as _ast
        src = open(os.path.join(_SCRIPTS, "heading_form_census.py"),
                   encoding="utf-8").read()
        tree = _ast.parse(src)
        bound, readers, doors = [], [], 0
        for node in _ast.walk(tree):
            if isinstance(node, _ast.Assign):
                refs = {n.id for n in _ast.walk(node.value)
                        if isinstance(n, _ast.Name)}
                for tgt in node.targets:
                    if isinstance(tgt, _ast.Name):
                        if tgt.id == "FOREIGN_REGISTRY_PATTERN" or \
                                "FOREIGN_REGISTRY_PATTERN" in refs:
                            bound.append(tgt.id)
            # ⚠️ Зов считается по ПРЯМОМУ аргументу, а не по `walk` узла:
            # внешний `frozenset(...)` СОДЕРЖИТ внутренний `re.findall(...)`,
            # и обход дал бы ДВА читателя там, где он ОДИН — дефект был у
            # МОЕЙ ПРОБЫ, и записан он, а не замазан.
            if isinstance(node, _ast.Call):
                if any(isinstance(a, _ast.Name)
                       and a.id == "FOREIGN_REGISTRY_PATTERN"
                       for a in node.args):
                    readers.append(getattr(node.func, "attr", None)
                                   or getattr(node.func, "id", None))
            if isinstance(node, _ast.FunctionDef) and \
                    node.name == "foreign_registry_names":
                doors += 1
        self.assertEqual(bound, ["FOREIGN_REGISTRY_PATTERN"],
                         f"у образца формы не одно ИМЯ, а {bound}")
        self.assertEqual(len(readers), 1,
                         f"образец читается {len(readers)} раз(а), а дверь "
                         f"обязана быть ОДНА: {readers}")
        self.assertEqual(doors, 1)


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
            row = ctl["forms"][M.FORM_FOREIGN]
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


if __name__ == "__main__":
    unittest.main()

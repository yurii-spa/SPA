#!/usr/bin/env python3
"""Батарея прибора и пробы §50 «Target architecture утверждена и записана» (ADR-1146).

Каждая сцена — положительный контроль одного звена: прибор зелен на ЦЕЛОМ
контуре и красен на КАЖДОМ порванном, с НАЗВАННЫМ звеном (`.claude/rules/
acceptance.md`, п. 3). Отдельно закрыты два класса, на которых цикл уже
обжигался:

* **ADR-333 — вердикт читается КОДОМ, а не текстом.** Сцена подаёт прибор,
  чей печатный отчёт говорит «утверждена», а `verdict_code` отвечает 1: проба
  обязана вернуть `not_satisfied`.
* **ADR-1144 — у двери ввоза ДВЕ половины.** `from pkg import sub` берёт
  АТРИБУТ пакета и подмену в `sys.modules` не читает, поэтому сцена подмены
  закрывает ОБЕ двери, и рядом стои́т контроль, что подмена вообще доходит.

# FROZEN-DATE-OK: injected-clock — обе стороны сравнения закреплены: дата
# рождения карточки лежит в тексте сцены, а «сколько сейчас» приходит якорем
# ``NOW`` аргументом ``now=`` в ``approved_axis``/``census``; стенных часов ни
# одна сцена не спрашивает.
"""

from __future__ import annotations

import importlib
import os
import shutil
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

from spa_core.analytics import target_architecture_record_census as tarc
from spa_core.monitoring import card_acceptance as ca

#: Якорь времени сцены. Передаётся аргументом ``now=`` — стенные часы к вердикту
#: сцен не допущены ни одной дверью.
NOW = datetime(2026, 12, 1, 12, 0, 0, tzinfo=timezone.utc)

PROBE_NAME = "target_architecture_is_recorded_and_approved"
REAL_ROOT = Path(tarc._default_repo_root())


def _real_card_text() -> str:
    return (REAL_ROOT / tarc.ORDER_CARD_REL).read_text(encoding="utf-8")


class _Scene:
    """Одноразовое дерево: карточка приказа, носитель и каталог трекера.

    Карточка и носитель КОПИРУЮТСЯ из настоящего дерева, а не набираются здесь:
    шкала (носитель, раздел, пояснение) принадлежит владельцу, и перепечатать её
    литералом значило бы мерить прозу автора сцены (урок ADR-1139).
    """

    def __init__(self):
        self.root = Path(tempfile.mkdtemp(prefix="spa_tarc_"))
        card = self.root / tarc.ORDER_CARD_REL
        card.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(REAL_ROOT / tarc.ORDER_CARD_REL, card)
        self.card = card
        docs = self.root / "docs"
        docs.mkdir(parents=True, exist_ok=True)
        self.carrier = docs / "PORTFOLIO_CIO_AS_IS.md"
        shutil.copyfile(REAL_ROOT / "docs" / "PORTFOLIO_CIO_AS_IS.md",
                        self.carrier)
        (docs / "decisions").mkdir(parents=True, exist_ok=True)
        self.tracker = self.root / "nimbalyst-local" / "tracker"
        self.tracker.mkdir(parents=True, exist_ok=True)

    def owner_card(self, name: str, status: str, *, created: str = "2026-11-19",
                   names_carrier: bool = True) -> Path:
        body = ["---", "trackerStatus:", "  type: owner-decision",
                'title: "сцена"', f"status: {status}", f"created: {created}",
                "---", "", "## Что случилось и почему это важно", ""]
        body.append("Носитель: `docs/PORTFOLIO_CIO_AS_IS.md`"
                    if names_carrier else "Про другое.")
        path = self.tracker / name
        path.write_text("\n".join(body) + "\n", encoding="utf-8")
        return path

    def adr(self, name: str, *, names_carrier: bool = True) -> Path:
        path = self.root / "docs" / "decisions" / name
        path.write_text("# " + name + "\n\n"
                        + ("PORTFOLIO_CIO_AS_IS.md\n" if names_carrier
                           else "про другое\n"), encoding="utf-8")
        return path

    def close(self):
        shutil.rmtree(self.root, ignore_errors=True)


class OwnerRequirementTests(unittest.TestCase):
    """Шкала читается ИЗ КАРТОЧКИ, и каждое её звено рвётся отдельно."""

    def test_the_live_card_still_names_the_carrier_and_the_section(self):
        req = tarc.owner_requirement(_real_card_text())
        self.assertEqual(req["deliverable"], "PORTFOLIO_CIO_AS_IS.md")
        self.assertEqual(req["section_title"], tarc.OWNER_SECTION_TITLE)
        self.assertEqual(req["tz_section"], tarc.OWNER_SECTION_NUMBER)

    def test_a_card_without_the_criterion_is_unmeasured_not_a_verdict(self):
        text = _real_card_text().replace(tarc.OWNER_CRITERION, "нечто иное.")
        with self.assertRaises(tarc.Unmeasured) as box:
            tarc.owner_requirement(text)
        self.assertIn("шкала", str(box.exception))

    def test_a_renamed_section_is_unmeasured_and_the_missing_claim_is_named(self):
        text = _real_card_text().replace(tarc.OWNER_SECTION_GLOSS, "иное.")
        with self.assertRaises(tarc.Unmeasured) as box:
            tarc.owner_requirement(text)
        self.assertIn(tarc.OWNER_SECTION_GLOSS, str(box.exception))

    def test_a_section_6_without_any_md_document_is_unmeasured(self):
        door = _FakeSectionDoor([{"section": 6, "title": "Deliverable",
                                  "body": "никакого документа тут нет"}])
        with self.assertRaises(tarc.Unmeasured) as box:
            tarc.owner_requirement(_real_card_text(), door=door)
        self.assertIn("не называет ни одного документа", str(box.exception))

    def test_a_chain_without_section_6_is_unmeasured_not_absent(self):
        door = _FakeSectionDoor([{"section": 5, "title": "As-Is", "body": "x"}])
        with self.assertRaises(tarc.Unmeasured) as box:
            tarc.owner_requirement(_real_card_text(), door=door)
        self.assertIn("не найден в цепи", str(box.exception))

    def test_a_door_without_its_function_is_unmeasured(self):
        """Дверь ПЕРЕДАНА без той функции, ради которой её ввозят.

        Сцена существует потому, что цикл #1217 нашёл ровно эту дыру: ни одна
        сцена не подавала прибор БЕЗ двери разбора, и мутация «проверку
        наличия функции снять» выживала.
        """
        class Bare:
            __name__ = "bare_door"

        with self.assertRaises(tarc.Unmeasured) as box:
            tarc._validate_section_door(Bare())
        self.assertIn("section_population", str(box.exception))


class _FakeSectionDoor:
    __name__ = "fake_section_door"

    def __init__(self, sections):
        self._sections = sections

    def section_population(self, card_text):
        return list(self._sections), len(self._sections)


class RecordedHalfTests(unittest.TestCase):
    """Половина «ЗАПИСАНА»: три звена, и каждое рвётся отдельно."""

    def setUp(self):
        self.scene = _Scene()
        self.addCleanup(self.scene.close)
        self.req = tarc.owner_requirement(_real_card_text())

    def test_the_real_carrier_is_complete(self):
        axis = tarc.recorded_axis(self.scene.root, self.req)
        self.assertEqual(axis["state"], "complete")
        self.assertGreater(axis["section_chars"], 0)

    def test_a_missing_carrier_is_unmeasured_not_incomplete(self):
        self.scene.carrier.unlink()
        axis = tarc.recorded_axis(self.scene.root, self.req)
        self.assertEqual(axis["state"], "unmeasured")
        self.assertIn("не прочитан", axis["reason"])

    def test_a_carrier_without_the_section_is_incomplete_and_says_which(self):
        text = self.scene.carrier.read_text(encoding="utf-8")
        self.scene.carrier.write_text(
            text.replace("## 6. Recommended architecture", "## 6. Нечто"),
            encoding="utf-8")
        axis = tarc.recorded_axis(self.scene.root, self.req)
        self.assertEqual(axis["state"], "incomplete")
        self.assertIn(tarc.OWNER_SECTION_TITLE, axis["reason"])

    def test_a_section_that_stopped_quoting_the_owner_is_incomplete(self):
        """Раздел есть, но отвечает на СВОЙ вопрос — соседу это невидимо.

        Это и есть ось, которой нет у `cio_as_is_deliverable_is_whole`: тот
        судит наличие заголовка и якорей, а не то, цитирует ли раздел
        требование владельца.
        """
        text = self.scene.carrier.read_text(encoding="utf-8")
        self.assertIn(tarc.OWNER_SECTION_GLOSS, text)
        self.scene.carrier.write_text(
            text.replace(tarc.OWNER_SECTION_GLOSS, "Что-то своё."),
            encoding="utf-8")
        axis = tarc.recorded_axis(self.scene.root, self.req)
        self.assertEqual(axis["state"], "incomplete")
        self.assertIn("не цитирует", axis["reason"])


class ApprovedHalfTests(unittest.TestCase):
    """Половина «УТВЕРЖДЕНА»: исходы РАЗЛИЧИМЫ, и два из них нельзя сливать."""

    def setUp(self):
        self.scene = _Scene()
        self.addCleanup(self.scene.close)
        self.req = tarc.owner_requirement(_real_card_text())

    def test_a_terminal_owner_status_is_the_only_approval(self):
        self.scene.owner_card("owner-decision-scene.md", "owner-done")
        axis = tarc.approved_axis(self.scene.tracker, self.req, now=NOW)
        self.assertEqual(axis["state"], "approved")
        self.assertIsNone(axis["blocking_party"])

    def test_needs_owner_is_pending_and_the_owner_holds_it(self):
        self.scene.owner_card("owner-decision-scene.md", "needs-owner",
                              created="2026-11-19")
        axis = tarc.approved_axis(self.scene.tracker, self.req, now=NOW)
        self.assertEqual(axis["state"], "pending_owner")
        self.assertEqual(axis["blocking_party"], "владелец")
        self.assertEqual(axis["cards"][0]["age_days"], 12.5)

    def test_ingested_is_pending_not_approved(self):
        """«Ответ ИНЖЕСТИРОВАН» ≠ «действие СОСТОЯЛОСЬ» (ADR-1103).

        Инжест делает АГЕНТ. Зачти его за утверждение — и критерий закрывался
        бы работой агента, то есть вернулся бы инв. #14.
        """
        self.scene.owner_card("owner-decision-scene.md", "ingested")
        axis = tarc.approved_axis(self.scene.tracker, self.req, now=NOW)
        self.assertEqual(axis["state"], "pending_owner")

    def test_no_card_naming_the_carrier_is_not_asked_and_the_agent_holds_it(self):
        """«Не спрошено» и «спрошено и ждёт» — РАЗНЫЕ исходы с разными держателями."""
        self.scene.owner_card("owner-decision-other.md", "needs-owner",
                              names_carrier=False)
        axis = tarc.approved_axis(self.scene.tracker, self.req, now=NOW)
        self.assertEqual(axis["state"], "not_asked")
        self.assertEqual(axis["blocking_party"], "агент")

    def test_a_non_owner_card_never_counts_as_approval(self):
        """Карточку `inbox-*` закрывает не владелец — инв. #14."""
        (self.scene.tracker / "inbox-scene.md").write_text(
            "---\nstatus: done\n---\n`docs/PORTFOLIO_CIO_AS_IS.md`\n",
            encoding="utf-8")
        self.scene.owner_card("owner-decision-scene.md", "needs-owner")
        axis = tarc.approved_axis(self.scene.tracker, self.req, now=NOW)
        self.assertEqual(axis["state"], "pending_owner")
        self.assertEqual([c["card"] for c in axis["cards"]],
                         ["owner-decision-scene.md"])

    def test_a_missing_tracker_is_unmeasured_with_a_named_reason(self):
        shutil.rmtree(self.scene.tracker)
        axis = tarc.approved_axis(self.scene.tracker, self.req, now=NOW)
        self.assertEqual(axis["state"], "unmeasured")
        self.assertIn("не прочитан", axis["reason"])

    def test_a_tracker_without_owner_cards_at_all_is_unmeasured_not_zero(self):
        """Ноль карточек очереди владельца — «нечем измерить», а не «не спрошено».

        Разрешить это в сторону `not_asked` значило бы выдать пустой каталог за
        находку о работе агента (инв. #17).
        """
        axis = tarc.approved_axis(self.scene.tracker, self.req, now=NOW)
        self.assertEqual(axis["state"], "unmeasured")
        self.assertIn("ни одной карточки очереди владельца", axis["reason"])

    def test_an_unknown_status_is_unmeasured_not_approved(self):
        self.scene.owner_card("owner-decision-scene.md", "frobnicated")
        axis = tarc.approved_axis(self.scene.tracker, self.req, now=NOW)
        self.assertEqual(axis["state"], "unmeasured")

    def test_an_unparseable_created_date_is_unmeasured_not_zero(self):
        """Дата ЕСТЬ и не разбирается — это НЕ ноль дней (инв. #17).

        Сцена заведена после мутационного прогона #1292: прежняя снимала поле
        `created` ЦЕЛИКОМ и до разбора даты не доходила ни разу, поэтому
        мутация «неразобранная дата даёт 0.0» ВЫЖИВАЛА. Дыра была в СЦЕНЕ.
        """
        path = self.scene.owner_card("owner-decision-scene.md", "needs-owner")
        path.write_text(path.read_text(encoding="utf-8").replace(
            "created: 2026-11-19", "created: 2026-13-45"), encoding="utf-8")
        axis = tarc.approved_axis(self.scene.tracker, self.req, now=NOW)
        self.assertEqual(axis["state"], "pending_owner")
        self.assertIsNone(axis["cards"][0]["age_days"])
        self.assertIn("возраст НЕ ИЗМЕРЕН", axis["reason"])

    def test_a_card_without_created_reports_an_unmeasured_age_not_zero(self):
        path = self.scene.owner_card("owner-decision-scene.md", "needs-owner")
        path.write_text(path.read_text(encoding="utf-8").replace(
            "created: 2026-11-19\n", ""), encoding="utf-8")
        axis = tarc.approved_axis(self.scene.tracker, self.req, now=NOW)
        self.assertIsNone(axis["cards"][0]["age_days"])
        self.assertIn("возраст НЕ ИЗМЕРЕН", axis["reason"])


class ConjunctionAndVerdictTests(unittest.TestCase):
    """Вердикт — конъюнкция, и шкала ОДНА."""

    def setUp(self):
        self.scene = _Scene()
        self.addCleanup(self.scene.close)

    def test_both_halves_green_is_the_only_satisfied_verdict(self):
        self.scene.owner_card("owner-decision-scene.md", "owner-done")
        doc = tarc.census(str(self.scene.root),
                          tracker_dir=str(self.scene.tracker), now=NOW)
        self.assertEqual(doc["verdict"], "recorded_and_approved")
        self.assertEqual(tarc.verdict_code(doc), 0)

    def test_pending_owner_is_not_satisfied_and_names_the_holder(self):
        self.scene.owner_card("owner-decision-scene.md", "needs-owner")
        doc = tarc.census(str(self.scene.root),
                          tracker_dir=str(self.scene.tracker), now=NOW)
        self.assertEqual(tarc.verdict_code(doc), 1)
        self.assertEqual(doc["blocking_party"], "владелец")

    def test_an_unmeasured_half_makes_the_conjunction_unmeasured(self):
        """Конъюнкция, у которой член НЕИЗВЕСТЕН, НЕИЗВЕСТНА (инв. #17)."""
        self.scene.owner_card("owner-decision-scene.md", "owner-done")
        self.scene.carrier.unlink()
        doc = tarc.census(str(self.scene.root),
                          tracker_dir=str(self.scene.tracker), now=NOW)
        self.assertEqual(doc["verdict"], "unmeasured")
        self.assertEqual(tarc.verdict_code(doc), 2)
        self.assertIn("ЗАПИСАНА", doc["unmeasured"])

    def test_an_unknown_verdict_is_unmeasured_not_a_pass(self):
        self.assertEqual(tarc.verdict_code({"verdict": "frobnicated"}), 2)
        self.assertEqual(tarc.verdict_code({}), 2)
        self.assertEqual(tarc.verdict_code(None), 2)

    def test_a_missing_order_card_is_unmeasured(self):
        self.scene.card.unlink()
        with self.assertRaises(tarc.Unmeasured):
            tarc.census(str(self.scene.root),
                        tracker_dir=str(self.scene.tracker), now=NOW)

    def test_the_second_question_never_moves_the_verdict(self):
        """ADR пишет АГЕНТ — и в вердикт не входит ни одним исходом (ADR-1080)."""
        self.scene.owner_card("owner-decision-scene.md", "needs-owner")
        without = tarc.census(str(self.scene.root),
                              tracker_dir=str(self.scene.tracker), now=NOW)
        self.scene.adr("ADR-9001-scene.md")
        with_adr = tarc.census(str(self.scene.root),
                               tracker_dir=str(self.scene.tracker), now=NOW)
        self.assertEqual(without["second_question"]["state"], "not_named")
        self.assertEqual(with_adr["second_question"]["state"], "named")
        self.assertEqual(without["verdict"], with_adr["verdict"])

    def test_the_second_question_cannot_make_the_conjunction_unmeasured(self):
        """Второй вопрос НЕ ИЗМЕРЕН — а вердикт по двум половинам владельца ЕСТЬ.

        Сцена заведена после мутационного прогона #1292: сравнение «с ADR ↔ без
        ADR» мутацию «второй вопрос входит в вердикт» НЕ РАЗЛИЧАЛО, потому что
        оба его исхода (`named`/`not_named`) оставляли конъюнкцию целой.
        Различает только ТРЕТИЙ исход второго вопроса, и получить его можно
        лишь нечитаемым реестром решений. Мутация без различающей сцены
        выживает — урок цикла #1202.
        """
        self.scene.owner_card("owner-decision-scene.md", "owner-done")
        shutil.rmtree(self.scene.root / "docs" / "decisions")
        doc = tarc.census(str(self.scene.root),
                          tracker_dir=str(self.scene.tracker), now=NOW)
        self.assertEqual(doc["second_question"]["state"], "unmeasured")
        self.assertEqual(doc["verdict"], "recorded_and_approved")
        self.assertEqual(doc["unmeasured"], [])

    def test_the_named_tracker_actually_reaches_the_door(self):
        """Проводка входа ЕСТЬ, а не только параметр.

        Контроль устроен так, чтобы уронивший проброс код краснел на ЛЮБОЙ
        машине: два каталога трекера дают ПРОТИВОПОЛОЖНЫЕ вердикты, и имя
        каталога печатается в отчёте.
        """
        self.scene.owner_card("owner-decision-scene.md", "owner-done")
        second = self.scene.root / "other-tracker"
        second.mkdir()
        (second / "owner-decision-scene.md").write_text(
            "---\nstatus: needs-owner\ncreated: 2026-11-19\n---\n"
            "`docs/PORTFOLIO_CIO_AS_IS.md`\n", encoding="utf-8")
        first = tarc.census(str(self.scene.root),
                            tracker_dir=str(self.scene.tracker), now=NOW)
        other = tarc.census(str(self.scene.root),
                            tracker_dir=str(second), now=NOW)
        self.assertEqual(first["verdict"], "recorded_and_approved")
        self.assertEqual(other["verdict"], "not_recorded_or_not_approved")
        self.assertEqual(other["tracker_dir"], str(second.resolve()))
        self.assertTrue(other["tracker_named"])

    def test_main_returns_the_same_scale_as_verdict_code(self):
        self.scene.owner_card("owner-decision-scene.md", "needs-owner")
        code = tarc.main(["--repo-root", str(self.scene.root),
                          "--tracker-dir", str(self.scene.tracker)])
        doc = tarc.census(str(self.scene.root),
                          tracker_dir=str(self.scene.tracker), now=NOW)
        self.assertEqual(code, tarc.verdict_code(doc))

    def test_main_answers_2_when_the_card_is_unreadable(self):
        self.scene.card.unlink()
        self.assertEqual(tarc.main(["--repo-root", str(self.scene.root),
                                    "--tracker-dir", str(self.scene.tracker)]),
                         2)


def _stub_doc(criterion=None):
    """Отчёт подделки: печатный ТЕКСТ намеренно противоречит вердикту-КОДУ."""
    return {
        "criterion": tarc.OWNER_CRITERION if criterion is None else criterion,
        "verdict": "подделка",
        "requirement": {"deliverable": "D.md", "section_title": "S",
                        "tz_section": 6},
        "halves": [{"axis": "ЗАПИСАНА", "state": "complete",
                    "reason": "утверждена и записана — ТЕКСТ, не код"},
                   {"axis": "УТВЕРЖДЕНА", "state": "pending_owner",
                    "reason": "утверждена — ТЕКСТ, не код",
                    "owner_cards_scanned": 1, "cards": []}],
        "second_question": {"adrs": []},
        "blocking_party": "владелец",
        "repo_root": "/stub", "tracker_dir": "/stub/tracker",
    }


class _StubCensus:
    """Поддельный прибор. `drop` снимает дверь НАСОВСЕМ — у типа, а не у экземпляра.

    Дверь снимается подклассом без метода, а не фокусом с ``__getattribute__``:
    проба спрашивает ``callable(getattr(mod, name, None))``, и сцена обязана
    воспроизвести именно отсутствие атрибута у МОДУЛЯ.
    """

    def __init__(self, *, code, criterion=None, doc=None, raises=None):
        self._code = code
        self._doc = _stub_doc(criterion) if doc is None else doc
        self._raises = raises
        self.seen = None

    def census(self, **kw):
        self.seen = dict(kw)
        if self._raises is not None:
            raise self._raises
        return self._doc

    def verdict_code(self, doc):
        return self._code


class _StubWithoutVerdictDoor(_StubCensus):
    """Прибор с именем и БЕЗ двери вердикта: `verdict_code` недостижим."""

    verdict_code = None


class ProbeTests(unittest.TestCase):
    """Проба читает ПРИБОР, а не свою копию его логики."""

    def _install(self, stub):
        """Закрыть ОБЕ двери ввоза (ADR-1144): `sys.modules` И атрибут пакета."""
        import spa_core.analytics as pkg
        name = ca.TARGET_ARCH_CENSUS_MODULE
        leaf = name.rsplit(".", 1)[1]
        previous = sys.modules.get(name)
        had_attr = hasattr(pkg, leaf)
        before = getattr(pkg, leaf, None)
        sys.modules[name] = stub
        setattr(pkg, leaf, stub)

        def restore():
            if previous is None:
                sys.modules.pop(name, None)
            else:
                sys.modules[name] = previous
            if had_attr:
                setattr(pkg, leaf, before)
            else:
                delattr(pkg, leaf)
        self.addCleanup(restore)

    def test_the_probe_is_registered_and_declares_both_trees(self):
        self.assertIn(PROBE_NAME, ca.PROBES)
        self.assertEqual(ca.probe_tree_inputs(PROBE_NAME),
                         ("repo_root", "tracker_dir"))

    def test_the_probe_declares_itself_the_measure_of_the_s50_criterion(self):
        self.assertEqual(
            ca.probes_by_s50_criterion().get(tarc.OWNER_CRITERION),
            [PROBE_NAME])

    def test_the_substitution_reaches_the_probe_at_all(self):
        """Контроль самой сцены: без него подмена могла бы не доходить."""
        stub = _StubCensus(code=0)
        self._install(stub)
        verdict, _ = ca.run_probe(PROBE_NAME)
        self.assertEqual(verdict, ca.SATISFIED)
        self.assertIsNotNone(stub.seen)

    def test_the_verdict_is_read_by_code_not_by_the_printed_text(self):
        """ADR-333: текст говорит «утверждена», код говорит 1."""
        self._install(_StubCensus(code=1))
        verdict, why = ca.run_probe(PROBE_NAME)
        self.assertEqual(verdict, ca.NOT_SATISFIED)
        self.assertIn("ТЕКСТ, не код", why)

    def test_code_two_is_unmeasured(self):
        self._install(_StubCensus(code=2))
        self.assertEqual(ca.run_probe(PROBE_NAME)[0], ca.UNMEASURED)

    def test_an_unknown_code_is_unmeasured_not_satisfied(self):
        self._install(_StubCensus(code=77))
        self.assertEqual(ca.run_probe(PROBE_NAME)[0], ca.UNMEASURED)

    def test_a_criterion_mismatch_is_unmeasured(self):
        self._install(_StubCensus(code=0, criterion="про другое"))
        verdict, why = ca.run_probe(PROBE_NAME)
        self.assertEqual(verdict, ca.UNMEASURED)
        self.assertIn("привязка не сходится", why)

    def test_a_prober_that_raises_is_unmeasured(self):
        self._install(_StubCensus(code=0, raises=RuntimeError("упал")))
        verdict, why = ca.run_probe(PROBE_NAME)
        self.assertEqual(verdict, ca.UNMEASURED)
        self.assertIn("упал", why)

    def test_a_prober_returning_not_a_report_is_unmeasured(self):
        self._install(_StubCensus(code=0, doc=["не отчёт"]))
        self.assertEqual(ca.run_probe(PROBE_NAME)[0], ca.UNMEASURED)

    def test_a_prober_without_the_verdict_door_is_unmeasured(self):
        self._install(_StubWithoutVerdictDoor(code=0))
        verdict, why = ca.run_probe(PROBE_NAME)
        self.assertEqual(verdict, ca.UNMEASURED)
        self.assertIn("verdict_code", why)

    def test_a_missing_prober_module_is_unmeasured(self):
        import spa_core.analytics as pkg
        name = ca.TARGET_ARCH_CENSUS_MODULE
        leaf = name.rsplit(".", 1)[1]
        previous, before = sys.modules.get(name), getattr(pkg, leaf, None)
        sys.modules[name] = None  # importlib поднимает ImportError на None
        if hasattr(pkg, leaf):
            delattr(pkg, leaf)

        def restore():
            if previous is None:
                sys.modules.pop(name, None)
            else:
                sys.modules[name] = previous
            if before is not None:
                setattr(pkg, leaf, before)
        self.addCleanup(restore)
        verdict, why = ca.run_probe(PROBE_NAME)
        self.assertEqual(verdict, ca.UNMEASURED)
        self.assertIn("не ввозится", why)

    def test_both_declared_trees_reach_the_prober(self):
        """Принять вход и не передать прибору = ЛОЖНОЕ объявление входа."""
        stub = _StubCensus(code=1)
        self._install(stub)
        ca.run_probe(PROBE_NAME, repo_root="/tree", tracker_dir="/tree/cards")
        self.assertEqual(stub.seen,
                         {"repo_root": "/tree", "tracker_dir": "/tree/cards"})

    def test_each_default_is_printed_separately_not_one_for_both(self):
        """Умолчаний ДВА (дерево и трекер), и каждое печатается СВОЁ.

        Сцена переписана после мутационного прогона #1292: прежняя искала
        подстроку «УМОЛЧАНИЕ прибора» и проходила по умолчанию ДЕРЕВА, поэтому
        мутация «умолчание ТРЕКЕРА не печатается» ВЫЖИВАЛА. Теперь каждое
        умолчание проверяется при названном соседе — то есть по одному.
        """
        stub = _StubCensus(code=1)
        self._install(stub)
        _, both = ca.run_probe(PROBE_NAME)
        self.assertEqual(both.count("УМОЛЧАНИЕ прибора"), 2)

        _, tracker_only = ca.run_probe(PROBE_NAME, repo_root="/tree")
        self.assertEqual(tracker_only.count("УМОЛЧАНИЕ прибора"), 1)
        self.assertIn("трекер /stub/tracker (УМОЛЧАНИЕ прибора)", tracker_only)

        _, tree_only = ca.run_probe(PROBE_NAME, tracker_dir="/tree/cards")
        self.assertEqual(tree_only.count("УМОЛЧАНИЕ прибора"), 1)
        self.assertIn("дерево /stub (УМОЛЧАНИЕ прибора)", tree_only)

        _, neither = ca.run_probe(PROBE_NAME, repo_root="/tree",
                                  tracker_dir="/tree/cards")
        self.assertNotIn("УМОЛЧАНИЕ прибора", neither)


class LiveTreeTests(unittest.TestCase):
    """Прибор отвечает о ЖИВОМ дереве — и это зов, а не разбор печати."""

    def test_the_live_tree_answers_without_raising(self):
        doc = tarc.census(str(REAL_ROOT),
                          tracker_dir=str(REAL_ROOT / "nimbalyst-local"
                                          / "tracker"), now=NOW)
        self.assertIn(doc["verdict"], ("recorded_and_approved",
                                       "not_recorded_or_not_approved",
                                       "unmeasured"))
        self.assertEqual(doc["criterion"], tarc.OWNER_CRITERION)
        self.assertIn(tarc.verdict_code(doc), (0, 1, 2))
        self.assertTrue(tarc.render(doc).startswith("Target architecture"))

    def test_the_module_is_importable_by_its_declared_name(self):
        """Имя в реестре и имя модуля — одно: иначе проба мерит пустоту."""
        self.assertIs(importlib.import_module(ca.TARGET_ARCH_CENSUS_MODULE),
                      tarc)


if __name__ == "__main__":
    unittest.main()

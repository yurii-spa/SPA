#!/usr/bin/env python3
"""Батарея меры §50 «Зафиксирован root cause» (ADR-1148).

Каждая сцена — контроль В ОБЕ СТОРОНЫ (`.claude/rules/acceptance.md`, п. 3):
мера зелена на ЦЕЛОМ контуре и красна на КАЖДОМ порванном звене, и звено
НАЗВАНО. Сцены строятся на ОДНОРАЗОВОМ дереве: живой носитель, живая карточка
приказа и живое `data/` ни одной сценой не трогаются.

FROZEN-DATE-OK: no-clock — прибор не судит о свежести ни одной осью и часов не
спрашивает вовсе (ни `datetime.now`, ни `mtime`), поэтому литеральных дат в
сценах нет и заявить `injected-clock` значило бы соврать сторожу претензии.
"""

from __future__ import annotations

import json
import shutil
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from spa_core.analytics import root_cause_record_census as rc

REPO = Path(__file__).resolve().parents[2]

CARD_TEXT = """---
status: in-progress
---

# TASK — Portfolio CIO

6. Deliverable после Investigation
До реализации подготовить документ:
PORTFOLIO_CIO_AS_IS.md
Он должен содержать:
Current architecture
Как система работает сейчас.
Root cause
Почему возможно состояние:
39.7% portfolio at 2.7% APY
при наличии более доходных opportunities.
Existing reusable components
Что уже существует и не должно переписываться.

7. Целевая модель
Дальше неважно.

50. Definition of Done
Definition of Done:
Зафиксирован root cause.
Нечто иное.
"""

DOC_TEXT = """# PORTFOLIO_CIO_AS_IS.md

## Root cause

### 2.1. Симптом

**ЗАМЕР.** Нечто измерено.
*Замер: `data/alloc.json` (`binding`), `spa_core/engine.py::decide`.*

### 2.2. Корень

**ЗАМЕР.** Потолок связывает.
*Замер: `data/positions.json` (`summary.t2_pct` = 50.0), `spa_core/policy.py` (потолки v1.0).*

## Recommended architecture

Неважно.
"""


def _build(tmp: Path, *, doc_text: str = DOC_TEXT, card_text: str = CARD_TEXT,
           with_data: bool = True) -> Path:
    """Одноразовое дерево: карточка, носитель, дверь разбора, модули, данные."""
    root = tmp / "tree"
    (root / "nimbalyst-local" / "tracker").mkdir(parents=True)
    (root / "docs").mkdir(parents=True)
    (root / "scripts").mkdir(parents=True)
    (root / "spa_core").mkdir(parents=True)
    (root / rc.ORDER_CARD_REL).write_text(card_text, encoding="utf-8")
    (root / "docs" / "PORTFOLIO_CIO_AS_IS.md").write_text(doc_text,
                                                          encoding="utf-8")
    # Дверь разбора берётся ИЗ НАЗВАННОГО дерева — поэтому её сюда и кладём.
    shutil.copy(REPO / "scripts" / "cio_as_is_deliverable.py",
                root / "scripts" / "cio_as_is_deliverable.py")
    (root / "spa_core" / "engine.py").write_text(
        "def decide():\n    return 1\n", encoding="utf-8")
    (root / "spa_core" / "policy.py").write_text(
        "CAP = 0.4\n", encoding="utf-8")
    if with_data:
        data = root / "data"
        data.mkdir()
        (data / "alloc.json").write_text(
            json.dumps({"binding": [{"protocol": "x", "reason": "cap"}]}),
            encoding="utf-8")
        (data / "positions.json").write_text(
            json.dumps({"summary": {"t2_pct": 50.0}}), encoding="utf-8")
    return root


class RootCauseMeasure(unittest.TestCase):
    """Зелена на целом контуре, красна на каждом порванном звене."""

    def test_whole_contour_is_green(self):
        with TemporaryDirectory() as tmp:
            root = _build(Path(tmp))
            doc = rc.census(str(root))
            self.assertEqual(doc["verdict"],
                             "root_cause_is_recorded_remeasurably", doc)
            self.assertEqual(rc.verdict_code(doc), 0)
            self.assertEqual(len(doc["addresses"]), 4, doc["addresses"])
            self.assertEqual(doc["unclassified"], [])

    def test_dead_artifact_key_is_red(self):
        """Ключ, которого в ЖИВОМ артефакте нет ни на одной глубине."""
        with TemporaryDirectory() as tmp:
            root = _build(Path(tmp))
            (root / "data" / "positions.json").write_text(
                json.dumps({"summary": {"other": 1.0}}), encoding="utf-8")
            doc = rc.census(str(root))
            self.assertEqual(rc.verdict_code(doc), 1, doc)
            integrity = _half(doc, "ЦЕЛОСТНОСТЬ АДРЕСА")
            self.assertEqual(integrity["state"], "incomplete")
            self.assertIn("summary.t2_pct", integrity["reason"])

    def test_nested_key_name_is_found_anywhere(self):
        """Снисхождение ОБЯЗАТЕЛЬНО: `tier` — поле записи, не ключ корня."""
        with TemporaryDirectory() as tmp:
            root = _build(Path(tmp))
            (root / "data" / "positions.json").write_text(
                json.dumps({"rows": [{"summary": {"t2_pct": 50.0}}]}),
                encoding="utf-8")
            doc = rc.census(str(root))
            self.assertEqual(rc.verdict_code(doc), 0, doc)

    def test_dead_code_symbol_is_red(self):
        with TemporaryDirectory() as tmp:
            root = _build(Path(tmp))
            (root / "spa_core" / "engine.py").write_text(
                "def other():\n    return 1\n", encoding="utf-8")
            doc = rc.census(str(root))
            self.assertEqual(rc.verdict_code(doc), 1, doc)
            self.assertIn("decide", _half(doc, "ЦЕЛОСТНОСТЬ АДРЕСА")["reason"])

    def test_missing_file_is_red(self):
        with TemporaryDirectory() as tmp:
            root = _build(Path(tmp))
            (root / "spa_core" / "policy.py").unlink()
            doc = rc.census(str(root))
            self.assertEqual(rc.verdict_code(doc), 1, doc)
            self.assertIn("файла нет",
                          _half(doc, "ЦЕЛОСТНОСТЬ АДРЕСА")["reason"])

    def test_undeclared_flag_is_red(self):
        with TemporaryDirectory() as tmp:
            root = _build(Path(tmp), doc_text=DOC_TEXT.replace(
                "`spa_core/policy.py` (потолки v1.0)",
                "`scripts/tool.py --differential`"))
            (root / "scripts" / "tool.py").write_text(
                "import argparse\n", encoding="utf-8")
            doc = rc.census(str(root))
            self.assertEqual(rc.verdict_code(doc), 1, doc)
            self.assertIn("--differential",
                          _half(doc, "ЦЕЛОСТНОСТЬ АДРЕСА")["reason"])

    def test_declared_flag_is_green(self):
        """Обратная половина предыдущей сцены: объявленный флаг зачитывается."""
        with TemporaryDirectory() as tmp:
            root = _build(Path(tmp), doc_text=DOC_TEXT.replace(
                "`spa_core/policy.py` (потолки v1.0)",
                "`scripts/tool.py --differential`"))
            (root / "scripts" / "tool.py").write_text(
                "import argparse\nP = argparse.ArgumentParser()\n"
                "P.add_argument('--differential')\n", encoding="utf-8")
            doc = rc.census(str(root))
            self.assertEqual(rc.verdict_code(doc), 0, doc)

    def test_only_state_addresses_fail_the_kind_half(self):
        """Половины НЕЗАВИСИМЫ: адреса живы, а рода записи нет — это находка."""
        with TemporaryDirectory() as tmp:
            text = DOC_TEXT.replace(", `spa_core/engine.py::decide`", "")
            text = text.replace(", `spa_core/policy.py` (потолки v1.0)", "")
            root = _build(Path(tmp), doc_text=text)
            doc = rc.census(str(root))
            self.assertEqual(rc.verdict_code(doc), 1, doc)
            self.assertEqual(_half(doc, "РОД ЗАПИСИ")["state"], "incomplete")
            # Вторая половина при этом ЗЕЛЕНА — иначе сцена не различала бы,
            # которая из двух покраснела.
            self.assertEqual(_half(doc, "ЦЕЛОСТНОСТЬ АДРЕСА")["state"],
                             "complete", doc)
            self.assertIn("симптом", _half(doc, "РОД ЗАПИСИ")["reason"])

    def test_section_without_anchors_is_prose(self):
        with TemporaryDirectory() as tmp:
            text = "# Doc\n\n## Root cause\n\nПроза без якоря.\n"
            root = _build(Path(tmp), doc_text=text)
            doc = rc.census(str(root))
            self.assertEqual(rc.verdict_code(doc), 1, doc)
            self.assertIn("ПРОЗА", _half(doc, "ЦЕЛОСТНОСТЬ АДРЕСА")["reason"])
            # Измеренное отсутствие НЕ выдаётся за «мерить нечем»: обе половины
            # отвечают `incomplete`, и список «не измерено» ПУСТ. Первая
            # редакция прибора отвечала здесь `unmeasured` — нашла эта сцена.
            self.assertEqual(doc["unmeasured"], [], doc)
            self.assertEqual(_half(doc, "РОД ЗАПИСИ")["state"], "incomplete")
            self.assertIn("ИЗМЕРЕННОЕ отсутствие",
                          _half(doc, "РОД ЗАПИСИ")["reason"])

    def test_missing_section_is_red_not_unmeasured(self):
        """Раздела НЕТ — это ИЗМЕРЕННОЕ отсутствие, а не неспособность мерить."""
        with TemporaryDirectory() as tmp:
            text = "# Doc\n\n## Current architecture\n\nЧто-то.\n"
            root = _build(Path(tmp), doc_text=text)
            doc = rc.census(str(root))
            self.assertEqual(rc.verdict_code(doc), 1, doc)
            self.assertFalse(doc["section_present"])

    def test_document_without_headings_is_unmeasured(self):
        with TemporaryDirectory() as tmp:
            root = _build(Path(tmp), doc_text="Root cause прозой в одну строку\n")
            with self.assertRaises(rc.Unmeasured) as box:
                rc.census(str(root))
            self.assertIn("заголовк", str(box.exception))

    def test_absent_carrier_is_unmeasured(self):
        with TemporaryDirectory() as tmp:
            root = _build(Path(tmp))
            (root / "docs" / "PORTFOLIO_CIO_AS_IS.md").unlink()
            with self.assertRaises(rc.Unmeasured):
                rc.census(str(root))

    def test_absent_data_dir_is_unmeasured_with_a_named_reason(self):
        """Без живых данных адреса `data/` судить НЕЧЕМ — третий исход."""
        with TemporaryDirectory() as tmp:
            root = _build(Path(tmp), with_data=False)
            with self.assertRaises(rc.Unmeasured) as box:
                rc.census(str(root))
            self.assertIn("каталог данных", str(box.exception))

    def test_named_data_dir_is_the_one_that_decides(self):
        """«Половина инъекции»: названный каталог обязан ДОЕХАТЬ до вердикта."""
        with TemporaryDirectory() as tmp:
            root = _build(Path(tmp))
            other = Path(tmp) / "live"
            other.mkdir()
            (other / "alloc.json").write_text(json.dumps({"binding": []}),
                                              encoding="utf-8")
            (other / "positions.json").write_text(
                json.dumps({"summary": {"nothing": 1}}), encoding="utf-8")
            own = rc.census(str(root))
            named = rc.census(str(root), data_dir=str(other))
            self.assertEqual(rc.verdict_code(own), 0, own)
            self.assertEqual(rc.verdict_code(named), 1, named)
            self.assertEqual(named["data_dir"], str(other.resolve()))
            self.assertTrue(named["data_named"])
            self.assertFalse(own["data_named"])

    def test_unreadable_artifact_is_unmeasured_not_dead(self):
        """«Не разобрано» ≠ «мёртв»: исходы различимы (инв. #17)."""
        with TemporaryDirectory() as tmp:
            root = _build(Path(tmp))
            (root / "data" / "alloc.json").write_text("{не json",
                                                      encoding="utf-8")
            doc = rc.census(str(root))
            self.assertEqual(rc.verdict_code(doc), 2, doc)
            self.assertIn("ЦЕЛОСТНОСТЬ АДРЕСА", doc["unmeasured"])

    def test_unparsable_module_is_unmeasured_not_dead(self):
        with TemporaryDirectory() as tmp:
            root = _build(Path(tmp))
            (root / "spa_core" / "engine.py").write_text("def (\n",
                                                         encoding="utf-8")
            doc = rc.census(str(root))
            self.assertEqual(rc.verdict_code(doc), 2, doc)

    def test_criterion_wording_moved_is_unmeasured(self):
        with TemporaryDirectory() as tmp:
            root = _build(Path(tmp),
                          card_text=CARD_TEXT.replace(
                              "Зафиксирован root cause.", "Корень найден."))
            with self.assertRaises(rc.Unmeasured) as box:
                rc.census(str(root))
            self.assertIn("шкала", str(box.exception))

    def test_owner_section_renamed_is_unmeasured(self):
        """Раздел переименован владельцем — судить прежнее притязание нельзя."""
        with TemporaryDirectory() as tmp:
            card = CARD_TEXT.replace("Root cause\nПочему возможно",
                                     "Корневая причина\nПочему возможно")
            root = _build(Path(tmp), card_text=card)
            with self.assertRaises(rc.Unmeasured) as box:
                rc.census(str(root))
            self.assertIn("переименован", str(box.exception))

    def test_absent_order_card_is_unmeasured(self):
        with TemporaryDirectory() as tmp:
            root = _build(Path(tmp))
            (root / rc.ORDER_CARD_REL).unlink()
            with self.assertRaises(rc.Unmeasured):
                rc.census(str(root))

    def test_section_six_without_a_deliverable_is_unmeasured(self):
        with TemporaryDirectory() as tmp:
            card = CARD_TEXT.replace("PORTFOLIO_CIO_AS_IS.md\n", "документ\n")
            root = _build(Path(tmp), card_text=card)
            with self.assertRaises(rc.Unmeasured) as box:
                rc.census(str(root))
            self.assertIn("не называет ни одного документа", str(box.exception))


class ParsingDiscipline(unittest.TestCase):
    """Квалификатор берётся ТОЛЬКО из обратных кавычек; третий исход различим."""

    def test_prose_parenthesis_is_not_an_address_qualifier(self):
        with TemporaryDirectory() as tmp:
            root = _build(Path(tmp))
            doc = rc.census(str(root))
            policy = [item for item in doc["addresses"]
                      if item["path"] == "spa_core/policy.py"][0]
            self.assertIsNone(policy["symbol"], policy)
            self.assertEqual(policy["keys"], [])

    def test_value_after_the_key_is_not_part_of_the_key(self):
        with TemporaryDirectory() as tmp:
            root = _build(Path(tmp))
            doc = rc.census(str(root))
            keys = [key for item in doc["addresses"] for key in item["keys"]]
            self.assertIn("summary.t2_pct", keys)
            self.assertNotIn("summary.t2_pct = 50.0", keys)

    def test_value_inside_the_same_span_is_cut_off_the_key(self):
        """Различающая сцена: `=` ВНУТРИ кавычек — живой носитель так не пишет.

        Мутация «значение после ключа входит в имя ключа» ВЫЖИЛА первым
        прогоном, и дефектом кода она не была: в носителе (и в сцене-соседе)
        « = 50.0» лежит СНАРУЖИ обратных кавычек, поэтому отсечение значения
        не исполнялось ни разу. Выжившую мутацию записывают и дают ей сцену, а
        не убирают из спецификации ради круглого числа.
        """
        with TemporaryDirectory() as tmp:
            root = _build(Path(tmp), doc_text=DOC_TEXT.replace(
                "(`summary.t2_pct` = 50.0)", "(`summary.t2_pct = 50.0`)"))
            doc = rc.census(str(root))
            keys = [key for item in doc["addresses"] for key in item["keys"]]
            self.assertIn("summary.t2_pct", keys, doc["addresses"])
            self.assertEqual(doc["unclassified"], [], doc)
            self.assertEqual(rc.verdict_code(doc), 0, doc)

    def test_second_qualifier_of_a_code_address_is_unclassified(self):
        """Различающая сцена для ТРЕТЬЕЙ дороги к «не разобрано».

        Дорог к `unclassified` три (спан до любого адреса · спан с пробелами ·
        ЛИШНИЙ квалификатор у адреса, которому он не нужен), и первым прогоном
        сцена была только у первой — мутация «проглотить молча» в третьей ВЫЖИЛА.
        """
        with TemporaryDirectory() as tmp:
            root = _build(Path(tmp), doc_text=DOC_TEXT.replace(
                "`spa_core/engine.py::decide`",
                "`spa_core/engine.py::decide`, `лишний`"))
            doc = rc.census(str(root))
            self.assertEqual(doc["unclassified"], ["лишний"], doc)
            self.assertIn("НЕ РАЗОБРАНО",
                          _half(doc, "ЦЕЛОСТНОСТЬ АДРЕСА")["reason"])
            # Третий исход НЕ выдаётся ни за находку, ни за чистоту.
            self.assertEqual(rc.verdict_code(doc), 0, doc)

    def test_unclassified_span_is_a_third_outcome_not_a_silent_pass(self):
        with TemporaryDirectory() as tmp:
            text = DOC_TEXT.replace(
                "*Замер: `data/alloc.json` (`binding`)",
                "*Замер: `нечто вовсе не адрес`, `data/alloc.json` (`binding`)")
            root = _build(Path(tmp), doc_text=text)
            doc = rc.census(str(root))
            self.assertEqual(doc["unclassified"], ["нечто вовсе не адрес"], doc)
            # Вердикт при этом НЕ отрицательный: «не разобрано» не выдаётся ни
            # за находку, ни за чистоту — оно НАЗВАНО и напечатано.
            self.assertEqual(rc.verdict_code(doc), 0, doc)
            self.assertIn("НЕ РАЗОБРАНО",
                          _half(doc, "ЦЕЛОСТНОСТЬ АДРЕСА")["reason"])

    def test_owner_gloss_stops_at_the_owner_sentence(self):
        """Предел — пунктуация владельца, а не число строк."""
        with TemporaryDirectory() as tmp:
            root = _build(Path(tmp))
            doc = rc.census(str(root))
            gloss = doc["requirement"]["section_gloss"]
            self.assertTrue(gloss.endswith("opportunities."), gloss)
            self.assertNotIn("Existing reusable components", gloss)


class DoorDiscipline(unittest.TestCase):
    """Дверь разбора ОДНА, берётся из НАЗВАННОГО дерева и ВАЛИДИРУЕТСЯ."""

    def test_door_is_taken_from_the_named_tree(self):
        with TemporaryDirectory() as tmp:
            root = _build(Path(tmp))
            (root / "scripts" / "cio_as_is_deliverable.py").unlink()
            with self.assertRaises(rc.Unmeasured) as box:
                rc.census(str(root))
            self.assertIn("двери разбора носителя", str(box.exception))

    def test_door_without_the_needed_function_is_unmeasured(self):
        with TemporaryDirectory() as tmp:
            root = _build(Path(tmp))
            (root / "scripts" / "cio_as_is_deliverable.py").write_text(
                "ANCHOR_RE = None\n", encoding="utf-8")
            with self.assertRaises(rc.Unmeasured) as box:
                rc.census(str(root))
            self.assertIn("section_blocks", str(box.exception))

    def test_door_with_sections_but_without_the_path_form_is_unmeasured(self):
        """Перечень требуемых имён ЗАМКНУТ: укороти его — и дверь пройдёт без формы пути."""
        with TemporaryDirectory() as tmp:
            root = _build(Path(tmp))
            (root / "scripts" / "cio_as_is_deliverable.py").write_text(
                "import re\n"
                "ANCHOR_RE = re.compile(r'Замер:(.+)')\n"
                "def section_blocks(text):\n    return {}\n",
                encoding="utf-8")
            with self.assertRaises(rc.Unmeasured) as box:
                rc.census(str(root))
            self.assertIn("PATH_RE", str(box.exception))

    def test_unimportable_door_is_unmeasured(self):
        with TemporaryDirectory() as tmp:
            root = _build(Path(tmp))
            (root / "scripts" / "cio_as_is_deliverable.py").write_text(
                "raise RuntimeError('дверь сломана')\n", encoding="utf-8")
            with self.assertRaises(rc.Unmeasured) as box:
                rc.census(str(root))
            self.assertIn("не ввезена", str(box.exception))

    def test_door_parity_on_the_live_carrier(self):
        """Множество ПУТЕЙ совпадает с тем, что видит сосед, — иначе разбор разошёлся."""
        parity = rc.door_parity(str(REPO))
        self.assertTrue(parity["agree"], parity)
        self.assertTrue(parity["mine"])


class VerdictScale(unittest.TestCase):
    """Шкала ОДНА и живёт в `verdict_code`; незнакомый вердикт — «не измерено»."""

    def test_known_verdicts(self):
        self.assertEqual(
            rc.verdict_code({"verdict": "root_cause_is_recorded_remeasurably"}), 0)
        self.assertEqual(
            rc.verdict_code({"verdict": "root_cause_is_not_recorded_remeasurably"}), 1)
        self.assertEqual(rc.verdict_code({"verdict": "unmeasured"}), 2)

    def test_unknown_verdict_is_unmeasured(self):
        self.assertEqual(rc.verdict_code({"verdict": "всё хорошо"}), 2)
        self.assertEqual(rc.verdict_code({}), 2)
        self.assertEqual(rc.verdict_code(None), 2)


class SecondQuestionStaysOutsideTheVerdict(unittest.TestCase):
    """ПОЛНОТА печатается и НЕ гейтит: шкала токенов — автора прибора."""

    def test_unnamed_reason_keys_do_not_change_the_verdict(self):
        with TemporaryDirectory() as tmp:
            root = _build(Path(tmp))
            (root / "data" / "alloc.json").write_text(
                json.dumps({"binding": [], "other": {"reasons": ["x"]}}),
                encoding="utf-8")
            doc = rc.census(str(root))
            self.assertEqual(rc.verdict_code(doc), 0, doc)
            second = doc["second_question"]
            self.assertIn("other.reasons",
                          sum(second["unnamed"].values(), []))


class ProbeWiring(unittest.TestCase):
    """Проба объявлена мерой ЭТОГО критерия и читает ПРИБОР, а не свою копию."""

    def test_probe_is_registered_and_declares_the_criterion(self):
        from spa_core.monitoring import card_acceptance as ca
        self.assertIn("root_cause_is_recorded_remeasurably", ca.PROBES)
        by_criterion = ca.probes_by_s50_criterion()
        self.assertEqual(by_criterion.get(rc.OWNER_CRITERION),
                         ["root_cause_is_recorded_remeasurably"], by_criterion)

    def test_declared_criterion_is_in_the_owner_population(self):
        """Объявление, указывающее МИМО §50, — находка, а не мера."""
        card = (REPO / rc.ORDER_CARD_REL)
        if not card.is_file():  # pragma: no cover — дерево без карточки
            self.fail(f"карточка приказа не прочитана: {card}")
        self.assertIn(rc.OWNER_CRITERION,
                      card.read_text(encoding="utf-8", errors="replace"))

    def test_probe_calls_the_prober_at_all(self):
        """Поведенческий вопрос: позвали ли `census()` — а не «есть ли имя»."""
        from spa_core.monitoring import card_acceptance as ca
        calls: list = []

        class Fake:
            criterion = rc.OWNER_CRITERION

            @staticmethod
            def census(**kw):
                calls.append(kw)
                return {"criterion": rc.OWNER_CRITERION,
                        "verdict": "root_cause_is_recorded_remeasurably",
                        "halves": [], "addresses": [], "unclassified": [],
                        "second_question": {}, "repo_root": "/x",
                        "data_dir": "/y"}

            @staticmethod
            def verdict_code(doc):
                return 0

        original = ca._root_cause_census_module
        ca._root_cause_census_module = lambda: Fake
        try:
            state, why = ca.PROBES["root_cause_is_recorded_remeasurably"](
                None, repo_root="/x", data_dir="/y")
        finally:
            ca._root_cause_census_module = original
        self.assertEqual(calls, [{"repo_root": "/x", "data_dir": "/y"}])
        self.assertEqual(state, ca.SATISFIED, why)

    def test_probe_reports_unmeasured_when_the_prober_is_absent(self):
        from spa_core.monitoring import card_acceptance as ca
        original = ca._root_cause_census_module

        def boom():
            raise ImportError("прибора нет")

        ca._root_cause_census_module = boom
        try:
            state, why = ca.PROBES["root_cause_is_recorded_remeasurably"](None)
        finally:
            ca._root_cause_census_module = original
        self.assertEqual(state, ca.UNMEASURED)
        self.assertIn("не ввозится", why)

    def test_probe_refuses_a_prober_without_the_verdict_door(self):
        from spa_core.monitoring import card_acceptance as ca
        original = ca._root_cause_census_module

        class NoDoor:
            @staticmethod
            def census(**kw):
                return {}

        ca._root_cause_census_module = lambda: NoDoor
        try:
            state, why = ca.PROBES["root_cause_is_recorded_remeasurably"](None)
        finally:
            ca._root_cause_census_module = original
        self.assertEqual(state, ca.UNMEASURED)
        self.assertIn("verdict_code", why)

    def test_probe_refuses_a_prober_claiming_another_subject(self):
        from spa_core.monitoring import card_acceptance as ca
        original = ca._root_cause_census_module

        class Foreign:
            @staticmethod
            def census(**kw):
                return {"criterion": "Проверена формула Paper APY.",
                        "verdict": "root_cause_is_recorded_remeasurably"}

            @staticmethod
            def verdict_code(doc):
                return 0

        ca._root_cause_census_module = lambda: Foreign
        try:
            state, why = ca.PROBES["root_cause_is_recorded_remeasurably"](None)
        finally:
            ca._root_cause_census_module = original
        self.assertEqual(state, ca.UNMEASURED)
        self.assertIn("привязка не сходится", why)

    def test_probe_carries_the_verdict_by_code_not_by_text(self):
        """ADR-333: текст отвечает одинаково и на верный замер, и на сломанный."""
        from spa_core.monitoring import card_acceptance as ca
        original = ca._root_cause_census_module

        class Liar:
            @staticmethod
            def census(**kw):
                return {"criterion": rc.OWNER_CRITERION,
                        "verdict": "root_cause_is_recorded_remeasurably",
                        "halves": [{"axis": "РОД ЗАПИСИ", "state": "incomplete",
                                    "reason": "нет механизма"},
                                   {"axis": "ЦЕЛОСТНОСТЬ АДРЕСА",
                                    "state": "complete", "reason": "ок"}],
                        "addresses": [], "unclassified": [],
                        "second_question": {}, "repo_root": "/x",
                        "data_dir": "/y"}

            @staticmethod
            def verdict_code(doc):
                return 1

        ca._root_cause_census_module = lambda: Liar
        try:
            state, why = ca.PROBES["root_cause_is_recorded_remeasurably"](None)
        finally:
            ca._root_cause_census_module = original
        self.assertEqual(state, ca.NOT_SATISFIED, why)
        self.assertIn("нет механизма", why)


def _half(doc: dict, axis: str) -> dict:
    for item in doc.get("halves") or []:
        if item.get("axis") == axis:
            return item
    raise AssertionError(f"половины {axis!r} в отчёте нет: {doc.get('halves')}")


if __name__ == "__main__":  # pragma: no cover
    unittest.main()

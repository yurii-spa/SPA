#!/usr/bin/env python3
"""Батарея ADR-1175 — производитель пункта §34 приказа «Portfolio CIO»: ``Confidence``.

Состояние, которое воспроизводит файл (замер прибора §34 на живом ``data/``
2026-12-03, карточка ``inbox-dva-punkta-otcheta-cio-nikto-ne-schitaet``): из
тринадцати пунктов CIO-секции утреннего отчёта **одиннадцать производились, а
``Confidence`` — нет**, и прибор держал по нему CRITICAL ``item_absent`` ВЕРНО:
«уровня уверенности нет; ближайшее — ``gates.target_fully_evidenced`` и
``apy_unevidenced``, но слово ``Confidence`` и его шкалу никто не производит».
Напечатать было нечем, а выдумать запрещено (``docs/37``).

Что здесь закреплено, и ПОЧЕМУ именно так
=========================================
1. **Мера судится ИСХОДОМ, а не структурой.** Ни одна сцена не ищет в
   производителе слов: все зовут его дверь и сверяют ВЕРДИКТ значением.
2. **У каждого повода есть ОБРАТНАЯ половина и ТРЕТЬЯ.** Каждый из пяти
   объявленных поводов проверяется чистым, сработавшим и НЕ ИЗМЕРЕННЫМ
   (ключа нет) — перечень поводов замкнут, и повод без трёх сцен был бы
   украшением (``.claude/rules/deployment.md``, «Проверка сторожа сторожей»).
3. **``LOW`` и «НЕ ИЗМЕРЕНО» РАЗЛИЧИМЫ** (инв. #17). Это несущая сцена:
   «уверенность низкая» и «уверенность не измерена» — разные утверждения о
   мире, и подмена второго первым напечатала бы владельцу вывод, которого
   никто не делал.
4. **Монотонность правила ИЗМЕРЕНА, а не заявлена:** слово при N+1
   сработавшем поводе никогда не выше, чем при N.
5. **Шкала и таблица читателей — ВХОДЫ**, поэтому обе ветки «объявление
   урезали» проверяются подачей другого перечня, а не подменой модульного
   атрибута, которая пережила бы сцену и навредила СОСЕДУ по процессу
   (``.claude/rules/deployment.md`` § «СОСЕД ПО ПРОЦЕССУ»).
6. **Форма носителя-СЛОВА закреплена у прибора в обе стороны:** слово вне
   объявленного словаря и ненайденный словарь дают НЕ ИЗМЕРЕНО с причиной, а
   не «пункт произведён» (fail-CLOSED).
7. **Проводка меряется НАСТОЯЩИМ писателем** CIO-секции на одноразовом
   ``data/``: живое состояние не трогается ничем.

Литеральных дат в предмете нет: поводы — флаги и перечни, не свежесть.
"""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from spa_core.analytics import daily_report_census as DRC
from spa_core.analytics import owner_confidence as OC
from spa_core.telegram.reports import daily

#: Запись решения в форме живого писателя 2026-12-02 (значения из артефакта, не
#: придуманы): все пять объявленных поводов ЧИСТЫ.
CLEAN_RECORD = {
    "verdict": "HOLD",
    "capital_usd": 100000.0,
    "gates": {"target_fully_evidenced": True, "gain_above_band": False,
              "payback_within_horizon": False},
    "apy_unevidenced": [],
    "warnings_count": 0,
    "admissible_trim": {"policy": {"approved": True, "trimmed_by_gate": False,
                                   "violations": []},
                        "cost": {"kind": "measured", "final_usd": 36.0}},
}

#: Как повод ДЕЛАЕТСЯ сработавшим и как — НЕ ИЗМЕРЕННЫМ. Таблица замкнута по
#: :data:`owner_confidence.CONFIDENCE_GROUNDS`: повод без обеих половин сцены
#: краснит :meth:`EveryGroundHasBothHalves.test_every_declared_ground_is_covered`.
def _flagged(key: str) -> dict:
    rec = json.loads(json.dumps(CLEAN_RECORD))
    if key == "target_fully_evidenced":
        rec["gates"]["target_fully_evidenced"] = False
    elif key == "rates_all_evidenced":
        rec["apy_unevidenced"] = ["euler_v2"]
    elif key == "policy_approved":
        rec["admissible_trim"]["policy"]["approved"] = False
    elif key == "cost_measured":
        rec["admissible_trim"]["cost"]["kind"] = "estimated"
    elif key == "no_warnings":
        rec["warnings_count"] = 3
    else:  # pragma: no cover — ловится сценой замкнутости перечня
        raise AssertionError(f"у повода {key!r} нет сцены «сработал»")
    return rec


def _unknown(key: str) -> dict:
    rec = json.loads(json.dumps(CLEAN_RECORD))
    if key == "target_fully_evidenced":
        rec["gates"].pop("target_fully_evidenced")
    elif key == "rates_all_evidenced":
        rec.pop("apy_unevidenced")
    elif key == "policy_approved":
        rec["admissible_trim"]["policy"].pop("approved")
    elif key == "cost_measured":
        rec["admissible_trim"]["cost"].pop("kind")
    elif key == "no_warnings":
        rec.pop("warnings_count")
    else:  # pragma: no cover
        raise AssertionError(f"у повода {key!r} нет сцены «НЕ ИЗМЕРЕН»")
    return rec


def _state(doc: dict, key: str) -> str:
    return next(row["state"] for row in doc["grounds"] if row["key"] == key)


class TheCleanRecordIsAnAnswer(unittest.TestCase):

    def test_all_grounds_clean_gives_the_highest_word(self):
        doc = OC.confidence_of_the_day(CLEAN_RECORD)
        self.assertEqual(doc["kind"], "measured", doc.get("reason"))
        self.assertEqual(doc["word"], "HIGH", doc["reason"])
        self.assertEqual(doc["flagged"], [])
        self.assertEqual(doc["unknown"], [])
        self.assertEqual([row["state"] for row in doc["grounds"]],
                         [OC.CLEAN] * len(OC.CONFIDENCE_GROUNDS))

    def test_zero_warnings_is_measured_and_equal_to_zero_not_absence(self):
        """«Предупреждений ноль» — ОТВЕТ, а не отсутствие ответа (инв. #17).

        Обратная половина рядом: ключа нет ⇒ повод НЕ ИЗМЕРЕН, и это другое
        состояние, чем «ноль».
        """
        self.assertEqual(_state(OC.confidence_of_the_day(CLEAN_RECORD), "no_warnings"),
                         OC.CLEAN)
        self.assertEqual(_state(OC.confidence_of_the_day(_unknown("no_warnings")),
                                "no_warnings"), OC.UNKNOWN)

    def test_a_flag_is_not_a_count_of_warnings(self):
        """``warnings_count: True`` — ЯРЛЫК, а не «одно предупреждение».

        ``bool`` в Python есть подвид ``int``, поэтому проверка «целое» без отсева
        ярлыка прочитала бы ``True`` как число и напечатала бы «предупреждений
        True». Это НЕ ИЗМЕРЕНО с названной причиной, а не повод.
        """
        doc = OC.confidence_of_the_day(dict(CLEAN_RECORD, warnings_count=True))
        self.assertEqual(_state(doc, "no_warnings"), OC.UNKNOWN)
        self.assertIn("не целое", _detail(doc, "no_warnings"))

    def test_a_gate_that_is_neither_yes_nor_no_is_unmeasured_not_clean(self):
        """Гейт, объявленный значением вне словаря гейтов, читать как чистый значило
        бы УГАДАТЬ — а угадывание здесь двигает слово ВВЕРХ, в опасную сторону."""
        rec = json.loads(json.dumps(CLEAN_RECORD))
        rec["gates"]["target_fully_evidenced"] = "yes"
        doc = OC.confidence_of_the_day(rec)
        self.assertEqual(_state(doc, "target_fully_evidenced"), OC.UNKNOWN)
        self.assertIn("не да/нет", _detail(doc, "target_fully_evidenced"))
        self.assertNotEqual(doc["word"], "HIGH", doc["reason"])
        # та же форма у второго да/нет-повода — политики
        rec2 = json.loads(json.dumps(CLEAN_RECORD))
        rec2["admissible_trim"]["policy"]["approved"] = "yes"
        self.assertEqual(_state(OC.confidence_of_the_day(rec2), "policy_approved"),
                         OC.UNKNOWN)

    def test_the_sides_outside_the_measure_are_named_not_implied_zero(self):
        doc = OC.confidence_of_the_day(CLEAN_RECORD)
        self.assertTrue(doc["not_measured"], "стороны ВНЕ замера не названы")
        self.assertEqual(len(doc["not_measured"]), len(OC.NOT_MEASURED_SIDES))
        self.assertIn("АГЕНТСКОЕ", doc["rule_owner"])


class EveryGroundHasBothHalves(unittest.TestCase):

    def test_every_declared_ground_is_covered(self):
        """Перечень поводов ЗАМКНУТ: у каждого есть сцена «сработал» и «НЕ ИЗМЕРЕН».

        Без этой сцены добавленный повод мог бы приехать без проверки — и слово
        собиралось бы из опоры, которую никто не мерил.
        """
        for key, _word in OC.CONFIDENCE_GROUNDS:
            with self.subTest(ground=key):
                self.assertEqual(_state(OC.confidence_of_the_day(_flagged(key)), key),
                                 OC.FLAGGED)
                self.assertEqual(_state(OC.confidence_of_the_day(_unknown(key)), key),
                                 OC.UNKNOWN)
                self.assertEqual(_state(OC.confidence_of_the_day(CLEAN_RECORD), key),
                                 OC.CLEAN)

    def test_every_declared_ground_has_a_reader(self):
        """Повод, объявленный без читателя, — НЕ ИЗМЕРЕНО, и перечни обязаны совпадать."""
        self.assertEqual(sorted(k for k, _ in OC.CONFIDENCE_GROUNDS),
                         sorted(OC._READERS))

    def test_a_ground_declared_without_a_reader_is_unmeasured_not_clean(self):
        """Обратная половина предыдущей: читателя убрали ⇒ повод НЕ ИЗМЕРЕН.

        Таблица читателей — ВХОД, поэтому сцена подаёт другую, а не правит
        модульный атрибут (он пережил бы сцену и солгал бы СОСЕДУ по процессу).
        """
        key = OC.CONFIDENCE_GROUNDS[0][0]
        shorter = {k: v for k, v in OC._READERS.items() if k != key}
        doc = OC.confidence_of_the_day(CLEAN_RECORD, readers=shorter)
        self.assertEqual(_state(doc, key), OC.UNKNOWN)
        self.assertIn("читателя у него нет", _detail(doc, key))
        self.assertEqual(doc["word"], "MEDIUM", doc["reason"])


def _detail(doc: dict, key: str) -> str:
    return next(row["detail"] for row in doc["grounds"] if row["key"] == key)


class LowIsNotTheSameAsUnmeasured(unittest.TestCase):

    def test_two_flagged_grounds_give_the_lowest_word_and_it_IS_an_answer(self):
        rec = _flagged("policy_approved")
        rec["warnings_count"] = 2
        doc = OC.confidence_of_the_day(rec)
        self.assertEqual(doc["kind"], "measured", doc.get("reason"))
        self.assertEqual(doc["word"], "LOW", doc["reason"])
        self.assertEqual(sorted(doc["flagged"]), ["no_warnings", "policy_approved"])

    def test_all_grounds_unmeasured_gives_NO_answer_rather_than_LOW(self):
        """Несущая сцена инв. #17: пустая запись НЕ низкая уверенность, а НЕИЗМЕРЕННАЯ."""
        doc = OC.confidence_of_the_day({})
        self.assertEqual(doc["kind"], "unmeasured")
        self.assertIsNone(doc["word"])
        self.assertNotEqual(doc["word"], "LOW")
        self.assertIn("ни один из объявленных поводов не измерим", doc["reason"])
        self.assertEqual(len(doc["unknown"]), len(OC.CONFIDENCE_GROUNDS))

    def test_no_record_at_all_is_unmeasured_with_a_named_reason(self):
        for junk in (None, [], "запись", 7):
            with self.subTest(junk=junk):
                doc = OC.confidence_of_the_day(junk)
                self.assertEqual(doc["kind"], "unmeasured")
                self.assertIn("записи решения нет", doc["reason"])

    def test_one_measured_ground_is_enough_for_an_answer(self):
        """Обратная половина «все не измерены»: ХОТЬ ОДИН измеренный повод ⇒ ответ ЕСТЬ,
        а неизмеренные НАЗЫВАЮТСЯ рядом."""
        doc = OC.confidence_of_the_day({"warnings_count": 0})
        self.assertEqual(doc["kind"], "measured", doc.get("reason"))
        self.assertEqual(doc["word"], "MEDIUM", doc["reason"])
        self.assertIn("НЕ ИЗМЕРЕНЫ поводы", doc["reason"])


class TheRuleIsMonotone(unittest.TestCase):

    def test_more_flagged_grounds_never_raise_the_word(self):
        """Монотонность ИЗМЕРЕНА: слово при N+1 поводе не выше, чем при N."""
        order = {"HIGH": 2, "MEDIUM": 1, "LOW": 0}
        keys = [k for k, _ in OC.CONFIDENCE_GROUNDS]
        rank_before = order[OC.confidence_of_the_day(CLEAN_RECORD)["word"]]
        rec = json.loads(json.dumps(CLEAN_RECORD))
        for key in keys:
            rec = _merge(rec, _flagged(key), key)
            word = OC.confidence_of_the_day(rec)["word"]
            self.assertLessEqual(order[word], rank_before,
                                 f"слово выросло после повода {key}: {word}")
            rank_before = order[word]

    def test_an_unmeasured_ground_makes_the_highest_word_unreachable(self):
        """Неизвестный повод НЕ читается как чистый — иначе «HIGH» означало бы
        «ничего плохого НЕ НАЙДЕНО», а не «всё проверено и чисто»."""
        for key, _word in OC.CONFIDENCE_GROUNDS:
            with self.subTest(ground=key):
                doc = OC.confidence_of_the_day(_unknown(key))
                self.assertEqual(doc["kind"], "measured", doc.get("reason"))
                self.assertNotEqual(doc["word"], "HIGH", doc["reason"])

    def test_a_scale_without_a_matching_rule_is_unmeasured_not_the_rosiest_word(self):
        """Шкала — ОБЪЯВЛЕНИЕ, и её правят. Правка, уронившая подходящее правило,
        обязана дать НЕ ИЗМЕРЕНО, а не самую оптимистичную подстановку."""
        doc = OC.confidence_of_the_day(CLEAN_RECORD, scale=(("LOW", 2, 0),))
        self.assertEqual(doc["kind"], "unmeasured")
        self.assertIsNone(doc["word"])
        self.assertIn("шкала не назвала правила", doc["reason"])
        # обратная половина: боевая шкала на той же записи слово НАЗЫВАЕТ
        self.assertEqual(OC.confidence_of_the_day(CLEAN_RECORD)["word"], "HIGH")

    def test_the_scale_is_printed_with_the_verdict(self):
        """Правило печатается рядом с ответом: спорить о слове надо со шкалой."""
        doc = OC.confidence_of_the_day(CLEAN_RECORD)
        self.assertEqual(doc["scale"], [list(row) for row in OC.CONFIDENCE_SCALE])

    def test_every_word_of_the_scale_is_in_the_owner_vocabulary(self):
        for word, _f, _u in OC.CONFIDENCE_SCALE:
            with self.subTest(word=word):
                self.assertIn(word, OC.CONFIDENCE_WORDS)


def _merge(base: dict, flagged: dict, key: str) -> dict:
    """Накопить сработавший повод ``key`` поверх уже накопленных."""
    out = json.loads(json.dumps(base))
    if key == "target_fully_evidenced":
        out["gates"]["target_fully_evidenced"] = False
    elif key == "rates_all_evidenced":
        out["apy_unevidenced"] = flagged["apy_unevidenced"]
    elif key == "policy_approved":
        out["admissible_trim"]["policy"]["approved"] = False
    elif key == "cost_measured":
        out["admissible_trim"]["cost"]["kind"] = "estimated"
    elif key == "no_warnings":
        out["warnings_count"] = flagged["warnings_count"]
    return out


# ────────────────── форма носителя-СЛОВА у прибора §34 ──────────────────

class TheProberKnowsTheWordCarrier(unittest.TestCase):

    def setUp(self):
        self.spec = DRC.ITEM_SPEC["Confidence"]

    def test_the_item_declares_the_producer_and_the_word_kind(self):
        self.assertEqual(self.spec["derived"],
                         ("spa_core.analytics.owner_confidence", "confidence_of_the_day"))
        self.assertEqual(self.spec["value_kind"], "word")
        self.assertEqual(self.spec["vocabulary_attr"], "CONFIDENCE_WORDS")
        self.assertNotIn("vocabulary", self.spec,
                         "словарь скопирован ВТОРЫМ списком — он расходится молча")

    def test_the_word_is_measured_and_reaches_the_text(self):
        out = DRC.derived_item(self.spec, CLEAN_RECORD,
                               "• Confidence: HIGH — поводов сработало 0", "Confidence")
        self.assertEqual(out["kind"], "produced", out.get("reason"))
        self.assertEqual(out["value"], "HIGH")
        self.assertIs(out["report_reach"], True)

    def test_the_same_word_NOT_in_the_text_does_not_reach(self):
        """Обратная половина: доходимость судится РЕНДЕРОМ, а не наличием пункта."""
        out = DRC.derived_item(self.spec, CLEAN_RECORD,
                               "• Confidence: производителя нет", "Confidence")
        self.assertEqual(out["kind"], "produced")
        self.assertIs(out["report_reach"], False)

    def test_a_word_outside_the_declared_vocabulary_is_unmeasured_not_produced(self):
        """fail-CLOSED: «слово вне словаря» и «производителя нет» — разные состояния,
        и зачесть первое за «пункт произведён» значило бы напечатать владельцу
        вывод, которого никто не объявлял."""
        fake = type("M", (), {"CONFIDENCE_WORDS": ("HIGH",),
                              "door": staticmethod(
                                  lambda _rec: {"kind": "measured", "word": "ОЧЕНЬ ВЫСОКАЯ"})})
        out = _derived_with(fake, self.spec, CLEAN_RECORD, "… ОЧЕНЬ ВЫСОКАЯ …")
        self.assertEqual(out["kind"], DRC.UNMEASURED)
        self.assertIn("не из объявленного словаря", out["reason"])

    def test_a_missing_vocabulary_attribute_is_unmeasured_with_a_named_reason(self):
        fake = type("M", (), {"door": staticmethod(
            lambda _rec: {"kind": "measured", "word": "HIGH"})})
        out = _derived_with(fake, self.spec, CLEAN_RECORD, "… HIGH …")
        self.assertEqual(out["kind"], DRC.UNMEASURED)
        self.assertIn("словарь словесного пункта не прочитан", out["reason"])

    def test_a_producer_that_says_unmeasured_is_relayed_with_ITS_reason(self):
        out = DRC.derived_item(self.spec, {}, "• Confidence: HIGH", "Confidence")
        self.assertEqual(out["kind"], DRC.UNMEASURED)
        self.assertIn("ни один из объявленных поводов не измерим", out["reason"])

    def test_the_numeric_half_of_the_contract_is_untouched(self):
        """Правка ADR-1175 добавила СЛОВЕСНУЮ половину и не сдвинула числовую:
        пункт «Risk» судится теми же парами, тем же вердиктом."""
        risk = DRC.ITEM_SPEC["Risk"]
        self.assertEqual(risk["value_kind"], "allocation")
        out = DRC.derived_item(risk, {}, "текст", "Risk")
        self.assertEqual(out["kind"], DRC.UNMEASURED)
        self.assertIn("половина сравнения не прочитана", out["reason"])


def _derived_with(module: object, spec: dict, record: dict, text: str) -> dict:
    """Позвать ``derived_item`` так, чтобы производителем был ПОДСТАВЛЕННЫЙ модуль.

    Ввоз идёт по ИМЕНИ, поэтому имя подменяется в ``sys.modules`` контекстом с
    возвратом: прямое присваивание пережило бы сцену и солгало бы соседу по
    процессу (``.claude/rules/deployment.md`` § «СОСЕД ПО ПРОЦЕССУ»).
    """
    import sys
    name = "spa_core.tests._confidence_scene_producer"
    scene_spec = dict(spec, derived=(name, "door"))
    sys.modules[name] = module  # type: ignore[assignment]
    try:
        return DRC.derived_item(scene_spec, record, text, "Confidence")
    finally:
        sys.modules.pop(name, None)


# ───────────────────────────── проводка в отчёт ─────────────────────────────

def _scene(tmp: Path, *, record: "dict | None" = None, ledger: bool = True) -> Path:
    """Одноразовый ``data/`` с лентой решений. Живое ``data/`` не трогается ничем."""
    ddir = tmp / "data"
    ddir.mkdir(parents=True, exist_ok=True)
    if ledger:
        rec = CLEAN_RECORD if record is None else record
        (ddir / "allocation_rationale_history.jsonl").write_text(
            json.dumps(rec, ensure_ascii=False) + "\n", encoding="utf-8")
    return ddir


class TheWordReachesTheMorningReport(unittest.TestCase):

    def test_the_real_writer_prints_the_word_and_its_support(self):
        with tempfile.TemporaryDirectory() as td:
            section = daily._build_cio_section(_scene(Path(td)))
        self.assertIn("Confidence:", section)
        self.assertIn("HIGH", section)
        self.assertIn("шкала АГЕНТСКАЯ", section)
        self.assertNotIn(f"Confidence: {daily._CIO_NO_PRODUCER}", section)

    def test_the_support_numbers_are_printed_next_to_the_word(self):
        """Три числа опоры обязаны стоять рядом: «HIGH при двух неизмеренных поводах»
        должно быть ВИДНО, а не угадываться по слову."""
        with tempfile.TemporaryDirectory() as td:
            section = daily._build_cio_section(
                _scene(Path(td), record=_unknown("no_warnings")))
        self.assertIn("MEDIUM", section)
        self.assertIn("НЕ ИЗМЕРЕНО 1 из 5", section)

    def test_a_refusing_producer_never_breaks_the_report(self):
        with tempfile.TemporaryDirectory() as td:
            ddir = _scene(Path(td))
            with mock.patch.object(OC, "confidence_of_the_day",
                                   side_effect=RuntimeError("сцена порвала производителя")):
                section = daily._build_cio_section(ddir)
        self.assertIn("производитель §34 отказал", section)
        self.assertNotIn("HIGH", section)

    def test_an_unmeasured_producer_says_so_rather_than_printing_a_word(self):
        with tempfile.TemporaryDirectory() as td:
            section = daily._build_cio_section(_scene(Path(td), record={"schema": "x"}))
        self.assertIn("НЕ ИЗМЕРЕНА", section)
        self.assertIn("ни один из объявленных поводов не измерим", section)


if __name__ == "__main__":  # pragma: no cover
    unittest.main()

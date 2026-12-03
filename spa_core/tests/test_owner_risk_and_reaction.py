#!/usr/bin/env python3
"""Батарея ADR-1173 — производители ДВУХ последних выводов §36 приказа «Portfolio CIO».

Авария, которую воспроизводит файл (замер прибора §36 на живом состоянии 2026-12-02,
карточка ``inbox-dva-vyvoda-osnovnogo-ekrana-ne-schitaet``): из девяти выводов основного
экрана владельца **два не производились никем** — «Изменится ли риск» и «Нужна ли моя
реакция». Прибор держал по ним два CRITICAL и был прав: напечатать их было нечем, а
выдумать запрещено (``docs/37``).

Что здесь закреплено, и ПОЧЕМУ именно так
=========================================
1. **Мера судится ИСХОДОМ, а не структурой.** Ни одна сцена не ищет в производителе
   слов: все зовут его двери и сверяют ВЕРДИКТ значением.
2. **У каждой сцены есть ОБРАТНАЯ половина.** «Риск падает» проверяется вместе с
   «риск растёт» и «риск не меняется»; «реакция не нужна» — вместе с каждым поводом
   оклика по отдельности. Проверка, никогда не видевшая настоящей поломки, —
   украшение (``.claude/rules/deployment.md``).
3. **Знак оси НЕСУЩИЙ.** У подушки кэша рост означает ПАДЕНИЕ риска, и сцена
   ``test_cash_buffer_axis_has_the_opposite_sign`` краснеет, если знак потерян: без
   неё «сложить всё как есть» дало бы верный ответ на сегодняшних числах и неверный
   на тех, где меняется только кэш.
4. **Сужение словаря фраз ИЗМЕРЕНО как несущее** (инв. #16). Прежний словарь
   «Нужна ли моя реакция» содержал «Ждут тебя» — счётчик ОЧЕРЕДИ карточек, про
   который сам прибор §36 говорит «ответ на другой вопрос». Сцена
   ``test_the_queue_counter_is_not_an_answer_about_the_decision`` показывает в обе
   стороны: с прежним словарём экран БЕЗ строки производителя объявлялся дошедшим.
5. **Проводка меряется НАСТОЯЩИМ сборщиком** на одноразовом ``data/``: живое
   состояние не трогается ничем, и зелёный «строка на экране» достижим тем же
   контуром, которым владелец читает отчёт.
6. **Третий исход различим у КАЖДОЙ двери** (инв. #17): посчитано · посчитано и
   РАВНО нулю («риск не меняется» — это ОТВЕТ) · НЕ ИЗМЕРЕНО с названной причиной.

Литеральных дат нет вовсе: предмет файла — доли и флаги, не свежесть. Момент сцены
сборщика — ВХОД (``now=``).
"""
from __future__ import annotations

import datetime as dt
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from spa_core.analytics import owner_risk_and_reaction as ORR
from spa_core.analytics import owner_ui_census as OUC
from spa_core.telegram.reports import daily, owner_words

#: Момент сцены — ВХОД, а не часы машины.
SCENE_NOW = dt.datetime(2026, 12, 2, 6, 0, tzinfo=dt.timezone.utc)

#: Запись решения в форме живого писателя 2026-12-02 (значения из артефакта, не
#: придуманы): ход снижает долю одного протокола 40 % → 25 %, подушка кэша не
#: двигается, ставки цели все доказаны.
LIVE_RECORD = {
    "verdict": "HOLD",
    "capital_usd": 100000.0,
    "current_positions": {"compound_v3": 40000.0, "fluid_fusdc": 20000.0,
                          "maple": 20000.0, "yearn_v3": 10000.0},
    "target_positions": {"aave_v3": 15000.0, "compound_v3": 25000.0, "fluid_fusdc": 20000.0,
                         "maple": 20000.0, "yearn_v3": 10000.0},
    "apy_evidenced_pct": {"aave_v3": 3.78, "compound_v3": 2.99, "fluid_fusdc": 6.05,
                          "maple": 5.25, "yearn_v3": 4.76},
    "warnings_count": 0,
    "gates": {"target_fully_evidenced": True, "gain_above_band": False},
    "admissible_trim": {"policy": {"approved": True, "trimmed_by_gate": False}},
    "target_apy_pp": 4.05358,
    "gain_pp": 0.11766,
    "cost_usd": 36.0,
    "payback_days": 111.68,
}


def _record(**over) -> dict:
    out = json.loads(json.dumps(LIVE_RECORD))
    for key, value in over.items():
        out[key] = value
    return out


# ───────────────────────────── «изменится ли риск» ───────────────────────────

class TheRiskShiftAnswersInThreeDirections(unittest.TestCase):
    """Три вердикта — и каждый достижим своей сценой, а не только удобный."""

    def test_the_live_move_lowers_the_risk_and_names_which_axes(self):
        out = ORR.risk_shift(LIVE_RECORD)
        self.assertEqual(out["kind"], "measured", out)
        self.assertEqual(out["verdict"], "down", out)
        self.assertEqual(out["phrase"], "риск ниже")
        self.assertEqual(out["axes"]["concentration_pp"]["before"], 40.0)
        self.assertEqual(out["axes"]["concentration_pp"]["after"], 25.0)
        self.assertIn("доля одного протокола", out["better"])
        self.assertEqual(out["worse"], [])

    def test_a_move_that_concentrates_raises_the_risk(self):
        """Обратная половина: тот же контур на ходе, который КОНЦЕНТРИРУЕТ."""
        rec = _record(target_positions={"compound_v3": 70000.0, "maple": 20000.0})
        rec["apy_evidenced_pct"] = dict(LIVE_RECORD["apy_evidenced_pct"])
        out = ORR.risk_shift(rec)
        self.assertEqual(out["verdict"], "up", out)
        self.assertEqual(out["phrase"], "риск выше")
        self.assertIn("доля одного протокола", out["worse"])

    def test_an_identical_allocation_is_an_answer_not_silence(self):
        """«Риск не меняется» — ИЗМЕРЕНО И РАВНО НУЛЮ, а не «нечего сказать» (инв. #17)."""
        rec = _record(target_positions=dict(LIVE_RECORD["current_positions"]))
        out = ORR.risk_shift(rec)
        self.assertEqual(out["kind"], "measured", out)
        self.assertEqual(out["verdict"], "same", out)
        self.assertEqual(out["phrase"], "риск не меняется")
        self.assertEqual((out["worse"], out["better"]), ([], []))
        self.assertIn("ни одна объявленная ось не двинулась", out["reason"])

    def test_a_single_worsening_axis_outweighs_every_improvement(self):
        """Вердикт МОНОТОНЕН и ошибается в сторону оклика: весов осей владелец не
        называл, и «в среднем лучше» было бы предпочтением автора, а не мерой."""
        # доля одного протокола падает (лучше), но кэш уходит в ноль (хуже)
        rec = _record(target_positions={"a": 25000.0, "b": 25000.0, "c": 25000.0, "d": 25000.0},
                      apy_evidenced_pct={"a": 1.0, "b": 1.0, "c": 1.0, "d": 1.0,
                                         **LIVE_RECORD["apy_evidenced_pct"]})
        out = ORR.risk_shift(rec)
        self.assertEqual(out["verdict"], "up", out)
        self.assertIn("подушка кэша", out["worse"], out)
        self.assertIn("доля одного протокола", out["better"], out)


class TheAxisSignIsLoadBearing(unittest.TestCase):

    def test_cash_buffer_axis_has_the_opposite_sign(self):
        """Рост подушки кэша означает ПАДЕНИЕ риска, и это объявлено в ``RISK_AXES``.

        Сцена двигает ТОЛЬКО кэш: доля одного протокола, разброс и доказанность
        остаются равными, поэтому вердикт получается РОВНО знаком этой оси. Потеряй
        знак — и «кэша стало больше» читалось бы как рост риска.
        """
        # «после» — ровно те же доли, но суммарно развёрнуто МЕНЬШЕ: кэша больше
        rec = _record(target_positions={"compound_v3": 20000.0, "fluid_fusdc": 10000.0,
                                        "maple": 10000.0, "yearn_v3": 5000.0})
        out = ORR.risk_shift(rec)
        self.assertEqual(out["axes"]["cash_buffer_pp"]["before"], 10.0)
        self.assertEqual(out["axes"]["cash_buffer_pp"]["after"], 55.0)
        self.assertIs(out["axes"]["cash_buffer_pp"]["worse"], False)
        self.assertIn("подушка кэша", out["better"], out)
        self.assertEqual(out["verdict"], "down", out)
        # и обратная половина: кэш УМЕНЬШИЛСЯ ⇒ та же ось ХУЖЕ
        rec2 = _record(target_positions={"compound_v3": 40000.0, "fluid_fusdc": 20000.0,
                                         "maple": 20000.0, "yearn_v3": 20000.0})
        out2 = ORR.risk_shift(rec2)
        self.assertIs(out2["axes"]["cash_buffer_pp"]["worse"], True)
        self.assertIn("подушка кэша", out2["worse"], out2)

    def test_every_declared_axis_can_move_the_verdict(self):
        """У КАЖДОЙ объявленной оси есть сцена, в которой она ОДНА решает вердикт.

        Без этого ось могла бы стоять в ``RISK_AXES`` и не участвовать ни в одном
        ответе — объявление без читателя (та же форма, что «модуль есть, зовущего нет»).
        """
        movers = {
            "concentration_pp": _record(
                target_positions={"compound_v3": 45000.0, "fluid_fusdc": 20000.0,
                                  "maple": 20000.0, "yearn_v3": 5000.0}),
            "cash_buffer_pp": _record(
                target_positions={"compound_v3": 40000.0, "fluid_fusdc": 20000.0,
                                  "maple": 20000.0, "yearn_v3": 20000.0}),
            "spread_hhi": _record(
                target_positions={"compound_v3": 40000.0, "fluid_fusdc": 30000.0,
                                  "maple": 10000.0, "yearn_v3": 10000.0}),
            "unevidenced_legs": _record(
                target_positions={"compound_v3": 40000.0, "fluid_fusdc": 20000.0,
                                  "maple": 20000.0, "unknown_pool": 10000.0}),
        }
        self.assertEqual(sorted(movers), sorted(k for k, _w, _s in ORR.RISK_AXES),
                         "у объявленной оси нет сцены — объявление без читателя")
        for axis, rec in movers.items():
            with self.subTest(axis=axis):
                out = ORR.risk_shift(rec)
                self.assertEqual(out["kind"], "measured", (axis, out))
                self.assertIs(out["axes"][axis]["worse"], True, (axis, out["axes"][axis]))
                self.assertEqual(out["verdict"], "up", (axis, out))


class TheRiskShiftRefusesInsteadOfGuessing(unittest.TestCase):
    """Три исхода различимы, и причина НАЗЫВАЕТСЯ (инв. #17)."""

    def test_no_capital_is_unmeasured_with_a_named_reason(self):
        out = ORR.risk_shift(_record(capital_usd=0.0))
        self.assertEqual(out["kind"], "unmeasured", out)
        self.assertIsNone(out["phrase"])
        self.assertIn("делить не на что", out["reason"])

    def test_a_missing_half_of_the_comparison_names_which_half(self):
        out = ORR.risk_shift(_record(target_positions=None))
        self.assertEqual(out["kind"], "unmeasured", out)
        self.assertIn("«после»", out["reason"])
        self.assertIn("прочитано", out["reason"])   # вторая половина НАЗВАНА прочитанной

    def test_no_evidenced_rates_is_unmeasured_not_a_calm_zero(self):
        """«Ноль недоказанных ног» без перечня доказанных ставок было бы выдумкой в
        сторону спокойствия — поэтому это НЕ ИЗМЕРЕНО."""
        rec = _record()
        del rec["apy_evidenced_pct"]
        out = ORR.risk_shift(rec)
        self.assertEqual(out["kind"], "unmeasured", out)
        self.assertIn("выдумкой в сторону спокойствия", out["reason"])

    def test_a_non_dict_record_is_unmeasured(self):
        for bad in (None, "запись", 7, []):
            with self.subTest(bad=bad):
                out = ORR.risk_shift(bad)
                self.assertEqual(out["kind"], "unmeasured", (bad, out))

    def test_the_axes_outside_the_measure_are_named_on_every_outcome(self):
        """Чего мера НЕ видит — названо ПОИМЁННО и на измеренном исходе, и на
        неизмеренном: вердикт этого модуля есть ответ об объявленных осях, а не о
        риске целиком, и нулём остальное не считается."""
        for rec in (LIVE_RECORD, _record(capital_usd=None)):
            with self.subTest(kind=ORR.risk_shift(rec)["kind"]):
                out = ORR.risk_shift(rec)
                self.assertEqual(tuple(out["not_measured"]), ORR.NOT_MEASURED_AXES)
                self.assertTrue(all(name.strip() for name in out["not_measured"]))


# ───────────────────────────── «нужна ли моя реакция» ────────────────────────

class TheReactionFlagNamesEveryTrigger(unittest.TestCase):

    def test_a_clean_record_needs_no_reaction(self):
        risk = ORR.risk_shift(LIVE_RECORD)
        out = ORR.reaction_needed(LIVE_RECORD, risk=risk)
        self.assertEqual(out["kind"], "measured", out)
        self.assertIs(out["needed"], False)
        self.assertEqual(out["phrase"], "реакция не нужна")
        self.assertEqual(out["triggers"], [])
        self.assertEqual(out["unmeasured_triggers"], [], out)

    def test_every_declared_trigger_has_a_scene_that_fires_it(self):
        """У КАЖДОГО повода из замкнутого перечня есть своя сцена — иначе повод стоял
        бы в ``REACTION_TRIGGERS`` и не срабатывал ни в одном ответе."""
        risk_up = ORR.risk_shift(_record(
            target_positions={"compound_v3": 70000.0, "maple": 20000.0}))
        scenes = {
            "policy_refused": (_record(
                admissible_trim={"policy": {"approved": False, "trimmed_by_gate": False}}), None),
            "trimmed_by_gate": (_record(
                admissible_trim={"policy": {"approved": True, "trimmed_by_gate": True}}), None),
            # РОВНО ОДНО предупреждение: сцена обязана отличаться от мутанта по ТОЙ оси,
            # которую он двигает. На `warnings_count=2` мутация порога `> 0` → `> 1`
            # ВЫЖИЛА (мутационный прогон #1324, мутация 09) — повод срабатывал в обеих
            # версиях, и сцена о пороге не говорила ничего.
            "warnings": (_record(warnings_count=1), None),
            "verdict_is_a_move": (_record(verdict="ACT"), None),
            "target_not_fully_evidenced": (_record(
                gates={"target_fully_evidenced": False}), None),
            "risk_goes_up": (LIVE_RECORD, risk_up),
        }
        self.assertEqual(sorted(scenes), sorted(k for k, _w in ORR.REACTION_TRIGGERS),
                         "у объявленного повода нет сцены — объявление без читателя")
        for trigger, (rec, risk) in scenes.items():
            with self.subTest(trigger=trigger):
                out = ORR.reaction_needed(rec, risk=risk or ORR.risk_shift(rec))
                self.assertEqual(out["kind"], "measured", (trigger, out))
                self.assertIs(out["needed"], True, (trigger, out))
                self.assertEqual(out["phrase"], "нужна твоя реакция")
                self.assertIn(trigger, out["triggers"], (trigger, out))
                self.assertIn(dict(ORR.REACTION_TRIGGERS)[trigger], out["reason"])

    def test_an_unmeasurable_trigger_is_named_beside_the_answer(self):
        """Повод, которого в записи нет, НАЗЫВАЕТСЯ рядом с ответом, а не читается как
        «нет повода»: ответ остаётся (другие поводы измерены), но умолчания нет."""
        rec = _record()
        del rec["warnings_count"]
        out = ORR.reaction_needed(rec, risk=ORR.risk_shift(rec))
        self.assertEqual(out["kind"], "measured", out)
        self.assertIs(out["needed"], False)
        self.assertIn("warnings", out["unmeasured_triggers"], out)
        self.assertIn("НЕ ИЗМЕРЕНЫ поводы", out["reason"])

    def test_risk_not_passed_in_is_an_unmeasured_trigger_not_a_quiet_no(self):
        out = ORR.reaction_needed(LIVE_RECORD)
        self.assertIn("risk_goes_up", out["unmeasured_triggers"], out)
        self.assertEqual(out["kind"], "measured", out)

    def test_all_triggers_unmeasurable_gives_no_answer_at_all(self):
        out = ORR.reaction_needed({})
        self.assertEqual(out["kind"], "unmeasured", out)
        self.assertIsNone(out["needed"])
        self.assertIsNone(out["phrase"])
        self.assertEqual(len(out["unmeasured_triggers"]), len(ORR.REACTION_TRIGGERS))

    def test_a_non_dict_record_is_unmeasured(self):
        self.assertEqual(ORR.reaction_needed(None)["kind"], "unmeasured")


class TheRiskIsMeasuredOnceAndPassedIn(unittest.TestCase):

    def test_owner_outputs_calls_the_risk_door_exactly_once(self):
        """Одно значение, посчитанное ДВАЖДЫ, расходится молча — поэтому ``owner_outputs``
        считает риск ОДИН раз и подаёт его второй двери ВХОДОМ."""
        with mock.patch.object(ORR, "risk_shift", wraps=ORR.risk_shift) as spy:
            doc = ORR.owner_outputs(LIVE_RECORD)
        self.assertEqual(spy.call_count, 1, "мера риска посчитана не один раз")
        self.assertEqual(doc["reaction"]["unmeasured_triggers"], [],
                         "повод о риске остался неизмеренным — значит вход не дошёл")


# ───────────────────────────── проводка на экран ─────────────────────────────

def _scene(tmp: Path, *, record: "dict | None" = None, ledger: bool = True) -> Path:
    """Одноразовый ``data/`` с лентой решений. Живое ``data/`` не трогается ничем."""
    ddir = tmp / "data"
    ddir.mkdir(parents=True, exist_ok=True)
    (ddir / "system_health.json").write_text(
        json.dumps({"overall_status": "OK", "checks": {}}), encoding="utf-8")
    if ledger:
        rec = LIVE_RECORD if record is None else record
        (ddir / "allocation_rationale_history.jsonl").write_text(
            json.dumps(rec, ensure_ascii=False) + "\n", encoding="utf-8")
    return ddir


class TheTwoOutputsReachTheMainScreen(unittest.TestCase):

    def test_both_phrases_are_printed_by_the_real_assembler(self):
        with tempfile.TemporaryDirectory() as td:
            ddir = _scene(Path(td))
            keys = daily._owner_risk_and_reaction_keys(ddir)
            head = daily.build_headline_message(dict(keys), ddir)
        self.assertEqual(keys[daily.OWNER_RISK_KEY], "риск ниже", keys)
        self.assertEqual(keys[daily.OWNER_REACTION_KEY], "реакция не нужна", keys)
        self.assertIn("После хода: риск ниже", head)
        self.assertIn("Решение дня: реакция не нужна", head)

    def test_the_same_scene_WITHOUT_the_producer_keys_says_not_measured(self):
        """Обратная половина: ``data`` без ключей ⇒ на экране СЛОВО «не измерено», а не
        молчание и не пропуск пункта (инв. #17)."""
        with tempfile.TemporaryDirectory() as td:
            head = daily.build_headline_message({}, _scene(Path(td)))
        self.assertIn(f"После хода: {daily._UNMEASURED}", head)
        self.assertIn(f"Решение дня: {daily._UNMEASURED}", head)
        self.assertNotIn("риск ниже", head)
        self.assertNotIn("реакция не нужна", head)

    def test_the_assembler_itself_puts_both_keys_into_data(self):
        """Производителя зовёт САМ сборщик отчёта, и его носитель — ключ ``data``.

        Дыру нашла мутация 23 прогона #1324: `data.update(…)` заменён на `data.update({})`
        и ВЫЖИЛ — батарея звала помощника напрямую, а «сборщик его позвал» не проверяла
        НИКАК. Прибор §36 читает ровно `data`, поэтому без этой сцены пропажа зова делала
        бы два вывода `absent` молча.
        """
        with tempfile.TemporaryDirectory() as td:
            ddir = _scene(Path(td))
            _details, data = daily.build_digest_message(
                data_dir=ddir, now=SCENE_NOW, drain=False)
        self.assertEqual(data.get(daily.OWNER_RISK_KEY), "риск ниже", data.get(daily.OWNER_RISK_WHY_KEY))
        self.assertEqual(data.get(daily.OWNER_REACTION_KEY), "реакция не нужна")
        # и обратная половина: без ленты решений ключи ЕСТЬ, а значений нет (инв. #17)
        with tempfile.TemporaryDirectory() as td:
            _details, data = daily.build_digest_message(
                data_dir=_scene(Path(td), ledger=False), now=SCENE_NOW, drain=False)
        self.assertIn(daily.OWNER_RISK_KEY, data)
        self.assertIsNone(data[daily.OWNER_RISK_KEY])

    def test_no_ledger_is_unmeasured_with_a_named_reason_in_data(self):
        with tempfile.TemporaryDirectory() as td:
            keys = daily._owner_risk_and_reaction_keys(_scene(Path(td), ledger=False))
        self.assertIsNone(keys[daily.OWNER_RISK_KEY])
        self.assertIsNone(keys[daily.OWNER_REACTION_KEY])
        self.assertIn("сравнивать нечего", str(keys[daily.OWNER_RISK_WHY_KEY]))

    def test_a_refusing_producer_never_breaks_the_report(self):
        """Отчёт не вправе падать от чужого отказа: фразы ``None``, причина НАЗВАНА."""
        with tempfile.TemporaryDirectory() as td:
            ddir = _scene(Path(td))
            with mock.patch.object(ORR, "owner_outputs",
                                   side_effect=RuntimeError("сцена порвала производителя")):
                keys = daily._owner_risk_and_reaction_keys(ddir)
                head = daily.build_headline_message(dict(keys), ddir)
        self.assertIsNone(keys[daily.OWNER_RISK_KEY])
        self.assertIn("производитель §36 отказал", str(keys[daily.OWNER_RISK_WHY_KEY]))
        self.assertIn("После хода", head)

    def test_both_phrases_pass_the_owner_words_door(self):
        """§36 запретил латиницу вне словаря владельца на основном экране: ни одна фраза
        производителя не обязана проходить через замену-заглушку."""
        for phrase in ORR.RISK_PHRASES + ORR.REACTION_PHRASES:
            with self.subTest(phrase=phrase):
                shown, rest, why = owner_words.for_owner_screen(phrase)
                self.assertEqual(shown, phrase, (rest, why))

    def test_the_label_is_declared_at_the_writer_and_moves_the_printed_line(self):
        """Ярлык объявлен ОДИН раз, у двери; подмени его — изменится НАПЕЧАТАННАЯ строка."""
        patched = tuple((name, "ЯРЛЫК-СЦЕНЫ" if name == "Изменится ли риск" else label)
                        for name, label in owner_words.SCREEN_LABELS)
        with tempfile.TemporaryDirectory() as td:
            ddir = _scene(Path(td))
            keys = daily._owner_risk_and_reaction_keys(ddir)
            with mock.patch.object(owner_words, "SCREEN_LABELS", patched):
                head = daily.build_headline_message(dict(keys), ddir)
        self.assertIn("ЯРЛЫК-СЦЕНЫ: риск ниже", head)
        self.assertNotIn("После хода: риск ниже", head)

    def test_the_headline_still_fits_its_budget_with_both_new_lines(self):
        with tempfile.TemporaryDirectory() as td:
            ddir = _scene(Path(td))
            keys = daily._owner_risk_and_reaction_keys(ddir)
            head = daily.build_headline_message(dict(keys), ddir)
        self.assertLessEqual(len(head), daily.HEADLINE_MAX_CHARS)
        self.assertIn("Решение дня", head, "строка вывода снята усечением — бюджета не хватает")


class TheQueueCounterIsNotAnAnswerAboutTheDecision(unittest.TestCase):

    def test_the_narrowed_dictionary_is_load_bearing(self):
        """Прежний словарь содержал «Ждут тебя» — счётчик ОЧЕРЕДИ. Сцена показывает в
        ОБЕ стороны, что сужение (инв. #16) несущее, а не косметика: на экране, где
        стои́т только счётчик, узкий словарь отвечает «не доходит», широкий — «доходит».
        """
        main = "🧑‍⚖️ Ждут тебя: карточек 20\n📄 Подробности — следующим сообщением."
        spec = OUC.OUTPUT_SPEC["Нужна ли моя реакция"]
        narrow = OUC._reach(dict(spec, phrases=ORR.REACTION_PHRASES), None, main)
        wide = OUC._reach(dict(spec, phrases=("Ждут тебя",) + ORR.REACTION_PHRASES), None, main)
        self.assertIs(narrow["reach"], False, narrow)
        self.assertIs(wide["reach"], True, wide)

    def test_the_carrier_key_is_the_one_the_writer_declares(self):
        """Прибор читает ТОТ ЖЕ ключ ``data``, которым писатель отчёта его кладёт.

        Без этой сверки «носитель» и «писатель» — два объявления одного имени, и
        разойдись они, прибор отвечал бы `produced` о ЧУЖОМ значении: у соседних ключей
        (`…_why`) значение тоже непустое, фраза на экране тоже стои́т, и вердикт остался
        бы зелёным на неверном носителе.
        """
        self.assertEqual(OUC.OUTPUT_SPEC["Изменится ли риск"]["data_key"],
                         daily.OWNER_RISK_KEY)
        self.assertEqual(OUC.OUTPUT_SPEC["Нужна ли моя реакция"]["data_key"],
                         daily.OWNER_REACTION_KEY)

    def test_the_census_imports_the_dictionary_and_keeps_no_copy(self):
        """Словарь ввезён у производителя: разойдись две копии — прибор молча перестал
        бы видеть фразу, которую экран печатает."""
        self.assertIs(OUC.REACTION_PHRASES, ORR.REACTION_PHRASES)
        self.assertIs(OUC.RISK_PHRASES, ORR.RISK_PHRASES)
        self.assertNotIn("Ждут тебя", OUC.REACTION_PHRASES)


class TheCensusSeesBothOutputsProduced(unittest.TestCase):
    """ИСХОД прибора §36 на одноразовой сцене — в обе стороны."""

    def _doc(self, ddir: Path, card: Path) -> dict:
        def reader(data_dir, now):
            keys = daily._owner_risk_and_reaction_keys(ddir)
            head = daily.build_headline_message(dict(keys), ddir)
            data = dict(keys)
            data["apy_today_pct"] = 3.8286
            return head, "📊 подробности", data, None
        return OUC.run(root=str(ddir.parent), data_dir=str(ddir), card_path=str(card),
                       write=False, now=SCENE_NOW, reader=reader, page_keys=[])

    def test_the_two_outputs_are_produced_and_reach_or_are_named_absent(self):
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            ddir = _scene(tmp)
            card = tmp / "card.md"
            card.write_text("нет раздела §36", encoding="utf-8")
            doc = self._doc(ddir, card)
            rows = doc["outputs"]["outputs"]
            for name in ("Изменится ли риск", "Нужна ли моя реакция"):
                with self.subTest(name=name):
                    self.assertEqual(rows[name]["kind"], "produced", (name, rows[name]))
                    self.assertIs(rows[name]["main_reach"], True, (name, rows[name]))
            self.assertNotIn("output_absent:Изменится ли риск",
                             {f["code"] for f in doc["findings"]})

            # обратная половина: ярлыка нет ⇒ строка не печатается ⇒ ИЗМЕРЕННОЕ «не доходит»
            narrow = tuple(p for p in owner_words.SCREEN_LABELS
                           if p[0] not in ("Изменится ли риск", "Нужна ли моя реакция"))
            with mock.patch.object(owner_words, "SCREEN_LABELS", narrow):
                doc2 = self._doc(ddir, card)
            rows2 = doc2["outputs"]["outputs"]
            for name in ("Изменится ли риск", "Нужна ли моя реакция"):
                with self.subTest(name=name, half="без строки"):
                    self.assertEqual(rows2[name]["kind"], "produced", (name, rows2[name]))
                    self.assertIs(rows2[name]["main_reach"], False, (name, rows2[name]))
            self.assertIn("output_not_on_main_screen:Изменится ли риск",
                          {f["code"] for f in doc2["findings"]})


if __name__ == "__main__":  # pragma: no cover
    unittest.main()

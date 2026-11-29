#!/usr/bin/env python3
"""Батарея прибора разбора блокировок RiskPolicy (ADR-1139, критерий §50 CIO).

Каждая проверка — РАЗЛИЧИТЕЛЬ: сцена рвёт РОВНО одно звено и требует СВОЮ
причину, запрещая чужую (`assertNotIn`). Форма дыры названа заранее уроком
#1202/#1217/#1285: мутация без различающей сцены выживает, потому что сцена
отвечает одинаково и на верный код, и на мутанта.

Все даты здесь — ВХОДЫ сцены и сам ПРЕДМЕТ разбора (день приказа сверяется с
датами записей журнала). Ни одна сцена не судит о СРОКЕ и не читает стенных
часов, поэтому литеральная дата тут не фитиль, а материал.

# FROZEN-DATE-OK: дата — сам ПРЕДМЕТ сцены (день приказа владельца и даты
# записей журнала сверяются между собой); свежести не судит ни одна проверка,
# стенные часы не читаются нигде, поэтому сдвиг календаря вердикт не меняет.
"""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from spa_core.analytics import risk_block_breakdown_census as rbc  # noqa: E402
from spa_core.monitoring import card_acceptance as ca  # noqa: E402

PROBE_NAME = "day65_risk_blocks_are_broken_down"

#: Карточка приказа в сцене несёт РОВНО те две строки владельца, из которых
#: прибор читает притязание. Остальной приказ сцене не нужен: предмет — разбор
#: притязания, а не вес карточки.
CARD = """# TASK — Portfolio CIO

SPA Daily Report — Day 65 (2026-08-13)

Portfolio: $100,867
Cycle: last status blocked_by_policy
Risk gate: 9 block event(s) today
"""

#: Исходник канона в сцене — минимальный `RiskConfig`, который разбирает
#: ЕДИНСТВЕННАЯ дверь ADR-1138. Значение предела — ВХОД сцены: именно им
#: проверяется, что прибор читает канон НАЗВАННОГО дерева, а не процесса.
POLICY_SRC = '''"""сцена: канон политики"""
from dataclasses import dataclass


@dataclass
class RiskConfig:
    version: str = "v1.0"
    max_single_chain_allocation: float = {limit!r}
'''


def _event(ts, date, *, after=95.0, limit=90.0, proto="morpho_steakhouse",
           target=None, held=None, violations=None):
    return {
        "ts": ts, "date": date, "source": "cycle_runner",
        "policy_version": "v1.0",
        "violations": ([f"{proto}: Chain concentration on ethereum after trade "
                        f"{after}% exceeds single-chain limit {limit}%"]
                       if violations is None else violations),
        "warnings": [],
        "blocked_target_usd": {"aave_v3": 10000.0, "pendle": 30000.0}
        if target is None else target,
        "held_positions_usd": {"aave_v3": 30000.0, "pendle": 10000.0}
        if held is None else held,
        "capital_usd": 100000.0,
    }


#: Серия ставок сцены: получатель доходнее источника ⇒ ход УЛУЧШАЛ доходность.
SERIES = {"series": {"aave_v3": [["2026-08-19", 2.7]],
                     "pendle": [["2026-08-19", 8.0]]}}


class Scene:
    """Одноразовое дерево замера: карточка · канон · каталог данных."""

    def __init__(self, tmp: Path, *, card=CARD, limit=0.9, events=None,
                 series=SERIES, policy=True, artifact="list"):
        self.root = tmp / "tree"
        (self.root / "nimbalyst-local" / "tracker").mkdir(parents=True)
        (self.root / rbc.ORDER_CARD_REL).write_text(card, encoding="utf-8")
        if policy:
            (self.root / "spa_core" / "risk").mkdir(parents=True)
            (self.root / rbc.POLICY_REL).write_text(
                POLICY_SRC.format(limit=limit), encoding="utf-8")
        (self.root / "docs").mkdir(parents=True, exist_ok=True)
        self.data = tmp / "data"
        self.data.mkdir()
        if events is None:
            events = [_event("2026-08-19T21:42:45+00:00", "2026-08-19")]
        payload = events if artifact == "list" else artifact
        (self.data / rbc.ARTIFACT_REL).write_text(
            json.dumps(payload), encoding="utf-8")
        if series is not None:
            (self.data / rbc.APY_SERIES_REL).write_text(
                json.dumps(series), encoding="utf-8")

    def census(self):
        return rbc.census(str(self.root), data_dir=str(self.data))

    def emit(self):
        report = self.census()
        (self.root / rbc.DELIVERABLE_REL).write_text(
            rbc.emit(report), encoding="utf-8")
        return self.census()

    def deliverable(self, text):
        (self.root / rbc.DELIVERABLE_REL).write_text(text, encoding="utf-8")
        return self.census()

    def axis(self, name, report=None):
        report = report or self.census()
        for axis in report["axes"]:
            if axis["axis"] == name:
                return axis
        raise AssertionError(f"оси {name!r} в отчёте нет: "
                            f"{[a['axis'] for a in report['axes']]}")


class CensusTests(unittest.TestCase):

    def setUp(self):
        import tempfile
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.addCleanup(self._tmp.cleanup)

    # ── Ось 1: притязание приказа ───────────────────────────────────────────

    def test_claim_comes_from_the_owners_own_words(self):
        """День и число — из карточки, а не из литерала прибора."""
        claim = Scene(self.tmp).axis("притязание приказа")
        self.assertEqual(claim["state"], "measured")
        self.assertEqual(claim["day"], "2026-08-13")
        self.assertEqual(claim["day_label"], "Day 65")
        self.assertEqual(claim["count"], 9)

    def test_claim_follows_the_card_and_is_not_pinned_in_the_prober(self):
        """ОБРАТНАЯ половина: другая карточка ⇒ другой день и другое число.

        Без этой половины литерал в приборе прошёл бы проверку выше.
        """
        card = CARD.replace("Day 65 (2026-08-13)", "Day 70 (2026-08-18)") \
                   .replace("9 block event(s)", "4 block event(s)")
        claim = Scene(self.tmp, card=card).axis("притязание приказа")
        self.assertEqual((claim["day"], claim["count"]), ("2026-08-18", 4))

    def test_card_without_the_day_line_is_unmeasured_naming_the_day(self):
        card = CARD.replace("SPA Daily Report — Day 65 (2026-08-13)", "")
        report = Scene(self.tmp, card=card).census()
        claim = self.axis_of(report, "притязание приказа")
        self.assertEqual(claim["state"], "unmeasured")
        self.assertIn("день приказа взять неоткуда", claim["reason"])
        self.assertNotIn("число блокировок взять неоткуда", claim["reason"])
        self.assertEqual(rbc.verdict_code(report), 2)

    def test_card_without_the_count_line_is_unmeasured_naming_the_count(self):
        card = CARD.replace("Risk gate: 9 block event(s) today", "")
        claim = Scene(self.tmp, card=card).axis("притязание приказа")
        self.assertEqual(claim["state"], "unmeasured")
        self.assertIn("число блокировок взять неоткуда", claim["reason"])
        self.assertNotIn("день приказа взять неоткуда", claim["reason"])

    def test_missing_card_is_refused_and_not_guessed(self):
        scene = Scene(self.tmp)
        (scene.root / rbc.ORDER_CARD_REL).unlink()
        with self.assertRaises(rbc.Unmeasured) as caught:
            scene.census()
        self.assertIn("карточки приказа нет", str(caught.exception))

    # ── Ось 2: популяция ────────────────────────────────────────────────────

    def test_order_day_absent_is_named_lost_with_the_earliest_record(self):
        axis = Scene(self.tmp).axis("популяция")
        self.assertEqual(axis["state"], "order_day_lost")
        self.assertIn("2026-08-13", axis["reason"])
        self.assertIn("2026-08-19", axis["reason"])
        self.assertIn("кольцевой буфер", axis["reason"])

    def test_order_day_present_is_a_different_state(self):
        """ОБРАТНАЯ половина оси: день приказа в журнале ЕСТЬ.

        Мерка, отвечающая «утрачен» всегда, судила бы НАЛИЧИЕ ЖУРНАЛА, а не
        наличие дня.
        """
        axis = Scene(self.tmp, events=[
            _event("2026-08-13T10:00:00+00:00", "2026-08-13")]).axis("популяция")
        self.assertEqual(axis["state"], "order_day_present")
        self.assertEqual(axis["order_day_events"], 1)

    def test_empty_log_is_unmeasured_not_day_lost(self):
        """Ноль записей ≠ «день утрачен»: сверять было не с чем вовсе."""
        axis = Scene(self.tmp, events=[]).axis("популяция")
        self.assertEqual(axis["state"], "unmeasured")
        self.assertIn("ни одной записи", axis["reason"])
        self.assertNotIn("кольцевой буфер", axis["reason"])

    def test_log_that_is_not_a_list_is_unmeasured(self):
        axis = Scene(self.tmp, artifact={"blocks": []}).axis("популяция")
        self.assertEqual(axis["state"], "unmeasured")
        self.assertIn("не список", axis["reason"])

    def test_absent_log_is_refused_and_is_not_no_blocks(self):
        scene = Scene(self.tmp)
        (scene.data / rbc.ARTIFACT_REL).unlink()
        with self.assertRaises(rbc.Unmeasured) as caught:
            scene.census()
        self.assertIn("НЕ «блокировок не было»", str(caught.exception))

    # ── Ось 3: девять полей владельца ───────────────────────────────────────

    def test_nine_owner_fields_are_the_subject_and_none_is_dropped(self):
        self.assertEqual(len(rbc.OWNER_FIELDS), 9)
        axis = Scene(self.tmp).axis("поля владельца")
        self.assertEqual(sorted(axis["fields"]), sorted(rbc.OWNER_FIELDS))

    def test_move_is_derived_from_the_two_recorded_dictionaries(self):
        row = Scene(self.tmp).census()["rows"][0]["fields"]
        self.assertEqual(row["source"]["value"], ["aave_v3"])
        self.assertEqual(row["destination"]["value"], ["pendle"])
        self.assertEqual(row["amount"]["value"], 20000.0)
        self.assertEqual(row["timestamp"]["state"], "recorded")
        self.assertEqual(row["source"]["state"], "derived")

    def test_a_record_without_a_move_marks_four_fields_unobservable(self):
        """ОБРАТНАЯ половина: предложение равно held ⇒ ход в записи не выражен."""
        same = {"aave_v3": 20000.0}
        row = Scene(self.tmp, events=[
            _event("2026-08-19T01:00:00+00:00", "2026-08-19",
                   target=same, held=same)]).census()["rows"][0]["fields"]
        for name in ("proposed action", "source", "destination", "amount"):
            self.assertEqual(row[name]["state"], "unobservable", name)
            self.assertIn("ход в записи не выражен", row[name]["reason"])

    def test_violation_is_parsed_by_form_not_by_substring(self):
        """Текст, несущий подстроку предела, но не форму, — НЕ разобранное правило."""
        row = Scene(self.tmp, events=[_event(
            "2026-08-19T02:00:00+00:00", "2026-08-19",
            violations=["approaching single-chain limit 90.0%"],
        )]).census()["rows"][0]["fields"]
        self.assertEqual(row["rule that blocked"]["state"], "unobservable")
        self.assertIn("не разобрано", row["rule that blocked"]["reason"])
        self.assertEqual(row["reason"]["state"], "recorded")

    def test_a_record_without_violations_cannot_name_a_rule(self):
        row = Scene(self.tmp, events=[_event(
            "2026-08-19T03:00:00+00:00", "2026-08-19", violations=[],
        )]).census()["rows"][0]["fields"]
        self.assertEqual(row["rule that blocked"]["state"], "unobservable")
        self.assertIn("нет ни одного нарушения", row["reason"]["reason"])
        self.assertEqual(row["whether block was correct"]["state"], "unobservable")

    # ── Правота блокировки: три исхода ──────────────────────────────────────

    def test_strict_excess_confirms_the_block(self):
        row = Scene(self.tmp).census()["rows"][0]["fields"]
        self.assertEqual(row["whether block was correct"]["value"]["verdict"],
                         "confirmed")

    def test_equal_to_the_limit_is_not_confirmed_by_the_record(self):
        """Третий исход, а НЕ «блокировка неверна»: запас ниже печатной точности."""
        row = Scene(self.tmp, events=[_event(
            "2026-08-19T04:00:00+00:00", "2026-08-19", after=90.0,
        )]).census()["rows"][0]["fields"]
        cell = row["whether block was correct"]["value"]
        self.assertEqual(cell["verdict"], "not_confirmed_by_record")
        self.assertIn("ниже разрешения печати", cell["rows"][0]["reason"])

    def test_below_the_limit_refutes_the_record(self):
        row = Scene(self.tmp, events=[_event(
            "2026-08-19T05:00:00+00:00", "2026-08-19", after=80.0,
        )]).census()["rows"][0]["fields"]
        self.assertEqual(row["whether block was correct"]["value"]["verdict"],
                         "refuted")

    def test_canon_comes_from_the_named_tree_not_from_the_process(self):
        """Канон читается ИЗ ИСХОДНИКА дерева сцены (класс ADR-1127).

        Сцена объявляет предел 80 %, а запись ссылается на 90 % — если бы прибор
        ввозил `spa_core.risk.policy` по имени, он прочитал бы канон ПРОЦЕССА
        (90 %) и ответил бы `confirmed`, то есть был бы зелен по построению.
        """
        report = Scene(self.tmp, limit=0.8).census()
        self.assertEqual(report["canon"]["value"], 80.0)
        cell = report["rows"][0]["fields"]["whether block was correct"]["value"]
        self.assertEqual(cell["verdict"], "refuted")
        self.assertIn("которой в политике нет", cell["rows"][0]["reason"])

    def test_unreadable_canon_makes_correctness_unobservable_not_correct(self):
        report = Scene(self.tmp, policy=False).census()
        self.assertEqual(report["canon"]["state"], "unmeasured")
        cell = report["rows"][0]["fields"]["whether block was correct"]
        self.assertEqual(cell["state"], "unobservable")
        self.assertIn("сверять правоту блокировки не с чем", cell["reason"])

    # ── Цена блокировки ─────────────────────────────────────────────────────

    def test_economic_consequence_is_derived_from_same_day_rates(self):
        cell = Scene(self.tmp).census()["rows"][0]["fields"]["economic consequence"]
        self.assertEqual(cell["state"], "derived")
        self.assertEqual(cell["value"]["source_apy_pct"], 2.7)
        self.assertEqual(cell["value"]["destination_apy_pct"], 8.0)
        self.assertAlmostEqual(cell["value"]["foregone_usd_per_year"], 1060.0, 2)

    def test_a_missing_rate_names_the_participant_and_refuses_to_interpolate(self):
        series = {"series": {"aave_v3": [["2026-08-18", 2.7]],
                             "pendle": [["2026-08-19", 8.0]]}}
        cell = Scene(self.tmp, series=series).census()[
            "rows"][0]["fields"]["economic consequence"]
        self.assertEqual(cell["state"], "unobservable")
        self.assertIn("aave_v3", cell["reason"])
        self.assertIn("не интерполируются", cell["reason"])

    # ── Ось 5: вердикт владельца ────────────────────────────────────────────

    def test_verdict_counts_improving_and_harmful_blocks_apart(self):
        """Знак разницы ставок различает два рода блокировок, а не один."""
        series = {"series": {"aave_v3": [["2026-08-19", 2.7]],
                             "pendle": [["2026-08-19", 8.0]],
                             "maple": [["2026-08-19", 1.0]]}}
        harmful = _event("2026-08-19T06:00:00+00:00", "2026-08-19",
                         target={"aave_v3": 10000.0, "maple": 30000.0},
                         held={"aave_v3": 30000.0, "maple": 10000.0})
        axis = Scene(self.tmp, series=series, events=[
            _event("2026-08-19T07:00:00+00:00", "2026-08-19"), harmful,
        ]).axis("вердикт о Risk Policy")
        self.assertEqual(axis["yield_improving_blocked"], 1)
        self.assertEqual(axis["yield_harmful_blocked"], 1)

    def test_repeated_attempts_of_one_move_count_as_one_move(self):
        """Сумма по СОБЫТИЯМ ценой портфеля не является, и прибор это различает."""
        axis = Scene(self.tmp, events=[
            _event("2026-08-19T08:00:00+00:00", "2026-08-19"),
            _event("2026-08-19T09:00:00+00:00", "2026-08-19"),
        ]).axis("вердикт о Risk Policy")
        self.assertEqual(axis["events"], 2)
        self.assertEqual(axis["distinct_moves"], 1)

    # ── Ось 4: разбор ───────────────────────────────────────────────────────

    def test_absent_deliverable_is_not_broken_down(self):
        report = Scene(self.tmp).census()
        axis = self.axis_of(report, "разбор")
        self.assertEqual(axis["state"], "absent")
        self.assertIn(rbc.DELIVERABLE_REL, axis["reason"])
        self.assertEqual(rbc.verdict_code(report), 1)

    def test_emitting_the_deliverable_closes_the_criterion(self):
        """ОБРАТНАЯ половина: разбор сгенерирован ⇒ вердикт `broken_down`."""
        report = Scene(self.tmp).emit()
        self.assertEqual(self.axis_of(report, "разбор")["state"], "complete")
        self.assertEqual(rbc.verdict_code(report), 0)

    def test_a_deliverable_that_misses_one_event_is_incomplete(self):
        """Протухший разбор: пришла новая блокировка, документ её не называет."""
        scene = Scene(self.tmp)
        scene.emit()
        fresh = json.loads((scene.data / rbc.ARTIFACT_REL).read_text())
        fresh.append(_event("2026-08-20T10:00:00+00:00", "2026-08-20"))
        (scene.data / rbc.ARTIFACT_REL).write_text(json.dumps(fresh))
        axis = scene.axis("разбор")
        self.assertEqual(axis["state"], "incomplete")
        self.assertEqual(axis["missing_events_total"], 1)
        self.assertIn("не названо событий", axis["reason"])
        self.assertNotIn("не названо полей", axis["reason"])

    def test_a_deliverable_that_misses_one_owner_field_is_incomplete(self):
        scene = Scene(self.tmp)
        text = rbc.emit(scene.census()).replace("economic consequence", "цена")
        axis = self.axis_of(scene.deliverable(text), "разбор")
        self.assertEqual(axis["state"], "incomplete")
        self.assertIn("economic consequence", str(axis["missing_fields"]))
        self.assertNotIn("не названо событий", axis["reason"])

    def test_silent_substitution_of_the_population_is_incomplete(self):
        """Несущая сцена: разбор ДРУГОЙ популяции без объявления подстановки."""
        scene = Scene(self.tmp)
        text = rbc.emit(scene.census()).replace(rbc.SUBSTITUTION_TOKEN, "Популяция")
        axis = self.axis_of(scene.deliverable(text), "разбор")
        self.assertEqual(axis["state"], "incomplete")
        self.assertFalse(axis["declares_substitution"])
        self.assertIn("выдаёт выжившую популяцию за популяцию приказа",
                      axis["reason"])

    def test_the_token_is_required_only_when_the_order_day_is_lost(self):
        """ОБРАТНАЯ половина подстановки: день приказа ЕСТЬ ⇒ токен не нужен.

        Без этой половины правило судило бы НАЛИЧИЕ ТОКЕНА, а не честность
        подстановки, и краснело бы на ВЕРНОМ состоянии.
        """
        scene = Scene(self.tmp, events=[
            _event("2026-08-13T10:00:00+00:00", "2026-08-13")])
        text = rbc.emit(scene.census()).replace(rbc.SUBSTITUTION_TOKEN, "Популяция")
        report = scene.deliverable(text)
        axis = self.axis_of(report, "разбор")
        self.assertEqual(axis["state"], "complete")
        self.assertEqual(rbc.verdict_code(report), 0)

    def test_a_deliverable_without_the_risk_policy_verdict_is_incomplete(self):
        scene = Scene(self.tmp)
        text = rbc.emit(scene.census()).replace(rbc.VERDICT_TOKEN, "Итоги")
        axis = self.axis_of(scene.deliverable(text), "разбор")
        self.assertEqual(axis["state"], "incomplete")
        self.assertFalse(axis["carries_verdict"])
        self.assertIn("вердикта о Risk Policy нет", axis["reason"])

    # ── Шкала вердикта ──────────────────────────────────────────────────────

    def test_unknown_verdict_is_unmeasured_and_not_silence(self):
        self.assertEqual(rbc.verdict_code({"verdict": "что-то новое"}), 2)
        self.assertEqual(rbc.verdict_code({}), 2)
        self.assertEqual(rbc.verdict_code({"verdict": "broken_down"}), 0)
        self.assertEqual(rbc.verdict_code({"verdict": "not_broken_down"}), 1)

    def test_named_tree_that_does_not_exist_is_refused(self):
        with self.assertRaises(rbc.Unmeasured) as caught:
            rbc.census(str(self.tmp / "нет-такого"))
        self.assertIn("НАЗВАННОЕ дерево не читается", str(caught.exception))

    # ── Вспомогательное ─────────────────────────────────────────────────────

    @staticmethod
    def axis_of(report, name):
        for axis in report["axes"]:
            if axis["axis"] == name:
                return axis
        raise AssertionError(f"оси {name!r} в отчёте нет")


class ProbeTests(unittest.TestCase):
    """Проба приёмки: читает ПРИБОР, а не свою копию его логики."""

    def setUp(self):
        import tempfile
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.addCleanup(self._tmp.cleanup)
        self.scene = Scene(self.tmp)

    def _probe(self, **kw):
        return ca.PROBES[PROBE_NAME](repo_root=str(self.scene.root),
                                     data_dir=str(self.scene.data), **kw)

    def test_probe_is_registered_and_declares_the_owner_criterion(self):
        self.assertIn(PROBE_NAME, ca.PROBES)
        # Сводка отдаёт СПИСОК имён на критерий (их может быть несколько), и
        # сверять его со строкой значило бы спорить с формой, а не с привязкой.
        self.assertIn(PROBE_NAME,
                      ca.probes_by_s50_criterion().get(rbc.OWNER_CRITERION) or [])

    def test_probe_carries_the_prober_verdict_in_both_directions(self):
        state, why = self._probe()
        self.assertEqual(state, ca.NOT_SATISFIED)
        self.assertIn("НЕ ПОЛНОСТЬЮ", why)
        self.scene.emit()
        state, why = self._probe()
        self.assertEqual(state, ca.SATISFIED)
        self.assertIn("подстановка популяции объявлена", why)

    def test_probe_passes_both_tree_inputs_to_the_prober(self):
        """Принять вход и не передать прибору = ЛОЖНОЕ объявление входа."""
        seen = {}

        class Stub:
            @staticmethod
            def census(**kw):
                seen.update(kw)
                return {"criterion": rbc.OWNER_CRITERION, "verdict": "broken_down",
                        "axes": [], "owner_fields": list(rbc.OWNER_FIELDS),
                        "data_dir": kw.get("data_dir")}

            @staticmethod
            def verdict_code(doc):
                return 0

        self._with_stub(Stub)
        state, _ = self._probe()
        self.assertEqual(state, ca.SATISFIED)
        self.assertEqual(seen.get("repo_root"), str(self.scene.root))
        self.assertEqual(seen.get("data_dir"), str(self.scene.data))

    def test_probe_refuses_a_prober_that_claims_another_subject(self):
        class Stub:
            @staticmethod
            def census(**kw):
                return {"criterion": "Разобраны чужие блокировки.",
                        "verdict": "broken_down", "axes": []}

            @staticmethod
            def verdict_code(doc):
                return 0

        self._with_stub(Stub)
        state, why = self._probe()
        self.assertEqual(state, ca.UNMEASURED)
        self.assertIn("привязка не сходится", why)

    def test_probe_refuses_a_prober_without_the_verdict_door(self):
        """Дыра покрытия #1217: ни одна сцена не подавала прибор БЕЗ двери."""
        class Stub:
            @staticmethod
            def census(**kw):
                return {}

        self._with_stub(Stub)
        state, why = self._probe()
        self.assertEqual(state, ca.UNMEASURED)
        self.assertIn("verdict_code", why)
        self.assertNotIn("привязка не сходится", why)

    def test_probe_reports_a_crashed_prober_as_unmeasured(self):
        class Stub:
            @staticmethod
            def census(**kw):
                raise RuntimeError("сцена: прибор упал")

            @staticmethod
            def verdict_code(doc):
                return 0

        self._with_stub(Stub)
        state, why = self._probe()
        self.assertEqual(state, ca.UNMEASURED)
        self.assertIn("сцена: прибор упал", why)

    def test_probe_reports_an_unimportable_prober_as_unmeasured(self):
        import unittest.mock as mock
        with mock.patch.object(ca, "RISK_BLOCK_CENSUS_MODULE",
                               "spa_core.analytics.нет_такого_прибора"):
            state, why = self._probe()
        self.assertEqual(state, ca.UNMEASURED)
        self.assertIn("не ввозится", why)

    def test_probe_carries_an_unknown_code_as_unmeasured(self):
        class Stub:
            @staticmethod
            def census(**kw):
                return {"criterion": rbc.OWNER_CRITERION, "verdict": "х",
                        "axes": []}

            @staticmethod
            def verdict_code(doc):
                return 77

        self._with_stub(Stub)
        state, why = self._probe()
        self.assertEqual(state, ca.UNMEASURED)
        self.assertIn("77", why)

    def _with_stub(self, stub):
        import unittest.mock as mock
        patcher = mock.patch.dict(
            sys.modules, {ca.RISK_BLOCK_CENSUS_MODULE: stub})
        patcher.start()
        self.addCleanup(patcher.stop)


if __name__ == "__main__":
    unittest.main()

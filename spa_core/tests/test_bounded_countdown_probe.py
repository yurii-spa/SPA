"""Приёмка прибора «где теряется отсчёт предела `_run_bounded`» (ADR-1017).

Правило батареи: про ЖИВЫЕ сцены здесь утверждается только то, что не зависит от того, как
хозяину повезло с GIL. Предмет замера — занятый вычислением ребёнок — по построению не
детерминирован (ADR-1015 § 4), и тест, требующий от него конкретного исхода, был бы бомбой
того же рода, что литеральный pid (`.claude/rules/deployment.md` § «ЛИЧНОСТЬ ПРОЦЕССА»).
Поэтому исходы утверждаются у СПЯЩИХ сцен (спящий ребёнок GIL не держит), а разбор мест —
на рукотворных отметках, где часов нет вовсе.
"""

import importlib.util
import sys
import threading
import unittest
from pathlib import Path

_REPO = Path(__file__).resolve().parents[2]
_SPEC = importlib.util.spec_from_file_location(
    "bounded_countdown_probe", _REPO / "scripts" / "bounded_countdown_probe.py")
probe = importlib.util.module_from_spec(_SPEC)
sys.modules["bounded_countdown_probe"] = probe
_SPEC.loader.exec_module(probe)

from spa_core.analytics import signal_aggregator  # noqa: E402


def _raw(**kw):
    """Рукотворные отметки: часов нет, поэтому разбор мест проверяем ТОЧНО, а не приблизительно."""
    base = {"t_call": 0.0, "t_start_enter": 0.0, "t_start_exit": 0.1, "t_wait_enter": 0.1,
            "t_flag_read": 0.1, "t_timed_acquire": 0.1, "t_timed_acquire_done": 0.2,
            "t_set_enter": 1.0, "t_set": 1.0, "t_child_enter": 0.0, "t_child_exit": 1.0,
            "t_return": 1.0}
    base.update(kw)
    return base


def _row(raw, *, limit_s=0.001, free_at_ask=False, wait_result=True, outcome="ok"):
    return {"limit_s": limit_s, "free_at_ask": free_at_ask, "wait_result": wait_result,
            "outcome": outcome, "wait_s": 0.1, "timed_acquire_s": 0.1}, raw


class ClassifyRowNamesThePlace(unittest.TestCase):
    """Пять мест и три «не измерено» — каждое со своей сценой, отличающейся РОВНО одним входом."""

    def test_late_in_start_when_start_returns_after_the_child_finished(self):
        row, raw = _row(_raw(t_start_exit=1.5, t_wait_enter=1.5, t_flag_read=1.5,
                             t_timed_acquire=1.5))
        place, reason = probe.classify_row(row, raw)
        self.assertEqual(place, "late_in_start")
        self.assertIn("start()", reason)

    def test_late_before_wait_when_the_call_itself_came_after_the_event(self):
        row, raw = _row(_raw(t_start_exit=0.5, t_wait_enter=1.5, t_flag_read=1.5,
                             t_timed_acquire=1.5))
        place, _ = probe.classify_row(row, raw)
        self.assertEqual(place, "late_before_wait")

    def test_late_flag_read_when_the_flag_was_read_after_the_event(self):
        row, raw = _row(_raw(t_flag_read=1.5, t_timed_acquire=1.6))
        place, _ = probe.classify_row(row, raw)
        self.assertEqual(place, "late_flag_read")

    def test_deadline_never_asked_when_the_waiter_was_already_free(self):
        row, raw = _row(_raw(t_timed_acquire=0.9), free_at_ask=True)
        place, reason = probe.classify_row(row, raw)
        self.assertEqual(place, "deadline_never_asked")
        self.assertIn("СВОБОДЕН", reason)

    def test_primitive_overstays_when_the_waiter_was_held_at_the_ask(self):
        row, raw = _row(_raw(), free_at_ask=False)
        place, reason = probe.classify_row(row, raw)
        self.assertEqual(place, "primitive_overstays")
        self.assertIn("ЗАНЯТ", reason)

    def test_within_limit_when_the_child_finished_inside_the_deadline(self):
        row, raw = _row(_raw(t_set_enter=0.15, t_set=0.15), limit_s=1.0)
        place, _ = probe.classify_row(row, raw)
        self.assertEqual(place, "within_limit")

    def test_missing_stamp_is_a_third_outcome_not_a_place(self):
        raw = _raw()
        del raw["t_set"]
        row, raw = _row(raw)
        place, reason = probe.classify_row(row, raw)
        self.assertIsNone(place)
        self.assertIn("НЕ ИЗМЕРЕНО", reason)

    def test_missing_flag_read_is_a_third_outcome_with_its_own_cause(self):
        raw = _raw()
        del raw["t_flag_read"]
        row, raw = _row(raw)
        place, reason = probe.classify_row(row, raw)
        self.assertIsNone(place)
        self.assertIn("флаг", reason.lower())

    def test_flag_read_inside_the_write_window_is_not_guessed(self):
        # Запись флага НАЧАЛАСЬ, но ещё не видна: утверждать «уже стояло» здесь нельзя.
        row, raw = _row(_raw(t_set_enter=1.0, t_set=1.2, t_flag_read=1.1))
        place, reason = probe.classify_row(row, raw)
        self.assertIsNone(place)
        self.assertIn("окна записи", reason)

    def test_missing_timed_acquire_observation_is_a_third_outcome(self):
        raw = _raw()
        del raw["t_timed_acquire"]
        row, raw = _row(raw, free_at_ask=None)
        place, reason = probe.classify_row(row, raw)
        self.assertIsNone(place)
        self.assertIn("НЕ ИЗМЕРЕНО", reason)


class SeriesVerdictRequiresUnanimity(unittest.TestCase):

    @staticmethod
    def _rows(places, outcome="ok"):
        return [{"outcome": outcome, "place": p, "place_reason": "—"} for p in places]

    def test_unanimous_series_names_its_place(self):
        v = probe.verdict_of_series(self._rows(["primitive_overstays"] * 3))
        self.assertEqual(v["verdict"], "COUNTDOWN_PRIMITIVE_OVERSTAYS")

    def test_every_place_has_its_own_verdict_word(self):
        for place in probe.PLACES:
            with self.subTest(place=place):
                v = probe.verdict_of_series(self._rows([place] * 2))
                self.assertEqual(v["verdict"], probe._PLACE_TO_VERDICT[place])

    def test_mixed_series_is_measured_and_says_so(self):
        v = probe.verdict_of_series(self._rows(["late_in_start", "primitive_overstays"]))
        self.assertEqual(v["verdict"], "COUNTDOWN_LATE_MIXED")
        self.assertIn("НЕ единогласен", v["reason"])

    def test_series_without_a_blind_row_is_unmeasured_not_a_place(self):
        v = probe.verdict_of_series(self._rows(["within_limit"], outcome="timeout"))
        self.assertEqual(v["verdict"], "COUNTDOWN_UNMEASURED")
        self.assertIn("ни одной слепой", v["reason"])

    def test_empty_series_is_unmeasured_not_zero(self):
        v = probe.verdict_of_series([])
        self.assertEqual(v["verdict"], "COUNTDOWN_UNMEASURED")

    def test_a_row_without_a_place_poisons_the_series_loudly(self):
        rows = self._rows(["primitive_overstays"]) + [
            {"outcome": "ok", "place": None, "place_reason": "НЕ ИЗМЕРЕНО: нет отметок"}]
        v = probe.verdict_of_series(rows)
        self.assertEqual(v["verdict"], "COUNTDOWN_UNMEASURED")

    def test_the_declaration_owns_its_own_contract(self):
        # Словарь мест и словарь вердиктов — одна мерка в двух видах; разойдись они, прибор
        # печатал бы вердикт, которого не умеет объяснить ни одна строка.
        self.assertEqual(len(probe.COUNTDOWN_VERDICTS), len(probe.PLACES) + 2)
        self.assertEqual(set(probe._PLACE_TO_VERDICT), set(probe.PLACES))


class CanaryAsksWhetherTheProbePerturbsItsSubject(unittest.TestCase):

    @staticmethod
    def _rows(oks, total):
        return ([{"outcome": "ok"}] * oks) + ([{"outcome": "timeout"}] * (total - oks))

    def test_transparent_when_both_series_see_blindness(self):
        c = probe.canary(self._rows(3, 4), self._rows(2, 4))
        self.assertEqual(c["verdict"], "CANARY_TRANSPARENT")
        self.assertIsNone(c["reason"])

    def test_perturbed_when_only_the_bare_series_sees_it(self):
        c = probe.canary(self._rows(0, 4), self._rows(4, 4))
        self.assertEqual(c["verdict"], "CANARY_PERTURBED")
        self.assertIn("ПЕРЕВЕРНУЛ", c["reason"])

    def test_subject_absent_when_the_bare_series_is_never_blind(self):
        c = probe.canary(self._rows(4, 4), self._rows(0, 4))
        self.assertEqual(c["verdict"], "CANARY_SUBJECT_ABSENT")

    def test_empty_series_is_not_an_answer(self):
        self.assertEqual(probe.canary([], [])["verdict"], "CANARY_SUBJECT_ABSENT")


class ControlsFailLoudlyOnEachBrokenLink(unittest.TestCase):

    def test_limit_honoured_control_holds_on_a_healthy_set(self):
        rows = [{"outcome": "timeout", "wait_result": False}] * 3
        self.assertTrue(probe._control_limit_honoured(rows)["ok"])

    def test_limit_honoured_control_breaks_when_the_limit_stays_silent(self):
        rows = [{"outcome": "ok", "wait_result": True}] * 3
        c = probe._control_limit_honoured(rows)
        self.assertFalse(c["ok"])
        self.assertIn("не показал честный отсчёт", c["reason"])

    def test_limit_honoured_control_breaks_on_an_empty_set(self):
        self.assertFalse(probe._control_limit_honoured([])["ok"])

    def test_legal_ok_control_holds_and_breaks(self):
        good = [{"outcome": "ok", "place": "within_limit"}] * 2
        bad = [{"outcome": "ok", "place": "primitive_overstays"}] * 2
        self.assertTrue(probe._control_legal_ok(good)["ok"])
        self.assertFalse(probe._control_legal_ok(bad)["ok"])
        self.assertFalse(probe._control_legal_ok([])["ok"])

    def test_primitive_quiet_control_holds_and_breaks(self):
        good = [{"place": "honoured"}] * 2
        bad = [{"place": "overstay"}] * 2
        self.assertTrue(probe._control_primitive_quiet(good)["ok"])
        self.assertFalse(probe._control_primitive_quiet(bad)["ok"])
        self.assertFalse(probe._control_primitive_quiet([])["ok"])


class RefusalsAreRefusalsNotSubstitutions(unittest.TestCase):

    def test_unknown_busyness_kind_is_refused(self):
        with self.assertRaises(probe.NotMeasured):
            probe._work("hibernate", 0.01, None)

    def test_unknown_kind_is_refused_by_the_independent_scene_too(self):
        with self.assertRaises(probe.NotMeasured):
            probe.primitive_control(kind="hibernate", work_s=0.01, limit_s=0.01, repeats=1)

    def test_stamp_vocabulary_is_closed(self):
        with self.assertRaises(probe.NotMeasured):
            probe._Stamps().mark("t_whenever")

    def test_zero_repeats_is_unmeasured_with_a_named_cause(self):
        doc = probe.measure(repeats=0)
        self.assertEqual(doc["verdict"], "COUNTDOWN_UNMEASURED")
        self.assertIn("повторов 0", doc["unmeasured_reason"])
        self.assertEqual(doc["canary"]["verdict"], "CANARY_SUBJECT_ABSENT")


class TheDoorToTheRunnerIsSingleAndReal(unittest.TestCase):

    def test_by_default_the_probe_calls_the_runner_itself(self):
        seen = []

        def spy(fn, timeout, label):
            seen.append((timeout, label))
            return signal_aggregator._run_bounded(fn, timeout, label)

        row = probe.trace_once(kind="sleep", work_s=0.01, limit_s=2.0, runner=spy)
        self.assertEqual(len(seen), 1)
        self.assertEqual(row["outcome"], "ok")
        # Инъекция существует ТОЛЬКО для контроля: умолчание есть сам бегун, а не копия.
        self.assertIs(probe._sa._run_bounded, signal_aggregator._run_bounded)

    def test_the_probe_restores_every_door_it_patched(self):
        before_threading = signal_aggregator.threading
        before_alloc = threading._allocate_lock
        probe.trace_once(kind="sleep", work_s=0.01, limit_s=2.0)
        self.assertIs(signal_aggregator.threading, before_threading)
        self.assertIs(threading._allocate_lock, before_alloc)

    def test_the_probe_restores_its_doors_even_when_the_module_raises(self):
        before_threading = signal_aggregator.threading
        before_alloc = threading._allocate_lock

        def boom():
            raise ValueError("модуль упал")

        row = probe.trace_once(kind="sleep", work_s=0.0, limit_s=2.0,
                               runner=lambda _fn, t, l: signal_aggregator._run_bounded(boom, t, l))
        self.assertEqual(row["outcome"], "error")
        self.assertEqual(row["exc"], "ValueError")
        self.assertIs(signal_aggregator.threading, before_threading)
        self.assertIs(threading._allocate_lock, before_alloc)

    def test_the_shim_delegates_everything_it_does_not_stamp(self):
        shim = probe._ThreadingShim(probe._Stamps())
        self.assertIs(shim.Lock, threading.Lock)
        self.assertIs(shim.current_thread, threading.current_thread)


class TheWaiterDoorObservesWhetherTheLockWasFree(unittest.TestCase):
    """Прямое наблюдение `free_at_ask` — своя сцена, и она детерминирована.

    Без неё значение `deadline_never_asked` было бы словом, которого прибор не напечатал ни
    разу: живая занятая сцена его не производит, а снятие неблокирующей пробы не краснило бы
    ничего — ровно тот выживший мутант, что указывает на НЕРАЗЛИЧАЮЩУЮ сцену (ADR-1015).
    """

    def test_a_free_lock_is_seen_as_free_and_the_deadline_is_not_asked(self):
        stamps = probe._Stamps()
        stamps.in_wait = True
        w = probe._StampedWaiter(stamps, threading.Lock())
        self.assertTrue(w.acquire())          # первый зов — очередь ожидающих, не предмет
        w.release()
        self.assertTrue(w.acquire(True, 0.001))
        self.assertIs(stamps.free_at_ask, True)
        self.assertIsNotNone(stamps.rows.get("t_timed_acquire"))

    def test_a_held_lock_is_seen_as_held_and_the_deadline_goes_to_the_os(self):
        stamps = probe._Stamps()
        stamps.in_wait = True
        real = threading.Lock()
        w = probe._StampedWaiter(stamps, real)
        self.assertTrue(w.acquire())          # первый зов занимает замок
        self.assertFalse(w.acquire(True, 0.001))
        self.assertIs(stamps.free_at_ask, False)


class ThePrimitivePlaceHasThreeBranches(unittest.TestCase):

    def test_not_acquired_is_an_honoured_deadline(self):
        self.assertEqual(probe._primitive_place(False, 0.5, 0.001), "honoured")

    def test_acquired_past_the_deadline_is_an_overstay(self):
        self.assertEqual(probe._primitive_place(True, 0.02, 0.001), "overstay")

    def test_acquired_inside_the_deadline_is_a_missed_window(self):
        self.assertEqual(probe._primitive_place(True, 0.0005, 0.001), "instant")


class LiveScenesThatDoNotDependOnGilLuck(unittest.TestCase):
    """Спящий ребёнок GIL не держит, поэтому эти исходы одинаковы на любом хозяине."""

    def test_a_sleeping_child_under_the_limit_makes_the_runner_say_its_word(self):
        row = probe.trace_once(kind="sleep", work_s=0.30, limit_s=0.01)
        self.assertEqual(row["outcome"], "timeout")
        self.assertIs(row["wait_result"], False)
        # Отметки конца работы к этому моменту НЕТ по построению — и это законно.
        self.assertIsNone(row["at"]["t_set"])
        self.assertIsNone(row["place"])
        self.assertIn("НЕ ИЗМЕРЕНО", row["place_reason"])

    def test_a_sleeping_child_over_the_limit_is_a_legal_ok(self):
        row = probe.trace_once(kind="sleep", work_s=0.05, limit_s=5.0)
        self.assertEqual(row["outcome"], "ok")
        self.assertEqual(row["place"], "within_limit")
        self.assertIsNotNone(row["child_work_s"])
        self.assertIs(row["free_at_ask"], False)

    def test_the_independent_scene_honours_a_deadline_beside_a_sleeping_neighbour(self):
        rows = probe.primitive_control(kind="sleep", work_s=0.30, limit_s=0.01, repeats=2)
        self.assertEqual([r["place"] for r in rows], ["honoured", "honoured"])
        self.assertEqual([r["got"] for r in rows], [False, False])

    def test_measure_answers_in_its_declared_vocabulary(self):
        doc = probe.measure(repeats=2, busy_s=0.03, sleep_s=0.05, sleep_limit_s=0.01,
                            sleep_over_limit_s=5.0)
        self.assertIn(doc["verdict"], probe.COUNTDOWN_VERDICTS)
        self.assertIn(doc["canary"]["verdict"], probe.CANARY_VERDICTS)
        self.assertEqual(set(doc["sides"]), {
            "busy_under_limit", "busy_over_limit", "sleep_under_limit", "sleep_over_limit",
            "bare_busy_under_limit"})
        self.assertIn("НЕЗАВИСИМЫЙ ПРИМИТИВ", probe.render(doc))


class CrossCheckOfTwoIndependentObservations(unittest.TestCase):
    """Утверждение о примитиве обязано держаться и у ГОЛОЙ сцены — иначе мерка подтверждает
    сама себя (класс ADR-913). Две сцены отличаются РОВНО ответом голой сцены."""

    @staticmethod
    def _trace(*, kind, work_s, limit_s):
        blind = kind == "busy" and limit_s < work_s
        timed_out = kind == "sleep" and limit_s < work_s
        return {"kind": kind, "work_s": work_s, "limit_s": limit_s,
                "outcome": "timeout" if timed_out else "ok",
                "wait_result": not timed_out, "free_at_ask": False, "shim": True,
                "place": "primitive_overstays" if blind else "within_limit",
                "place_reason": "—", "wait_s": 0.1, "timed_acquire_s": 0.1,
                "start_cost_s": 0.0, "gap_to_wait_s": 0.0, "child_work_s": work_s,
                "wall_s": work_s, "at": {n: 0.0 for n in probe.STAMPS}, "exc": None}

    @staticmethod
    def _bare(*, kind, work_s, limit_s):
        return {"kind": kind, "work_s": work_s, "limit_s": limit_s, "outcome": "ok",
                "exc": None, "wall_s": work_s, "shim": False}

    @staticmethod
    def _prim(place):
        def door(*, kind, work_s, limit_s, repeats):
            # У СПЯЩЕГО соседа срок обязан соблюдаться — иначе не держится свой контроль.
            p = "honoured" if kind == "sleep" else place
            return [{"kind": kind, "work_s": work_s, "limit_s": limit_s,
                     "got": p != "honoured", "seconds": 0.02, "place": p, "over_x": 20.0}
                    for _ in range(repeats)]
        return door

    def _measure(self, place):
        return probe.measure(repeats=2, busy_s=0.05, busy_limit_s=0.001, busy_over_limit_s=5.0,
                             sleep_s=0.05, sleep_limit_s=0.001, sleep_over_limit_s=5.0,
                             trace_door=self._trace, bare_door=self._bare,
                             primitive_door=self._prim(place))

    def test_agreeing_observations_let_the_verdict_stand(self):
        doc = self._measure("overstay")
        self.assertEqual(doc["verdict"], "COUNTDOWN_PRIMITIVE_OVERSTAYS")
        self.assertIsNone(doc["unmeasured_reason"])

    def test_disagreeing_observations_give_no_answer_at_all(self):
        doc = self._measure("honoured")
        self.assertEqual(doc["verdict"], "COUNTDOWN_UNMEASURED")
        self.assertIn("СПОРЯТ", doc["unmeasured_reason"])
        self.assertEqual(doc["primitive"]["overstay_n"], 0)


if __name__ == "__main__":
    unittest.main()


# ─── ВТОРАЯ ОСЬ: БЮДЖЕТ (ADR-1212) ────────────────────────────────────────────
#
# Батарея ниже написана по замеру 07.12: первая ось вышла `COUNTDOWN_UNMEASURED`, канарейка —
# `CANARY_SUBJECT_ABSENT`, и ровно в той же печати стояло «предел 0.001 с · start() 0.012440 …
# 0.082721 с». Каждая сцена здесь отличается от соседней РОВНО одним входом, а у каждого
# печатаемого утверждения есть обратная половина: проверка, никогда не видевшая другого ответа,
# различать два ответа не умеет (`.claude/rules/deployment.md` § «Проверка сторожа сторожей»).


def _brow(*, limit_s=0.001, wall_s=0.05, start_cost_s=0.0, gap_to_wait_s=0.0, wait_s=0.0,
          outcome="timeout", shim=True, **kw):
    """Строка ДЛЯ ВОПРОСА О БЮДЖЕТЕ. Часов нет: отрезки набраны руками, как и у `_raw`."""
    row = {"limit_s": limit_s, "wall_s": wall_s, "outcome": outcome, "shim": shim,
           "start_cost_s": start_cost_s, "gap_to_wait_s": gap_to_wait_s, "wait_s": wait_s}
    row.update(kw)
    return row


def _bare(*, limit_s=0.001, wall_s=0.05, outcome="timeout"):
    """БОСАЯ строка: отрезков у неё нет ВОВСЕ — это не пропуск, а её устройство."""
    return {"limit_s": limit_s, "wall_s": wall_s, "outcome": outcome, "shim": False}


class BudgetRowSaysWhetherTheCallFitAndWhereItWent(unittest.TestCase):
    """Три состояния строки и четыре места — и ни одно не сливается с другим (инв. #17)."""

    def test_a_call_inside_its_limit_is_honoured_and_has_no_place(self):
        state, place, reason = probe.classify_budget_row(_brow(limit_s=1.0, wall_s=0.5))
        self.assertEqual(state, "honoured")
        self.assertIsNone(place)
        self.assertIsNone(reason)

    def test_exactly_at_the_limit_is_honoured_not_blown(self):
        # Граница берётся КОНСЕРВАТИВНО: ровно-в-предел находкой не является.
        state, _, _ = probe.classify_budget_row(_brow(limit_s=0.05, wall_s=0.05))
        self.assertEqual(state, "honoured")

    def test_one_microsecond_past_the_limit_is_already_blown(self):
        # Обратная половина соседа выше: порог РАБОТАЕТ, а не просто объявлен.
        state, _, _ = probe.classify_budget_row(_brow(limit_s=0.05, wall_s=0.050001))
        self.assertEqual(state, "blown")

    def test_blown_inside_start_is_named_by_the_first_door_in_time(self):
        state, place, reason = probe.classify_budget_row(
            _brow(limit_s=0.001, wall_s=0.05, start_cost_s=0.049, wait_s=0.0005))
        self.assertEqual((state, place), ("blown", "in_start"))
        self.assertIn("Thread.start()", reason)

    def test_blown_inside_the_wait_is_not_blamed_on_start(self):
        state, place, _ = probe.classify_budget_row(
            _brow(limit_s=0.001, wall_s=0.05, start_cost_s=0.0005, wait_s=0.049))
        self.assertEqual((state, place), ("blown", "in_wait"))

    def test_blown_after_the_wait_is_its_own_place(self):
        state, place, reason = probe.classify_budget_row(
            _brow(limit_s=0.001, wall_s=0.05, start_cost_s=0.0005, gap_to_wait_s=0.0,
                  wait_s=0.0005))
        self.assertEqual((state, place), ("blown", "after_wait"))
        self.assertIn("ПОСЛЕ выхода из ожидания", reason)

    def test_no_single_segment_over_the_limit_is_spread_not_a_scapegoat(self):
        # Сумма 0.0032 > 0.001, а каждый отрезок по одному — нет. Назвать здесь любой из них
        # значило бы указать на невиновного.
        state, place, reason = probe.classify_budget_row(
            _brow(limit_s=0.001, wall_s=0.0032, start_cost_s=0.0008, gap_to_wait_s=0.0008,
                  wait_s=0.0008))
        self.assertEqual((state, place), ("blown", "spread"))
        self.assertIn("СУММОЙ", reason)

    def test_a_bare_row_is_judged_blown_without_a_place_and_says_why(self):
        state, place, reason = probe.classify_budget_row(_bare(limit_s=0.001, wall_s=0.05))
        self.assertEqual((state, place), ("blown", None))
        self.assertIn("БОСАЯ", reason)

    def test_a_missing_limit_is_unmeasured_not_honoured(self):
        row = _brow()
        row["limit_s"] = None
        state, place, reason = probe.classify_budget_row(row)
        self.assertEqual((state, place), ("unmeasured", None))
        self.assertIn("limit_s", reason)

    def test_a_missing_wall_is_unmeasured_not_honoured(self):
        row = _brow()
        row["wall_s"] = None
        state, _, reason = probe.classify_budget_row(row)
        self.assertEqual(state, "unmeasured")
        self.assertIn("wall_s", reason)

    def test_every_place_has_its_own_word_and_the_vocabulary_is_closed(self):
        self.assertEqual(probe.BUDGET_PLACES,
                         ("in_start", "in_wait", "after_wait", "spread"))
        self.assertEqual(len(set(probe.BUDGET_VERDICTS)), 3)
        self.assertEqual(probe.BUDGET_VERDICTS,
                         ("BUDGET_HONOURED", "BUDGET_BLOWN", "BUDGET_UNMEASURED"))


class BudgetSeriesNeedsTwoAgreeingObservations(unittest.TestCase):
    """Отметки добавляет шим, и его цена сама могла бы пробить бюджет — поэтому рядом судится
    БОСАЯ сторона. Сцены отличаются РОВНО ответом босой стороны."""

    def test_a_clean_series_is_honoured_and_says_so(self):
        d = probe.verdict_of_budget([_brow(limit_s=1.0, wall_s=0.1)] * 3,
                                    [_bare(limit_s=1.0, wall_s=0.1)] * 3)
        self.assertEqual(d["verdict"], "BUDGET_HONOURED")
        self.assertEqual((d["blown_n"], d["bare_blown_n"]), (0, 0))
        self.assertIsNone(d["place"])

    def test_a_unanimous_blown_series_names_its_place_and_the_worst_overrun(self):
        d = probe.verdict_of_budget(
            [_brow(limit_s=0.001, wall_s=0.05, start_cost_s=0.049)] * 2,
            [_bare(limit_s=0.001, wall_s=0.05)] * 2)
        self.assertEqual(d["verdict"], "BUDGET_BLOWN")
        self.assertEqual(d["place"], "in_start")
        self.assertEqual(d["worst_over_x"], 50.0)
        self.assertEqual(d["places"]["in_start"], 2)

    def test_the_worst_overrun_is_taken_from_the_blown_rows_only(self):
        # Сцена РАЗЛИЧАЮЩАЯ: строка, уложившаяся в предел, имеет МЕНЬШЕЕ отношение
        # «стена/предел», и взять максимум по всему ряду было бы тем же числом. Поэтому
        # уложившаяся строка здесь имеет БО́ЛЬШИЙ предел: максимум по всему ряду дал бы
        # 0.5, а по пробитым — 50.0. Без такой сцены мутация «считать по всем строкам»
        # выжила бы.
        d = probe.verdict_of_budget(
            [_brow(limit_s=0.001, wall_s=0.05, start_cost_s=0.049),
             _brow(limit_s=10.0, wall_s=5.0, start_cost_s=0.0)],
            [_bare(limit_s=0.001, wall_s=0.05), _bare(limit_s=10.0, wall_s=5.0)])
        self.assertEqual(d["verdict"], "BUDGET_BLOWN")
        self.assertEqual((d["blown_n"], d["total_n"]), (1, 2))
        self.assertEqual(d["worst_over_x"], 50.0)
        self.assertEqual(d["place"], "in_start")

    def test_a_blown_series_with_two_places_keeps_the_finding_and_drops_the_place(self):
        # «Где» не единогласно ⇒ одна правка класс не закроет. Находка при этом СТОИТ.
        d = probe.verdict_of_budget(
            [_brow(limit_s=0.001, wall_s=0.05, start_cost_s=0.049),
             _brow(limit_s=0.001, wall_s=0.05, start_cost_s=0.0005, wait_s=0.049)],
            [_bare(limit_s=0.001, wall_s=0.05)] * 2)
        self.assertEqual(d["verdict"], "BUDGET_BLOWN")
        self.assertIsNone(d["place"])
        self.assertIn("МЕСТО не единогласно", d["reason"])

    def test_a_blown_row_without_a_place_also_withholds_the_place(self):
        d = probe.verdict_of_budget(
            [_brow(limit_s=0.001, wall_s=0.05, start_cost_s=0.049), _bare()],
            [_bare(limit_s=0.001, wall_s=0.05)] * 2)
        self.assertEqual(d["verdict"], "BUDGET_BLOWN")
        self.assertIsNone(d["place"])
        self.assertIn("без места 1", d["reason"])

    def test_disagreeing_observations_give_no_answer_at_all(self):
        d = probe.verdict_of_budget(
            [_brow(limit_s=0.001, wall_s=0.05, start_cost_s=0.049)] * 2,
            [_bare(limit_s=0.001, wall_s=0.0005)] * 2)
        self.assertEqual(d["verdict"], "BUDGET_UNMEASURED")
        self.assertIn("СПОРЯТ", d["reason"])

    def test_the_disagreement_is_symmetric(self):
        # Обратная половина: спор в ДРУГУЮ сторону тоже есть «не измерено», а не «соблюдён».
        d = probe.verdict_of_budget(
            [_brow(limit_s=0.001, wall_s=0.0005)] * 2,
            [_bare(limit_s=0.001, wall_s=0.05)] * 2)
        self.assertEqual(d["verdict"], "BUDGET_UNMEASURED")
        self.assertIn("СПОРЯТ", d["reason"])

    def test_an_empty_shim_series_is_unmeasured_not_zero(self):
        d = probe.verdict_of_budget([], [_bare()])
        self.assertEqual(d["verdict"], "BUDGET_UNMEASURED")
        self.assertIn("ноль наблюдений", d["reason"])

    def test_an_empty_bare_series_is_unmeasured_too(self):
        # Без босой стороны утверждение сверялось бы само с собой (класс ADR-913).
        # ПРИЧИНА утверждается наравне с вердиктом: мутация «не спрашивать босой ряд»
        # оставляет `BUDGET_UNMEASURED`, но называет ДРУГУЮ причину («СПОРЯТ» вместо
        # «ноль наблюдений») — и такая подмена есть дефект (инв. #17 о НАЗВАННОЙ причине).
        # Мутант M10 первого прогона выжил ровно на этом: вердикт сверялся, причина нет.
        d = probe.verdict_of_budget([_brow()], [])
        self.assertEqual(d["verdict"], "BUDGET_UNMEASURED")
        self.assertIn("ноль наблюдений", d["reason"])

    def test_an_empty_bare_series_never_yields_honoured(self):
        # Вторая половина того же мутанта, и она ОПАСНЕЕ: ряд, уложившийся в предел, при
        # пустой босой стороне дал бы `BUDGET_HONOURED` — «бюджет соблюдён» без единого
        # перекрёстного наблюдения, то есть fail-OPEN тише красного теста.
        d = probe.verdict_of_budget([_brow(limit_s=1.0, wall_s=0.1)], [])
        self.assertEqual(d["verdict"], "BUDGET_UNMEASURED")
        self.assertIn("ноль наблюдений", d["reason"])

    def test_a_row_without_stamps_poisons_the_series_loudly(self):
        bad = _brow()
        bad["wall_s"] = None
        d = probe.verdict_of_budget([_brow(), bad], [_bare(), _bare()])
        self.assertEqual(d["verdict"], "BUDGET_UNMEASURED")
        self.assertIn("без отметок", d["reason"])

    def test_an_unmeasured_bare_row_poisons_it_as_well(self):
        bad = _bare()
        bad["limit_s"] = None
        d = probe.verdict_of_budget([_brow(), _brow()], [_bare(), bad])
        self.assertEqual(d["verdict"], "BUDGET_UNMEASURED")
        self.assertIn("без отметок", d["reason"])


class TheExitCodeAnswersForBothAxesAtOnce(unittest.TestCase):
    """Код возврата — функция ВСЕХ осей, и ни одна не поглощает другую.

    С 08.12 (ADR-1215) осей три плюс перемер эквивалентности, поэтому `_doc` собирает ПОЛНЫЙ
    документ: прежний двухключевой словарь описывал бы документ, которого прибор больше не
    производит, и «измерено» одной оси выдавало бы себя за «измерено всеми». Прежние четыре
    утверждения о паре `countdown × budget` сохранены ДОСЛОВНО — им лишь назван нейтральный
    фон новых осей, чтобы каждое утверждение по-прежнему меняло РОВНО один вход.
    """

    @staticmethod
    def _doc(countdown, budget, deadline="DEADLINE_HONOURED", equiv="EQUIV_HOLDS"):
        return {"verdict": countdown, "budget": {"verdict": budget},
                "deadline": {"verdict": deadline}, "equivalence": {"verdict": equiv}}

    def test_an_unmeasured_countdown_keeps_code_two_even_with_a_measured_budget(self):
        # Это СЕГОДНЯШНЕЕ состояние хоста: находка второй оси печатается, но неснятый вопрос
        # первой она собой не подменяет.
        self.assertEqual(probe.exit_code_of(
            self._doc("COUNTDOWN_UNMEASURED", "BUDGET_BLOWN")), 2)

    def test_an_unmeasured_budget_gives_code_two_even_with_a_measured_countdown(self):
        self.assertEqual(probe.exit_code_of(
            self._doc("COUNTDOWN_LATE_IN_START", "BUDGET_UNMEASURED")), 2)

    def test_a_blown_budget_with_everything_measured_is_a_finding(self):
        self.assertEqual(probe.exit_code_of(
            self._doc("COUNTDOWN_LATE_IN_START", "BUDGET_BLOWN")), 1)

    def test_a_honoured_budget_with_everything_measured_is_clean(self):
        self.assertEqual(probe.exit_code_of(
            self._doc("COUNTDOWN_LATE_IN_START", "BUDGET_HONOURED")), 0)

    def test_a_document_without_the_budget_key_is_unmeasured_not_clean(self):
        # Ключа нет ⇒ «не спрашивали», и выдать это за «соблюдён» было бы fail-OPEN.
        self.assertEqual(probe.exit_code_of({"verdict": "COUNTDOWN_LATE_IN_START"}), 2)

    # ── ТРЕТЬЯ ось и перемер эквивалентности (ADR-1215) ──────────────────────
    # Каждое утверждение меняет РОВНО один вход против полностью измеренного фона: иначе
    # «неснятый вопрос» и «находка» были бы неразличимы по происхождению.

    def test_an_overstayed_os_deadline_is_a_finding_even_with_a_honoured_budget(self):
        # Несущее утверждение ADR-1215: бюджет СОБЛЮДЁН, а срок в ОС пересижен — и ответ
        # обязан быть находкой. Сведи третью ось ко второй, и этот код стал бы нулём.
        self.assertEqual(probe.exit_code_of(
            self._doc("COUNTDOWN_LATE_IN_START", "BUDGET_HONOURED",
                      deadline="DEADLINE_OVERSTAYED")), 1)

    def test_an_unmeasured_os_deadline_gives_code_two_even_when_all_else_is_clean(self):
        self.assertEqual(probe.exit_code_of(
            self._doc("COUNTDOWN_LATE_IN_START", "BUDGET_HONOURED",
                      deadline="DEADLINE_UNMEASURED")), 2)

    def test_a_document_without_the_deadline_key_is_unmeasured_not_clean(self):
        self.assertEqual(probe.exit_code_of(
            {"verdict": "COUNTDOWN_LATE_IN_START", "budget": {"verdict": "BUDGET_HONOURED"},
             "equivalence": {"verdict": "EQUIV_HOLDS"}}), 2)

    def test_a_stale_equivalence_is_a_finding(self):
        # «Эквивалентен» без живого читателя устаревает МОЛЧА (класс ADR-1185): устаревание
        # обязано быть находкой, а не тишиной.
        self.assertEqual(probe.exit_code_of(
            self._doc("COUNTDOWN_LATE_IN_START", "BUDGET_HONOURED", equiv="EQUIV_STALE")), 1)

    def test_an_unmeasured_equivalence_gives_code_two(self):
        self.assertEqual(probe.exit_code_of(
            self._doc("COUNTDOWN_LATE_IN_START", "BUDGET_HONOURED",
                      equiv="EQUIV_UNMEASURED")), 2)

    def test_a_document_without_the_equivalence_key_is_unmeasured_not_clean(self):
        self.assertEqual(probe.exit_code_of(
            {"verdict": "COUNTDOWN_LATE_IN_START", "budget": {"verdict": "BUDGET_HONOURED"},
             "deadline": {"verdict": "DEADLINE_HONOURED"}}), 2)

    def test_an_unmeasured_axis_outranks_a_finding_of_another(self):
        # Находка одной оси неснятый вопрос другой собой НЕ подменяет: fail-CLOSED.
        self.assertEqual(probe.exit_code_of(
            self._doc("COUNTDOWN_LATE_IN_START", "BUDGET_BLOWN",
                      deadline="DEADLINE_UNMEASURED")), 2)


class TheBudgetSurvivesEveryEarlyRefusalOfTheFirstAxis(unittest.TestCase):
    """Положительный контроль НАХОДКИ 07.12: канарейка отказала, а бюджет ИЗМЕРЕН и ПРОБИТ.

    Посчитай вторую ось после канарейки — и она пропала бы ровно в том случае, ради которого
    написана. Сцена рукотворная: живого GIL здесь нет, и исход не зависит от удачи хозяина.
    """

    @staticmethod
    def _trace(*, kind, work_s, limit_s):
        # Исход НЕ лжёт (`timeout` у занятого под пределом), а бюджет пробит в `start()`.
        timed_out = limit_s < work_s
        return {"kind": kind, "work_s": work_s, "limit_s": limit_s,
                "outcome": "timeout" if timed_out else "ok",
                "wait_result": not timed_out, "free_at_ask": False, "shim": True,
                "place": None if timed_out else "within_limit", "place_reason": "—",
                "wait_s": 0.00001, "timed_acquire_s": 0.00001, "start_cost_s": work_s,
                "gap_to_wait_s": 0.0, "child_work_s": work_s, "wall_s": work_s,
                "at": {n: 0.0 for n in probe.STAMPS}, "exc": None}

    @staticmethod
    def _bare_door(*, kind, work_s, limit_s):
        return {"kind": kind, "work_s": work_s, "limit_s": limit_s,
                "outcome": "timeout" if limit_s < work_s else "ok",
                "exc": None, "wall_s": work_s, "shim": False}

    @staticmethod
    def _prim(*, kind, work_s, limit_s, repeats):
        p = "honoured" if kind == "sleep" else "overstay"
        return [{"kind": kind, "work_s": work_s, "limit_s": limit_s, "got": p != "honoured",
                 "seconds": 0.02, "place": p, "over_x": 20.0} for _ in range(repeats)]

    def _measure(self):
        return probe.measure(repeats=2, busy_s=0.05, busy_limit_s=0.001, busy_over_limit_s=5.0,
                             sleep_s=0.05, sleep_limit_s=0.001, sleep_over_limit_s=5.0,
                             trace_door=self._trace, bare_door=self._bare_door,
                             primitive_door=self._prim)

    def test_the_canary_refuses_and_the_budget_still_answers(self):
        doc = self._measure()
        self.assertEqual(doc["canary"]["verdict"], "CANARY_SUBJECT_ABSENT")
        self.assertEqual(doc["verdict"], "COUNTDOWN_UNMEASURED")
        self.assertEqual(doc["budget"]["verdict"], "BUDGET_BLOWN")
        self.assertEqual(doc["budget"]["place"], "in_start")

    def test_the_printed_report_carries_the_budget_line(self):
        out = probe.render(self._measure())
        self.assertIn("БЮДЖЕТ: BUDGET_BLOWN", out)
        # И первая ось продолжает говорить своё: одна строка другую не вытеснила.
        self.assertIn("ГДЕ ТЕРЯЕТСЯ ОТСЧЁТ: COUNTDOWN_UNMEASURED", out)

    def test_zero_repeats_still_carries_a_budget_key(self):
        doc = probe.measure(repeats=0)
        self.assertEqual(doc["budget"]["verdict"], "BUDGET_UNMEASURED")

    def test_zero_repeats_still_carries_the_third_axis_and_the_equivalence(self):
        # Отсутствие ключа сделало бы «не спрашивали» неотличимым от «соблюдено» (инв. #17).
        doc = probe.measure(repeats=0)
        self.assertEqual(doc["deadline"]["verdict"], "DEADLINE_UNMEASURED")
        self.assertEqual(doc["equivalence"]["verdict"], "EQUIV_UNMEASURED")

    def test_the_canary_refuses_and_the_third_axis_still_answers(self):
        # Та же несущая половина, что у второй оси: посчитай третью ПОСЛЕ канарейки, и на этом
        # хосте она пропала бы ровно в том случае, ради которого написана.
        doc = self._measure()
        self.assertEqual(doc["canary"]["verdict"], "CANARY_SUBJECT_ABSENT")
        self.assertIn(doc["deadline"]["verdict"], probe.DEADLINE_VERDICTS)
        self.assertIn(doc["equivalence"]["verdict"], probe.EQUIV_VERDICTS)
        out = probe.render(doc)
        self.assertIn("СРОК В ОС:", out)
        self.assertIn("ЭКВИВАЛЕНТНОСТЬ child_work_s×limit_s:", out)


class TheVerdictDoorIsSingleAndBothReadersUseIt(unittest.TestCase):
    """Своего `measure` и своей печати у читателя нет: второй путь был бы местом, где печать
    CLI и печать шага расходятся молча (урок ADR-1211)."""

    def test_the_door_returns_the_code_the_rule_computes(self):
        seen = {}

        def fake(argv=None):
            seen["called"] = True
            return {"verdict": "COUNTDOWN_LATE_IN_START",
                    "budget": {"verdict": "BUDGET_BLOWN", "blown_n": 2, "total_n": 2,
                               "bare_blown_n": 2, "bare_total_n": 2,
                               "places": {p: 0 for p in probe.BUDGET_PLACES},
                               "place": None, "reason": "—"},
                    "deadline": {"verdict": "DEADLINE_HONOURED", "overstayed_n": 0,
                                 "total_n": 8, "not_asked_n": 0, "unmeasured_rows": 0,
                                 "bare": {"total_n": 4, "over_n": 0, "worst_over_x": None},
                                 "sides": {}, "overstayed_sides": [], "reason": "—"},
                    "equivalence": {"verdict": "EQUIV_HOLDS", "total_n": 8, "absent_n": 4,
                                    "agrees_n": 4, "diverges_n": 0, "unmeasured_rows": 0,
                                    "sides": {}, "reason": "—"},
                    "canary": {"verdict": "CANARY_TRANSPARENT"},
                    "series": {"blind_n": 2, "total_n": 2,
                               "places": {p: 0 for p in probe.PLACES}},
                    "controls": {}, "primitive": {}, "sides": {},
                    "scene": {"busy_s": 0.05, "busy_limit_s": 0.001, "over_x": 50.0,
                              "repeats": 2, "switch_interval_s": 0.005}}

        real = probe._measure_or_refuse
        probe._measure_or_refuse = fake
        try:
            code, lines, doc = probe.verdict([])
        finally:
            probe._measure_or_refuse = real
        self.assertTrue(seen["called"])
        self.assertEqual(code, probe.exit_code_of(doc))
        self.assertEqual(code, 1)
        self.assertTrue(any(ln.startswith("БЮДЖЕТ:") for ln in lines))

    def test_the_cli_takes_its_code_from_the_same_door(self):
        real = probe.verdict
        probe.verdict = lambda argv=None: (7, ["строка"], {"verdict": "x"})
        try:
            self.assertEqual(probe.main([]), 7)
        finally:
            probe.verdict = real

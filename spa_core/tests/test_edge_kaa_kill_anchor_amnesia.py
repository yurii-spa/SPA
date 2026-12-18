"""Батарея прибора #191 KAA — Kill-Anchor Amnesia (`scripts/edge_kaa_kill_anchor_amnesia.py`).

У КАЖДОЙ сцены есть обратная половина: проверка, которая никогда не видела противоположного
ответа, украшением и является (`.claude/rules/deployment.md`, «Проверка сторожа сторожей»).

Сеть НЕ трогается ни одной сценой, и ни одна не читает `data/aggressive_lab/` — этого каталога
в git нет, а тест, зависящий от неверсионированных данных, был бы красным в CI ПО ПОСТРОЕНИЮ,
скип же сделал бы «не измерено» неотличимым от «прошло» (урок #465). Живые числа снимает CLI.
"""
# LLM_FORBIDDEN
from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[2]
for _p in (str(_ROOT), str(_ROOT / "scripts")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import edge_kaa_kill_anchor_amnesia as KAA  # noqa: E402


# ── сцена: два дня, цена ETH падает на 10 % ──────────────────────────────────────────────

def _day(date: str, eth: float, ratio: float = 1.0) -> dict:
    return {
        "date": date,
        "eth_price_usd": eth,
        "funding_rate_8h": 0.0001,
        "lrt_eth_ratio": {"eeth": ratio, "weeth": ratio, "ezeth": ratio,
                          "steth": ratio, "reth": ratio},
        "restaking_apy": {"eeth": 0.03, "weeth": 0.03, "steth": 0.03, "reth": 0.03},
        "defi_apy": {"susde": 0.08, "pendle_pt_susde": 0.09, "pendle_yt_susde": 0.2,
                     "points": 0.1, "aave_v3_wsteth": 0.02, "lp_eth_stable": 0.18},
    }


DAY_A = _day("2026-01-01", 2000.0)
DAY_B = _day("2026-01-02", 1800.0, ratio=0.99)


class Doors(unittest.TestCase):
    def test_every_door_is_the_canonical_object_not_a_namesake(self):
        """Тождество двери отвечает ТОЛЬКО `is`: одноимённая своя копия прошла бы сверку
        по имени и отвечала бы о себе, а не о дереве (урок приёмки #1385)."""
        from spa_core.strategy_lab.aggressive_lab import harness as H
        from spa_core.strategy_lab.aggressive_lab import roster as R
        from spa_core.strategy_lab.base import MarketSnapshot
        import edge_frozen_mark_provenance as FMP
        d = KAA.doors()
        self.assertIs(d["book_state"], H._book_state)
        self.assertIs(d["restore_mtm"], H._restore_mtm)
        self.assertIs(d["build_roster"], R.build_roster)
        self.assertIs(d["base_mark_hook"], R._AggressiveBase._mark_to_market_pct)
        self.assertIs(d["snapshot"], MarketSnapshot)
        self.assertIs(d["read_forward_rows"], FMP.read_forward_rows)
        self.assertIs(d["classify_series"], FMP.classify_series)
        self.assertIs(d["code_causes"], FMP.code_causes)


class _StubBase:
    """Минимальная книга-сцена: только то, что читают двери сохранения харнесса."""

    def __init__(self):
        self._equity = 100_000.0
        self._days = 0
        self._killed = False
        self._kill_reason = ""
        self._cum_cost = 0.0
        self._cum_funding = 0.0
        self._cum_mtm = 0.0
        self._mtm_source = None
        # ЯКОРЬ ВХОДА ВНЕ сохраняемого набора харнесса (`_entry_px` там нет ни в одном
        # кортеже) — это и есть общая форма класса: одна охрана на якоре, которого
        # перезапуск не возвращает.
        self._entry_px = None
        self._prev_eth = None


class _DefectiveGuard(_StubBase):
    """ДОПОЧИНОЧНАЯ форма крюка (#154 §2.2): ОДНА охрана на два разных якоря, и она
    затирает `_prev_eth`, только что восстановленный харнессом."""

    def _mark_to_market_pct(self, market):
        eth = market.require("eth_price")
        if self._entry_px is None:
            self._entry_px = eth
            self._prev_eth = eth
            return 0.0
        prev = getattr(self, "_prev_eth", self._entry_px)
        ret = (eth - prev) / prev if prev else 0.0
        self._prev_eth = eth
        self._mtm_source = "realized_backtest_series"
        return ret


class _CorrectGuard(_StubBase):
    """Починенная форма: охраны РАЗДЕЛЬНЫЕ, восстановленный якорь переживает перезапуск."""

    def _mark_to_market_pct(self, market):
        eth = market.require("eth_price")
        if self._entry_px is None:
            self._entry_px = eth
        if self._prev_eth is None:
            self._prev_eth = eth
            return 0.0
        prev = self._prev_eth
        ret = (eth - prev) / prev if prev else 0.0
        self._prev_eth = eth
        self._mtm_source = "realized_backtest_series"
        return ret


class RestartSurvival(unittest.TestCase):
    """§2 — предмет назван ПРОГОНОМ настоящих дверей сохранения, а не чтением исходника."""

    @classmethod
    def setUpClass(cls):
        cls.census = KAA.restart_survival_census(DAY_A, DAY_B)

    def test_the_real_roster_loses_no_mark_across_a_restart(self):
        """Состояние дерева ПОСЛЕ починки #191: ни одна книга марку не теряет.

        До починки здесь стояло `lost_books == ["eth_directional"]`; замер, вызвавший
        правку, — в реестре (#191 §1–§3) и в журнале 2026-W51."""
        self.assertEqual(self.census["lost_books"], [])
        self.assertEqual(self.census["n_lost"], 0)

    def test_the_eth_book_declares_the_SAME_mark_with_and_without_a_restart(self):
        c = self.census["books"]["eth_directional"]
        self.assertEqual(c["verdict"], KAA.SURVIVES)
        self.assertEqual(c["source_after_restart"], "realized_backtest_series")
        self.assertAlmostEqual(c["mark_no_restart"], -0.1, places=9)
        self.assertAlmostEqual(c["mark_after_restart"], -0.1, places=9)

    def test_the_entry_anchor_is_persisted_by_the_real_harness_door(self):
        """Якорь входа читает СТОП-КРАН: не сохранив его, гейт сравнивал бы сегодня с
        сегодня. Проверяется настоящей дверью, а не чтением кортежа глазами."""
        self.assertIn("entry_eth", self.census["books"]["eth_directional"]["persisted_keys"])
        self.assertIn("entry_ratio", self.census["books"]["lrt_neutral"]["persisted_keys"])

    def test_a_book_with_the_PRE_REPAIR_guard_IS_found_positive_control(self):
        """Положительный контроль: прибор, никогда не видевший дефекта, о своей
        способности его найти не говорит НИЧЕГО. Сцена воспроизводит дочиненную охрану."""
        c = KAA.restart_survival_census(
            DAY_A, DAY_B, roster_factory=lambda: {"defective": _DefectiveGuard()})
        b = c["books"]["defective"]
        self.assertEqual(b["verdict"], KAA.LOST)
        self.assertAlmostEqual(b["mark_no_restart"], -0.1, places=9)
        self.assertEqual(b["mark_after_restart"], 0.0)
        self.assertIsNone(b["source_after_restart"])
        self.assertEqual(c["lost_books"], ["defective"])

    def test_the_same_scene_with_the_REPAIRED_guard_is_clean_reverse_half(self):
        """Обратная половина к контролю выше: та же сцена, та же дверь, отличается ТОЛЬКО
        форма охраны — иначе «LOST» читался бы как свойство сцены."""
        c = KAA.restart_survival_census(
            DAY_A, DAY_B, roster_factory=lambda: {"correct": _CorrectGuard()})
        self.assertEqual(c["books"]["correct"]["verdict"], KAA.SURVIVES)
        self.assertEqual(c["lost_books"], [])

    def test_the_repaired_guard_marks_even_when_the_STORED_state_predates_the_repair(self):
        """Живое состояние на диске СЕГОДНЯ несёт `prev_eth` и НЕ несёт `entry_eth`
        (его туда никто не писал до #191). Значит починки одного харнесса было бы мало:
        проверяем ровно тот случай — восстановление из ДОПОЧИНОЧНОГО словаря."""
        d = KAA.doors()
        snap = d["snapshot"]
        book = d["build_roster"]({}, notional_usd=100_000.0)["eth_directional"]
        book._mark_to_market_pct(snap(**DAY_A))
        state = d["book_state"](book)
        state.pop("entry_eth", None)                  # словарь, записанный ДО починки
        self.assertIn("prev_eth", state)
        fresh = d["build_roster"]({}, notional_usd=100_000.0)["eth_directional"]
        d["restore_mtm"](fresh, state)
        fresh._mtm_source = None
        mark = fresh._mark_to_market_pct(snap(**DAY_B))
        self.assertAlmostEqual(mark, -0.1, places=9)
        self.assertEqual(fresh._mtm_source, "realized_backtest_series")

    def test_a_book_without_a_mark_hook_is_its_own_verdict_not_a_survivor(self):
        self.assertEqual(self.census["books"]["points_farm"]["verdict"], KAA.NO_HOOK)

    def test_a_gap_in_the_scene_is_UNMEASURED_not_zero(self):
        """Третий исход (инв. #17): дня без цены достаточно, чтобы вердикт о книге не
        выдавался вовсе — «гап» никогда не подменяется «марка не потеряна»."""
        blind_a = dict(DAY_A, eth_price_usd=None)
        blind_b = dict(DAY_B, eth_price_usd=None)
        c = KAA.restart_survival_census(blind_a, blind_b, books=["eth_directional"])
        v = c["books"]["eth_directional"]["verdict"]
        self.assertTrue(v.startswith("НЕ ИЗМЕРЕНО"), v)
        self.assertNotIn(KAA.SURVIVES, v)


class KillAnchorCensus(unittest.TestCase):
    """§2b — якоря, которые читает СТОП-КРАН, спрашиваются ЕДИНСТВЕННОЙ дверью #154."""

    def test_no_book_of_the_real_roster_has_a_blinded_kill_anchor(self):
        cz = KAA.doors()["code_causes"](None)
        blinded = {sid: c["anchors_not_persisted_read_by_kill"]
                   for sid, c in cz["books"].items()
                   if c.get("anchors_not_persisted_read_by_kill")}
        self.assertEqual(blinded, {}, f"ослеплённые стоп-краны: {blinded}")

    def test_no_book_of_the_real_roster_has_a_blinded_mark_anchor(self):
        cz = KAA.doors()["code_causes"](None)
        blinded = {sid: c["anchors_not_persisted_read_by_mark"]
                   for sid, c in cz["books"].items()
                   if c.get("anchors_not_persisted_read_by_mark")}
        self.assertEqual(blinded, {}, f"ослеплённые крюки марки: {blinded}")


class RestartCadence(unittest.TestCase):
    """§1 — частота перезапуска ЗАМЕРЕНА, а не предположена; у довода три опоры."""

    @staticmethod
    def _panel(tmp: Path, *, subject_fwd_declared: int, subject_bt_declared: int,
               neighbour_fwd_declared: int, neighbour: str = "lrt_neutral") -> Path:
        panel = tmp / "data" / "aggressive_lab"
        def _write(book: str, bt_declared: int, fwd_declared: int, n_bt: int = 10, n_fwd: int = 10):
            d = panel / book
            d.mkdir(parents=True, exist_ok=True)
            rows = []
            for i in range(n_bt):
                rows.append({"phase": "backtest", "date": f"2024-01-{i + 1:02d}",
                             "equity_usd": 100_000.0, "mtm_today_pct": 0.0,
                             "mtm_source": "realized_backtest_series" if i < bt_declared else None})
            for i in range(n_fwd):
                rows.append({"phase": "forward", "date": f"2026-08-{i + 1:02d}",
                             "equity_usd": 100_000.0, "mtm_today_pct": 0.0,
                             "mtm_source": "realized_backtest_series" if i < fwd_declared else None})
            (d / "realized_series.jsonl").write_text(
                "\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
        _write("eth_directional", subject_bt_declared, subject_fwd_declared)
        _write(neighbour, 10, neighbour_fwd_declared)
        return panel

    def test_no_forward_mark_while_backtest_marks_and_a_neighbour_marks_is_EVERY_TICK(self):
        import tempfile
        with tempfile.TemporaryDirectory() as td:
            panel = self._panel(Path(td), subject_fwd_declared=0, subject_bt_declared=9,
                                neighbour_fwd_declared=9)
            v = KAA.restart_cadence(panel)
            self.assertEqual(v["verdict"], KAA.EVERY_TICK)
            self.assertEqual(v["forward_declared"], 0)
            self.assertEqual(v["backtest_declared"], 9)
            self.assertIn("lrt_neutral", v["neighbours_with_forward_mark"])

    def test_a_subject_that_DOES_declare_forward_marks_is_NOT_every_tick_reverse_half(self):
        import tempfile
        with tempfile.TemporaryDirectory() as td:
            panel = self._panel(Path(td), subject_fwd_declared=7, subject_bt_declared=9,
                                neighbour_fwd_declared=9)
            self.assertEqual(KAA.restart_cadence(panel)["verdict"], KAA.NOT_EVERY_TICK)

    def test_a_hook_silent_in_the_BACKTEST_block_too_is_UNMEASURED_not_every_tick(self):
        """Опора (1) довода: если крюк молчит и там, где перезапуска НЕТ, молчание в
        forward-блоке о перезапуске не говорит ничего."""
        import tempfile
        with tempfile.TemporaryDirectory() as td:
            panel = self._panel(Path(td), subject_fwd_declared=0, subject_bt_declared=0,
                                neighbour_fwd_declared=9)
            with self.assertRaises(KAA.Unmeasured):
                KAA.restart_cadence(panel)

    def test_no_neighbour_with_a_forward_mark_is_UNMEASURED_not_every_tick(self):
        """Опора (3): без соседа «перезапуск» и «в блоке марок нет вовсе» НЕРАЗЛИЧИМЫ."""
        import tempfile
        with tempfile.TemporaryDirectory() as td:
            panel = self._panel(Path(td), subject_fwd_declared=0, subject_bt_declared=9,
                                neighbour_fwd_declared=0)
            with self.assertRaises(KAA.Unmeasured):
                KAA.restart_cadence(panel)

    def test_an_absent_panel_is_UNMEASURED_with_a_named_reason(self):
        import tempfile
        with tempfile.TemporaryDirectory() as td:
            with self.assertRaises(KAA.Unmeasured):
                KAA.restart_cadence(Path(td) / "nowhere")


class SuppressedTail(unittest.TestCase):
    """§3 — контрфакт считает ровно то, что объявил, и отказывается там, где не может."""

    @staticmethod
    def _rows(equities, dates):
        return [{"phase": "forward", "date": d, "equity_usd": e, "mtm_today_pct": 0.0,
                 "mtm_source": None} for d, e in zip(dates, equities)]

    def test_flat_carry_plus_a_real_price_fall_reproduces_the_fall(self):
        dates = ["2026-01-01", "2026-01-02", "2026-01-03"]
        rows = self._rows([100_000.0, 100_000.0, 100_000.0], dates)
        eth = {"2026-01-01": 100.0, "2026-01-02": 90.0, "2026-01-03": 81.0}
        t = KAA.suppressed_tail(rows, eth)
        self.assertAlmostEqual(t["published_total_pct"], 0.0, places=9)
        self.assertAlmostEqual(t["honest_total_pct"], -19.0, places=6)
        self.assertAlmostEqual(t["suppressed_total_pp"], 19.0, places=6)
        # хвост печатается РЯДОМ с доходностью (инв. #8) и у честной кривой он НЕ нулевой
        self.assertLess(t["honest_max_dd_pct"], -18.0)
        self.assertAlmostEqual(t["published_max_dd_pct"], 0.0, places=9)

    def test_carry_is_taken_from_the_published_series_not_invented(self):
        """Обратная половина к сцене выше: при РАСТУЩЕМ кэрри честная кривая обязана
        отличаться от чистого хода цены ровно на этот кэрри."""
        dates = ["2026-01-01", "2026-01-02"]
        rows = self._rows([100_000.0, 101_000.0], dates)      # кэрри +1 %
        eth = {"2026-01-01": 100.0, "2026-01-02": 90.0}       # марка −10 %
        t = KAA.suppressed_tail(rows, eth)
        self.assertAlmostEqual(t["honest_total_pct"], -9.0, places=6)

    def test_a_missing_price_day_is_UNMEASURED_not_a_filled_price(self):
        dates = ["2026-01-01", "2026-01-02"]
        rows = self._rows([100_000.0, 100_000.0], dates)
        with self.assertRaises(KAA.Unmeasured):
            KAA.suppressed_tail(rows, {"2026-01-01": 100.0})

    def test_a_published_NONZERO_mark_refuses_the_counterfactual(self):
        """Если марка подавлена НЕ во всех строках, дневное отношение equity кэрри не
        равно — контрфакт на таком ряде был бы арифметикой о другом ряде."""
        dates = ["2026-01-01", "2026-01-02"]
        rows = self._rows([100_000.0, 100_000.0], dates)
        rows[1]["mtm_today_pct"] = -0.01
        with self.assertRaises(KAA.Unmeasured):
            KAA.suppressed_tail(rows, {"2026-01-01": 100.0, "2026-01-02": 90.0})

    def test_a_row_without_a_numeric_equity_is_UNMEASURED(self):
        dates = ["2026-01-01", "2026-01-02"]
        rows = self._rows([100_000.0, None], dates)
        with self.assertRaises(KAA.Unmeasured):
            KAA.suppressed_tail(rows, {"2026-01-01": 100.0, "2026-01-02": 90.0})

    def test_an_empty_window_is_UNMEASURED(self):
        with self.assertRaises(KAA.Unmeasured):
            KAA.suppressed_tail([], {"2026-01-01": 100.0})


class BlindedKill(unittest.TestCase):
    """§4 — «сработал бы» и «сработал бы при амнезии» это ДВА РАЗНЫХ счёта."""

    def test_a_gradual_depeg_fires_the_true_anchor_and_NOT_the_amnesiac_one(self):
        # по 1 % в день шесть дней: от входа −6 %, за день — 1 %, порог 5 %
        series = {f"2026-01-{i + 1:02d}": 1.0 - 0.01 * i for i in range(7)}
        c = KAA.blinded_kill_census(series, kind=KAA.RATIO_KILL, thr_pct=5.0)
        self.assertGreater(c["n_fired_true_anchor"], 0)
        self.assertEqual(c["n_fired_amnesia"], 0)
        self.assertGreater(c["worst_from_true_entry_pct"], 5.0)
        self.assertLess(c["worst_single_day_pct"], 5.0)

    def test_a_one_day_collapse_fires_BOTH_reverse_half(self):
        """Обратная половина: амнезия слепа не ко всему — обвал ЗА ОДИН ДЕНЬ она видит.
        Без этой сцены «амнезия = 0» читалось бы как свойство меры, а не события."""
        series = {"2026-01-01": 1.0, "2026-01-02": 0.90}
        c = KAA.blinded_kill_census(series, kind=KAA.RATIO_KILL, thr_pct=5.0)
        self.assertEqual(c["n_fired_true_anchor"], 1)
        self.assertEqual(c["n_fired_amnesia"], 1)

    def test_a_quiet_series_measures_ZERO_and_says_so_as_a_measurement(self):
        series = {f"2026-01-{i + 1:02d}": 1.0 + 0.0001 * i for i in range(10)}
        c = KAA.blinded_kill_census(series, kind=KAA.RATIO_KILL, thr_pct=5.0)
        self.assertEqual(c["n_fired_true_anchor"], 0)
        self.assertEqual(c["n_fired_amnesia"], 0)
        self.assertEqual(c["n_days"], 10)          # ряд ПРОЧИТАН — это замер нуля
        self.assertAlmostEqual(c["margin_to_threshold_pp"], 5.0, places=3)

    def test_the_lp_kill_shape_is_the_square_root_one_not_the_ratio_one(self):
        # LP-стоимость = sqrt(P/P_entry) − 1: падение цены вдвое = −29,3 %, а не −50 %
        series = {"2026-01-01": 100.0, "2026-01-02": 50.0}
        c = KAA.blinded_kill_census(series, kind=KAA.LP_KILL, thr_pct=-25.0)
        self.assertAlmostEqual(c["worst_from_true_entry_pct"], -29.2893, places=3)
        self.assertEqual(c["n_fired_true_anchor"], 1)

    def test_an_lp_fall_short_of_the_threshold_does_NOT_fire_reverse_half(self):
        series = {"2026-01-01": 100.0, "2026-01-02": 60.0}   # sqrt(0.6)−1 = −22,5 %
        c = KAA.blinded_kill_census(series, kind=KAA.LP_KILL, thr_pct=-25.0)
        self.assertEqual(c["n_fired_true_anchor"], 0)
        self.assertGreater(c["margin_to_threshold_pp"], 0.0)

    def test_a_series_shorter_than_two_points_is_UNMEASURED(self):
        with self.assertRaises(KAA.Unmeasured):
            KAA.blinded_kill_census({"2026-01-01": 1.0}, kind=KAA.RATIO_KILL, thr_pct=5.0)

    def test_an_undeclared_kill_shape_is_UNMEASURED_not_a_default(self):
        with self.assertRaises(KAA.Unmeasured):
            KAA.blinded_kill_census({"2026-01-01": 1.0, "2026-01-02": 0.5},
                                    kind="whatever", thr_pct=5.0)

    def test_the_window_is_an_INPUT_and_narrows_the_answer(self):
        series = {"2026-01-01": 1.0, "2026-01-02": 0.90, "2026-01-03": 0.90}
        whole = KAA.blinded_kill_census(series, kind=KAA.RATIO_KILL, thr_pct=5.0)
        later = KAA.blinded_kill_census(series, kind=KAA.RATIO_KILL, thr_pct=5.0,
                                        start="2026-01-02")
        self.assertEqual(whole["n_fired_true_anchor"], 2)   # оба дня ниже входа на 10 %
        self.assertEqual(later["n_fired_true_anchor"], 0)   # вход сместился — отклонения нет


class SeriesDoor(unittest.TestCase):
    def test_a_corrupt_cache_is_never_read_as_a_series(self):
        """Испорченный кэш перечитывается с фида, а не становится выдуманным рядом.
        Сеть здесь недоступна намеренно — значит ответ обязан быть `unmeasured`."""
        import tempfile
        with tempfile.TemporaryDirectory() as td:
            bad = Path(td) / "cache.json"
            bad.write_text("{не json", encoding="utf-8")
            orig = KAA.load_series.__globals__["_import_root"]
            try:
                KAA.load_series.__globals__["_import_root"] = lambda: (_ for _ in ()).throw(
                    ImportError("сеть и дерево недоступны в сцене"))
                with self.assertRaises(KAA.Unmeasured):
                    KAA.load_series(bad)
            finally:
                KAA.load_series.__globals__["_import_root"] = orig

    def test_a_valid_cache_is_returned_without_touching_the_feed_reverse_half(self):
        import tempfile
        with tempfile.TemporaryDirectory() as td:
            good = Path(td) / "cache.json"
            good.write_text(json.dumps({"price": {"eth": {"2026-01-01": 100.0}},
                                        "ratio": {"eeth": {"2026-01-01": 1.0}}}),
                            encoding="utf-8")
            orig = KAA.load_series.__globals__["_import_root"]
            try:
                KAA.load_series.__globals__["_import_root"] = lambda: (_ for _ in ()).throw(
                    AssertionError("фид не должен был вызываться при исправном кэше"))
                doc = KAA.load_series(good)
            finally:
                KAA.load_series.__globals__["_import_root"] = orig
            self.assertEqual(doc["price"]["eth"]["2026-01-01"], 100.0)


class Invariants(unittest.TestCase):
    def test_the_prober_imports_no_money_path_package(self):
        """Меряется AST, а не глазами: `spa_core.execution` / `risk` / `governance` в
        приборе не ввозятся ни одной строкой."""
        import ast
        src = Path(_ROOT / "scripts" / "edge_kaa_kill_anchor_amnesia.py").read_text(encoding="utf-8")
        tree = ast.parse(src)
        names = []
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                names += [a.name for a in node.names]
            elif isinstance(node, ast.ImportFrom):
                names.append(node.module or "")
        for forbidden in ("spa_core.execution", "spa_core.risk", "spa_core.governance"):
            self.assertFalse([n for n in names if n and n.startswith(forbidden)],
                             f"{forbidden} ввезён прибором")

    def test_the_prober_declares_itself_advisory(self):
        self.assertTrue(KAA.IS_ADVISORY)
        self.assertTrue(KAA.OUTSIDE_RISKPOLICY)


if __name__ == "__main__":
    unittest.main()

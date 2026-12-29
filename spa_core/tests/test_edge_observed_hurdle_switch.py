"""Батарея #198 OHS — Observed-Hurdle Switch.

Каждая сцена — положительный контроль: воспроизводит СВОЙ способ соврать и краснеет.
Живой `data/` и сеть НЕ читаются ни одной сценой (панель и ряд ставок строятся в tmp).

Предмет проверки — не «модуль импортируется», а ИСХОД: направление переключения,
причинность окна, третий исход при отсутствии котировки (инв. #17), начисление
пошлины оборота и тождество чужих дверей (`is`, а не имя — урок приёмки #1385).
"""
# LLM_FORBIDDEN
from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
for _p in (str(ROOT), str(ROOT / "scripts")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import edge_observed_hurdle_switch as ohs  # noqa: E402


def _history(markets: dict) -> Path:
    import tempfile
    p = Path(tempfile.mkdtemp(prefix="ohs_hist_")) / "pendle_pt_history.json"
    p.write_text(json.dumps({"markets": markets}))
    return p


def _mkt(kind: str, maturity: str, series: list) -> dict:
    return {"kind": kind, "maturity": maturity, "series": series}


class HurdleSeries(unittest.TestCase):
    def test_median_across_quoted_markets(self):
        h = _history({
            "A": _mkt("stable_synth", "2026-12-31", [{"date": "2026-01-01", "implied_yield": 0.04}]),
            "B": _mkt("stable_rwa", "2026-12-31", [{"date": "2026-01-01", "implied_yield": 0.10}]),
            "C": _mkt("stable_synth", "2026-12-31", [{"date": "2026-01-01", "implied_yield": 0.06}]),
        })
        self.assertAlmostEqual(ohs.hurdle_series(h)["2026-01-01"], 0.06)

    def test_non_stable_kinds_are_not_the_hurdle(self):
        """lrt/lst — НЕ порог: их ставка несёт ETH-риск. Включи их, и порог поедет."""
        h = _history({
            "S": _mkt("stable_synth", "2026-12-31", [{"date": "2026-01-01", "implied_yield": 0.04}]),
            "L": _mkt("lrt", "2026-12-31", [{"date": "2026-01-01", "implied_yield": 0.90}]),
            "T": _mkt("lst", "2026-12-31", [{"date": "2026-01-01", "implied_yield": 0.90}]),
        })
        self.assertAlmostEqual(ohs.hurdle_series(h)["2026-01-01"], 0.04)

    def test_pre_maturity_quote_is_excluded_by_the_declared_axis(self):
        """PT в последнюю неделю цени́тся к номиналу: 165% — артефакт, а не ставка рынка."""
        h = _history({
            "near": _mkt("stable_synth", "2026-01-05",
                         [{"date": "2026-01-01", "implied_yield": 1.65}]),
            "far": _mkt("stable_synth", "2026-12-31",
                        [{"date": "2026-01-01", "implied_yield": 0.05}]),
        })
        self.assertAlmostEqual(ohs.hurdle_series(h, min_dtm=7)["2026-01-01"], 0.05)
        # обратная половина: без отсева приматурная котировка ВХОДИТ и двигает медиану
        self.assertAlmostEqual(ohs.hurdle_series(h, min_dtm=0)["2026-01-01"], 0.85)

    def test_missing_implied_yield_is_absent_not_zero(self):
        h = _history({
            "A": _mkt("stable_synth", "2026-12-31",
                      [{"date": "2026-01-01", "implied_yield": None},
                       {"date": "2026-01-02", "implied_yield": 0.05}]),
        })
        s = ohs.hurdle_series(h)
        self.assertNotIn("2026-01-01", s)       # не 0.0 — ОТСУТСТВУЕТ
        self.assertAlmostEqual(s["2026-01-02"], 0.05)

    def test_market_without_maturity_is_refused_not_assumed_alive(self):
        h = _history({"A": {"kind": "stable_synth", "maturity": None,
                            "series": [{"date": "2026-01-01", "implied_yield": 0.05}]}})
        self.assertEqual(ohs.hurdle_series(h), {})


class Causality(unittest.TestCase):
    def test_window_is_strictly_before_the_day(self):
        """День i не вправе знать свой возврат: подмена ТОЛЬКО r[i] carry[i] не меняет."""
        a = [0.001] * 40
        b = list(a); b[35] = 9.0
        self.assertEqual(ohs.trailing_carry(a)[35], ohs.trailing_carry(b)[35])
        self.assertNotEqual(ohs.trailing_carry(a)[36], ohs.trailing_carry(b)[36])

    def test_insufficient_history_is_none_not_zero(self):
        c = ohs.trailing_carry([0.001] * 40)
        self.assertTrue(all(v is None for v in c[:max(ohs.L_GRID)]))
        self.assertIsNotNone(c[max(ohs.L_GRID)])

    def test_carry_is_annualised_mean_over_the_whole_grid(self):
        c = ohs.trailing_carry([0.001] * 40)
        self.assertAlmostEqual(c[35], 0.001 * 365.0, places=9)


class SwitchDirection(unittest.TestCase):
    """Обе половины: богатый carry ⇒ панель · бедный carry ⇒ порог."""

    def setUp(self):
        self.axis = [f"2026-01-{d:02d}" for d in range(1, 32)] + \
                    [f"2026-02-{d:02d}" for d in range(1, 29)]

    def test_rich_carry_stays_in_the_panel(self):
        ew = [0.002] * len(self.axis)              # ~73 %/год
        hurdle = {d: 0.05 for d in self.axis}
        st, _ = ohs.ohs_path(self.axis, ew, hurdle)
        self.assertEqual(st[-1], ohs.SIG_PANEL)

    def test_poor_carry_moves_to_the_hurdle(self):
        ew = [0.00001] * len(self.axis)            # ~0,4 %/год
        hurdle = {d: 0.05 for d in self.axis}
        st, _ = ohs.ohs_path(self.axis, ew, hurdle)
        self.assertEqual(st[-1], ohs.SIG_HURDLE)

    def test_missing_quote_freezes_state_instead_of_switching(self):
        """ТРЕТИЙ исход (инв. #17): на незнании не переключаемся ни в одну сторону."""
        ew = [0.00001] * len(self.axis)
        hurdle = {d: 0.05 for d in self.axis}
        del hurdle[self.axis[-1]]
        st, rate = ohs.ohs_path(self.axis, ew, hurdle)
        self.assertIsNone(rate[-1])
        self.assertEqual(st[-1], st[-2])           # состояние ЗАМОРОЖЕНО, а не сброшено


class Accounting(unittest.TestCase):
    def test_turnover_toll_is_charged_on_every_switch(self):
        axis = [f"d{i}" for i in range(10)]
        ew = [0.0] * 10
        rate = [0.0] * 10
        never = [ohs.SIG_PANEL] * 10
        often = [ohs.SIG_PANEL, ohs.SIG_HURDLE] * 5
        quiet = ohs.run_switch(ew, never, rate, 0, 10)
        busy = ohs.run_switch(ew, often, rate, 0, 10)
        self.assertEqual(quiet["turnover_yr"], 0.0)
        self.assertGreater(busy["turnover_yr"], 0.0)
        self.assertLess(busy["apy"], quiet["apy"])   # пошлина ЕСТЬ, а не нарисована

    def test_legacy_constant_leg_pays_the_registry_constant(self):
        axis = [f"d{i}" for i in range(20)]
        ew = [0.0] * 20
        state = [ohs.SIG_HURDLE] * 20
        rate = [0.20] * 20                            # наблюдаемые 20 %
        obs = ohs.run_switch(ew, state, rate, 0, 20)
        leg = ohs.run_switch(ew, state, rate, 0, 20, legacy_rate=ohs.LEGACY_RWA_PCT / 100.0)
        self.assertGreater(obs["apy"], leg["apy"])    # 20 % против 3,4 % — вот и весь предмет §A

    def test_fire_pct_reports_the_share_of_hurdle_days(self):
        axis = [f"d{i}" for i in range(10)]
        state = [ohs.SIG_PANEL] * 5 + [ohs.SIG_HURDLE] * 5
        r = ohs.run_switch([0.0] * 10, state, [0.0] * 10, 0, 10)
        self.assertAlmostEqual(r["fire_pct"], 50.0)

    def test_static_twin_holds_the_declared_share_without_turnover(self):
        twin = ohs.static_twin([0.001] * 20, [0.0] * 20, 0, 20, 0.5)
        self.assertEqual(twin["turnover_yr"], 0.0)
        self.assertAlmostEqual(twin["hurdle_share"], 0.5)


class Geometry(unittest.TestCase):
    def test_blocks_do_not_overlap_and_the_stub_is_not_a_block(self):
        blks, stub = ohs.blocks(852)
        self.assertEqual(len(blks), 4)
        self.assertEqual(blks[0][0], ohs.WARMUP)
        for (a1, b1), (a2, _) in zip(blks, blks[1:]):
            self.assertEqual(b1, a2)
        self.assertEqual(stub, 852 - ohs.WARMUP - 4 * ohs.BLOCK_DAYS)
        self.assertGreater(stub, 0)

    def test_short_window_is_refused_loudly(self):
        with self.assertRaises(ValueError):
            ohs.run_switch([0.0] * 5, [ohs.SIG_PANEL] * 5, [0.0] * 5, 0, 1)

    def test_empty_universe_is_refused_instead_of_averaging_nothing(self):
        with self.assertRaises(ValueError):
            ohs.ew_returns({}, [])


class CensusThirdOutcome(unittest.TestCase):
    def test_uncovered_axis_is_unmeasured_not_clean(self):
        c = ohs.hurdle_census(["2026-01-01"], {})
        self.assertFalse(c["measured"])
        self.assertIn("покрыт", c["why"])

    def test_covered_axis_reports_the_contrast_with_the_constant(self):
        axis = [f"2026-01-{d:02d}" for d in range(1, 11)]
        c = ohs.hurdle_census(axis, {d: 0.10 for d in axis})
        self.assertTrue(c["measured"])
        self.assertAlmostEqual(c["coverage_pct"], 100.0)
        self.assertEqual(c["days_above_legacy"], 10)


class SingleDoor(unittest.TestCase):
    def test_foreign_doors_are_imported_not_copied(self):
        """Тождество — `is`, а не имя: своя копия Calmar/perf вернула бы предмет ADR-774."""
        import edge_xsc_real_panel as xsc
        import edge_real_panel_ensemble as ens
        self.assertIs(ohs.calmar_or_unmeasured, xsc.calmar_or_unmeasured)
        self.assertIs(ohs.perf, ens.perf)
        self.assertIs(ohs.plb_load, ens.plb_load)
        self.assertIs(ohs.book_census, xsc.book_census)
        self.assertIs(ohs.require_straddle, xsc.require_straddle)

    def test_calmar_refuses_below_the_entry_toll(self):
        v, why = ohs.calmar_or_unmeasured(0.10, ohs.ENTRY_TOLL / 2)
        self.assertIsNone(v)
        self.assertIn("пошлин", why)

    def test_advisory_flags_are_declared(self):
        self.assertTrue(ohs.IS_ADVISORY)
        self.assertTrue(ohs.OUTSIDE_RISKPOLICY)

    def test_execution_domain_is_not_imported(self):
        src = (ROOT / "scripts" / "edge_observed_hurdle_switch.py").read_text()
        self.assertNotIn("spa_core.execution", src)
        self.assertIn("LLM_FORBIDDEN", src)


class CliRefusal(unittest.TestCase):
    def test_missing_panel_is_exit_two_not_a_silent_zero(self):
        rc = ohs.main(["--panel-dir", "/private/tmp/ohs_nope",
                       "--history", "/private/tmp/ohs_nope.json"])
        self.assertEqual(rc, 2)


if __name__ == "__main__":
    unittest.main()

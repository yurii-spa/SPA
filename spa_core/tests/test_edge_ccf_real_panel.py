"""Батарея реестра #193 (CCF-REAL) и #194 (CMW).

Сеть не читается, `data/` не читается, живой трек не открывается: все сцены — рукописные
ряды в памяти. Каждая проба отвечает на ОДИН вопрос и названа этим вопросом.

FROZEN-DATE-OK: no-clock — ни одна сцена не спрашивает ни календарь, ни часы: предмет
батареи — арифметика весов, а не свежесть.
"""
# LLM_FORBIDDEN
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
for p in (str(ROOT), str(ROOT / "scripts")):
    if p not in sys.path:
        sys.path.insert(0, p)

import edge_ccf_real_panel as ccf  # noqa: E402
import edge_cmw_window_free as cmw  # noqa: E402
from edge_real_panel_ensemble import _pearson  # noqa: E402


def _panel(n: int = 120) -> dict:
    """Три книги: две СОДВИГАЮЩИЕСЯ, одна ЗАМОРОЖЕННАЯ (плоский ряд)."""
    a = [0.01 if i % 2 == 0 else -0.008 for i in range(n)]
    b = [0.009 if i % 2 == 0 else -0.007 for i in range(n)]   # почти копия a
    c = [0.0] * n                                              # плоская — корреляции НЕТ
    return {"a": a, "b": b, "c": c}


class CorrelationHasAThirdOutcome(unittest.TestCase):
    def test_a_flat_series_has_no_correlation_rather_than_zero(self):
        flat = [0.0] * 40
        moving = [0.01 if i % 3 else -0.02 for i in range(40)]
        self.assertIsNone(ccf.pearson_or_none(flat, moving))

    def test_the_neighbouring_door_answers_zero_on_the_same_input(self):
        """Положительный контроль ПРИЧИНЫ, по которой у #193 своя дверь.

        Если сосед однажды научится третьему исходу, эта проба покраснеет — и тогда свою
        дверь надо будет снимать, а не держать рядом.
        """
        flat = [0.0] * 40
        moving = [0.01 if i % 3 else -0.02 for i in range(40)]
        self.assertEqual(_pearson(flat, moving), 0.0)

    def test_two_moving_series_get_a_number(self):
        v = ccf.pearson_or_none([0.01, -0.02, 0.03, -0.01], [0.02, -0.03, 0.05, -0.02])
        self.assertIsNotNone(v)
        self.assertGreater(v, 0.9)

    def test_too_few_points_is_not_measured(self):
        self.assertIsNone(ccf.pearson_or_none([0.01, 0.02], [0.01, 0.02]))

    def test_mean_pair_corr_is_none_when_every_partner_is_flat(self):
        rets = {"x": [0.01, -0.02, 0.03, -0.01, 0.02], "y": [0.0] * 5, "z": [0.0] * 5}
        self.assertIsNone(ccf.mean_pair_corr(rets, ["x", "y", "z"], "x", 0, 5))

    def test_definable_pairs_counts_only_the_defined_ones(self):
        ok, total = ccf.definable_pairs(_panel(60), ["a", "b", "c"], 0, 60)
        self.assertEqual(total, 3)
        self.assertEqual(ok, 1)      # только пара (a, b); обе пары с плоской c НЕ определены


class WeightsAreCausalAndShaped(unittest.TestCase):
    def test_the_future_cannot_move_todays_weight(self):
        rets = _panel(120)
        path_a, _ = ccf.ccf_weights(rets, ["a", "b", "c"], 20, 0.0)
        tampered = {k: list(v) for k, v in rets.items()}
        for k in tampered:                       # переписан ТОЛЬКО хвост
            tampered[k][80:] = [-0.5] * (120 - 80)
        path_b, _ = ccf.ccf_weights(tampered, ["a", "b", "c"], 20, 0.0)
        self.assertEqual(path_a[:81], path_b[:81])

    def test_a_cut_book_keeps_exactly_half_and_the_rest_goes_to_cash(self):
        rets = _panel(80)
        path, state = ccf.ccf_weights(rets, ["a", "b", "c"], 20, 0.0)
        active = [i for i, s in enumerate(state) if s == ccf.SIG_ACTIVE]
        self.assertTrue(active, "сцена не произвела ни одного активного дня")
        w = path[active[0]]
        n = 3
        cut = [b for b in ("a", "b", "c") if abs(w[b] - ccf.CUT_FACTOR / n) < 1e-12]
        self.assertTrue(cut)
        self.assertAlmostEqual(w["_cash"], len(cut) * (1.0 - ccf.CUT_FACTOR) / n, places=12)
        self.assertAlmostEqual(sum(w[b] for b in ("a", "b", "c")) + w["_cash"], 1.0, places=12)

    def test_the_short_window_outcome_is_its_own_name(self):
        _, state = ccf.ccf_weights(_panel(60), ["a", "b", "c"], 20, 0.0)
        self.assertEqual(state[:20], [ccf.SIG_SHORT] * 20)

    def test_an_all_flat_universe_reports_no_definable_pair_rather_than_cutting(self):
        rets = {"p": [0.0] * 60, "q": [0.0] * 60}
        path, state = ccf.ccf_weights(rets, ["p", "q"], 10, 0.0)
        self.assertEqual(state[30], ccf.SIG_NO_CORR)
        self.assertEqual(path[30]["_cash"], 0.0)

    def test_one_book_universe_is_refused(self):
        with self.assertRaises(ValueError):
            ccf.ccf_weights({"a": [0.0] * 50}, ["a"], 10, 0.0)

    def test_static_twin_refuses_an_empty_window(self):
        path, _ = ccf.ccf_weights(_panel(60), ["a", "b", "c"], 10, 0.0)
        with self.assertRaises(ValueError):
            ccf.static_twin(path, ["a", "b", "c"], 30, 30, 60)


class TheVerdictNeedsEveryHalf(unittest.TestCase):
    def _cell(self, ccf_apy, ccf_dd, ew_apy, ew_dd, tw_apy, tw_dd):
        return ccf.judge_cell({"apy": ccf_apy, "maxdd": ccf_dd},
                              {"apy": ew_apy, "maxdd": ew_dd},
                              {"apy": tw_apy, "maxdd": tw_dd})

    def test_beating_ew_but_not_the_twin_is_not_a_pass(self):
        c = self._cell(0.10, 0.05, 0.05, 0.05, 0.099, 0.05)
        self.assertTrue(c["order_ok"])
        self.assertFalse(c["timing_ok"])
        self.assertFalse(c["cell_ok"])

    def test_beating_both_but_losing_to_the_rwa_floor_is_not_a_pass(self):
        c = self._cell(0.02, 0.05, 0.01, 0.05, 0.01, 0.05)
        self.assertTrue(c["order_ok"] and c["timing_ok"])
        self.assertFalse(c["beats_rwa"])
        self.assertFalse(c["cell_ok"])

    def test_a_worse_tail_is_not_a_pass_even_with_more_apy(self):
        c = self._cell(0.20, 0.09, 0.05, 0.05, 0.05, 0.05)
        self.assertFalse(c["order_ok"])
        self.assertFalse(c["cell_ok"])

    def test_all_three_halves_together_do_pass(self):
        c = self._cell(0.12, 0.04, 0.05, 0.05, 0.06, 0.05)
        self.assertTrue(c["cell_ok"])

    def test_no_cell_at_all_is_unmeasured_not_negative(self):
        self.assertEqual(ccf.overall_verdict([]), "UNMEASURED")

    def test_passing_ew_only_everywhere_is_tilt_not_positive(self):
        cells = [{"cell_ok": False, "order_ok": True}, {"cell_ok": False, "order_ok": True}]
        self.assertEqual(ccf.overall_verdict(cells), "TILT_ONLY")


class SelectionNamesItsOwnThirdOutcome(unittest.TestCase):
    def test_a_rule_that_accepts_a_silent_point_can_never_report_an_empty_constraint(self):
        """НАХОДКА батареи: при `min_fire = 0` третий исход НЕДОСТИЖИМ ПО ПОСТРОЕНИЮ.

        Точка с высоким ρ, не срабатывающая ни разу, тождественна равному весу, её maxDD
        РАВНА maxDD EW, и ограничение «не хуже EW» она удерживает ВСЕГДА. Ветка «ограничение
        пусто» существует, достижимости у неё нет. Проба закрепляет именно это, а не
        «выбор работает».
        """
        n = 200
        # Книги с РАЗНОЙ периодичностью ⇒ взаимная корреляция низкая ⇒ точки с высоким ρ
        # молчат. Первая редакция сцены брала почти-копии (корреляция ≈ 1), у них
        # срабатывает КАЖДАЯ точка, и сцена покраснела ВЕРНО: предпосылки у неё не было.
        rets = {"a": [0.01 if (i // 2) % 2 else -0.012 for i in range(n)],
                "b": [0.011 if (i // 3) % 2 else -0.009 for i in range(n)],
                "c": [0.009 if (i // 5) % 2 else -0.011 for i in range(n)]}
        sel = ccf.select_on_train(rets, list("abc"), 150, n, min_fire=0.0)
        self.assertTrue(sel["constrained"])
        silent = [g for g in sel["grid"] if g["active_share"] == 0.0]
        self.assertTrue(silent, "сцена не обеспечила предпосылку: молчащих точек нет")

    def test_requiring_the_mechanism_to_fire_makes_the_third_outcome_reachable(self):
        """Обратная половина: с порогом срабатывания ветка «ограничение пусто» ДОСТИЖИМА.

        Книги почти-копии (корреляция ≈ 1), поэтому срабатывает КАЖДАЯ точка сетки и ни
        одной молчащей в запасе нет; а снижение экспозиции здесь хвост не уменьшает, потому
        что пошлина оборота рубит дни. Тогда `constrained` ОБЯЗАН стать False.
        """
        n = 200
        rets = {"a": [1e-5 + 1e-6 * (1 if (i // 3) % 2 else -1) for i in range(n)],
                "b": [1e-5 + 1e-6 * (1 if (i // 3) % 2 else -1) for i in range(n)],
                "c": [1e-5 + 1e-6 * (1 if (i // 5) % 2 else -1) for i in range(n)]}
        sel = ccf.select_on_train(rets, list("abc"), 150, n, min_fire=0.9)
        self.assertFalse(sel["constrained"],
                         "сцена не обеспечила предпосылку: срабатывающая точка удержала хвост EW")
        self.assertIn("БЕЗ ограничения", sel["why"])

    def test_a_universe_where_nothing_fires_is_unmeasured_not_a_choice(self):
        """Третий исход самого выбора: механизм на вселенной ВЫКЛЮЧЕН — выбирать нечего."""
        n = 200
        rets = {"a": [0.0] * n, "b": [0.0] * n}
        sel = ccf.select_on_train(rets, ["a", "b"], 150, n, min_fire=0.05)
        self.assertIsNone(sel["L"])
        self.assertIsNone(sel["rho"])
        self.assertEqual(sel["firing_points"], 0)
        self.assertIn("ВЫКЛЮЧЕН", sel["why"])

    def test_the_declared_default_is_not_moved_by_the_new_input(self):
        """Умолчание `min_fire` — объявленное ДО чисел правило записи #193; вход его не трогает."""
        import inspect
        sig = inspect.signature(ccf.select_on_train)
        self.assertEqual(sig.parameters["min_fire"].default, 0.0)


class CorrelationNeverExceedsOne(unittest.TestCase):
    def test_two_near_identical_series_do_not_correlate_above_one(self):
        """Первая редакция двери отдавала 1.0000000000000002 и ПЕРЕХОДИЛА порог ρ = 1,0."""
        a = [0.01 if i % 2 == 0 else -0.008 for i in range(40)]
        b = [0.009 if i % 2 == 0 else -0.007 for i in range(40)]
        v = ccf.pearson_or_none(a, b)
        self.assertLessEqual(v, 1.0)
        self.assertGreater(v, 0.999)

    def test_an_unreachable_threshold_leaves_the_signal_silent(self):
        _, state = ccf.ccf_weights(_panel(80), ["a", "b", "c"], 20, 1.0)
        self.assertEqual(set(state[20:]), {ccf.SIG_NO_CUT})

    def test_a_perfectly_anticorrelated_pair_does_not_go_below_minus_one(self):
        a = [0.01 if i % 2 == 0 else -0.008 for i in range(40)]
        self.assertGreaterEqual(ccf.pearson_or_none(a, [-x for x in a]), -1.0)


class CmwHasNoFreeParameterAndOneDoor(unittest.TestCase):
    def test_the_mix_imports_the_193_door_rather_than_copying_it(self):
        self.assertIs(cmw.ccf_weights, ccf.ccf_weights)
        self.assertIs(cmw.static_twin, ccf.static_twin)
        self.assertIs(cmw.equal_path, ccf.equal_path)

    def test_the_mix_is_the_arithmetic_mean_of_the_three_window_paths(self):
        rets = _panel(140)
        books = ["a", "b", "c"]
        mixed, states = cmw.mix_weights(rets, books)
        paths = [ccf.ccf_weights(rets, books, L, cmw.RHO_FIXED)[0] for L in cmw.L_MIX]
        for i in (0, 35, 70, 139):
            for k in books + ["_cash"]:
                self.assertAlmostEqual(
                    mixed[i][k], sum(p[i].get(k, 0.0) for p in paths) / len(paths), places=12)
        self.assertEqual(sorted(states), sorted(cmw.L_MIX))

    def test_an_empty_window_set_is_refused_rather_than_averaged(self):
        with self.assertRaises(ValueError):
            cmw.mix_weights(_panel(60), ["a", "b", "c"], windows=())

    def test_blocks_do_not_overlap_and_the_tail_is_named(self):
        blks, tail = cmw.blocks_of(852, warmup=30, size=180)
        self.assertEqual(len(blks), 4)
        self.assertEqual(blks[0][0], 30)
        for (lo1, hi1), (lo2, _) in zip(blks, blks[1:]):
            self.assertEqual(hi1, lo2)
        self.assertEqual(tail, 852 - 30 - 4 * 180)
        self.assertGreater(tail, 0, "сцена обязана иметь НЕСУДИМЫЙ хвост, иначе она его не проверяет")

    def test_too_few_blocks_is_unmeasured_not_negative(self):
        rows = [{"dd_ok": True, "apy_ok": True, "timing_ok": True} for _ in range(3)]
        self.assertEqual(cmw.verdict_of(rows), "UNMEASURED")

    def test_one_bad_tail_block_sinks_the_whole_rule(self):
        rows = [{"dd_ok": True, "apy_ok": True, "timing_ok": True} for _ in range(4)]
        rows[2]["dd_ok"] = False
        self.assertEqual(cmw.verdict_of(rows), "NEGATIVE")

    def test_two_of_four_on_timing_is_not_enough(self):
        rows = [{"dd_ok": True, "apy_ok": True, "timing_ok": i < 2} for i in range(4)]
        self.assertEqual(cmw.verdict_of(rows), "NEGATIVE")

    def test_three_of_four_on_apy_and_timing_with_a_clean_tail_is_a_candidate(self):
        rows = [{"dd_ok": True, "apy_ok": i > 0, "timing_ok": i > 0} for i in range(4)]
        self.assertEqual(cmw.verdict_of(rows), "CANDIDATE")


class BothToolsRefuseAMissingPanel(unittest.TestCase):
    def test_ccf_main_returns_two_when_the_panel_is_absent(self):
        self.assertEqual(ccf.main(["--panel-dir", "/tmp/spa-no-such-panel-193"]), 2)

    def test_cmw_main_returns_two_when_the_panel_is_absent(self):
        self.assertEqual(cmw.main(["--panel-dir", "/tmp/spa-no-such-panel-194"]), 2)


class TheToolsStayAdvisory(unittest.TestCase):
    def test_both_declare_themselves_outside_riskpolicy(self):
        for mod in (ccf, cmw):
            self.assertTrue(mod.IS_ADVISORY)
            self.assertTrue(mod.OUTSIDE_RISKPOLICY)

    def test_neither_imports_the_execution_domain(self):
        for name in ("scripts/edge_ccf_real_panel.py", "scripts/edge_cmw_window_free.py"):
            src = (ROOT / name).read_text(encoding="utf-8")
            self.assertNotIn("spa_core.execution", src)
            self.assertNotIn("spa_core/execution", src.replace("spa_core/execution не импортирован", ""))


if __name__ == "__main__":
    unittest.main()

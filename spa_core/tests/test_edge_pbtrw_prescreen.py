"""Контроли прибора идей #177 PBTRW / #178 SB3 (`scripts/edge_pbtrw_prescreen.py`).

Каждый тест — положительный контроль над конкретным утверждением записи реестра, и у
каждого утверждения проверяются ОБЕ стороны: там, где прибор обязан молчать, и там,
где он обязан ответить ИНАЧЕ. Проверка «функция вернула что-то» контролем не является.

Даты в синтетических сценах производятся от ОБЪЯВЛЕННОГО якоря и живут по обе стороны
шва `REAL_OOS_SPLIT`, который ИМПОРТИРОВАН из прибора, а не перепечатан: сдвинь он —
сцены поедут вместе с ним, а не покраснеют от календаря.
"""
# LLM_FORBIDDEN
from __future__ import annotations

import ast
import datetime
import json
import unittest
from pathlib import Path

import importlib.util

MODULE_PATH = Path(__file__).resolve().parents[2] / "scripts" / "edge_pbtrw_prescreen.py"


def _load_module(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader, f"не удалось ввезти {path}"
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


P = _load_module(MODULE_PATH, "edge_pbtrw_prescreen")


def _axis(n: int, start: str) -> list:
    d0 = datetime.date.fromisoformat(start)
    return [d0 + datetime.timedelta(days=i) for i in range(n)]


class ThirdOutcomeOfTheScreen(unittest.TestCase):
    """Calmar рукава без наблюдённой просадки — НЕ ИЗМЕРЕН, а не ∞ и не 0."""

    def setUp(self) -> None:
        self.dates = _axis(400, "2024-07-01")
        # quiet: никогда не вниз. drawdown: регулярно вниз.
        self.rets = {
            "quiet": [0.0] + [0.0003] * 399,
            "drawdown": [0.0] + [(-0.01 if i % 7 == 0 else 0.0012) for i in range(399)],
        }

    def test_arm_without_an_observed_down_day_is_unmeasured_with_a_named_reason(self) -> None:
        screen = P.screen_arms(self.dates, self.rets)
        self.assertFalse(screen["quiet"]["measured"])
        self.assertIsNone(screen["quiet"]["calmar"])
        self.assertIn("НЕ НАБЛЮДЁН", screen["quiet"]["reason"])

    def test_arm_with_an_observed_down_day_is_measured(self) -> None:
        """Обратная половина: иначе «НЕ ИЗМЕРЕН» был бы ответом про любой рукав."""
        screen = P.screen_arms(self.dates, self.rets)
        self.assertTrue(screen["drawdown"]["measured"])
        self.assertIsNotNone(screen["drawdown"]["calmar"])
        self.assertIsNone(screen["drawdown"]["reason"])

    def test_both_unmeasured_policies_are_declared_and_they_DIFFER(self) -> None:
        screen = P.screen_arms(self.dates, self.rets)
        refuse = P.admitted_set(screen, 0.0, "refuse")
        admit = P.admitted_set(screen, 0.0, "admit")
        self.assertNotIn("quiet", refuse)
        self.assertIn("quiet", admit)
        self.assertNotEqual(refuse, admit)

    def test_unknown_policy_refuses_instead_of_guessing(self) -> None:
        screen = P.screen_arms(self.dates, self.rets)
        with self.assertRaises(ValueError):
            P.admitted_set(screen, 1.0, "whatever")

    def test_a_short_window_is_unmeasured_too(self) -> None:
        screen = P.screen_arms(self.dates[:1], {k: v[:1] for k, v in self.rets.items()})
        for arm in self.rets:
            self.assertFalse(screen[arm]["measured"])
            self.assertIn("короче", screen[arm]["reason"])


class CausalityOfTheTrainScreen(unittest.TestCase):
    """Отбор `train` не имеет права знать TEST-половину, отбор `full` — обязан."""

    def setUp(self) -> None:
        self.dates = _axis(900, "2024-07-01")
        base = [0.0] + [0.0004] * 899
        self.rets = {"a": list(base), "b": list(base)}
        self.rets["b"][5] = -0.02          # просадка ДО шва — видна обоим режимам

    def _poison_after_split(self, rets: dict) -> dict:
        out = {k: list(v) for k, v in rets.items()}
        cut = datetime.date.fromisoformat(P.OOS_SPLIT)
        for i, d in enumerate(self.dates):
            if d >= cut:
                out["a"][i] = -0.02        # катастрофа ТОЛЬКО после шва
        return out

    def test_train_screen_does_not_change_when_post_split_data_changes(self) -> None:
        before = P.screen_arms(self.dates, self.rets, upto=P.OOS_SPLIT)
        after = P.screen_arms(self.dates, self._poison_after_split(self.rets), upto=P.OOS_SPLIT)
        self.assertEqual(before, after)

    def test_full_screen_DOES_change_when_post_split_data_changes(self) -> None:
        """Обратная половина: равенство в обоих режимах означало бы, что окно не режется."""
        before = P.screen_arms(self.dates, self.rets, upto=None)
        after = P.screen_arms(self.dates, self._poison_after_split(self.rets), upto=None)
        self.assertNotEqual(before, after)


class BasketGeometry(unittest.TestCase):
    def setUp(self) -> None:
        self.dates = _axis(500, "2024-07-01")
        self.rets = {
            "good": [0.0] + [(0.0006 if i % 5 else -0.001) for i in range(499)],
            "bad": [0.0] + [(-0.02 if i % 3 == 0 else 0.0002) for i in range(499)],
        }

    def test_single_arm_btrw_is_bitwise_the_static_single_arm_portfolio(self) -> None:
        """«При n=1 это static #3» — проверяемое тождество, а не формулировка заказа."""
        eq_b, hist = P.btrw_curve(self.dates, self.rets, ["good"])
        eq_s = P.single_arm_curve(self.dates, self.rets, "good")
        self.assertEqual(eq_b, eq_s)
        self.assertEqual(set(hist), {"good"})
        self.assertTrue(all(abs(w - 1.0) < 1e-12 for w in hist["good"]))

    def test_an_arm_outside_the_basket_carries_EXACTLY_zero(self) -> None:
        eq_only_good, _ = P.btrw_curve(self.dates, self.rets, ["good"])
        eq_with_bad, _ = P.btrw_curve(self.dates, self.rets, ["good", "bad"])
        self.assertEqual(eq_only_good, P.single_arm_curve(self.dates, self.rets, "good"))
        self.assertNotEqual(eq_only_good, eq_with_bad)   # обратная половина

    def test_weights_renormalise_over_the_basket_only(self) -> None:
        _eq, hist = P.btrw_curve(self.dates, self.rets, ["good", "bad"])
        for i in range(len(self.dates)):
            self.assertAlmostEqual(sum(hist[a][i] for a in ("good", "bad")), 1.0, places=12)

    def test_empty_basket_yields_NOTHING_not_zeros(self) -> None:
        eq, hist = P.btrw_curve(self.dates, self.rets, [])
        self.assertEqual(eq, [])
        self.assertEqual(hist, {})

    def test_memory_off_is_a_control_that_actually_differs(self) -> None:
        on, _ = P.btrw_curve(self.dates, self.rets, ["good", "bad"], use_memory=True)
        off, _ = P.btrw_curve(self.dates, self.rets, ["good", "bad"], use_memory=False)
        self.assertNotEqual(on, off)


class GridShape(unittest.TestCase):
    def setUp(self) -> None:
        self.dates = _axis(900, "2024-07-01")
        self.rets = {
            "steady": [0.0] + [(0.0007 if i % 11 else -0.0004) for i in range(899)],
            "rough": [0.0] + [(-0.03 if i % 4 == 0 else 0.0009) for i in range(899)],
        }

    def test_a_higher_threshold_admits_a_SUBSET(self) -> None:
        screen = P.screen_arms(self.dates, self.rets, upto=P.OOS_SPLIT)
        prev = None
        for thr in sorted(P.THRESHOLDS):
            cur = set(P.admitted_set(screen, thr, "refuse"))
            if prev is not None:
                self.assertTrue(cur <= prev, f"порог {thr} допустил имя, которого не было ниже")
            prev = cur

    def test_an_empty_cell_is_unmeasured_and_carries_no_metrics(self) -> None:
        screen = P.screen_arms(self.dates, self.rets, upto=P.OOS_SPLIT)
        self.assertEqual(P.admitted_set(screen, 1e9, "refuse"), [])
        rows, _ = P.grid(self.dates, self.rets, "train")
        self.assertTrue(rows)
        for r in rows:
            if r["n"] == 0:
                self.assertIsNone(r["pbtrw"])
                self.assertIsNone(r["ew_admitted"])
                self.assertIn("НЕ ИЗМЕРЕНО", r["unmeasured"])

    def test_unknown_screen_mode_refuses(self) -> None:
        with self.assertRaises(ValueError):
            P.grid(self.dates, self.rets, "sometimes")


class PanelDirIsAnInput(unittest.TestCase):
    """Каталог панели — ВХОД; нечитаемый каталог есть ТРЕТИЙ исход, а не ноль."""

    def test_unreadable_panel_is_unmeasured_with_the_directory_NAMED(self) -> None:
        missing = Path("/nonexistent") / "spa-pbtrw-no-such-panel"
        rep = P.real_panel_report(missing)
        self.assertFalse(rep["measured"])
        self.assertEqual(rep["panel_dir"], str(missing))
        self.assertTrue(rep["reason"])

    def test_a_readable_panel_is_measured(self) -> None:
        """Обратная половина: иначе «НЕ ИЗМЕРЕНО» было бы ответом про любой каталог."""
        with _synthetic_panel() as panel_dir:
            rep = P.real_panel_report(panel_dir)
            self.assertTrue(rep["measured"], rep.get("reason"))
            self.assertEqual(rep["panel_dir"], str(panel_dir))
            self.assertGreaterEqual(len(rep["books"]), 2)


class DeadWeightCensus(unittest.TestCase):
    """Книга с ОДНИМ значением возврата на всю половину — ЗАМОРОЖЕНА, а не тиха."""

    def test_census_names_the_frozen_book_and_not_the_moving_one(self) -> None:
        with _synthetic_panel() as panel_dir:
            cen = P.dead_weight_census(panel_dir)
        self.assertIn("frozen_book", cen["frozen_on_test"])
        self.assertNotIn("moving_book", cen["frozen_on_test"])
        self.assertIn("moving_book", cen["drawdown_capable_on_test"])
        self.assertNotIn("frozen_book", cen["drawdown_capable_on_test"])
        self.assertEqual(cen["per_book"]["frozen_book"]["distinct_returns"], 1)
        self.assertEqual(cen["per_book"]["frozen_book"]["down_days"], 0)
        self.assertGreater(cen["per_book"]["moving_book"]["down_days"], 0)

    def test_a_book_that_never_falls_is_NOT_called_frozen(self) -> None:
        """Третье состояние: двигается, но вниз НЕ ХОДИТ — это не заморозка."""
        with _synthetic_panel() as panel_dir:
            cen = P.dead_weight_census(panel_dir)
        row = cen["per_book"]["rising_book"]
        self.assertFalse(row["frozen"])
        self.assertFalse(row["can_draw_down"])
        self.assertGreater(row["distinct_returns"], 1)


class SeamIsAnInput(unittest.TestCase):
    """Шов реальной панели — ВХОД, а не константа: оба объявленных шва меряются."""

    def test_two_declared_seams_exist_and_differ(self) -> None:
        self.assertGreaterEqual(len(P.REAL_SPLITS), 2)
        self.assertEqual(len(set(P.REAL_SPLITS)), len(P.REAL_SPLITS))
        self.assertIn(P.REAL_OOS_SPLIT, P.REAL_SPLITS)

    def test_census_answers_about_the_seam_it_was_GIVEN(self) -> None:
        with _synthetic_panel() as panel_dir:
            a = P.dead_weight_census(panel_dir, split=P.REAL_SPLITS[0])
            b = P.dead_weight_census(panel_dir, split=P.REAL_SPLITS[1])
        self.assertEqual(a["oos_split"], P.REAL_SPLITS[0])
        self.assertEqual(b["oos_split"], P.REAL_SPLITS[1])
        self.assertNotEqual(a["per_book"]["moving_book"]["test_days"],
                            b["per_book"]["moving_book"]["test_days"])

    def test_report_answers_about_the_seam_it_was_GIVEN(self) -> None:
        with _synthetic_panel() as panel_dir:
            a = P.real_panel_report(panel_dir, split=P.REAL_SPLITS[0])
            b = P.real_panel_report(panel_dir, split=P.REAL_SPLITS[1])
        self.assertTrue(a["measured"] and b["measured"])
        self.assertEqual(a["oos_split"], P.REAL_SPLITS[0])
        self.assertEqual(b["oos_split"], P.REAL_SPLITS[1])
        self.assertNotEqual(a["screen_train"]["moving_book"]["calmar"],
                            b["screen_train"]["moving_book"]["calmar"])

    def test_the_seam_reaches_the_METRICS_not_only_the_screen(self) -> None:
        """Полуинъекция — та же бомба: шов, дошедший до отбора и НЕ дошедший до
        разреза кривой, оставляет TRAIN/TEST-числа отвечающими про чужое окно.
        Мутация «btrw176._split(..., REAL_OOS_SPLIT)» ВЫЖИЛА у первой редакции
        этих сцен — они смотрели только на отбор."""
        with _synthetic_panel() as panel_dir:
            a = P.real_panel_report(panel_dir, split=P.REAL_SPLITS[0])
            b = P.real_panel_report(panel_dir, split=P.REAL_SPLITS[1])
        for book in ("moving_book", "rising_book"):
            self.assertNotEqual(a["per_arm"][book]["test"]["apy"],
                                b["per_arm"][book]["test"]["apy"],
                                f"{book}: TEST-метрика не изменилась от смены шва")
            self.assertNotEqual(a["per_arm"][book]["train"]["apy"],
                                b["per_arm"][book]["train"]["apy"],
                                f"{book}: TRAIN-метрика не изменилась от смены шва")


class GeneratorTautology(unittest.TestCase):
    """Утверждение записи #178: на ФИКСТУРЕ порядок по Calmar = порядок по спецификации."""

    def test_declared_ratio_order_equals_train_calmar_order(self) -> None:
        taut = P.generator_tautology()
        self.assertTrue(taut["measured"], taut.get("reason"))
        series = P.btrw176._load_fixture()
        dates, returns = P.btrw176._build_returns(series)
        screen = P.screen_arms(dates, returns, upto=P.OOS_SPLIT)
        by_declared = sorted(
            taut["declared"], key=lambda a: -(taut["declared"][a]["declared_ratio"] or -1e9))
        by_calmar = sorted(
            P.STRATEGIES,
            key=lambda a: -(screen[a]["calmar"] if screen[a]["measured"] else -1e9))
        self.assertEqual(by_declared, by_calmar)


class ReuseNotCopy(unittest.TestCase):
    """Линейка одна: метрики, шов и возвраты ИМПОРТИРОВАНЫ у прибора #176."""

    def setUp(self) -> None:
        self.tree = ast.parse(MODULE_PATH.read_text(encoding="utf-8"))

    def test_the_module_imports_the_176_instrument(self) -> None:
        # мерка считает И имя модуля, И ввезённые из него имена: `from scripts import X`
        # прячет X в `node.names`, и мерка, смотрящая только на `node.module`, ответила бы
        # «не ввезён» о ввезённом — дефект был бы У МЕРКИ, а не у прибора.
        names = set()
        for node in ast.walk(self.tree):
            if isinstance(node, ast.ImportFrom):
                if node.module:
                    names.add(node.module)
                names.update(a.name for a in node.names)
            elif isinstance(node, ast.Import):
                names.update(a.name for a in node.names)
        self.assertTrue(any("edge_btrw_crisis_memory" in n for n in names), sorted(names))

    def test_the_module_does_NOT_define_its_own_metric_doors(self) -> None:
        defined = {n.name for n in ast.walk(self.tree)
                   if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))}
        for forbidden in ("_perf", "_split", "_build_returns", "_load_fixture", "_window_map"):
            self.assertNotIn(forbidden, defined,
                             f"{forbidden} переопределён — две линейки вместо одной")


# ── синтетическая панель: сцена для §3/§4 без живых данных ────────────────────
import contextlib  # noqa: E402
import tempfile  # noqa: E402


@contextlib.contextmanager
def _synthetic_panel():
    """Три книги по 300 дней, страддл шва `REAL_OOS_SPLIT` (импортирован, не вписан).

    frozen_book  — равная марка всю TEST-половину (ЗАМОРОЖЕНА);
    moving_book  — ходит в обе стороны (просадка ИЗМЕРИМА);
    rising_book  — двигается, но вниз НЕ ХОДИТ (третье состояние).
    """
    # Ось накрывает ОБА объявленных шва (`REAL_SPLITS`), иначе сцена отвечала бы
    # только про один из них, а второй молча оставался бы без контроля.
    cut = datetime.date.fromisoformat(min(P.REAL_SPLITS))
    last = datetime.date.fromisoformat(max(P.REAL_SPLITS))
    start = cut - datetime.timedelta(days=200)
    n_days = (last - start).days + 200
    dates = [start + datetime.timedelta(days=i) for i in range(n_days)]
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        specs = {
            "frozen_book": lambda i, d: (0.0 if d >= cut else (0.001 if i % 9 else -0.002)),
            "moving_book": lambda i, d: (0.0012 if i % 6 else -0.004),
            "rising_book": lambda i, d: (0.0005 if i % 2 else 0.0009),
        }
        for book, fn in specs.items():
            eq = 100_000.0
            lines = []
            for i, d in enumerate(dates):
                if i:
                    eq *= (1.0 + fn(i, d))
                lines.append(json.dumps({"date": d.isoformat(), "equity_usd": round(eq, 6),
                                         "phase": "backtest"}))
            (root / book).mkdir(parents=True, exist_ok=True)
            (root / book / "realized_series.jsonl").write_text("\n".join(lines) + "\n")
        yield root


if __name__ == "__main__":
    unittest.main()

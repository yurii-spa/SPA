"""Батарея прибора #188 FSC (`scripts/edge_fsc_forward_stress.py`).

ЧТО ЭТА БАТАРЕЯ ПРОВЕРЯЕТ И ЧЕГО НЕ ПРОВЕРЯЕТ

Предмет — ПРИБОР, а не число панели. Реальная панель `data/aggressive_lab/` в git НЕ
лежит (runtime-артефакт), поэтому ни одна сцена её не читает: тест, зависящий от
неверсионированных данных, был бы красным в CI ПО ПОСТРОЕНИЮ, а скип сделал бы «не
измерено» неотличимым от «прошло» (урок #465). Живое число #188 снято CLI и записано
в реестр вместе с датой; здесь — ПОВЕДЕНИЕ прибора на синтетических сценах.

У каждого отказа есть обратная половина: сцена, где тот же прибор ОТВЕЧАЕТ. Проверка,
никогда не видевшая обоих исходов, не различает ничего (`.claude/rules/deployment.md`).
"""
# LLM_FORBIDDEN
from __future__ import annotations

import importlib.util
import json
import sys
import unittest
from pathlib import Path
from typing import Dict, List, Optional, Sequence

ROOT = Path(__file__).resolve().parents[2]
for _p in (str(ROOT), str(ROOT / "scripts")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import edge_frozen_mark_provenance as FMP  # noqa: E402
import edge_srw_real_panel as SRW  # noqa: E402
import edge_fsc_forward_stress as FSC  # noqa: E402


# ───────────────────────────── сцены ─────────────────────────────
def _day(i: int) -> str:
    """Календарная дата i-го дня ряда. Якорь литеральный намеренно: предметом здесь
    является ПОРЯДОК строк, а не сегодняшнее число (`FROZEN-DATE-OK: ось сцены —
    порядковый номер дня, стенные часы в приборе не читаются ни разу)."""
    import datetime
    return (datetime.date(2026, 1, 1) + datetime.timedelta(days=i)).isoformat()


def write_book(panel: Path, book: str, rets: Sequence[float], *,
               phase: str = "forward", mark: Optional[str] = "realized_backtest_series",
               mark_values: Optional[Sequence[float]] = None,
               bt_rets: Optional[Sequence[float]] = None) -> None:
    """Положить книгу: forward-блок из `rets` (+ при желании backtest-блок из `bt_rets`).

    Первая строка блока — точка входа, поэтому строк на единицу больше, чем доходностей.
    """
    d = panel / book
    d.mkdir(parents=True, exist_ok=True)
    rows: List[dict] = []
    k = 0
    for name, series in (("backtest", bt_rets), (phase, rets)):
        if series is None:
            continue
        eq = 100_000.0
        for i, r in enumerate([0.0] + list(series)):
            eq *= (1.0 + r)
            row = {"date": _day(k), "equity_usd": eq, "phase": name,
                   "mtm_today_pct": (mark_values[i % len(mark_values)]
                                     if mark_values else 0.0)}
            if mark is not None:
                row["mtm_source"] = mark
            else:
                row["mtm_source"] = None
            rows.append(row)
            k += 1
    (d / "realized_series.jsonl").write_text(
        "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")


def flat_panel(tmp: Path, *, days: int = 140, stress_days: int = 0,
               eth_stress_days: int = 0, n_quiet: int = 8,
               stress_carrier: str = "lrt_neutral") -> Path:
    """Панель из 10 книг: восемь тихо начисляют, двое роняют по ОТДЕЛЬНОМУ счётчику.

    `stress_days` — падения носителя `stress_carrier`; `eth_stress_days` — падения
    `eth_directional`. Счётчики РАЗДЕЛЬНЫЕ нарочно: сцена «падает только eth» обязана
    быть отличима от «падают оба», иначе вычитание eth из вселенной не проверено ничем.
    Величина падения (−5 %) заведомо перевешивает начисление остальных и под порог
    не подгонялась.
    """
    panel = tmp / "aggressive_lab"
    for i in range(n_quiet):
        write_book(panel, f"quiet_{i}", [0.0001] * days)
    write_book(panel, FSC.ETH_BOOK,
               [(-0.05 if i < eth_stress_days else 0.0001) for i in range(days)])
    write_book(panel, stress_carrier,
               [(-0.05 if i < stress_days else 0.0001) for i in range(days)])
    return panel


# ───────────────────────────── сами проверки ─────────────────────────────
class OrderThreshold(unittest.TestCase):
    def test_the_threshold_is_the_one_the_order_declared_not_one_invented_here(self) -> None:
        # заказ #187 §6 п.2: «≥ 30 таких дней на окне»
        self.assertEqual(FSC.ORDER_MIN_STRESS_DAYS, 30)
        self.assertEqual(FSC.ETH_BOOK, "eth_directional")

    def test_the_stress_definition_is_the_SAME_OBJECT_as_186_187(self) -> None:
        """Своя копия определения стресс-дня сделала бы число несравнимым с #187.

        Сверяется ТОЖДЕСТВО объекта (`is`), а не имя: мутант со своей `def` того же
        имени пережил бы сверку `__qualname__` (урок приёмки #1385).
        """
        self.assertIs(FSC.asynchrony_census, SRW.asynchrony_census)
        self.assertIs(FSC.ew_returns, SRW.ew_returns)
        self.assertEqual(FSC.T_STRESS, SRW.T_STRESS)
        self.assertIs(FSC.mark_source_census, FMP.mark_source_census)

    def test_the_prober_never_reads_the_wall_clock(self) -> None:
        src = (ROOT / "scripts" / "edge_fsc_forward_stress.py").read_text(encoding="utf-8")
        for door in ("datetime.now", "date.today", "time.time("):
            self.assertNotIn(door, src, f"прибор спросил стенные часы через {door}")


class ThirdOutcomes(unittest.TestCase):
    """Каждый объявленный третий исход — ОТКАЗ С ПРИЧИНОЙ, и ни один не возвращает число."""

    def setUp(self) -> None:
        import tempfile
        self.tmp = Path(tempfile.mkdtemp(prefix="fsc188-"))

    def test_an_unreadable_block_is_unmeasured_not_zero(self) -> None:
        with self.assertRaises(FSC.Unmeasured) as cm:
            FSC.forward_axis(self.tmp / "nothing_here")
        self.assertIn("не прочитан", str(cm.exception))

    def test_a_single_book_is_refused(self) -> None:
        panel = self.tmp / "one"
        write_book(panel, FSC.ETH_BOOK, [0.0001] * 140)
        with self.assertRaises(FSC.Unmeasured) as cm:
            FSC.forward_axis(panel)
        self.assertIn("одной книги", str(cm.exception))

    def test_a_short_window_is_unmeasured_and_names_the_absolute_count(self) -> None:
        panel = flat_panel(self.tmp / "short", days=60)
        with self.assertRaises(FSC.Unmeasured) as cm:
            FSC.forward_axis(panel)
        why = str(cm.exception)
        self.assertIn(str(FSC.MIN_WINDOW), why)
        self.assertIn("другой вопрос", why)

    def test_a_long_enough_window_IS_measured_the_other_half(self) -> None:
        panel = flat_panel(self.tmp / "long", days=FSC.MIN_WINDOW + 5)
        axis, rets, books = FSC.forward_axis(panel)
        self.assertGreaterEqual(len(axis), FSC.MIN_WINDOW)
        self.assertEqual(len(books), 10)
        self.assertEqual(len(rets[FSC.ETH_BOOK]), len(axis))

    def test_a_panel_without_the_eth_book_is_refused(self) -> None:
        panel = self.tmp / "noeth"
        for i in range(4):
            write_book(panel, f"quiet_{i}", [0.0001] * 140)
        with self.assertRaises(FSC.Unmeasured) as cm:
            FSC.forward_axis(panel)
        self.assertIn(FSC.ETH_BOOK, str(cm.exception))
        self.assertIn("другой вопрос", str(cm.exception))

    def test_a_mark_jump_inside_the_block_is_refused_the_door_125_does_not_check_it(self) -> None:
        """Дверь #125 разрыв внутри блока НЕ проверяет — поэтому вопрос задаётся здесь."""
        panel = flat_panel(self.tmp / "jump", days=140)
        write_book(panel, "quiet_0", [0.0001] * 70 + [2.0] + [0.0001] * 69)
        with self.assertRaises(FSC.Unmeasured) as cm:
            FSC.forward_axis(panel)
        self.assertIn("разрыв марки", str(cm.exception))

    def test_a_block_without_a_jump_passes_the_other_half(self) -> None:
        panel = flat_panel(self.tmp / "nojump", days=140)
        jumps = {b: j for b, j in FSC.jump_census(panel).items() if j}
        self.assertEqual(jumps, {}, "сцена без разрыва не должна их находить")
        self.assertEqual(len(FSC.forward_axis(panel)[0]), 140)


class VerdictBothWays(unittest.TestCase):
    def setUp(self) -> None:
        import tempfile
        self.tmp = Path(tempfile.mkdtemp(prefix="fsc188v-"))

    def test_fewer_than_the_threshold_closes_the_axis(self) -> None:
        panel = flat_panel(self.tmp / "closed", days=140, stress_days=5)
        rep = FSC.run(panel, verbose=False)
        self.assertEqual(rep["verdict"], FSC.AXIS_CLOSED)
        self.assertEqual(rep["stress_days_ex_eth"], 5)
        self.assertIn("ЗАКРЫТА", rep["why"])

    def test_at_or_above_the_threshold_opens_it_the_other_half(self) -> None:
        panel = flat_panel(self.tmp / "open", days=140,
                           stress_days=FSC.ORDER_MIN_STRESS_DAYS)
        rep = FSC.run(panel, verbose=False)
        self.assertEqual(rep["verdict"], FSC.AXIS_OPEN)
        self.assertEqual(rep["stress_days_ex_eth"], FSC.ORDER_MIN_STRESS_DAYS)

    def test_the_count_is_taken_WITHOUT_the_eth_book(self) -> None:
        """Стресс, который делает ОДНА eth_directional, заказом не засчитывается."""
        panel = flat_panel(self.tmp / "ethonly", days=140,
                           stress_days=0, eth_stress_days=40)
        rep = FSC.run(panel, verbose=False)
        self.assertGreater(rep["stress_days_all"], 0, "сцена обязана дать стресс на U_all")
        self.assertEqual(rep["stress_days_ex_eth"], 0)
        self.assertEqual(rep["verdict"], FSC.AXIS_CLOSED)

    def test_a_circular_axis_is_NAMED_even_when_the_count_passes(self) -> None:
        """Урок #187: счёт выше порога, но держится на ОДНОЙ книге — это названо."""
        panel = flat_panel(self.tmp / "circ", days=140, stress_days=40)
        rep = FSC.run(panel, verbose=False)
        self.assertEqual(rep["verdict"], FSC.AXIS_OPEN)
        self.assertTrue(rep["circular"], "ось держится на одной книге и это не названо")
        self.assertEqual(rep["loo_worst"]["book"], "lrt_neutral")
        self.assertIn("кругова", rep["why"])

    def test_a_two_day_window_is_refused_not_counted(self) -> None:
        panel = flat_panel(self.tmp / "tiny", days=140, stress_days=1)
        _, rets, books = FSC.forward_axis(panel)
        with self.assertRaises(FSC.Unmeasured) as cm:
            FSC.stress_count(rets, books, 0, 1)
        self.assertIn("не ответ", str(cm.exception))
        with self.assertRaises(FSC.Unmeasured):
            FSC.stress_count(rets, [], 0, 100)

    def test_leave_one_out_covers_every_book_and_keeps_two_in_the_rest(self) -> None:
        panel = flat_panel(self.tmp / "loo", days=140, stress_days=40)
        axis, rets, books = FSC.forward_axis(panel)
        loo = FSC.leave_one_out(rets, books, 0, len(axis))
        self.assertEqual([b for b, _ in sorted(loo)], sorted(books))
        self.assertEqual(FSC.leave_one_out(rets, books[:2], 0, len(axis)), [])


class WaitingHelpsIsItsOwnQuestion(unittest.TestCase):
    """«Появятся ли данные» — ОТДЕЛЬНЫЙ вопрос; у него ТРИ исхода, и они различимы."""

    def setUp(self) -> None:
        import tempfile
        self.tmp = Path(tempfile.mkdtemp(prefix="fsc188w-"))

    def test_no_daily_mark_means_waiting_will_NOT_open_it(self) -> None:
        panel = flat_panel(self.tmp / "nomark", days=140, stress_days=1)
        for b in sorted(p.name for p in panel.iterdir()):
            write_book(panel, b, [0.0001] * 140, mark=None)
        rep = FSC.run(panel, verbose=False)
        self.assertIs(rep["waiting_helps"], False)
        self.assertEqual(rep["mark_census"]["n_observed"], 0)
        self.assertIn("ОЖИДАНИЕ её не откроет", rep["why"])
        # сколько книг спрошено — ИЗМЕРЕНО, а не вписано константой
        self.assertIn(f"0 из {rep['mark_census']['n_read']}", rep["why"])
        self.assertEqual(rep["mark_census"]["n_read"], 10)

    def test_an_observed_daily_mark_means_waiting_CAN_the_other_half(self) -> None:
        panel = self.tmp / "observed"
        vals = [0.01 * i for i in range(1, 140)]
        for i in range(9):
            write_book(panel, f"quiet_{i}", [0.0001] * 140, mark_values=vals)
        write_book(panel, FSC.ETH_BOOK, [0.0001] * 140, mark_values=vals)
        rep = FSC.run(panel, verbose=False)
        self.assertIs(rep["waiting_helps"], True)
        self.assertGreater(rep["mark_census"]["n_observed"], 0)
        self.assertIn("данные ПОЯВЯТСЯ", rep["why"])

    def test_a_silent_154_door_is_UNMEASURED_not_a_guess_in_either_direction(self) -> None:
        panel = flat_panel(self.tmp / "silent", days=140, stress_days=1)
        boom = lambda *a, **k: (_ for _ in ()).throw(RuntimeError("дверь молчит"))
        saved = FSC.mark_source_census
        FSC.mark_source_census = boom
        try:
            rep = FSC.run(panel, verbose=False)
        finally:
            FSC.mark_source_census = saved  # подмена НЕ переживает сцену (урок #1219)
        self.assertIsNone(rep["waiting_helps"])
        self.assertIn("unmeasured", rep["mark_census"])
        self.assertIn("НЕ ИЗМЕРЕНО", rep["why"])
        self.assertNotIn("не откроет", rep["why"])
        self.assertNotIn("ПОЯВЯТСЯ", rep["why"])


class BaselineDoesNotBorrowTheOrdersThreshold(unittest.TestCase):
    def setUp(self) -> None:
        import tempfile
        self.tmp = Path(tempfile.mkdtemp(prefix="fsc188b-"))

    def test_the_baseline_reports_count_AND_share_and_no_order_verdict(self) -> None:
        """30 из 131 — это 22,9 %, 30 из 852 — 3,5 %. Абсолютный порог НЕ переносится."""
        panel = self.tmp / "bt" / "aggressive_lab"
        for i in range(9):
            write_book(panel, f"quiet_{i}", [0.0001] * 140, bt_rets=[0.0001] * 300)
        write_book(panel, FSC.ETH_BOOK, [0.0001] * 140,
                   bt_rets=[(-0.05 if i < 40 else 0.0001) for i in range(300)])
        out = FSC.backtest_baseline(panel, verbose=False)
        self.assertIn("share_all", out)
        self.assertIn("share_ex_eth", out)
        self.assertNotIn("order_verdict", out)
        self.assertNotIn("verdict", out)
        self.assertAlmostEqual(out["share_all"], out["stress_days_all"] / out["axis"][2])

    def test_an_unreadable_baseline_is_named_not_zero(self) -> None:
        out = FSC.backtest_baseline(self.tmp / "void", verbose=False)
        self.assertEqual(out["verdict"], FSC.UNMEASURED)
        self.assertNotIn("stress_days_all", out)


class ExitCode(unittest.TestCase):
    def setUp(self) -> None:
        import tempfile
        self.tmp = Path(tempfile.mkdtemp(prefix="fsc188e-"))

    def test_unmeasured_exits_2_and_a_measured_run_exits_0(self) -> None:
        self.assertEqual(FSC.main(["--panel-dir", str(self.tmp / "gone"), "--no-baseline"]), 2)
        panel = flat_panel(self.tmp / "ok", days=140, stress_days=1)
        self.assertEqual(FSC.main(["--panel-dir", str(panel), "--no-baseline"]), 0)

    def test_the_json_report_carries_the_verdict_and_the_threshold(self) -> None:
        panel = flat_panel(self.tmp / "js", days=140, stress_days=1)
        out = self.tmp / "r.json"
        FSC.main(["--panel-dir", str(panel), "--no-baseline", "--json", str(out)])
        rep = json.loads(out.read_text(encoding="utf-8"))
        self.assertEqual(rep["threshold"], FSC.ORDER_MIN_STRESS_DAYS)
        self.assertEqual(rep["order"], "#187 §6 п.2")
        self.assertEqual(rep["verdict"], FSC.AXIS_CLOSED)


class AdvisoryInvariants(unittest.TestCase):
    def test_the_prober_is_advisory_and_outside_riskpolicy(self) -> None:
        self.assertTrue(FSC.IS_ADVISORY)
        self.assertTrue(FSC.OUTSIDE_RISKPOLICY)

    def test_it_imports_neither_execution_nor_risk_nor_the_live_track(self) -> None:
        """Меряется ИМПОРТ и ОТКРЫТИЕ файла, а не слово в прозе.

        Первая редакция этой сцены искала подстроку «RiskPolicy» и краснела на СВОЁМ
        же докстринге, где сказано «RiskPolicy v1.0 не читалась» — мерка ловила
        объяснение вместо предмета.
        """
        import ast
        src = (ROOT / "scripts" / "edge_fsc_forward_stress.py").read_text(encoding="utf-8")
        tree = ast.parse(src)
        imported: List[str] = []
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imported += [a.name for a in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module:
                imported.append(node.module)
        for mod in imported:
            self.assertFalse(mod.startswith("spa_core.execution"), mod)
            self.assertFalse(mod.startswith("spa_core.risk"), mod)
            self.assertFalse(mod.startswith("spa_core.governance"), mod)
        self.assertNotIn("equity_curve_daily", src)
        self.assertNotIn("golive", src.lower())


if __name__ == "__main__":
    unittest.main()

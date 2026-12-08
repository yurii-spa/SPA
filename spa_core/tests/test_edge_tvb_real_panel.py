"""Батарея прибора #180 TVB-REAL (`scripts/edge_tvb_real_panel.py`).

Живая панель не читается: сцена — одноразовая синтетическая панель в tmp_path с тремя
книгами ровно тех форм, что нашёл замер #180 на реальной панели:
  * `drift`  — детерминированный дрейф без единого дня вниз (форма `points_farm`);
  * `risky`  — книга с наблюдённым хвостом (форма `pendle_pt_levered`);
  * `frozen` — замороженная марка (форма `lp_eth_stable`).
Каждый тест — положительный контроль одного утверждения записи #180.
"""
# FROZEN-DATE-OK: injected-clock — даты сцены строятся от литерального якоря и передаются
# прибору как вход (ось панели); стенные часы прибор не спрашивает вовсе.
import datetime
import json
import math

import pytest

from scripts import edge_tvb_real_panel as tvb

ANCHOR = datetime.date(2024, 3, 6)
N_DAYS = 760   # ось обязана накрыть оба объявленных шва (2025-06-30 и 2026-01-01)


def _risky_ret(i: int) -> float:
    # детерминированная «волна» с настоящими днями вниз и просадкой > 96 bp
    return 0.0008 + 0.012 * math.sin(i * 0.37) * (1.0 if i % 7 else 1.6)


def _write_book(root, name, rets):
    d = root / name
    d.mkdir()
    eq = 100_000.0
    lines = []
    for i, r in enumerate(rets):
        eq *= 1.0 + r
        day = ANCHOR + datetime.timedelta(days=i)
        lines.append(json.dumps({"date": day.isoformat(), "as_of": day.isoformat(),
                                 "phase": "backtest", "equity_usd": round(eq, 6)}))
    (d / "realized_series.jsonl").write_text("\n".join(lines) + "\n")


@pytest.fixture()
def panel(tmp_path):
    _write_book(tmp_path, "drift", [0.0] + [0.00013] * (N_DAYS - 1))
    _write_book(tmp_path, "risky", [0.0] + [_risky_ret(i) for i in range(1, N_DAYS)])
    _write_book(tmp_path, "frozen", [0.0] * N_DAYS)
    return tmp_path


def test_zero_variance_is_a_third_outcome_not_a_number():
    s = tvb.book_stats([0.0] * 50, 0, 50)
    assert s["ir"] is None and s["calmar"] is None
    assert s["af"] == 0.0 and s["distinct"] == 1 and s["down_days"] == 0


def test_drift_book_is_active_by_af_but_shows_no_tail():
    """Ядро находки #180: af=1 не значит «хвост наблюдён»."""
    s = tvb.book_stats([0.0003] * 100, 0, 100)
    assert s["af"] == 1.0
    assert s["down_days"] == 0 and s["calmar"] is None
    assert not tvb.mature(s)


def test_tvb179_concentrates_on_the_drift_book_and_passes_its_own_acceptance(panel):
    r = tvb.run(panel)
    for seam in r["seams"].values():
        w = seam["tvb179"]["weights"]
        assert w["drift"] > 0.99, w
        # приёмка заказа #179 выполнена — и именно поэтому она мерой не является
        assert seam["tvb179"]["weight_af_lt_005"] == 0.0


def test_three_denominators_and_the_maturity_gate(panel):
    r = tvb.run(panel)
    for seam in r["seams"].values():
        sel = seam["selection"]
        assert sel["calmar_admit"]["arm"] == "drift"
        assert sel["ir"]["arm"] == "drift"
        assert sel["gated_calmar"]["arm"] == "risky"
        # refuse не судит книгу без наблюдённой просадки
        assert sel["calmar_refuse"]["arm"] == "risky"


def test_gated_weights_exclude_immature_books(panel):
    r = tvb.run(panel)
    for seam in r["seams"].values():
        wg = seam["tvb_gated"]["weights"]
        assert set(wg) == {"risky"}
        # одна зрелая книга под потолком 40 % ⇒ 60 % остаются кэшем, а не растягиваются
        assert wg["risky"] == pytest.approx(tvb.CAP)
        assert seam["tvb_gated"]["cash_share"] == pytest.approx(1.0 - tvb.CAP)


def test_capped_redistributes_and_never_exceeds_cap():
    w = tvb.capped({"a": 10.0, "b": 1.0, "c": 1.0, "d": 1.0}, 0.40)
    assert max(w.values()) <= 0.40 + 1e-12
    assert sum(w.values()) == pytest.approx(1.0)
    assert tvb.capped({"a": 0.0}, 0.4) == {}


def test_seam_outside_the_axis_is_refused():
    dates = [ANCHOR + datetime.timedelta(days=i) for i in range(10)]
    with pytest.raises(ValueError):
        tvb.window_bounds(dates, "2030-01-01")


def test_unknown_denominator_is_refused():
    with pytest.raises(ValueError):
        tvb.select_arm({"a": tvb.book_stats([0.01, -0.02, 0.01], 0, 3)}, "sharpe")


def test_missing_panel_is_unmeasured_exit_2(tmp_path, capsys):
    assert tvb.main(["--panel-dir", str(tmp_path / "nope")]) == 2
    assert "НЕ ИЗМЕРЕНО" in capsys.readouterr().err


def test_advisory_flags():
    assert tvb.IS_ADVISORY and tvb.OUTSIDE_RISKPOLICY and tvb.LLM_FORBIDDEN


def test_many_down_days_but_shallow_drawdown_is_not_mature():
    """Форма `pendle_yt_susde`: дней вниз хватает, просадка ниже пошлины 96 bp."""
    rets = [0.0004, -0.0001] * 40
    s = tvb.book_stats(rets, 0, len(rets))
    assert s["down_days"] >= tvb.K_DOWN and s["max_dd"] < tvb.DD_FLOOR
    assert not tvb.mature(s)


def test_deep_drawdown_but_few_down_days_is_not_mature():
    """Форма `levered_restaking`: одна-две ступени вниз, хвост глубокий, но не наблюдён."""
    rets = [0.0] * 60 + [-0.15] + [0.0] * 60
    s = tvb.book_stats(rets, 0, len(rets))
    assert s["max_dd"] >= tvb.DD_FLOOR and s["down_days"] < tvb.K_DOWN
    assert not tvb.mature(s)


def test_seam_at_the_axis_edge_is_refused():
    dates = [ANCHOR + datetime.timedelta(days=i) for i in range(10)]
    with pytest.raises(ValueError):
        tvb.window_bounds(dates, ANCHOR.isoformat())          # TRAIN пуст
    with pytest.raises(ValueError):
        tvb.window_bounds(dates, dates[-1].isoformat())       # TEST из одного дня

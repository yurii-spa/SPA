"""Батарея прибора #182 YTX (`scripts/edge_yt_theta_census.py`).

Ни одного чтения живого `data/` и ни одного байта сети: наборы — синтетические словари,
исходники генератора — синтетические СТРОКИ, передаваемые прибору входом. У каждого
утверждения есть РАЗЛИЧАЮЩАЯ сцена в обе стороны: источник, который поле ЧИТАЕТ, против
источника, который его роняет; ряд, который ДОХОДИТ до экспирации, против ряда, который не
доходит; индексируемый РЯД против объявленного СКАЛЯРА. Мутация «спрашивать не про то»
без обратной сцены выживает (урок #1202/#1217).
"""
# FROZEN-DATE-OK: injected-clock — даты сцен построены от литеральных якорей и переданы
# прибору как вход (окно панели); стенные часы прибор не спрашивает вовсе.
from __future__ import annotations

import datetime
import math

import pytest

from scripts import edge_yt_theta_census as ytx

WINDOW = ("2024-03-06", "2026-07-05")


def _market(maturity, series_dates, underlying="susde", iy=0.12, tvl=1.0, kind="stable_synth"):
    return {"maturity": maturity, "underlying": underlying, "kind": kind,
            "series": [{"date": d, "implied_yield": iy, "tvl_usd": tvl} for d in series_dates]}


# ── §1 экспирации: обе стороны каждой оси ────────────────────────────────────
def test_expiry_in_window_is_counted_and_out_of_window_is_not():
    ds = {"markets": {
        "IN": _market("2025-01-10", ["2024-12-01", "2025-01-07"]),
        "OUT": _market("2027-01-10", ["2026-12-01"]),
    }}
    r = ytx.expiries_in_window(ds, *WINDOW, "susde")
    assert r["markets_of_underlying"] == 2
    assert r["expiries_in_window"] == 1
    assert [x["market"] for x in r["rows"] if x["in_window"]] == ["IN"]


def test_series_reaching_maturity_is_distinguished_from_series_stopping_short():
    ds = {"markets": {
        "SHORT": _market("2025-01-10", ["2025-01-07"]),
        "REACHES": _market("2025-02-10", ["2025-02-10"]),
    }}
    r = ytx.expiries_in_window(ds, *WINDOW, "susde")
    by = {x["market"]: x for x in r["rows"]}
    assert by["SHORT"]["series_reaches_maturity"] is False
    assert by["SHORT"]["days_from_last_point_to_maturity"] == 3
    assert by["REACHES"]["series_reaches_maturity"] is True
    assert r["expiries_reaching_maturity_in_series"] == 1


def test_other_underlying_is_not_counted_as_this_books_expiry():
    ds = {"markets": {"ETH": _market("2025-01-10", ["2025-01-07"], underlying="weeth")}}
    r = ytx.expiries_in_window(ds, *WINDOW, "susde")
    assert r["markets_of_underlying"] == 0 and r["expiries_in_window"] == 0


def test_market_without_maturity_is_named_unmeasured_not_silently_zero():
    ds = {"markets": {"NOMAT": {"underlying": "susde", "kind": "x",
                                "series": [{"date": "2025-01-01", "implied_yield": 0.1}]}}}
    r = ytx.expiries_in_window(ds, *WINDOW, "susde")
    assert r["expiries_in_window"] == 0
    assert r["skipped"] and "maturity" in r["skipped"][0]["why"]


def test_market_with_empty_series_leaves_the_gap_unmeasured():
    ds = {"markets": {"EMPTY": _market("2025-01-10", [])}}
    row = ytx.expiries_in_window(ds, *WINDOW, "susde")["rows"][0]
    assert row["series_last"] is None
    assert row["days_from_last_point_to_maturity"] is None
    assert row["series_reaches_maturity"] is False


# ── §2 читает ли ГЕНЕРАТОР поле экспирации — две противоположные сцены ───────
_DROPS = '''
def load_real_susde_history():
    for sym, m in (deep.get("markets") or {}).items():
        if str(m.get("underlying", "")).lower() != "susde":
            continue
        for p in m.get("series", []):
            d, iy, tvl = p.get("date"), p.get("implied_yield"), p.get("tvl_usd")
'''
_READS = '''
def load_real_susde_history():
    for sym, m in (deep.get("markets") or {}).items():
        mat = m.get("maturity")
        for p in m.get("series", []):
            d, iy, tvl = p.get("date"), p.get("implied_yield"), p.get("tvl_usd")
'''


def test_generator_that_drops_maturity_is_reported_as_not_observing_it():
    g = ytx.generator_observes_maturity(_DROPS)
    assert g["reads_maturity"] is False
    assert "implied_yield" in g["string_keys_read"]
    assert g["collapses_markets_by_date"] is True


def test_generator_that_reads_maturity_is_reported_as_observing_it():
    g = ytx.generator_observes_maturity(_READS)
    assert g["reads_maturity"] is True


def test_missing_loader_function_is_unmeasured_not_false():
    g = ytx.generator_observes_maturity("def something_else():\n    pass\n")
    assert g.get("unmeasured") and ytx.PT_LOADER_FUNC in g["unmeasured"]
    assert "reads_maturity" not in g, "«двери нет» и «поле не читается» — разные ответы"


def test_unparsable_source_is_unmeasured_for_both_ast_doors():
    bad = "def broken(:\n"
    assert ytx.generator_observes_maturity(bad).get("unmeasured")
    assert ytx.book_tail_terms(bad, ytx.BOOK).get("unmeasured")
    assert ytx.accrual_census(bad).get("unmeasured")
    assert ytx.feed_key_definitions(bad).get("unmeasured")


# ── member theta: обе стороны ────────────────────────────────────────────────
_BOOK_NO_THETA = '''
class PendleYtSusde:
    id = "pendle_yt_susde"
    def _daily_yield_pct(self, market):
        return market.require("defi_apy", "pendle_yt_susde") / 365.0
'''
_BOOK_WITH_THETA = '''
class PendleYtSusde:
    id = "pendle_yt_susde"
    def _daily_yield_pct(self, market):
        yt = market.require("defi_apy", "pendle_yt_susde")
        return yt / 365.0 - self._theta_per_day
'''


def test_book_without_a_decay_term_is_reported_as_having_none():
    b = ytx.book_tail_terms(_BOOK_NO_THETA, ytx.BOOK)
    assert b["has_theta_term"] is False and b["theta_like_names"] == []


def test_book_with_a_decay_term_is_reported_as_having_one():
    b = ytx.book_tail_terms(_BOOK_WITH_THETA, ytx.BOOK)
    assert b["has_theta_term"] is True
    assert "_theta_per_day" in b["theta_like_names"]


def test_absent_book_class_is_unmeasured():
    assert ytx.book_tail_terms(_BOOK_NO_THETA, "нет-такой-книги").get("unmeasured")


# ── §3 перепись начисления: наблюдённое против объявленного ──────────────────
_ROSTER = '''
class Observed:
    id = "observed"
    def _daily_yield_pct(self, market):
        return market.require("defi_apy", "susde") / 365.0

class Declared:
    id = "declared"
    def _daily_yield_pct(self, market):
        pt = market.require("defi_apy", "pendle_pt_susde")
        lev = float(self._cfg.get("leverage", 3.0))
        return pt * lev - float(self._cfg.get("borrow_apy", 0.05))

class NoAccrual:
    id = "no_accrual"
    def _mark_to_market_pct(self, market):
        return 0.0
'''


def test_accrual_census_separates_observed_series_from_declared_constants():
    c = ytx.accrual_census(_ROSTER)
    assert c["observed"]["observed_series"] == ["defi_apy.susde"]
    assert c["observed"]["accrual_fully_observed"] is True
    assert c["declared"]["n_declared"] == 2
    assert {d["key"] for d in c["declared"]["declared_constants"]} == {"leverage", "borrow_apy"}
    assert c["declared"]["accrual_fully_observed"] is False


def test_book_without_an_accrual_method_is_unmeasured_not_zero():
    assert ytx.accrual_census(_ROSTER)["no_accrual"]["unmeasured"]


_ABSTRACT = (
    "class Base:\n"
    "    id = \"base\"\n"
    "    def _daily_yield_pct(self, market):\n"
    "        raise NotImplementedError\n"
)


_DYNAMIC_KEY = (
    "class Dyn:\n"
    "    id = \"dyn\"\n"
    "    def _daily_yield_pct(self, market):\n"
    "        pt = market.require(\"defi_apy\", \"susde\")\n"
    "        return pt * float(self._cfg.get(self._lever_key, 2.0))\n"
)


def test_a_declared_term_whose_key_is_not_a_literal_is_counted_and_named_unmeasured():
    """РАЗЛИЧАЮЩАЯ сцена: ключ зова не литерал. Промолчать здесь значило бы объявить
    книгу «целиком наблюдённой» по неспособности прочитать ключ (fail-OPEN)."""
    c = ytx.accrual_census(_DYNAMIC_KEY)["dyn"]
    assert c["n_declared"] == 1
    assert c["declared_constants"][0]["key"] is None
    assert c["declared_constants"][0]["unmeasured"]
    assert c["declared_constants"][0]["default"] == 2.0
    assert c["accrual_fully_observed"] is False
    assert c["accrual_reads_nothing"] is False


def test_an_abstract_accrual_is_its_own_outcome_not_a_declared_constant():
    """ТРЕТИЙ исход: метод есть, но не читает НИЧЕГО. Ссыпать его в корзину констант
    значило бы раздуть класс — та же ошибка, что «не измерено, выданное за ответ»."""
    c = ytx.accrual_census(_ABSTRACT)["base"]
    assert c["accrual_reads_nothing"] is True
    assert c["accrual_fully_observed"] is False
    assert c["n_observed"] == 0 and c["n_declared"] == 0
    obs = ytx.accrual_census(_ROSTER)["observed"]
    assert obs["accrual_reads_nothing"] is False


# ── §3b второй хоп: индексируемый РЯД это НЕ объявленный скаляр ─────────────
_FEEDS = '''
def _snapshot_for(self, date):
    defi = {}
    defi["susde"] = float(self._susde[date])
    pt = float(self._pt[date])
    defi["pendle_pt_susde"] = pt
    defi["pendle_yt_susde"] = pt + self._yt_premium
    defi["lp_eth_stable"] = float(DEFAULT_LP_FEE_APY)
'''


def test_second_hop_calls_a_subscripted_series_a_series_not_a_constant():
    fk = ytx.feed_key_definitions(_FEEDS)
    assert fk["susde"]["carries_declared_term"] is False, \
        "self._susde[date] — наблюдённый РЯД, а не объявленная константа"
    assert "_susde" in fk["susde"]["series_names"]


def test_second_hop_finds_the_declared_scalar_added_to_the_observed_series():
    fk = ytx.feed_key_definitions(_FEEDS)
    assert fk["pendle_yt_susde"]["carries_declared_term"] is True
    assert "_yt_premium" in fk["pendle_yt_susde"]["declared_names"]
    assert fk["pendle_pt_susde"]["carries_declared_term"] is False
    assert "DEFAULT_LP_FEE_APY" in fk["lp_eth_stable"]["declared_names"]


# ── §4 theta: математика и третьи исходы ────────────────────────────────────
def test_theta_is_the_amortised_yt_price_and_falls_with_tenor():
    iy, t = 0.20, 0.5
    pt_price = 1.0 / (1.0 + iy * t)
    assert ytx.theta_per_day(iy, t) == pytest.approx((1.0 - pt_price) / (t * 365.0))
    assert ytx.theta_per_day(iy, 0.25) > ytx.theta_per_day(iy, 0.5) > ytx.theta_per_day(iy, 1.0)


def test_theta_is_zero_at_zero_rate_and_negative_at_a_negative_rate():
    assert ytx.theta_per_day(0.0, 0.5) == pytest.approx(0.0)
    assert ytx.theta_per_day(-0.10, 0.5) < 0.0, \
        "отрицательная ставка ⇒ цена YT отрицательна; подрезать её в ноль значило бы выдумать"


def test_theta_refuses_a_non_positive_tenor():
    with pytest.raises(ValueError):
        ytx.theta_per_day(0.10, 0.0)


def test_counterfactual_charges_theta_only_on_days_with_an_observed_rate():
    dates = [datetime.date(2025, 1, 1) + datetime.timedelta(days=i) for i in range(4)]
    returns = {ytx.BOOK: [0.001] * 4}
    pt = {"2025-01-01": 0.20, "2025-01-03": 0.20}      # двух дней ставки НЕТ
    cf = ytx.counterfactual(dates, returns, [ytx.BOOK], pt, 0.5)
    assert cf["days_without_rate"] == 2
    theta = ytx.theta_per_day(0.20, 0.5)
    assert cf["series"][0] == pytest.approx(0.001 - theta)
    assert cf["series"][1] == pytest.approx(0.001), "ставки нет ⇒ ряд НЕ ТРОГАЕМ, а не theta=0"
    assert cf["series"][2] == pytest.approx(0.001 - theta)


def test_pt_series_for_panel_takes_the_highest_tvl_market_of_the_day():
    ds = {"markets": {
        "SMALL": _market("2025-03-01", ["2025-01-01"], iy=0.05, tvl=10.0),
        "BIG": _market("2025-06-01", ["2025-01-01"], iy=0.30, tvl=1e6),
        "OTHER": _market("2025-06-01", ["2025-01-01"], underlying="weeth", iy=0.99, tvl=1e9),
    }}
    pt = ytx.pt_series_for_panel(ds, "susde")
    assert pt == {"2025-01-01": 0.30}, "правило выбора обязано совпасть с правилом генератора"


# ── отказ fail-CLOSED и объявленные флаги ───────────────────────────────────
def test_flags_declare_advisory_and_outside_riskpolicy():
    assert ytx.IS_ADVISORY is True
    assert ytx.OUTSIDE_RISKPOLICY is True
    assert ytx.LLM_FORBIDDEN is True
    assert ytx.TENORS_YEARS == (0.25, 0.5, 1.0)


def test_main_refuses_an_unreadable_panel_with_code_2(tmp_path, capsys):
    rc = ytx.main(["--panel-dir", str(tmp_path / "нет"),
                   "--pendle-dataset", str(tmp_path / "нет.json"),
                   "--source-tree", str(tmp_path)])
    assert rc == 2
    assert "НЕ ИЗМЕРЕНО" in capsys.readouterr().err


def test_main_prints_every_default_it_had_to_choose(capsys):
    ytx.main([])
    err = capsys.readouterr().err
    for label in ("панель", "набор Pendle", "дерево исходников"):
        assert f"{label} не назван" in err, f"выбор «{label}» обязан ПЕЧАТАТЬСЯ"

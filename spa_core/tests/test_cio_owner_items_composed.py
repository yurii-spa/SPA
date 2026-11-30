"""Батарея ADR-1154 — §34 ТЗ «Portfolio CIO»: два пункта владельца СЛОЖЕНЫ у писателя.

Предмет. Замер #1299 (`spa_core.analytics.daily_report_census` на живом каталоге
данных): из тринадцати пунктов CIO-секции утреннего отчёта `Target allocation` и
`Expected incremental return` числились `components_only` — слагаемые в записи
решения были, а числа ВЛАДЕЛЬЦА (доли в %, строка «Cash», доллары по 7d/30d/90d)
не складывал никто. Складывает ПИСАТЕЛЬ ленты
(`spa_core.paper_trading.allocation_rationale`); отчёт и прибор только печатают.

Каждое звено проверяется в ОБЕ стороны: сцена, где слагаемые есть и значение
сложено, и сцена, где звено порвано — с НАЗВАННЫМ звеном. Литеральных дат нет:
отметки строятся от одного якоря ``_NOW``.

Доходимость судится ЧУЖОЙ дверью (`daily_report_census.value_reaches`), а не своим
сравнением строк: своя мерка подтвердила бы свой же рендер по построению
(урок заказа G1114 п. 5). У двери есть и ОБРАТНАЯ половина — текст без значений
доходимости дать не должен.
"""
from __future__ import annotations

import datetime as dt
import json

from spa_core.analytics import daily_report_census as DR
from spa_core.analytics.transaction_economics import UNMEASURED
from spa_core.paper_trading import allocation_rationale as AR
from spa_core.telegram.reports import daily as RD

_NOW = dt.datetime.now(dt.timezone.utc).replace(microsecond=0)


def _iso(hours_ago: float) -> str:
    return (_NOW - dt.timedelta(hours=hours_ago)).isoformat()


#: ЗАМЕР с живой ленты 30.11 (`data/allocation_rationale_history.jsonl`, последняя
#: строка): капитал, разрыв ставки, стоимость переключения И окупаемость, которую
#: посчитал ГЕЙТ (`rebalance_economics.evaluate`). Пара существует ради одного
#: вопроса: воспроизводит ли сложение прироста то же приведение к году, на котором
#: стои́т окупаемость. Числа писало НЕ проверяемое здесь сложение — иначе контроль
#: сверял бы код сам с собой.
_GATE_PAIR = {"capital_usd": 100000.0, "gain_pp": 0.008145, "cost_usd": 36.0,
              "payback_days": 1613.26}


# ───────────────────────── доли раскладки и строка «Cash» ─────────────────────

def test_shares_are_percent_of_capital_and_cash_is_the_remainder():
    rows = AR.compose_target_allocation(
        {"aave_v3": 15000.0, "compound_v3": 25000.0, "maple": 20000.0}, 100000.0)
    assert rows == {"aave_v3": 15.0, "compound_v3": 25.0, "maple": 20.0, "Cash": 40.0}
    assert abs(sum(rows.values()) - 100.0) < 1e-9
    assert AR.OWNER_ALLOCATION_CASH_ROW in rows


def test_cash_row_is_a_row_of_the_allocation_even_when_the_book_is_full():
    rows = AR.compose_target_allocation({"aave_v3": 100000.0}, 100000.0)
    assert rows["Cash"] == 0.0 and set(rows) == {"aave_v3", "Cash"}


def test_cash_is_not_clamped_when_positions_exceed_capital():
    # Перебор капитала есть НАБЛЮДЕНИЕ о раскладке. Обрежь долю нулём — и он
    # исчез бы молча, а это ровно тот класс, против которого написан инв. #17.
    rows = AR.compose_target_allocation({"aave_v3": 120000.0}, 100000.0)
    assert rows["Cash"] == -20.0


def test_no_capital_is_the_third_outcome_not_zero_shares():
    for cap in (None, 0.0, -1.0, float("nan"), float("inf"), "100000", True):
        assert AR.compose_target_allocation({"aave_v3": 15000.0}, cap) is None, cap


def test_no_numeric_position_is_the_third_outcome_not_an_all_cash_allocation():
    assert AR.compose_target_allocation({}, 100000.0) is None
    assert AR.compose_target_allocation(None, 100000.0) is None
    assert AR.compose_target_allocation({"aave_v3": None}, 100000.0) is None


def test_a_single_unreadable_position_is_skipped_and_named_by_the_cash_row():
    # Позиция без числа не обнуляется и не роняет сложение: она не попадает в
    # размещённое, и остаток честно оказывается в «Cash».
    rows = AR.compose_target_allocation({"aave_v3": 15000.0, "broken": None}, 100000.0)
    assert rows == {"aave_v3": 15.0, "Cash": 85.0} and "broken" not in rows


# ───────────────────── долларовый прирост по горизонтам ──────────────────────

def test_the_live_pair_confirms_the_gate_itself_annualises_over_365_days():
    """Про знаменатель ГЕЙТА спрашивается у числа, которое посчитал гейт.

    Дверь окупаемости берётся ЧУЖАЯ (`trim_shape._payback_days` — независимая
    реализация, объявившая паритет с гейтом), а не своя: своя сверила бы код сам
    с собой."""
    from spa_core.paper_trading.trim_shape import _payback_days
    assert _payback_days(_GATE_PAIR["cost_usd"], _GATE_PAIR["gain_pp"],
                         _GATE_PAIR["capital_usd"]) == _GATE_PAIR["payback_days"]


def test_gross_stands_on_the_same_annualisation_as_the_gates_payback():
    """Сложение и окупаемость стоя́т на ОДНОМ знаменателе — иначе это два числа
    про разные ходы, и об этом никто не сказал бы вслух (класс ADR-1140).

    Сцена выбрана с ТОЧНЫМ центовым округлением (3,65 пп на $100 000 дают ровно
    $70 / $300 / $900), и это несущая часть контроля: первая редакция взяла живую
    пару, где горизонт 90 дней округляется до цента, и получила 1611,94 против
    1613,26 — то есть мерила ошибку округления, а не формулу. Дефект был у МЕРКИ."""
    from spa_core.paper_trading.trim_shape import _payback_days
    got = AR.compose_expected_incremental_return(3.65, 100000.0, 36.0)
    assert got["gross"] == {"7d": 70.0, "30d": 300.0, "90d": 900.0}
    per_year = got["gross"]["90d"] * AR.GATE_DAYS_YEAR / 90.0
    assert round(36.0 / (per_year / AR.GATE_DAYS_YEAR), 2) \
        == _payback_days(36.0, 3.65, 100000.0)


def test_net_is_gross_minus_the_switching_cost_paid_once():
    got = AR.compose_expected_incremental_return(1.0, 100000.0, 250.0)
    assert got["gross"] == {"7d": 19.18, "30d": 82.19, "90d": 246.58}
    assert got["net"] == {"7d": -230.82, "30d": -167.81, "90d": -3.42}
    for h in got["net"]:
        assert round(got["net"][h] - got["gross"][h], 2) == -250.0


def test_every_owner_horizon_is_composed_and_none_is_invented():
    got = AR.compose_expected_incremental_return(1.0, 100000.0, 0.0)
    assert set(got["gross"]) == set(AR.OWNER_RETURN_HORIZONS) == {"7d", "30d", "90d"}


def test_missing_cost_leaves_net_unmeasured_while_gross_is_still_composed():
    # «Стоимости не знаем» и «стоимость нулевая» — РАЗНЫЕ утверждения. Подставь
    # ноль — и ход стал бы бесплатным молча.
    got = AR.compose_expected_incremental_return(1.0, 100000.0, None)
    assert got["net"] is None and got["gross"]["30d"] == 82.19


def test_missing_gain_or_capital_composes_nothing_and_says_so():
    for gain, cap in ((None, 100000.0), (float("nan"), 100000.0), (1.0, None), (1.0, 0.0)):
        got = AR.compose_expected_incremental_return(gain, cap, 10.0)
        assert got == {"net": None, "gross": None}, (gain, cap)


def test_a_negative_gap_composes_a_negative_return_rather_than_nothing():
    got = AR.compose_expected_incremental_return(-1.0, 100000.0, 0.0)
    assert got["gross"]["90d"] == -246.58


# ───────────────────────────── основание записи ──────────────────────────────

def test_basis_names_the_annualisation_method_not_just_the_word_annual():
    out = AR.compose_owner_items({"gain_pp": 1.0, "cost_usd": 250.0},
                                 target_positions={"aave_v3": 15000.0}, capital_usd=100000.0)
    basis = out["owner_items_basis"]
    assert f"{AR.GATE_DAYS_YEAR:.0f}" in basis["annualisation"]
    assert "payback_days" in basis["annualisation"]
    assert basis["horizons"] == list(AR.OWNER_RETURN_HORIZONS)
    assert "100 ×" in basis["target_allocation"]
    assert basis["expected_incremental_return_gross_usd"]["7d"] == 19.18


def test_basis_carries_the_reason_when_nothing_was_composed():
    out = AR.compose_owner_items({"gain_pp": None, "cost_usd": None},
                                 target_positions={}, capital_usd=None)
    assert out["target_allocation"] is None and out["expected_incremental_return_usd"] is None
    basis = out["owner_items_basis"]
    assert basis["capital_usd"] is None
    assert basis["target_allocation"].startswith("НЕ СЛОЖЕНО")
    assert basis["expected_incremental_return_usd"].startswith("НЕ СЛОЖЕНО")


def test_the_annualisation_constant_is_the_gates_own_and_not_a_second_copy():
    from spa_core.allocator import rebalance_economics as RE
    assert AR.GATE_DAYS_YEAR is RE._DAYS_YEAR


# ───────────────────── запись ленты несёт оба пункта ─────────────────────────

def _doc(**over) -> dict:
    dec = {"decision": "HOLD", "reasons": ["gain_below_band"],
           "legs": [{"protocol": "aave_v3", "delta_usd": 5000.0, "direction": "increase"},
                    {"protocol": "compound_v3", "delta_usd": -5000.0, "direction": "decrease"}],
           "gates": {"has_legs": False}, "apy_now_pp": 3.8, "apy_opt_pp": 3.9,
           "gain_pp": _GATE_PAIR["gain_pp"], "required_gain_pp": 0.5,
           "cost_usd": _GATE_PAIR["cost_usd"], "payback_days": _GATE_PAIR["payback_days"],
           "turnover_usd": 15000.0, "turnover_frac": 0.15, "warnings": []}
    dec.update(over)
    return {"cycle_date": (_NOW.date()).isoformat(), "generated_at": _iso(1.0),
            "params": {"policy_version": "v1.2", "mode": "paper", "decision_ttl_s": 600},
            "decision_shadow": dec}


def _record(**over) -> dict:
    rec = AR.build_history_record(
        _doc(), apy_pct={"aave_v3": 4.0}, apy_sources={"aave_v3": "live"},
        current_positions={"aave_v3": 10000.0},
        target_positions={"aave_v3": 15000.0, "compound_v3": 25000.0,
                          "fluid_fusdc": 20000.0, "maple": 20000.0, "yearn_v3": 10000.0},
        capital_usd=_GATE_PAIR["capital_usd"], book_id="conservative")
    rec.update(over)
    return rec


def test_the_writer_puts_both_owner_items_in_the_durable_record():
    rec = _record()
    assert rec["target_allocation"]["Cash"] == 10.0
    assert rec["target_allocation"]["compound_v3"] == 25.0
    assert set(rec["expected_incremental_return_usd"]) == {"7d", "30d", "90d"}
    assert rec["owner_items_basis"]["annualisation"]
    # Брутто остаётся в записи РЯДОМ с нетто: `Switching cost` — отдельный пункт
    # владельца, и спрячь стоимость внутрь одного значения — читатель вычтет её
    # дважды. Знаменатель сверяется выше, на сцене с точным округлением.
    gross = rec["owner_items_basis"]["expected_incremental_return_gross_usd"]
    assert set(gross) == set(rec["expected_incremental_return_usd"])
    for h in gross:
        assert round(gross[h] - rec["expected_incremental_return_usd"][h], 2) \
            == round(rec["cost_usd"], 2)


def test_the_writer_never_raises_when_there_is_nothing_to_compose():
    rec = AR.build_history_record(
        _doc(gain_pp=None, cost_usd=None), apy_pct={}, apy_sources={},
        current_positions={}, target_positions={}, capital_usd=0.0)
    assert rec["target_allocation"] is None
    assert rec["expected_incremental_return_usd"] is None
    assert rec["owner_items_basis"]["target_allocation"].startswith("НЕ СЛОЖЕНО")


# ───────────────────── прибор §34: три исхода различимы ─────────────────────

def _items(records: list, text: str | None) -> dict:
    carriers = {"records": records, "records_reason": None}
    return DR.measure_items(carriers, text, None)


def test_the_census_calls_both_items_produced_once_the_writer_has_written():
    it = _items([_record()], None)
    rows = it["items"]
    assert rows["Target allocation"]["kind"] == "produced"
    assert rows["Expected incremental return"]["kind"] == "produced"
    assert it["tally"] == {"produced": 10, "components_only": 0, "absent": 3, UNMEASURED: 0}
    assert rows["Target allocation"]["carrier"] == f"{DR.RECORD_REL}: target_allocation"


def test_a_row_written_before_the_writer_is_components_only_not_absent():
    """ТРЕТИЙ исход (инв. #17). Склей его с `absent` — и ДОСТАВКА производителя
    читалась бы как регрессия: пункт «потерял» слагаемые, которых не терял."""
    old = {k: v for k, v in _record().items()
           if k not in ("target_allocation", "expected_incremental_return_usd")}
    rows = _items([old], None)["items"]
    for name, comps in (("Target allocation", "target_positions"),
                        ("Expected incremental return", "gain_pp")):
        assert rows[name]["kind"] == "components_only", name
        assert comps in rows[name]["components_present"], name
        assert comps in rows[name]["carrier"], name
        assert "ADR-1154" in rows[name]["reason"], name


def test_a_row_without_the_field_and_without_components_is_absent():
    bare = {k: v for k, v in _record().items()
            if k not in ("target_allocation", "expected_incremental_return_usd",
                         "target_positions", "capital_usd", "gain_pp", "cost_usd")}
    rows = _items([bare], None)["items"]
    assert rows["Target allocation"]["kind"] == "absent"
    assert rows["Expected incremental return"]["kind"] == "absent"


def test_three_items_stay_absent_because_inventing_their_numbers_is_forbidden():
    # `Expected persistence` · `Risk` · `Confidence`: ни поля, ни слагаемых. Этот
    # цикл их НЕ закрывает, и сказано это замером, а не прозой.
    rows = _items([_record()], None)["items"]
    for name in ("Expected persistence", "Risk", "Confidence"):
        assert rows[name]["kind"] == "absent" and rows[name]["reason"]


# ───────────────── рендер отчёта и доходимость ЧУЖОЙ дверью ─────────────────

def test_the_report_prints_the_shares_and_the_cash_row(tmp_path):
    (tmp_path / RD._CIO_RECORD_FILENAME).write_text(
        json.dumps(_record()) + "\n", encoding="utf-8")
    text = RD._build_cio_section(tmp_path)
    assert "• Target allocation:" in text and "Cash 10,000 %" in text
    assert RD._CIO_NO_PRODUCER not in text.split("• Target allocation:")[1].split("\n")[0]


def test_the_report_prints_the_net_return_and_names_it_net(tmp_path):
    (tmp_path / RD._CIO_RECORD_FILENAME).write_text(
        json.dumps(_record()) + "\n", encoding="utf-8")
    text = RD._build_cio_section(tmp_path)
    line = [ln for ln in text.split("\n") if ln.startswith("• Expected incremental return")][0]
    assert "нетто" in line and "7d" in line and "90d" in line


def test_the_report_keeps_the_honest_line_for_a_row_written_before_the_writer(tmp_path):
    old = {k: v for k, v in _record().items()
           if k not in ("target_allocation", "expected_incremental_return_usd")}
    (tmp_path / RD._CIO_RECORD_FILENAME).write_text(json.dumps(old) + "\n", encoding="utf-8")
    text = RD._build_cio_section(tmp_path)
    alloc = [ln for ln in text.split("\n") if ln.startswith("• Target allocation")][0]
    inc = [ln for ln in text.split("\n")
           if ln.startswith("• Expected incremental return")][0]
    assert RD._CIO_NO_PRODUCER in alloc and "доли в % и строка «Cash»" in alloc
    assert RD._CIO_NO_PRODUCER in inc and "только слагаемые" in inc


def test_the_horizon_order_comes_from_the_writer_not_from_the_report():
    assert RD._cio_return_horizons() == tuple(AR.OWNER_RETURN_HORIZONS)


def test_the_net_return_reaches_the_owner_through_the_census_door(tmp_path):
    """Доходимость судит ПРИБОР §34, а не эта батарея: своя мерка подтвердила бы
    свой же рендер по построению."""
    rec = _record()
    (tmp_path / RD._CIO_RECORD_FILENAME).write_text(json.dumps(rec) + "\n", encoding="utf-8")
    text = RD._build_cio_section(tmp_path)
    it = _items([rec], text)
    assert it["items"]["Expected incremental return"]["report_reach"] is True
    assert "Expected incremental return" in it["reach_report_names"]


def test_the_same_door_refuses_a_text_that_does_not_carry_the_values():
    """ОБРАТНАЯ половина: чего отчёт не печатает, дверь находить не должна."""
    rec = _record()
    it = _items([rec], f"{DR.OWNER_SECTION_TITLE}\nничего по существу\n")
    assert it["items"]["Expected incremental return"]["report_reach"] is False


def test_round_shares_have_no_render_with_enough_digits_so_reach_is_unmeasured(tmp_path):
    """Доли 15 % / 25 % / 10 % несут ДВЕ значащие цифры, а дверь доходимости требует
    ≥``MIN_SIGNIFICANT_DIGITS``. Поэтому доходимость раскладки остаётся НЕ ИЗМЕРЕНА —
    и это свойство ДВЕРИ, а не производителя: напечатано всё."""
    rec = _record()
    (tmp_path / RD._CIO_RECORD_FILENAME).write_text(json.dumps(rec) + "\n", encoding="utf-8")
    text = RD._build_cio_section(tmp_path)
    assert "15,000 %" in text                                   # напечатано
    assert DR.value_reaches(rec["target_allocation"], "allocation", text) is None
    assert DR._significant_digits(15.0, 3) < DR.MIN_SIGNIFICANT_DIGITS

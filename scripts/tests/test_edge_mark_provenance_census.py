"""Контроли прибора #174 MPX / #175 DWD (`scripts/edge_mark_provenance_census.py`).

Каждый тест — контроль В ОБЕ СТОРОНЫ или названная дверь отказа.  Живой `data/` не читается ни
одним тестом: все сцены — синтетические каталоги в `tmp_path`, а настоящий прогон бэктеста
подменяется ИНЪЕКТИРОВАННЫМ прогонщиком (`runner=`), поэтому набор не зависит ни от сети, ни от
наборов на диске, ни от календаря.
"""
# LLM_FORBIDDEN
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import edge_mark_provenance_census as mpx  # noqa: E402


# ── §1 перепись марки ───────────────────────────────────────────────────────────────────────

def _row(date, val, src="realized_backtest_series", phase="backtest"):
    return {"date": date, "mtm_today_pct": val, "mtm_source": src, "phase": phase}


def _days(n, start=1):
    return [f"2024-03-{d:02d}" for d in range(start, start + n)]


def test_census_counts_TRANSITIONS_not_days():
    """Доля «марка меняется» есть свойство ПАР дней: у n строк переходов n−1.

    Делить на n означало бы, что ряд из одного дня «не меняется на 100 %», то есть выдать
    отсутствие пары за наблюдение.
    """
    rows = [_row(d, v) for d, v in zip(_days(4), [1.0, 1.0, 2.0, 2.0])]
    c = mpx.mark_census(rows)
    assert c["n"] == 4 and c["transitions"] == 3
    assert c["changes"] == 1
    assert c["change_frac"] == pytest.approx(1 / 3)
    assert c["longest_const_run"] == 2


def test_census_separates_DECLARED_from_NULL_the_distinction_of_154():
    rows = [_row(_days(3)[0], 0.0, None), _row(_days(3)[1], 0.0), _row(_days(3)[2], 0.0)]
    c = mpx.mark_census(rows)
    assert (c["declared"], c["null"]) == (2, 1)
    assert c["distinct"] == 1


def test_no_hook_is_decided_by_DECLARED_first_not_by_the_fraction():
    """Книга без крюка марки не есть «константа»: у неё марки нет вовсе (#154 §2.1).

    Сцена нарочно противоречива — источник не объявлен ни в один день, а значения ХОДЯТ каждый
    день.  Порядок проверок пин: читай долю первой, и ответ был бы `path`.
    """
    rows = [_row(d, float(i), None) for i, d in enumerate(_days(5))]
    c = mpx.mark_census(rows)
    assert c["change_frac"] == 1.0
    assert mpx.classify_mark(c) == "no_hook"


def test_constant_and_path_the_control_in_both_directions():
    quiet = [_row(d, 1.0) for d in _days(100)]
    quiet[50]["mtm_today_pct"] = 2.0          # 2 перехода из 99 ⇒ 2,0 %
    moving = [_row(d, float(i)) for i, d in enumerate(_days(28))]
    assert mpx.classify_mark(mpx.mark_census(quiet)) == "constant"
    assert mpx.classify_mark(mpx.mark_census(moving)) == "path"


def test_classify_REFUSES_when_there_is_no_transition_at_all():
    with pytest.raises(mpx.Unmeasured, match="переходов нет"):
        mpx.classify_mark(mpx.mark_census([_row("2024-03-01", 1.0)]))


def test_threshold_band_is_the_real_gap_between_the_two_sides():
    """Полоса — это БЛИЖАЙШИЕ соседи порога с двух сторон, а не крайние значения набора.

    Снизу их нарочно ДВА (0,002 и 0,013): с одним значением `max(below)` и `min(below)` дают
    одно и то же, и сцена не различала бы верную границу от неверной — выжившая мутация #06
    первой редакции была дефектом ИМЕННО этой сцены, а не прибора.
    """
    lo, hi = mpx.constant_threshold_band({"a": 0.013, "z": 0.002, "b": 0.093, "c": 0.996,
                                          "d": None}, const_max=0.05)
    assert (lo, hi) == (0.013, 0.093)


def test_threshold_band_names_an_EMPTY_side_as_None_not_as_a_number():
    assert mpx.constant_threshold_band({"a": 0.9}, const_max=0.05) == (None, 0.9)


# ── чтение блока ────────────────────────────────────────────────────────────────────────────

def test_backtest_rows_REFUSES_a_missing_file_with_the_path_named(tmp_path):
    with pytest.raises(mpx.Unmeasured, match="ряда нет"):
        mpx.backtest_rows(tmp_path / "nope.jsonl")


def test_backtest_rows_REFUSES_an_unparseable_line_with_its_NUMBER(tmp_path):
    p = tmp_path / "s.jsonl"
    p.write_text(json.dumps(_row("2024-03-01", 0.0)) + "\n{ not json\n")
    with pytest.raises(mpx.Unmeasured, match="s.jsonl:2"):
        mpx.backtest_rows(p)


def test_backtest_rows_REFUSES_a_block_shorter_than_the_minimum(tmp_path):
    p = tmp_path / "s.jsonl"
    p.write_text("\n".join(json.dumps(_row(d, 0.0)) for d in _days(5)))
    with pytest.raises(mpx.Unmeasured, match="< 60"):
        mpx.backtest_rows(p)


def test_backtest_rows_takes_ONLY_the_backtest_block(tmp_path):
    """Форвардные строки в блок не входят: у них другой писатель и другая свежесть входа."""
    p = tmp_path / "s.jsonl"
    rows = [_row(f"2024-{m:02d}-{d:02d}", 1.0) for m in (3, 4, 5) for d in range(1, 26)]
    rows += [_row("2026-08-05", 9.0, phase="forward")]
    p.write_text("\n".join(json.dumps(r) for r in rows))
    got = mpx.backtest_rows(p)
    assert len(got) == 75
    assert all(r["phase"] == "backtest" for r in got)


# ── ось полного наблюдения ──────────────────────────────────────────────────────────────────

def test_feed_axis_is_the_INTERSECTION_not_the_union():
    """Дверь, найденная замером: на оси-объединении книга, чей фид в начале отсутствует,
    fail-CLOSE'ится на первом дне и мертва весь прогон — тогда снятие ЛЮБОГО фида ничего не
    меняет, и атрибуция ответила бы «ни от чего не зависит» про незапущенную книгу."""
    fields = {"a": {"2024-01-01": 1.0, "2024-06-01": 1.0, "2024-12-31": 1.0},
              "b": {"2024-03-01": 1.0, "2024-11-30": 1.0}}
    assert mpx.feed_axis(fields) == ("2024-03-01", "2024-11-30")


def test_feed_axis_handles_the_NESTED_per_symbol_form():
    fields = {"flat": {"2024-02-01": 1.0, "2024-09-01": 1.0},
              "nested": {"steth": {"2024-04-01": 1.0}, "reth": {"2024-08-01": 1.0}}}
    assert mpx.feed_axis(fields) == ("2024-04-01", "2024-08-01")


def test_feed_axis_REFUSES_an_empty_feed_by_name():
    with pytest.raises(mpx.Unmeasured, match="фид b пуст"):
        mpx.feed_axis({"a": {"2024-01-01": 1.0, "2024-02-01": 1.0}, "b": {}})


def test_feed_axis_REFUSES_feeds_that_do_not_overlap():
    with pytest.raises(mpx.Unmeasured, match="не пересекаются"):
        mpx.feed_axis({"a": {"2024-01-01": 1.0, "2024-02-01": 1.0},
                       "b": {"2025-01-01": 1.0, "2025-02-01": 1.0}})


# ── вердикт одной пары (книга, фид) ─────────────────────────────────────────────────────────

def test_verdict_no_effect_value_changed_mark_lost_and_unmeasured_are_FOUR_outcomes():
    base = [("d1", 1.0, "s"), ("d2", 2.0, "s")]
    assert mpx._verdict(base, [("d1", 1.0, "s"), ("d2", 2.0, "s")]) == "no_effect"
    assert mpx._verdict(base, [("d1", 1.0, "s"), ("d2", 3.0, "s")]) == "value_changed"
    assert mpx._verdict(base, [("d1", 0.0, None), ("d2", 0.0, None)]) == "mark_lost"
    assert mpx._verdict(base, [("d1", 1.0, "s")]) == "unmeasured"
    assert mpx._verdict([], []) == "unmeasured"


def test_mark_lost_is_only_claimed_when_the_BASELINE_had_a_mark_to_lose():
    """У книги без крюка (база не объявляет источника) «марка потеряна» сказать нельзя —
    терять было нечего.  Иначе `points_farm` зависела бы от всех шести фидов сразу."""
    base = [("d1", 0.0, None), ("d2", 0.0, None)]
    assert mpx._verdict(base, [("d1", 0.0, None), ("d2", 0.0, None)]) == "no_effect"


# ── класс источника ────────────────────────────────────────────────────────────────────────

def test_source_class_reads_the_declared_FAMILIES_in_all_four_shapes():
    none = {f: "no_effect" for f in mpx.ALL_FEEDS}
    assert mpx.source_class({**none, "eth_price_series": "mark_lost"}) == "price"
    assert mpx.source_class({**none, "lrt_ratio_series": "value_changed"}) == "price"
    assert mpx.source_class({**none, "funding_series": "mark_lost"}) == "rate"
    assert mpx.source_class({**none, "eth_price_series": "mark_lost",
                             "funding_series": "mark_lost"}) == "price+rate"
    assert mpx.source_class(none) == "constant"


def test_source_class_calls_an_UNMEASURED_feed_unmeasured_not_constant():
    """«Не измерено» доказательством независимости не является (инв. #17).  Без этой двери
    прибор, у которого прогон не состоялся, назвал бы ВСЕ книги константами."""
    deps = {f: "no_effect" for f in mpx.ALL_FEEDS}
    deps["funding_series"] = "unmeasured"
    assert mpx.source_class(deps) == "unmeasured"
    deps["eth_price_series"] = "mark_lost"
    assert mpx.source_class(deps) == "price", "измеренная зависимость сильнее пробела"


# ── верность реконструкции ─────────────────────────────────────────────────────────────────

def test_fidelity_is_a_fraction_of_SHARED_days():
    recon = [("d1", 1.0, "s"), ("d2", 2.0, "s"), ("d3", 3.0, "s")]
    com = [{"date": "d1", "mtm_today_pct": 1.0}, {"date": "d2", "mtm_today_pct": 9.0}]
    f = mpx.fidelity(recon, com)
    assert (f["shared"], f["identical"]) == (2, 1)
    assert f["frac"] == pytest.approx(0.5)


def test_fidelity_with_NO_shared_day_is_unmeasured_not_zero():
    f = mpx.fidelity([("d1", 1.0, "s")], [{"date": "zz", "mtm_today_pct": 1.0}])
    assert f["frac"] is None and f["identical"] is None
    assert "общих дней" in f["reason"]


# ── атрибуция целиком, на ИНЪЕКТИРОВАННОМ прогонщике ────────────────────────────────────────

def _planted_runner(tmp_root):
    """Прогонщик-сцена: `dependent` теряет марку без `funding_series`, `independent` — никогда.

    Это положительный контроль атрибуции И отрицательный в одном прогонщике: если прибор
    припишет зависимость независимой книге, тест покраснеет на ТОЙ ЖЕ сцене.
    """
    def runner(fields, start, end, work):
        mpx.guard_disposable(Path(work))
        gone = fields.get("funding_series") is None
        dep = [(f"d{i}", (0.0 if gone else float(i)), (None if gone else "s")) for i in range(5)]
        ind = [(f"d{i}", float(i), "s") for i in range(5)]
        return {"dependent": dep, "independent": ind}
    return runner


def test_a_PLANTED_feed_dependency_IS_found_and_an_independent_book_is_NOT(tmp_path):
    fields = {f: {"2024-01-01": 1.0} for f in mpx.ALL_FEEDS}
    res = mpx.ablation_attribution(fields, "2024-01-01", "2024-01-02",
                                   runner=_planted_runner(tmp_path), work_root=tmp_path)
    assert res["attribution"]["dependent"]["funding_series"] == "mark_lost"
    assert mpx.source_class(res["attribution"]["dependent"]) == "rate"
    assert set(res["attribution"]["independent"].values()) == {"no_effect"}
    assert mpx.source_class(res["attribution"]["independent"]) == "constant"


def test_a_feed_absent_from_the_fields_is_UNMEASURED_for_every_book(tmp_path):
    fields = {f: {"2024-01-01": 1.0} for f in mpx.ALL_FEEDS if f != "restaking_series"}
    res = mpx.ablation_attribution(fields, "2024-01-01", "2024-01-02",
                                   runner=_planted_runner(tmp_path), work_root=tmp_path)
    assert res["attribution"]["independent"]["restaking_series"] == "unmeasured"
    assert mpx.source_class(res["attribution"]["independent"]) == "unmeasured"


def test_the_prober_REFUSES_to_run_inside_the_live_data_tree():
    """Прогон бэктеста ПИШЕТ блок backtest.  Направь его в живой `data/` — и он перепишет те
    самые байты, которыми считает весь реестр, молча.  Отказ стои́т ДО прогона."""
    live = Path(mpx.__file__).resolve().parent.parent / "data"
    with pytest.raises(mpx.Unmeasured, match="внутри живого data"):
        mpx.guard_disposable(live / "aggressive_lab")
    mpx.guard_disposable(Path("/private/tmp/some-disposable-tree"))   # обратная сторона


# ── чтение реальных наборов ─────────────────────────────────────────────────────────────────

def test_real_feed_fields_REFUSES_a_missing_set(tmp_path):
    with pytest.raises(mpx.Unmeasured, match="набора нет"):
        mpx.real_feed_fields(tmp_path, loader=lambda: ({"2024-01-01": 0.1}, {"2024-01-01": 0.1}))


def test_real_feed_fields_REFUSES_a_set_without_a_series_section(tmp_path):
    (tmp_path / "prices_deep.json").write_text(json.dumps({"generated_at": "x"}))
    with pytest.raises(mpx.Unmeasured, match="раздела `series` нет"):
        mpx.real_feed_fields(tmp_path, loader=lambda: ({"2024-01-01": 0.1}, {"2024-01-01": 0.1}))


def test_real_feed_fields_builds_the_ratio_by_PAIRING_dates_and_drops_unpaired_days(tmp_path):
    (tmp_path / "prices_deep.json").write_text(json.dumps({"series": {
        "eth": {"2024-01-01": 100.0, "2024-01-02": 200.0},
        "steth": {"2024-01-01": 99.0, "2024-01-03": 1.0},     # 01-03 парой не обеспечен
    }}))
    (tmp_path / "funding_deep.json").write_text(json.dumps({"series": {"2024-01-01": 0.0001}}))
    (tmp_path / "restaking_deep.json").write_text(json.dumps({"series": {
        "steth": {"2024-01-01": 0.03}}}))
    out = mpx.real_feed_fields(tmp_path, loader=lambda: ({"2024-01-01": 0.1}, {"2024-01-01": 0.1}),
                               ratio_symbols=("steth",))
    assert out["lrt_ratio_series"]["steth"] == {"2024-01-01": pytest.approx(0.99)}


def test_real_feed_fields_drops_a_NON_NUMERIC_point_rather_than_coercing_it(tmp_path):
    (tmp_path / "prices_deep.json").write_text(json.dumps({"series": {
        "eth": {"2024-01-01": 100.0, "2024-01-02": None, "2024-01-03": "oops"}}}))
    (tmp_path / "funding_deep.json").write_text(json.dumps({"series": {"2024-01-01": 0.0001}}))
    (tmp_path / "restaking_deep.json").write_text(json.dumps({"series": {
        "steth": {"2024-01-01": 0.03}}}))
    out = mpx.real_feed_fields(tmp_path, loader=lambda: ({"2024-01-01": 0.1}, {"2024-01-01": 0.1}))
    assert out["eth_price_series"] == {"2024-01-01": 100.0}


# ── §3 (#175) население окна ────────────────────────────────────────────────────────────────

def test_population_has_FOUR_classes_and_mark_sparse_is_NOT_accrual_only():
    """`levered_restaking` напечатала −19,6 % просадки одиннадцатью ходами марки за 666 дней.
    Слить её с «только начисление» значило бы выбросить НАБЛЮДЁННУЮ просадку."""
    axis = [f"2024-{m:02d}-{d:02d}" for m in (3, 4) for d in range(1, 21)]   # 40 дней, 39 пар
    idx = list(range(len(axis)))
    marks = {
        "walker": {d: float(i) for i, d in enumerate(axis)},
        "sparse": {d: (1.0 if i < 39 else 2.0) for i, d in enumerate(axis)},   # 1/39 = 2,6 %
        "accrual": {d: 0.0 for d in axis},
        "dead": {d: 0.0 for d in axis},
    }
    n = len(axis)
    rets = {"walker": [0.001] * n, "sparse": [0.001] * n,
            "accrual": [0.001] * n, "dead": [0.0] * n}
    decl = {"walker": n, "sparse": n, "accrual": 0, "dead": 0}
    pop = mpx.producing_population(axis, marks, rets, idx, declared=decl)["population"]
    assert pop["mark_path"] == ["walker"]
    assert pop["mark_sparse"] == ["sparse"]
    assert pop["accrual_only"] == ["accrual"]
    assert pop["frozen"] == ["dead"]


def test_a_book_frozen_in_ONE_window_is_still_alive_in_the_other():
    """Население считается ПО ОКНУ: книга, умершая к 2026-му, в TRAIN наблюдение произвела, а
    в TEST — нет.  Мерить её на полной оси значило бы приписать TEST наблюдение, которого там
    не было (это и есть измеренная причина разницы 1,00 против 1,97)."""
    axis = _days(20)
    marks = {"half": {d: (float(i) if i < 10 else 5.0) for i, d in enumerate(axis)}}
    rets = {"half": [0.001] * 10 + [0.0] * 10}
    decl = {"half": 20}
    first = mpx.producing_population(axis, marks, rets, list(range(10)), declared=decl)
    second = mpx.producing_population(axis, marks, rets, list(range(10, 20)), declared=decl)
    assert first["population"]["mark_path"] == ["half"]
    assert second["population"]["frozen"] == ["half"]


def test_ew_REFUSES_an_empty_book_list_instead_of_returning_zeros():
    with pytest.raises(mpx.Unmeasured, match="из нуля книг"):
        mpx.ew({"a": [0.1]}, [], [0])


def test_dilution_ratio_is_None_when_the_WIDE_drawdown_is_zero():
    rets = {"a": [0.001] * 30, "b": [0.001] * 30}
    d = mpx.dilution(rets, ["a", "b"], ["a"], list(range(30)))
    assert d["dd_ratio"] is None, "единица здесь была бы выдуманным отношением"


def test_dilution_measures_the_UNDERSTATEMENT_the_control_in_both_directions():
    """Пять книг с одним провалом −10 % и пять нулей: равновесный портфель по десяти делит
    просадку РОВНО вдвое.  Провал один нарочно — у многодневной просадки отношение искажает
    сложный процент (замер на 30 днях по −1 %: 1,864, а не 2,000), и тогда сцена мерила бы
    арифметику капитализации, а не знаменатель.  Обратная сторона — тот же срез без нулей
    отношения не меняет."""
    deep = [0.0] * 10 + [-0.10] + [0.0] * 19
    flat = [0.0] * 30
    rets = {f"live{i}": list(deep) for i in range(5)}
    rets.update({f"zero{i}": list(flat) for i in range(5)})
    all_books = sorted(rets)
    live = [b for b in all_books if b.startswith("live")]
    wide = mpx.dilution(rets, all_books, live, list(range(30)))
    assert wide["dd_ratio"] == pytest.approx(2.0, rel=1e-3)
    same = mpx.dilution(rets, live, live, list(range(30)))
    assert same["dd_ratio"] == pytest.approx(1.0, rel=1e-9)


def test_window_index_REFUSES_an_axis_that_lies_on_ONE_side_of_the_seam():
    with pytest.raises(mpx.Unmeasured, match="по обе стороны шва"):
        mpx.window_index(["2024-01-01", "2024-01-02"], seam="2026-01-01")
    got = mpx.window_index(["2025-12-31", "2026-01-01"], seam="2026-01-01")
    assert (len(got["TRAIN"]), len(got["TEST"]), len(got["FULL"])) == (1, 1, 2)


# ── интеграция §3 на синтетической панели ───────────────────────────────────────────────────

def test_section_deadweight_NAMES_the_frozen_book_on_a_synthetic_panel(tmp_path):
    """Сцена целиком: три книги, одна из которых замерзает в 2026-м.  Прибор обязан назвать её
    поимённо и напечатать заниженность просадки; на панели без замёрзших — отношение 1,00."""
    def write(book, pairs):
        d = tmp_path / book
        d.mkdir()
        eq, out = 100000.0, []
        for date, mark in pairs:
            eq *= (1.0 + mark / 100.0)
            out.append(json.dumps({"date": date, "phase": "backtest", "equity_usd": eq,
                                   "mtm_today_pct": mark,
                                   "mtm_source": "realized_backtest_series"}))
        (d / "realized_series.jsonl").write_text("\n".join(out))
    # ≥ 201 общий день: `rpe.plb_load` ОТКАЗЫВАЕТ судить панель короче 200 дней, и этот отказ
    # верен — сцена обязана обеспечить свою предпосылку, а не ослаблять чужую дверь.
    dates = [f"2025-{m:02d}-{d:02d}" for m in (5, 6, 7, 8, 9, 10, 11, 12) for d in range(1, 29)] + \
            [f"2026-{m:02d}-{d:02d}" for m in (1, 2, 3, 4) for d in range(1, 29)]
    seam = dates.index("2026-01-01")
    write("walker", [(d, (-0.3 if i % 2 else 0.25)) for i, d in enumerate(dates)])
    write("other", [(d, (0.2 if i % 3 else -0.1)) for i, d in enumerate(dates)])
    write("freezer", [(d, (0.3 if i % 2 else -0.4) if i < seam else 0.0)
                      for i, d in enumerate(dates)])
    res = mpx.section_deadweight(tmp_path, seam="2026-01-01")
    assert res["windows"]["TEST"]["population"]["frozen"] == ["freezer"]
    assert res["windows"]["TRAIN"]["population"]["frozen"] == []
    assert res["windows"]["TEST"]["not_frozen"]["dd_ratio"] > 1.05
    assert res["windows"]["TRAIN"]["not_frozen"]["dd_ratio"] == pytest.approx(1.0, rel=1e-9)


def test_real_feed_fields_REFUSES_a_series_section_that_is_PRESENT_but_EMPTY(tmp_path):
    """«Раздел есть, в нём ноль рядов» — не пустой ответ, а НЕ ИЗМЕРЕНО: пустой набор прошёл бы
    дальше и дал бы ось, собранную из остальных фидов, то есть вердикт про фид, которого не было."""
    (tmp_path / "prices_deep.json").write_text(json.dumps({"series": {}}))
    with pytest.raises(mpx.Unmeasured, match="нет или он пуст"):
        mpx.real_feed_fields(tmp_path, loader=lambda: ({"2024-01-01": 0.1}, {"2024-01-01": 0.1}))


def test_population_threshold_points_the_RIGHT_way():
    """Книга, чья марка ходит КАЖДЫЙ день, обязана попасть в `mark_path`, а не в разреженные:
    переверни сравнение — и знаменатель просадки соберётся из замороженных книг."""
    axis = [f"2024-{m:02d}-{d:02d}" for m in (3, 4) for d in range(1, 21)]
    n = len(axis)
    marks = {"walker": {d: float(i) for i, d in enumerate(axis)}}
    det = mpx.producing_population(axis, marks, {"walker": [0.001] * n}, list(range(n)),
                                   declared={"walker": n})
    assert det["population"]["mark_path"] == ["walker"]
    assert det["detail"]["walker"]["mark_frac"] == pytest.approx(1.0)


def test_deadweight_not_frozen_cut_EXCLUDES_the_frozen_book_from_the_denominator(tmp_path):
    """Срез «произвели хоть одно наблюдение» обязан быть УЖЕ полного набора, когда кто-то
    заморожен.  Сравни его с самим собой — и отношение всегда 1,00, то есть прибор отвечал бы
    «занижения нет» ровно там, где оно есть."""
    def write(book, marks):
        d = tmp_path / book
        d.mkdir()
        eq, out = 100000.0, []
        for date, mark in marks:
            eq *= (1.0 + mark / 100.0)
            out.append(json.dumps({"date": date, "phase": "backtest", "equity_usd": eq,
                                   "mtm_today_pct": mark,
                                   "mtm_source": "realized_backtest_series"}))
        (d / "realized_series.jsonl").write_text("\n".join(out))
    dates = [f"2025-{m:02d}-{d:02d}" for m in (5, 6, 7, 8, 9, 10, 11, 12) for d in range(1, 29)] + \
            [f"2026-{m:02d}-{d:02d}" for m in (1, 2, 3, 4) for d in range(1, 29)]
    seam = dates.index("2026-01-01")
    write("walker", [(d, (-0.5 if i % 2 else 0.3)) for i, d in enumerate(dates)])
    write("freezer", [(d, (0.3 if i % 2 else -0.4) if i < seam else 0.0)
                      for i, d in enumerate(dates)])
    res = mpx.section_deadweight(tmp_path, seam="2026-01-01")
    cut = res["windows"]["TEST"]["not_frozen"]
    assert (cut["n_all"], cut["n_observed"]) == (2, 1)
    assert cut["dd_ratio"] > 1.5


def test_a_mark_that_MOVES_while_the_equity_is_frozen_is_NOT_called_frozen():
    """Третья форма, которой на реальной панели сегодня нет, а в прибор она заложена нарочно:
    книга, чьё equity заморожено убийством, но чья строка продолжает печатать меняющуюся марку.
    Назвать её `frozen` значило бы объявить «наблюдений нет» о книге, которая их печатает, —
    и ни одна сцена первой редакции этого не различала (выжившая мутация #22).
    """
    axis = [f"2024-{m:02d}-{d:02d}" for m in (3, 4) for d in range(1, 21)]
    n = len(axis)
    marks = {"stuck": {d: (1.0 if i < n - 1 else 2.0) for i, d in enumerate(axis)}}
    det = mpx.producing_population(axis, marks, {"stuck": [0.0] * n}, list(range(n)),
                                   declared={"stuck": n})
    assert det["population"]["frozen"] == []
    assert det["population"]["mark_sparse"] == ["stuck"]
    assert det["detail"]["stuck"]["ret_frac"] == 0.0 and det["detail"]["stuck"]["changes"] == 1

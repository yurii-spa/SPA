"""Батарея прибора #181 MTG (`scripts/edge_maturity_grid.py`).

Живая панель не читается ни одним тестом: сцены — синтетические оси и наборы возвратов,
передаваемые прибору ВХОДОМ. Каждый тест — контроль одного утверждения записи #181, и у
каждого утверждения о пороге есть РАЗЛИЧАЮЩАЯ сцена (ось, которая разделяет, против оси,
которая не разделяет) — иначе мутация «спрашивать не про то» выжила бы (урок #1202).
"""
# FROZEN-DATE-OK: injected-clock — даты сцен строятся от литерального якоря и передаются
# прибору как вход (ось панели); стенные часы прибор не спрашивает вовсе.
from __future__ import annotations

import ast
import datetime
import math
from pathlib import Path

import pytest

from scripts import edge_maturity_grid as mtg
from scripts import edge_tvb_real_panel as tvb

ANCHOR = datetime.date(2024, 3, 6)
N_DAYS = 760          # ось обязана накрыть оба объявленных шва
SPLIT = "2025-06-30"


def _axis(n: int = N_DAYS):
    return [ANCHOR + datetime.timedelta(days=i) for i in range(n)]


def _risky(i: int) -> float:
    return 0.0008 + 0.012 * math.sin(i * 0.37) * (1.0 if i % 7 else 1.6)


def _panel():
    """Три формы, найденные на реальной панели: дрейф · хвост · заморозка."""
    dates = _axis()
    returns = {
        "drift": [0.0004 + 1e-9 * i for i in range(len(dates))],
        "risky": [_risky(i) for i in range(len(dates))],
        "frozen": [0.0] * len(dates),
    }
    return dates, returns, sorted(returns)


# ── 1. сетка — ровно та, что объявил заказ #180 п. 1 ──────────────────────────
def test_declared_grid_is_the_one_the_order_asked_for():
    assert mtg.K_GRID == (10, 15, 20, 30)
    assert mtg.DD_FLOOR_BP_GRID == (50, 96, 150)
    assert mtg.GATED_DENOM == "gated_calmar"


def test_flags_declare_advisory_and_outside_riskpolicy():
    assert mtg.IS_ADVISORY is True
    assert mtg.OUTSIDE_RISKPOLICY is True
    assert mtg.LLM_FORBIDDEN is True


# ── 2. предикат зрелости — ОДНА дверь, своей копии у прибора нет ──────────────
def test_the_prober_has_no_own_maturity_predicate():
    """Зов `mature`/`select_arm`/`gated_ir_weights` обязан идти в дверь #180.

    Мерится AST: в модуле не должно быть СВОЕГО сравнения по `down_days`, иначе две
    мерки зрелости разошлись бы при первой правке одной из них.
    """
    src = Path(mtg.__file__).read_text()
    tree = ast.parse(src)
    own = [n for n in ast.walk(tree)
           if isinstance(n, ast.Compare)
           and any(isinstance(x, ast.Constant) and isinstance(x.value, str)
                   and x.value == "down_days" for x in ast.walk(n))]
    assert own == [], f"прибор завёл свою мерку зрелости: {len(own)} сравнений"
    called = {n.func.attr for n in ast.walk(tree)
              if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)}
    assert {"mature", "select_arm", "gated_ir_weights"} <= called


def test_door_defaults_are_exactly_the_thresholds_180_declared():
    """Умолчания двери НЕ сдвинуты: иначе числа #180 перестали бы воспроизводиться."""
    s = {"down_days": 20, "max_dd": 0.0096}
    assert tvb.mature(s) is True
    assert tvb.mature(s, 20, 0.0096) is True
    assert tvb.mature({"down_days": 19, "max_dd": 0.0096}) is False
    assert tvb.mature({"down_days": 20, "max_dd": 0.0095}) is False


# ── 3. третий исход: зрелых книг нет ⇒ НЕ ИЗМЕРЕНО, а не ноль ────────────────
def test_cell_with_no_mature_book_is_a_third_outcome_not_a_zero():
    dates, returns, books = _panel()
    tr = {b: tvb.book_stats(returns[b], 1, 400) for b in books}
    c = mtg.cell(dates, returns, books, SPLIT, tr, k_down=999, dd_floor=9.0, static_apy=1.0)
    assert c["n_mature"] == 0
    assert c["unmeasured"], "пустой набор зрелых обязан НАЗВАТЬ причину"
    assert c["tvbg"] is None and c["tvbg_minus_static_pp"] is None
    assert c["arm"] is None


def test_cell_with_mature_books_measures_a_delta_against_the_anchor():
    dates, returns, books = _panel()
    tr = {b: tvb.book_stats(returns[b], 1, 400) for b in books}
    c = mtg.cell(dates, returns, books, SPLIT, tr, k_down=10, dd_floor=0.0096, static_apy=0.0)
    assert c["unmeasured"] is None
    assert "risky" in c["mature_books"]
    assert c["tvbg_minus_static_pp"] is not None
    assert c["arm_minus_static_pp"] is not None


# ── 4. вырожденность оси — ДВЕ противоположные сцены ─────────────────────────
def test_axis_degeneracy_says_not_separating_when_no_book_is_inside_the_band():
    tr = {
        "flat": {"max_dd": 0.0, "down_days": 0},
        "deep": {"max_dd": 0.60, "down_days": 180},
    }
    d = mtg.axis_degeneracy(tr)
    assert d["books_inside_dd_band"] == []
    assert d["dd_axis_separates"] is False
    assert d["k_axis_separates"] is False


def test_axis_degeneracy_says_separating_when_a_book_is_inside_the_band():
    tr = {
        "flat": {"max_dd": 0.0, "down_days": 0},
        "mid": {"max_dd": 0.0100, "down_days": 20},     # 100 bp ∈ [50, 150], 20 ∈ [10, 30]
        "deep": {"max_dd": 0.60, "down_days": 180},
    }
    d = mtg.axis_degeneracy(tr)
    assert d["books_inside_dd_band"] == ["mid"]
    assert d["dd_axis_separates"] is True
    assert d["books_inside_k_band"] == ["mid"]
    assert d["k_axis_separates"] is True


# ── 5. критический порог: назван и объявлен внутри/вне сетки ─────────────────
def test_critical_floor_names_the_threshold_and_whether_the_grid_reaches_it():
    tr = {"oracle": {"max_dd": 0.0023, "down_days": 17}}
    c = mtg.critical_floor_for(tr, "oracle")
    assert c["max_dd_bp"] == pytest.approx(23.0, abs=0.1)
    assert c["inside_declared_grid"] is False, "23 bp ниже самого слабого пола сетки (50 bp)"
    c2 = mtg.critical_floor_for({"x": {"max_dd": 0.0100, "down_days": 25}}, "x")
    assert c2["inside_declared_grid"] is True


def test_critical_floor_for_absent_book_is_unmeasured():
    assert mtg.critical_floor_for({}, "нет-такой")["unmeasured"]


# ── 6. зонд вне сетки ОБЪЯВЛЯЕТ себя подгонкой ───────────────────────────────
def test_out_of_grid_probe_declares_itself_fitted_and_not_an_edge():
    dates, returns, books = _panel()
    # форма реального oracle-рукава: много мелких плюсов и редкие мелкие минусы ⇒
    # дней вниз хватает на K=10, а просадка остаётся НИЖЕ самого слабого пола сетки (50 bp)
    returns[mtg.ORACLE_ARM] = [(-0.0012 if i % 30 == 0 else 0.0020) for i in range(len(dates))]
    books = sorted(returns)
    tr = {b: tvb.book_stats(returns[b], 1, 400) for b in books}
    og = mtg.out_of_grid_probe(dates, returns, books, SPLIT, tr, static_apy=0.0)
    assert og["fitted_after_seeing_sign"] is True
    assert "эджем не является" in og["label"]
    assert mtg.ORACLE_ARM in og["mature_books"], "порог подобран РОВНО под допуск рукава"


def test_out_of_grid_probe_without_the_oracle_book_is_unmeasured():
    dates, returns, books = _panel()
    tr = {b: tvb.book_stats(returns[b], 1, 400) for b in books}
    og = mtg.out_of_grid_probe(dates, returns, books, SPLIT, tr, static_apy=0.0)
    assert og.get("unmeasured"), "книги нет ⇒ НЕ ИЗМЕРЕНО, а не выдуманный порог"


# ── 7. сводка требует ОБА шва, а не один ────────────────────────────────────
def _fake_res(deltas_by_seam, arms=("risky", "risky")):
    seams = list(deltas_by_seam)
    return {"seams": {s: {"cells": [{
        "k_down": 20, "dd_floor_bp": 96, "arm": arms[i],
        "arm_is_anchor": arms[i] == mtg.BASELINE_ARM, "unmeasured": None,
        "tvbg_minus_static_pp": deltas_by_seam[s],
        "arm_minus_static_pp": deltas_by_seam[s],
    }]} for i, s in enumerate(seams)}}


def test_summary_counts_a_cell_only_when_it_wins_on_both_seams():
    both = mtg.summarise(_fake_res({"a": 1.0, "b": 2.0}))
    assert both["cells_where_tvbg_beats_anchor_on_both_seams"], "обе положительны ⇒ клетка названа"
    one = mtg.summarise(_fake_res({"a": 1.0, "b": -2.0}))
    assert one["cells_where_tvbg_beats_anchor_on_both_seams"] == [], \
        "положительна ОДНА — это шов, а не порог"
    # ось одиночного рукава — ОТДЕЛЬНОЕ утверждение, и без него мутация all→any
    # на ней выживает (замер #181: мутация 15 из 37)
    assert both["cells_where_single_mature_arm_beats_anchor_on_both_seams"]
    assert one["cells_where_single_mature_arm_beats_anchor_on_both_seams"] == []


def test_summary_marks_the_anchor_only_when_both_seams_pick_it():
    r = mtg.summarise(_fake_res({"a": -1.0, "b": -1.0},
                                arms=(mtg.BASELINE_ARM, mtg.BASELINE_ARM)))
    assert r["cells_where_anchor_selected_on_both_seams"] == [[20, 96]]
    r2 = mtg.summarise(_fake_res({"a": -1.0, "b": -1.0}, arms=(mtg.BASELINE_ARM, "risky")))
    assert r2["cells_where_anchor_selected_on_both_seams"] == []


def _cell(unmeasured):
    return {"k_down": 30, "dd_floor_bp": 150, "arm": None, "arm_is_anchor": False,
            "unmeasured": unmeasured, "tvbg_minus_static_pp": None,
            "arm_minus_static_pp": None}


def test_summary_names_cells_with_no_mature_book_as_a_third_outcome():
    res = {"seams": {s: {"cells": [_cell("зрелых книг 0")]} for s in ("a", "b")}}
    assert mtg.summarise(res)["cells_with_no_mature_book"] == [[30, 150]]


def test_a_cell_unmeasured_on_only_one_seam_is_not_called_unmeasured():
    """РАЗЛИЧАЮЩАЯ сцена: без неё мутация all→any у этой оси выживает."""
    res = {"seams": {"a": {"cells": [_cell("зрелых книг 0")]},
                     "b": {"cells": [_cell(None)]}}}
    assert mtg.summarise(res)["cells_with_no_mature_book"] == []


# ── 8. отказ fail-CLOSED с НАЗВАННОЙ причиной ───────────────────────────────
def test_main_refuses_an_unreadable_panel_with_code_2(tmp_path, capsys):
    rc = mtg.main(["--panel-dir", str(tmp_path / "нет-такого")])
    assert rc == 2
    assert "НЕ ИЗМЕРЕНО" in capsys.readouterr().err


def test_main_prints_the_default_panel_when_it_was_not_named(capsys):
    mtg.main(["--panel-dir", "/нет/такого/каталога"])
    assert "НЕ ИЗМЕРЕНО" in capsys.readouterr().err
    rc = mtg.main([])
    err = capsys.readouterr().err
    assert "умолчание" in err, "выбор дерева обязан ПЕЧАТАТЬСЯ, а не делаться молча"
    assert rc in (0, 2)

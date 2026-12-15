"""Батарея прибора #187 SRW-REAL (`scripts/edge_srw_real_panel.py`).

Все сцены — синтетические ряды доходностей без календаря: ни дат, ни часов, ни сети,
ни живого `data/`. Каждая проверка — положительный контроль одного звена меры.
"""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

import edge_srw_real_panel as m  # noqa: E402

N = 200


def _panel():
    """Три книги: `beta` падает каждые 5 дней, `hedge` в эти дни растёт, `flat` стоит."""
    beta, hedge, flat = [], [], []
    for i in range(N):
        shock = i % 5 == 0
        beta.append(-0.03 if shock else 0.002)
        hedge.append(0.004 if shock else 0.0001)
        flat.append(0.0)
    return {"beta": beta, "hedge": hedge, "flat": flat}, ["beta", "flat", "hedge"]


def test_weights_sum_to_one_and_loser_is_zeroed():
    rets, books = _panel()
    path, state = m.srw_weights(rets, books)
    i = N - 1
    assert state[i] == m.SIG_ACTIVE
    assert abs(sum(path[i].values()) - 1.0) < 1e-12
    assert path[i]["beta"] == 0.0
    assert path[i]["hedge"] > path[i]["flat"] > 0.0
    assert path[i]["hedge"] * len(books) >= m.TOP_RATIO_MIN


def test_weights_at_day_i_do_not_read_day_i():
    rets, books = _panel()
    base, _ = m.srw_weights(rets, books)
    i = 150
    mutated = {b: list(v) for b, v in rets.items()}
    for b in books:
        mutated[b][i] = -0.5
    again, _ = m.srw_weights(mutated, books)
    assert again[i] == base[i]
    assert again[i + 1] != base[i + 1]          # а следующий день уже обязан его увидеть


def test_window_is_exactly_the_lookback():
    """Один стресс-день: виден ровно L дней после себя и ни днём дольше."""
    books = ["a", "b"]
    rets = {b: [0.0] * N for b in books}
    for d in (10, 11, 12, 13, 14):
        rets["a"][d] = -0.05
    _, state = m.srw_weights(rets, books)
    assert state[14] == m.SIG_FEW                 # пятый стресс-день ещё не в окне дня 14
    assert state[15] == m.SIG_ACTIVE
    assert state[10 + m.L_WINDOW] == m.SIG_ACTIVE  # день 10 ещё в окне
    assert state[10 + m.L_WINDOW + 1] == m.SIG_FEW  # выпал ⇒ осталось четыре


def test_few_stress_days_and_no_resilient_book_are_different_outcomes():
    books = ["a", "b"]
    calm = {b: [0.001] * N for b in books}
    path, state = m.srw_weights(calm, books)
    assert set(state) == {m.SIG_FEW}
    assert path[-1] == {"a": 0.5, "b": 0.5}

    crash = {b: [-0.02] * N for b in books}      # все падают глубже ε ⇒ устойчивых НЕТ
    path2, state2 = m.srw_weights(crash, books)
    assert state2[-1] == m.SIG_NONE_RESILIENT
    assert path2[-1] == {"a": 0.5, "b": 0.5}
    assert m.SIG_NONE_RESILIENT != m.SIG_FEW


def test_static_twin_is_the_mean_weight_and_is_identity_on_constant_path():
    rets, books = _panel()
    path, _ = m.srw_weights(rets, books)
    twin = m.static_twin(path, books, 100, N)
    mw = m.mean_weights(path, books, 100, N)
    assert twin[0] == twin[-1] == mw
    assert abs(sum(mw.values()) - 1.0) < 1e-9
    const = [{"beta": 0.2, "flat": 0.3, "hedge": 0.5} for _ in range(N)]
    back = m.static_twin(const, books, 100, N)[100]
    assert all(abs(back[b] - const[0][b]) < 1e-12 for b in books)
    with pytest.raises(ValueError):
        m.mean_weights(path, books, 50, 50)


def test_asynchrony_census_reports_absence_as_none_not_zero():
    books = ["a", "b"]
    calm = {b: [0.001] * N for b in books}
    c = m.asynchrony_census(calm, books, 0, N)
    assert c["stress_days"] == 0 and c["async_share"] is None
    assert c["score"] == {"a": None, "b": None}

    rets, bk = _panel()
    c2 = m.asynchrony_census(rets, bk, 0, N)
    assert c2["stress_days"] == N // 5 and c2["async_share"] == 1.0
    assert c2["score"]["beta"] < 0 < c2["score"]["hedge"]
    sync = {b: [(-0.02 if i % 5 == 0 else 0.001) for i in range(N)] for b in books}
    assert m.asynchrony_census(sync, books, 0, N)["async_share"] == 0.0


def test_least_resilient_is_chosen_on_train_only():
    rets, books = _panel()
    idx = 120
    name, ratio = m.least_resilient_on_train(rets, books, idx)
    assert name == "beta" and ratio < 0.05
    flipped = {b: list(v) for b, v in rets.items()}
    for i in range(idx, N):                       # после шва роли меняются местами
        flipped["beta"][i], flipped["hedge"][i] = rets["hedge"][i], rets["beta"][i]
    assert m.least_resilient_on_train(flipped, books, idx) == (name, ratio)
    with pytest.raises(RuntimeError):
        m.least_resilient_on_train(rets, books, m.L_WINDOW + 1)


def _r(apy, maxdd):
    return {"apy": apy, "maxdd": maxdd}


def test_judge_cell_names_each_half_separately():
    ok = m.judge_cell(_r(0.10, 0.02), _r(0.05, 0.03), _r(0.06, 0.02), 1.5)
    assert ok["order_ok"] and ok["timing_ok"]
    assert abs(ok["d_apy_vs_ew_pp"] - 5.0) < 1e-9 and abs(ok["d_apy_vs_twin_pp"] - 4.0) < 1e-9
    # выигрыш у EW есть, у двойника нет ⇒ постоянный перекос, а не выбор момента
    tilt = m.judge_cell(_r(0.10, 0.02), _r(0.05, 0.03), _r(0.099, 0.02), 1.5)
    assert tilt["order_ok"] and not tilt["timing_ok"]
    # худшая maxDD рвёт ОБЕ половины по отдельности
    assert not m.judge_cell(_r(0.10, 0.04), _r(0.05, 0.03), _r(0.06, 0.05), 1.5)["order_ok"]
    assert not m.judge_cell(_r(0.10, 0.04), _r(0.05, 0.05), _r(0.06, 0.03), 1.5)["timing_ok"]
    # доля лучшей книги ниже порога рвёт приёмку заказа при любом ΔAPY
    low = m.judge_cell(_r(0.10, 0.02), _r(0.05, 0.03), _r(0.06, 0.02), 1.19)
    assert not low["ratio_ok"] and not low["order_ok"] and low["timing_ok"]
    # ΔAPY по обе стороны порога 0,50 п.п. (значения двоично точные: сравнение не о float)
    assert m.judge_cell(_r(0.0078125, 0.02), _r(0.0, 0.03), _r(0.0, 0.02), 1.5)["order_ok"]
    assert not m.judge_cell(_r(0.00390625, 0.02), _r(0.0, 0.03), _r(0.0, 0.02), 1.5)["order_ok"]


def test_overall_verdict_requires_every_cell():
    good = {"order_ok": True, "timing_ok": True}
    tilt = {"order_ok": True, "timing_ok": False}
    bad = {"order_ok": False, "timing_ok": True}
    assert m.overall_verdict([]) == "UNMEASURED"
    assert m.overall_verdict([good, good]) == "POSITIVE"
    assert m.overall_verdict([good, tilt]) == "TILT_ONLY"
    assert m.overall_verdict([good, bad]) == "NEGATIVE"
    assert m.overall_verdict([tilt, bad]) == "NEGATIVE"


def test_missing_panel_dir_is_unmeasured_not_a_verdict(tmp_path, capsys):
    assert m.main(["--panel-dir", str(tmp_path / "no_such")]) == 2
    assert "НЕ ИЗМЕРЕНО" in capsys.readouterr().err


def test_advisory_flags_and_no_execution_import():
    assert m.IS_ADVISORY is True and m.OUTSIDE_RISKPOLICY is True
    # Спрашивать sys.modules ЭТОГО процесса нельзя: сосед по шарду мог ввезти пакет раньше
    # (§ «СОСЕД ПО ПРОЦЕССУ»). Вопрос задаётся свежему интерпретатору.
    import subprocess
    code = ("import sys; sys.path.insert(0, %r); import edge_srw_real_panel; "
            "print(sorted(n for n in sys.modules if n.startswith('spa_core.execution')))"
            % str(ROOT / "scripts"))
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, cwd=str(ROOT))
    assert out.returncode == 0, out.stderr
    assert out.stdout.strip() == "[]"

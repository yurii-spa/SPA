"""Батарея прибора #184 XSC-REAL / #185 BCF (`scripts/edge_xsc_real_panel.py`).

Живая панель не читается ни одним тестом: сцена — одноразовая синтетическая панель в
`tmp_path` из книг ровно тех форм, что замер #184 нашёл на реальной панели:
  * `drift`  — дрейф без единого дня вниз (форма `points_farm`, std 2,8·10⁻⁸);
  * `risky`  — книга с наблюдённым хвостом (форма `pendle_pt_levered`);
  * `sick`   — книга, уходящая вниз на TEST (форма `eth_directional`);
  * `frozen` — замороженная марка (форма `lp_eth_stable`).

Каждый тест — положительный контроль ОДНОГО утверждения записи, и у каждой двери
проверены ОБЕ стороны: там, где утверждение «отказывает», есть сцена, где оно
«пропускает», иначе мера не различает ничего.
"""
# FROZEN-DATE-OK: injected-clock — даты сцены строятся от литерального якоря ANCHOR и
# передаются прибору как ВХОД (ось панели, аргумент `panel_dir`); сам прибор стенные часы
# не спрашивает вовсе — в `scripts/edge_xsc_real_panel.py` нет ни импорта datetime, ни time.
import datetime
import json

import pytest

from scripts import edge_xsc_real_panel as xsc

ANCHOR = datetime.date(2024, 3, 6)


# ── сцена ─────────────────────────────────────────────────────────────────────────────────
def _axis(n: int, anchor: datetime.date) -> list:
    """Ось сцены строится от ПЕРЕДАННОГО якоря — часы приходят ВХОДОМ, а не из глобали.

    Приём №1 `.claude/rules/deployment.md`: якорь обязан быть АРГУМЕНТОМ вызова. Читать
    `ANCHOR` из модульной области внутри этой функции означало бы пометку, которую код не
    подтверждает — ровно то, что меряет `test_injected_clock_claim.py` (#477).
    """
    return [(anchor + datetime.timedelta(days=i)).isoformat() for i in range(n)]


def _write_book(panel_dir, name: str, dates, rets) -> None:
    """Записать книгу в сцену. `dates` ОТ ЯКОРЯ — прибор получит их как вход, а не от часов."""
    d = panel_dir / name
    d.mkdir(parents=True, exist_ok=True)
    eq = 100_000.0
    rows = [{"date": dates[0], "equity_usd": eq, "phase": "backtest"}]
    for i in range(1, len(dates)):
        eq *= 1.0 + rets[i - 1]
        rows.append({"date": dates[i], "equity_usd": eq, "phase": "backtest"})
    (d / "realized_series.jsonl").write_text("\n".join(json.dumps(r) for r in rows) + "\n")


@pytest.fixture()
def scene(tmp_path):
    """Панель из четырёх форм, 400 дней: достаточно для L=60 и для обеих половин шва."""
    n = 400
    dates = _axis(n, ANCHOR)
    panel = tmp_path / "aggressive_lab"
    drift = [0.00020] * (n - 1)
    risky = [(0.0030 if i % 7 else -0.0150) for i in range(n - 1)]
    sick = [(0.0010 if i < 250 else -0.0025) for i in range(n - 1)]
    frozen = [0.0] * (n - 1)
    for name, r in (("drift", drift), ("risky", risky), ("sick", sick), ("frozen", frozen)):
        _write_book(panel, name, dates, r)
    return panel, dates


# ── 1. дверь панели ───────────────────────────────────────────────────────────────────────
def test_panel_door_is_plb_load_and_refuses_an_empty_directory(tmp_path, scene):
    panel, _ = scene
    axis, rets, books = xsc.plb_load(panel)
    assert books == ["drift", "frozen", "risky", "sick"]
    assert len(axis) == 399                       # 400 отметок ⇒ 399 возвратов
    empty = tmp_path / "nothing"
    empty.mkdir()
    with pytest.raises(RuntimeError, match="refusing to fabricate a panel"):
        xsc.plb_load(empty)


def test_cli_refuses_a_missing_panel_dir_with_a_named_cause(tmp_path, capsys):
    rc = xsc.main(["--panel-dir", str(tmp_path / "absent")])
    assert rc == 2
    assert "НЕ ИЗМЕРЕНО" in capsys.readouterr().err


# ── 2. третий исход у Calmar (пошлина входа #129, инв. #17) ───────────────────────────────
def test_calmar_has_three_distinguishable_outcomes():
    v, why = xsc.calmar_or_unmeasured(0.20, 0.05)          # просадка выше пошлины
    assert v == pytest.approx(4.0) and why == "измерено"

    v, why = xsc.calmar_or_unmeasured(0.20, 0.0050)        # 50 бп < 96 бп
    assert v is None and "НЕ риск-мера" in why

    v, why = xsc.calmar_or_unmeasured(0.20, 0.0)           # просадки нет вовсе
    assert v is None and "НЕ НАБЛЮДЕНО" in why


def test_the_toll_is_the_declared_number_not_a_nearby_one():
    """Контроль ОБЕИХ сторон порога: ровно на пошлине — измерено, на бесконечно малую ниже — нет."""
    assert xsc.calmar_or_unmeasured(0.1, xsc.ENTRY_TOLL)[0] is not None
    assert xsc.calmar_or_unmeasured(0.1, xsc.ENTRY_TOLL - 1e-9)[0] is None


# ── 3. причинность критерия ───────────────────────────────────────────────────────────────
def test_trailing_mean_window_is_strictly_before_the_day():
    r = [0.0] * 100
    r[70] = 1.0                                   # всплеск ровно в дне 70
    s = xsc.trailing_mean(r, 60)
    assert s[70] == pytest.approx(0.0)            # день 70 ещё НЕ виден дню 70
    assert s[71] == pytest.approx(1.0 / 60)       # и виден дню 71
    assert s[59] is None and s[60] is not None    # до L окна нет — None, а не ноль


# ── 4. веса XSC ───────────────────────────────────────────────────────────────────────────
def test_xsc_alpha_zero_never_holds_cash_and_alpha_one_holds_all_displaced(scene):
    panel, _ = scene
    _, rets, books = xsc.plb_load(panel)
    p0, breadth = xsc.xsc_weights(rets, books, 1, 20, 0.0)
    p1, _ = xsc.xsc_weights(rets, books, 1, 20, 1.0)
    assert max(w["_cash"] for w in p0) == 0.0
    assert max(w["_cash"] for w in p1) > 0.0
    for i, (w0, w1) in enumerate(zip(p0, p1)):
        assert sum(w0[b] for b in books) + w0["_cash"] == pytest.approx(1.0)
        assert sum(w1[b] for b in books) + w1["_cash"] == pytest.approx(1.0)
        assert w1["_cash"] == pytest.approx(breadth[i] / len(books))


def test_a_demoted_book_gets_exactly_zero_weight(scene):
    panel, _ = scene
    _, rets, books = xsc.plb_load(panel)
    path, breadth = xsc.xsc_weights(rets, books, 1, 20, 0.25)
    assert max(breadth) >= 1, "сцена не демотировала ни одного дня — она ничего не проверяет"
    for w, b_count in zip(path, breadth):
        assert sum(1 for b in books if w[b] == 0.0) == b_count


def test_xsc_refuses_a_k_that_would_leave_no_survivors(scene):
    panel, _ = scene
    _, rets, books = xsc.plb_load(panel)
    with pytest.raises(ValueError, match="оставить выживших"):
        xsc.xsc_weights(rets, books, len(books), 20, 0.0)
    xsc.xsc_weights(rets, books, len(books) - 1, 20, 0.0)   # обратная половина: k=N-1 допустим


# ── 5. контроль, изолирующий ось α ────────────────────────────────────────────────────────
def test_alpha_twin_is_an_identity_when_it_carries_no_cash(scene):
    """При w̄ = 0 α-двойник ОБЯЗАН совпасть с исходным путём до последнего знака.

    Это положительный контроль самой МЕРЫ: если двойник при нулевом кэше отличается от
    оригинала, то всякая напечатанная Δ несёт его собственное возмущение, а не ось α.
    """
    panel, _ = scene
    _, rets, books = xsc.plb_load(panel)
    path, _ = xsc.xsc_weights(rets, books, 1, 20, 0.0)
    twin = xsc.scaled_cash_twin(path, books, 0.0)
    for a, b in zip(path, twin):
        for k in list(books) + ["_cash"]:
            assert a[k] == pytest.approx(b[k], abs=1e-12)


def test_alpha_twin_keeps_risky_proportions_and_the_declared_cash(scene):
    panel, _ = scene
    _, rets, books = xsc.plb_load(panel)
    path, _ = xsc.xsc_weights(rets, books, 1, 20, 0.0)
    twin = xsc.scaled_cash_twin(path, books, 0.40)
    for src, dst in zip(path, twin):
        assert dst["_cash"] == pytest.approx(0.40)
        assert sum(dst[b] for b in books) == pytest.approx(0.60)
        live = [b for b in books if src[b] > 0]
        if len(live) > 1:                          # пропорции рискового капитала сохранены
            s_ratio = src[live[0]] / src[live[1]]
            d_ratio = dst[live[0]] / dst[live[1]]
            assert d_ratio == pytest.approx(s_ratio)


def test_alpha_twin_routes_an_all_cash_day_to_cash_and_invents_no_book(scene):
    panel, _ = scene
    _, rets, books = xsc.plb_load(panel)
    allcash = [{**{b: 0.0 for b in books}, "_cash": 1.0}]
    twin = xsc.scaled_cash_twin(allcash, books, 0.10)
    assert twin[0]["_cash"] == 1.0
    assert all(twin[0][b] == 0.0 for b in books)


# ── 6. шов обязан разрезать ось (бомба perf([]) = нули) ───────────────────────────────────
def test_require_straddle_refuses_a_seam_that_leaves_an_empty_side(scene):
    _, dates = scene
    axis, _, _ = xsc.plb_load(scene[0])
    xsc.require_straddle(axis, axis[200])                       # пропускает по существу
    with pytest.raises(RuntimeError, match="окно, которого нет"):
        xsc.require_straddle(axis, axis[-3])                    # TEST — 3 дня
    with pytest.raises(RuntimeError, match="окно, которого нет"):
        xsc.require_straddle(axis, axis[2])                     # TRAIN — 2 дня


def test_run_weights_refuses_a_window_of_one_day(scene):
    panel, _ = scene
    _, rets, books = xsc.plb_load(panel)
    path, _ = xsc.xsc_weights(rets, books, 1, 20, 0.0)
    with pytest.raises(ValueError, match="отказываюсь судить портфель"):
        xsc.run_weights(rets, books, path, 10, 11)
    assert xsc.run_weights(rets, books, path, 10, 300)["n_days"] == 290


# ── 7. BCF — ни одного свободного числа, и оба крайних исхода ─────────────────────────────
def test_bcf_goes_all_cash_when_every_book_is_sick_and_holds_none_when_none_is(scene):
    panel, _ = scene
    _, rets, books = xsc.plb_load(panel)

    all_down = {b: [-0.001] * 300 for b in books}
    path, breadth = xsc.bcf_weights(all_down, books)
    assert path[200]["_cash"] == pytest.approx(1.0)
    assert breadth[200] == len(books)

    all_up = {b: [0.001] * 300 for b in books}
    path, breadth = xsc.bcf_weights(all_up, books)
    assert path[200]["_cash"] == pytest.approx(0.0)
    assert breadth[200] == 0


def test_bcf_declares_no_signal_before_the_window_exists(scene):
    panel, _ = scene
    _, rets, books = xsc.plb_load(panel)
    path, breadth = xsc.bcf_weights(rets, books)
    for i in range(xsc.L_WINDOW):
        assert path[i]["_cash"] == 0.0
        assert breadth[i] == 0
        assert path[i][books[0]] == pytest.approx(1.0 / len(books))


def test_bcf_cash_is_exactly_the_observed_breadth_fraction(scene):
    panel, _ = scene
    _, rets, books = xsc.plb_load(panel)
    path, breadth = xsc.bcf_weights(rets, books)
    fired = 0
    for i in range(xsc.L_WINDOW + 1, len(path)):
        assert path[i]["_cash"] == pytest.approx(breadth[i] / len(books))
        fired += 1 if breadth[i] else 0
    assert fired > 0, "ширина не выстрелила ни разу — сцена ничего не проверяет"


# ── 8. отбор конфигурации по TRAIN не подглядывает в TEST ─────────────────────────────────
def test_train_chosen_ignores_test_and_prefers_a_measurable_train_calmar():
    rows = [
        {"k": 1, "M": 10, "alpha": 0.0,
         "train": {"apy": 0.10, "calmar": 2.0}, "test": {"apy": 99.0}},
        {"k": 2, "M": 20, "alpha": 0.5,
         "train": {"apy": 0.50, "calmar": None}, "test": {"apy": 99.0}},
        {"k": 3, "M": 40, "alpha": 1.0,
         "train": {"apy": 0.05, "calmar": 9.0}, "test": {"apy": -99.0}},
    ]
    assert xsc.train_chosen(rows)["k"] == 3        # лучший TRAIN-Calmar, худший TEST
    no_calmar = [r for r in rows if r["train"]["calmar"] is None]
    assert xsc.train_chosen(no_calmar)["k"] == 2   # ни одной измеримой ⇒ по TRAIN APY


# ── 9. перепись зрелости судит объявленной пошлиной ───────────────────────────────────────
def test_census_maturity_uses_the_declared_toll_and_separates_the_forms(scene):
    panel, _ = scene
    axis, rets, books = xsc.plb_load(panel)
    c = xsc.book_census(axis, rets, books, 300)
    assert c["risky"]["mature"] is True            # наблюдённый хвост
    assert c["drift"]["mature"] is False           # 0 дней вниз
    assert c["frozen"]["mature"] is False          # марка не двигалась
    assert c["drift"]["down_days"] == 0
    assert c["frozen"]["distinct"] == 1
    assert c["risky"]["down_days"] > 0


# ── 10. сквозной прогон печатает ось α отдельно от оси отбора ─────────────────────────────
def test_run_reports_the_alpha_axis_against_its_own_twin(scene):
    panel, _ = scene
    axis, _, _ = xsc.plb_load(panel)
    rep = xsc.run(panel, verbose=False, seams=(axis[200],), min_side=120)
    seam = sorted(rep["seams"])[0]
    uo = rep["seams"][seam]["universes"]["U_all"]
    rows = uo["xsc"]
    assert rows, "сетка пуста — прогон ничего не измерил"
    for r in rows:
        assert "atwin" in r and "twin" in r
        if r["alpha"] == 0.0:                      # при α=0 ось α обязана быть ровно нулевой
            assert r["test"]["apy"] == pytest.approx(r["atwin"]["test_apy"]
                                                     if "test_apy" in r["atwin"]
                                                     else r["atwin"]["apy"], abs=1e-9)
    assert any("ось α" in ln for ln in xsc.verdict_lines(rep))


def test_run_declares_unmeasured_when_a_universe_is_too_small(tmp_path, scene):
    """U_mature из < 3 книг — НЕ ИЗМЕРЕНО с причиной, а не тихо пропущенная вселенная."""
    _, dates = scene
    panel = tmp_path / "tiny"
    for name, r in (("drift", [0.0002] * 399), ("frozen", [0.0] * 399),
                    ("drift2", [0.0003] * 399), ("frozen2", [0.0] * 399)):
        _write_book(panel, name, dates, r)
    axis, _, _ = xsc.plb_load(panel)
    rep = xsc.run(panel, verbose=False, seams=(axis[200],), min_side=120)
    seam = sorted(rep["seams"])[0]
    mat = rep["seams"][seam]["universes"]["U_mature"]
    assert mat["status"] == "НЕ ИЗМЕРЕНО"
    assert "< 3" in mat["why"]


def test_the_declared_defaults_are_the_registry_numbers_not_whatever_a_caller_passed():
    """Швы и пошлина объявлены ДО чисел; вход их не отменяет, а делает сцену возможной.

    Контроль на противоположный дефект: сделав шов входом, легко потерять САМО объявление —
    тогда «швы #180» стали бы тем, что передал последний вызывающий.
    """
    assert xsc.SEAMS == ("2025-06-30", "2026-01-01")      # швы #180 TVB-REAL
    assert xsc.ENTRY_TOLL == 0.0096                        # пошлина входа #129
    assert xsc.L_WINDOW == 60                              # окно критерия #40
    assert xsc.ALPHA_GRID == (0.0, 0.10, 0.25, 0.50, 0.75, 1.0)   # сетка заказа #183
    assert xsc.K_GRID == (1, 2, 3) and xsc.M_GRID == (10, 20, 40)
    assert xsc.TWIN_EDGE_PP == 0.50
    import inspect
    assert inspect.signature(xsc.run).parameters["seams"].default is xsc.SEAMS


def test_the_prober_never_asks_the_wall_clock():
    """Претензия `injected-clock` в шапке этой батареи — ЗАМЕР, а не записка.

    Урок памяти «претензия честна, а причина при ней выдумана»: сторож претензии меряет
    AST ОДНОГО файла и подтвердил бы её по якорю ANCHOR выше. Здесь проверяется то, на
    чём претензия стои́т по существу — что у прибора нет НИ ОДНОЙ двери к часам.
    """
    import ast as _ast
    import pathlib as _pl
    src = _pl.Path(xsc.__file__).with_suffix(".py").read_text()
    tree = _ast.parse(src)
    imported = set()
    for node in _ast.walk(tree):
        if isinstance(node, _ast.Import):
            imported.update(a.name.split(".")[0] for a in node.names)
        elif isinstance(node, _ast.ImportFrom) and node.module:
            imported.add(node.module.split(".")[0])
    assert "datetime" not in imported, "прибор ввёз datetime — претензия injected-clock ложна"
    assert "time" not in imported, "прибор ввёз time — претензия injected-clock ложна"


# ── 11. дыры сцен, найденные мутационным прогоном (все шесть выживших) ────────────────────
def test_demotion_state_cannot_see_the_day_it_allocates(scene):
    """Мутация M06 (`j = i - 1` → `j = i`) ПЕРЕЖИЛА 22 зелёных теста.

    Ни одна сцена не различала «состояние дня i по score[i−1]» от «по score[i]»: на всех
    прежних сценах обе ветки давали один и тот же состав демоушена. Разницу создаёт книга,
    которая в окне до дня i ЛУЧШАЯ, а ровно в дне i обваливается: причинная проводка её в
    этот день НЕ демотирует, подглядывающая — демотирует.
    """
    n = 200
    books = ["a", "b", "c"]
    # a — лучшая весь путь; обвал ровно в дне CRASH
    crash = 150
    rets = {
        "a": [0.004] * (n - 1),
        "b": [0.001] * (n - 1),
        "c": [0.0005] * (n - 1),
    }
    # score окна [i-L, i) у `a` остаётся лучшим; но среднее ВКЛЮЧАЯ день crash — худшим
    rets["a"][crash] = -0.60

    causal, _ = xsc.xsc_weights(rets, books, 1, 1, 0.0)
    # score[j] = mean(r[j-L : j]) ⇒ обвал дня `crash` впервые входит в score[crash+1],
    # а оно читается днём crash+2. Подглядывающая проводка (j = i) увидела бы его днём
    # crash+1 — и ровно этот ОДИН день разницы есть предмет мутации M06.
    assert causal[crash]["a"] > 0.0, "сцена не воспроизводит предмет: `a` уже демотирована"
    assert causal[crash + 1]["a"] > 0.0, "день обвала виден слишком рано — причинность течёт"
    assert causal[crash + 2]["a"] == 0.0, "обвал так и не был замечен — сцена не различает"


def test_the_alpha_twin_normalisation_is_tested_on_a_path_that_needs_it(scene):
    """Мутация M10 (убрать деление на `tot`) ПЕРЕЖИЛА, потому что прежняя сцена подавала
    путь с α=0, у которого рисковые веса уже суммируются в 1,0 — там нормировка тождественна.

    Это ровно урок «сцена по ЗНАЧЕНИЮ не проверяет ФОРМУ». Здесь подаётся путь, НЕСУЩИЙ
    кэш (α>0): сумма рисковых весов < 1, и ненормированный двойник выдаёт долю меньше
    объявленной.
    """
    panel, _ = scene
    _, rets, books = xsc.plb_load(panel)
    path, _ = xsc.xsc_weights(rets, books, 1, 20, 0.75)
    carrying = [w for w in path if w["_cash"] > 0.0]
    assert carrying, "сцена не несёт кэша — мутация нормировки на ней невидима"
    twin = xsc.scaled_cash_twin(path, books, 0.40)
    for src, dst in zip(path, twin):
        if src["_cash"] <= 0.0:
            continue
        assert sum(src[b] for b in books) < 1.0 - 1e-9     # предпосылка сцены
        assert sum(dst[b] for b in books) == pytest.approx(0.60)
        assert dst["_cash"] == pytest.approx(0.40)


def test_turnover_is_actually_charged(scene):
    """Мутация M16 (`tw * COST_BPS` → `0.0 * COST_BPS`) ПЕРЕЖИЛА: ни один тест не платил.

    Два пути с ТОЖДЕСТВЕННЫМИ дневными возвратами книг, но разным оборотом: доходность
    обязана РАЗЛИЧАТЬСЯ ровно на издержку, и путь с оборотом — быть хуже.
    """
    n = 60
    books = ["a", "b"]
    rets = {"a": [0.0] * n, "b": [0.0] * n}            # возвраты нулевые: виден ТОЛЬКО оборот
    still = [{"a": 0.5, "b": 0.5, "_cash": 0.0} for _ in range(n)]
    churn = [({"a": 1.0, "b": 0.0, "_cash": 0.0} if i % 2 else {"a": 0.0, "b": 1.0, "_cash": 0.0})
             for i in range(n)]
    r_still = xsc.run_weights(rets, books, still, 0, n)
    r_churn = xsc.run_weights(rets, books, churn, 0, n)
    assert r_still["turnover_yr"] == pytest.approx(0.0)
    assert r_churn["turnover_yr"] > 0.0
    assert r_churn["apy"] < r_still["apy"] - 1e-6, "оборот не стоил ничего"


def _verdict_rows(alpha, test_apy, test_dd, atwin_apy, atwin_dd, twin_apy):
    return {"k": 1, "M": 10, "alpha": alpha,
            "train": {"apy": 0.1, "calmar": 2.0, "maxdd": 0.05},
            "test": {"apy": test_apy, "maxdd": test_dd, "calmar": 1.0, "calmar_why": "измерено"},
            "atwin": {"apy": atwin_apy, "maxdd": atwin_dd},
            "twin": {"apy": twin_apy, "maxdd": 0.05},
            "systemic_frac_test": 1.0, "breadth_mean_test": 3.0}


def _one_cell(rows):
    return {"seams": {"S": {"universes": {"U": {
        "books": ["a", "b", "c"], "xsc": rows,
        "ew": {"test": {"apy": 0.0, "maxdd": 0.05}},
        "bcf": {"test": {"apy": 0.0, "maxdd": 0.05},
                "twin": {"apy": 0.0, "maxdd": 0.05},
                "atwin": {"apy": 0.0, "maxdd": 0.05}},
    }}}}}


def test_the_alpha_axis_of_the_verdict_is_judged_against_the_alpha_twin():
    """Мутация M25 (мерить ось α о EW-двойника) ПЕРЕЖИЛА — а это ровно §2 записи #184.

    Сцена: строка α>0 ХУЖЕ своего α-двойника и МНОГО лучше EW-двойника. Вердикт обязан
    сказать 0 прошедших; меряющий о EW сказал бы 1.
    """
    rows = [_verdict_rows(0.0, 0.10, 0.02, 0.10, 0.02, 0.10),
            _verdict_rows(0.5, 0.10, 0.02, 0.20, 0.02, 0.01)]
    out = "\n".join(xsc.verdict_lines(_one_cell(rows)))
    assert "на ≥0.50 п.п. при не худшей maxDD: 0/1" in out, out


def test_the_verdict_refuses_a_row_whose_drawdown_got_worse():
    """Мутация M26 (убрать условие по maxDD) ПЕРЕЖИЛА.

    Сцена: строка обгоняет α-двойника по APY на 1 п.п., но просадка у неё ХУЖЕ. Порог
    объявлен «при не худшей maxDD» ⇒ не прошла.
    """
    rows = [_verdict_rows(0.0, 0.10, 0.02, 0.10, 0.02, 0.10),
            _verdict_rows(0.5, 0.11, 0.09, 0.10, 0.02, 0.01)]
    out = "\n".join(xsc.verdict_lines(_one_cell(rows)))
    assert "на ≥0.50 п.п. при не худшей maxDD: 0/1" in out, out
    # обратная половина: та же строка с НЕ худшей просадкой — проходит
    rows2 = [_verdict_rows(0.0, 0.10, 0.02, 0.10, 0.02, 0.10),
             _verdict_rows(0.5, 0.11, 0.02, 0.10, 0.02, 0.01)]
    assert "на ≥0.50 п.п. при не худшей maxDD: 1/1" in "\n".join(xsc.verdict_lines(_one_cell(rows2)))


def test_the_verdict_excludes_alpha_zero_from_the_alpha_axis():
    """Мутация M27 (`alpha > 0` → все строки) ПЕРЕЖИЛА.

    Строка α=0 несёт кэша НОЛЬ, её α-двойник тождествен ей, Δ = 0 — и она обязана не
    входить в знаменатель оси α вовсе. Знаменатель 1 против 2 и есть предмет.
    """
    rows = [_verdict_rows(0.0, 0.10, 0.02, 0.10, 0.02, 0.01),
            _verdict_rows(0.5, 0.10, 0.02, 0.10, 0.02, 0.01)]
    out = "\n".join(xsc.verdict_lines(_one_cell(rows)))
    assert "0/1" in out and "0/2" not in out, out

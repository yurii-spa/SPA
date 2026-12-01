"""
#172 HCC + #173 PBE — pinned tests for `scripts/edge_hedge_candidate_census.py`.

Every scene is synthetic and in-memory: the real panel and the real rates series are never read.
The control that matters most is `test_POSITIVE_control_a_hedge_that_pays_is_found`: the registry
verdict of #172 is "no book on this panel is worth hedging", and that verdict from an instrument
that could never say "hedge_pays" would be worth nothing.
"""
# LLM_FORBIDDEN
# FROZEN-DATE-OK: literal ISO dates are synthetic axis labels compared only to the TRAIN/TEST
# split constant and to each other, never to the wall clock.
from __future__ import annotations

import datetime
import importlib.util
import math
import random
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parent.parent


def _load(name: str):
    sys.path.insert(0, str(SCRIPTS))
    spec = importlib.util.spec_from_file_location(f"_t_{name}", SCRIPTS / f"{name}.py")
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules[f"_t_{name}"] = mod
    spec.loader.exec_module(mod)
    return mod


hcc = _load("edge_hedge_candidate_census")
xlh = hcc.xlh


def _axis(start="2024-06-01", end="2026-06-30"):
    a, b = datetime.date.fromisoformat(start), datetime.date.fromisoformat(end)
    return [(a + datetime.timedelta(days=i)).isoformat() for i in range((b - a).days + 1)]


def _world(books_fn, *, seed=7, funding=0.0001, start="2024-06-01", end="2026-06-30"):
    """ETH — seeded random walk (σ 3 %/д); книги строятся из дневной доходности ETH."""
    axis = _axis(start, end)
    rnd = random.Random(seed)
    px = [3000.0]
    for _ in axis[1:]:
        px.append(px[-1] * (1.0 + rnd.gauss(0.0, 0.03)))
    eth = dict(zip(axis, px))
    eth_r = [0.0] + [px[i] / px[i - 1] - 1.0 for i in range(1, len(px))]
    rets = books_fn(eth_r, random.Random(seed + 1))
    series = {"eth": eth, "funding": {d: funding for d in axis}, "reth": {}}
    return axis, rets, sorted(rets), series


def _carry(apy):
    return (1.0 + apy) ** (1.0 / 365.0) - 1.0


def _row(c, book):
    return next(r for r in c["rows"] if r["book"] == book)


def test_POSITIVE_control_a_hedge_that_pays_is_found():
    def books(eth_r, rnd):
        out = {"beta_book": [e + _carry(0.40) for e in eth_r]}
        for k in range(4):
            out[f"carry_{k}"] = [_carry(0.05) + rnd.gauss(0, 0.0005) for _ in eth_r]
        return out
    c = hcc.census(*_world(books))
    r = _row(c, "beta_book")
    assert r["verdict"] == "hedge_pays"
    assert abs(r["stats"]["beta"] - 1.0) < 1e-6 and r["stats"]["r2"] > 0.99
    assert r["perf"]["TEST"]["hedged"]["apy"] > 0.35       # carry survives the hedge
    assert r["perf"]["TEST"]["hedged"]["maxdd"] > -0.02    # and the ETH swing is gone
    assert r["perf"]["TEST"]["book"]["maxdd"] < -0.30


def test_NEGATIVE_control_low_residual_carry_loses_to_excision():
    def books(eth_r, rnd):
        out = {"beta_book": [e + _carry(0.01) for e in eth_r]}
        for k in range(4):
            out[f"carry_{k}"] = [_carry(0.15) + rnd.gauss(0, 0.0005) for _ in eth_r]
        return out
    r = _row(hcc.census(*_world(books)), "beta_book")
    assert r["verdict"] == "excise_better"


def test_significant_but_tiny_beta_is_IMMATERIAL_not_a_hedge_result():
    # β 0.05 с t ≫ 2, но ETH объясняет ~6 % дисперсии: книга при этом ДОХОДНЕЕ альтернативы.
    # Без двери материальности вердикт сказал бы «hedge_pays» про хедж, который ничего не снял.
    def books(eth_r, rnd):
        out = {"tiny": [_carry(0.60) + 0.05 * e + rnd.gauss(0, 0.006) for e in eth_r]}
        for k in range(4):
            out[f"carry_{k}"] = [_carry(0.05) + rnd.gauss(0, 0.0005) for _ in eth_r]
        return out
    r = _row(hcc.census(*_world(books)), "tiny")
    assert abs(r["stats"]["t"]) >= hcc.T_MIN
    assert r["stats"]["r2"] < hcc.R2_MIN
    assert r["perf"]["TRAIN"]["hedged"]["apy"] > r["perf"]["TRAIN"]["alt"]["apy"]
    assert r["perf"]["TEST"]["hedged"]["apy"] > r["perf"]["TEST"]["alt"]["apy"]
    assert r["verdict"] == "immaterial"


def test_independent_book_is_NO_BETA():
    def books(eth_r, rnd):
        return {"indep": [_carry(0.10) + rnd.gauss(0, 0.002) for _ in eth_r],
                "other": [_carry(0.05) + rnd.gauss(0, 0.0005) for _ in eth_r]}
    r = _row(hcc.census(*_world(books)), "indep")
    assert abs(r["stats"]["t"]) < hcc.T_MIN
    assert r["verdict"] == "no_beta"


def test_alternative_is_the_OTHER_books_not_including_itself():
    def books(eth_r, rnd):
        return {"a": [e + _carry(0.30) for e in eth_r],
                "b": [_carry(0.07) + rnd.gauss(0, 0.0003) for _ in eth_r]}
    c = hcc.census(*_world(books))
    ra, rb = _row(c, "a"), _row(c, "b")
    for w in ("TRAIN", "TEST", "FULL"):
        assert ra["perf"][w]["alt"] == rb["perf"][w]["book"]
        assert rb["perf"][w]["alt"] == ra["perf"][w]["book"]


def test_classify_boundaries():
    good = {"TRAIN": 0.2, "TEST": 0.2}
    alt = {"TRAIN": 0.1, "TEST": 0.1}
    assert hcc.classify(None, good, alt) == "unmeasured"
    assert hcc.classify({"t": 1.99, "r2": 0.9}, good, alt) == "no_beta"
    assert hcc.classify({"t": -2.0, "r2": hcc.R2_MIN}, good, alt) == "hedge_pays"
    assert hcc.classify({"t": 5.0, "r2": hcc.R2_MIN - 1e-9}, good, alt) == "immaterial"
    assert hcc.classify({"t": 5.0, "r2": 0.9}, good, {"TRAIN": 0.1, "TEST": 0.3}) == "excise_better"
    assert hcc.classify({"t": 5.0, "r2": 0.9}, good, {"TRAIN": 0.3, "TEST": 0.1}) == "excise_better"
    assert hcc.classify({"t": float("nan"), "r2": 0.9}, good, alt) == "no_beta"


def test_beta_stats_exact_and_zero():
    x = [math.sin(i) * 0.01 for i in range(100)]
    s = hcc.beta_stats(x, [2.0 * v for v in x])
    assert s["beta"] == pytest.approx(2.0) and s["r2"] == pytest.approx(1.0) and math.isinf(s["t"])
    z = hcc.beta_stats(x, [0.001] * 100)
    assert z["beta"] == 0.0 and z["t"] == 0.0 and z["r2"] == 0.0
    with pytest.raises(xlh.Unmeasured):
        hcc.beta_stats(x[:10], x[:10])


def test_hedged_book_funding_sign_toll_and_unmeasured_days():
    out = hcc.hedged_book([0.0] * 4, [0.0] * 4, [0.001, 0.001, None, 0.001], beta=-1.0,
                          entry_toll=0.01)
    r = out["returns"]
    assert r[0] == pytest.approx(-0.001 - 0.01)     # long leg PAYS funding + entry toll |β|·toll
    assert r[1] == pytest.approx(-0.001)
    assert r[2] == 0.0                               # no observation ⇒ no contribution …
    assert out["funding_unmeasured_days"] == 1      # … and it is COUNTED, not silently zero
    pos = hcc.hedged_book([0.0, 0.0], [0.02, -0.01], [0.0005, 0.0005], beta=0.5, entry_toll=0.0)
    assert pos["returns"] == pytest.approx([-0.01 + 0.00025, 0.005 + 0.00025])


def test_axis_that_does_not_straddle_the_split_is_UNMEASURED():
    def books(eth_r, rnd):
        return {"a": [e for e in eth_r], "b": [0.0 for _ in eth_r]}
    with pytest.raises(xlh.Unmeasured):
        hcc.census(*_world(books, start="2024-01-01", end="2025-06-01"))


def test_single_book_is_UNMEASURED():
    def books(eth_r, rnd):
        return {"a": [e for e in eth_r]}
    with pytest.raises(xlh.Unmeasured):
        hcc.census(*_world(books))


# ── #173 ─────────────────────────────────────────────────────────────────────────────────────

def _episodic(axis, starts, *, length=80, depth=0.03):
    """Книга с плато carry и посаженными медленными просадками заданной длины."""
    out = [0.0002] * len(axis)
    for s in starts:
        out[s] = -depth
        for k in range(s + 1, s + length):
            out[k] = 0.0
        out[s + length] = depth / (1 - depth) + 0.001
    return out


def test_per_book_episodes_counted_and_split():
    axis = _axis("2024-03-01", "2026-07-01")
    split_i = axis.index(xlh.SPLIT)
    rets = {"two": _episodic(axis, [50, split_i + 50]), "flat": [0.0002] * len(axis)}
    eps = hcc.per_book_episodes(axis, rets, sorted(rets))
    assert eps["two"]["n"] == 2 and eps["two"]["train"] == 1 and eps["two"]["test"] == 1
    assert eps["two"]["qualifies"] is True
    assert eps["flat"]["n"] == 0 and eps["flat"]["qualifies"] is False


def test_per_book_lead_runs_only_qualifying_books_with_THEIR_returns_and_names_the_rest():
    axis = _axis("2024-03-01", "2026-07-01")
    split_i = axis.index(xlh.SPLIT)
    rets = {"two": _episodic(axis, [50, split_i + 50]),
            "one": _episodic(axis, [100]),
            "flat": [0.0002] * len(axis)}
    calls = []

    def fake_lead(ax, r, books, series):
        calls.append(list(books))
        return {"per_h": {60: {"real_max_dev": 0.5, "placebo": {"p95": 0.4},
                               "real_percentile": 0.99, "best_feature": "f",
                               "best_auc_full": 1.0}},
                "leads": [{"lead_days": 30}, {"lead_days": None}]}

    p = hcc.per_book_lead(axis, rets, sorted(rets), {}, run_lead=fake_lead)
    assert calls == [["two"]]
    assert p["tested"] == ["two"] and p["need_percentile"] == pytest.approx(0.95)
    assert p["results"]["one"]["status"] == "unmeasured"
    assert "1 <" in p["results"]["one"]["reason"]
    assert p["results"]["flat"]["status"] == "unmeasured"
    v = p["results"]["two"]["per_h"][60]
    assert v["past_p95"] is True and v["past_family"] is True
    assert p["results"]["two"]["leads"] == [30, None]
    assert p["total_episodes"] == 3


def test_family_threshold_tightens_with_books_tested():
    assert hcc.bonferroni_percentile(0) is None
    assert hcc.bonferroni_percentile(1) == pytest.approx(0.95)
    assert hcc.bonferroni_percentile(2) == pytest.approx(0.975)
    assert hcc.bonferroni_percentile(10) == pytest.approx(0.995)


def test_family_threshold_not_met_is_reported_as_not_past():
    axis = _axis("2024-03-01", "2026-07-01")
    split_i = axis.index(xlh.SPLIT)
    rets = {"a": _episodic(axis, [50, split_i + 50]), "b": _episodic(axis, [60, split_i + 70])}

    def lead(ax, r, books, series):
        return {"per_h": {30: {"real_max_dev": 0.45, "placebo": {"p95": 0.4},
                               "real_percentile": 0.96, "best_feature": "f",
                               "best_auc_full": 0.95}}, "leads": []}

    p = hcc.per_book_lead(axis, rets, sorted(rets), {}, run_lead=lead)
    v = p["results"]["a"]["per_h"][30]
    assert v["past_p95"] is True              # one book alone would look like a signal …
    assert v["past_family"] is False          # … two books tested need 97.5 %, not 95 %


def test_module_is_advisory():
    assert hcc.IS_ADVISORY is True and hcc.OUTSIDE_RISKPOLICY is True

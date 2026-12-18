"""Hermetic checks for scripts/edge_corr_filter_oos.py (idea #192 CCF). Fixture-only, no network."""
import importlib.util
from pathlib import Path

_p = Path(__file__).resolve().parents[2] / "scripts" / "edge_corr_filter_oos.py"
_spec = importlib.util.spec_from_file_location("edge_ccf", _p)
m = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(m)


def test_flat_series_correlation_is_undefined_not_zero():
    assert m.corr([1.0, 1.0, 1.0], [1.0, 2.0, 3.0]) is None


def test_perfect_correlation():
    assert abs(m.corr([1, 2, 3, 4], [2, 4, 6, 8]) - 1.0) < 1e-12


def test_rho_none_is_equal_weight_and_deterministic():
    d, r = m.load()
    a = m.simulate(d, r, 0, 100, 10, None)[0]
    b = m.simulate(d, r, 0, 100, 10, None)[0]
    assert a == b and a[-1] > 0


def test_signal_uses_only_past_data():
    # changing returns on day i must not change the weights/equity BEFORE day i
    d, r = m.load()
    base = m.simulate(d, r, 0, 120, 20, 0.2)[0]
    r2 = {b: list(v) for b, v in r.items()}
    for b in m.BOOKS:
        r2[b][100] = -0.5
    alt = m.simulate(d, r2, 0, 120, 20, 0.2)[0]
    assert base[:101] == alt[:101]


def test_signal_beats_equal_weight_tail_on_test_half():
    d, r = m.load()
    cut = next(i for i, x in enumerate(d) if x >= m.SPLIT)
    ew = m.stats(m.simulate(d, r, cut, len(d), 10, None)[0])
    cc = m.stats(m.simulate(d, r, cut, len(d), 10, 0.2)[0])
    assert cc["mdd_pct"] < ew["mdd_pct"]

# LLM_FORBIDDEN
"""Батарея #196 SHR: механика сжатия + детерминизм + контроль «λ=1 == EW»."""
import importlib
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
S = importlib.import_module("scripts.edge_shrunk_tail_weights")


def test_lambda_one_is_equal_weight():
    w = S.shrunk_weights(["a", "b", "c"], {"a": 0.01, "b": 0.2, "c": 0.5}, 1.0)
    assert all(abs(v - 1 / 3) < 1e-12 for v in w.values())


def test_lambda_zero_is_inverse_worst_and_sums_to_one():
    w = S.shrunk_weights(["a", "b"], {"a": 0.1, "b": 0.2}, 0.0)
    assert abs(sum(w.values()) - 1) < 1e-12 and abs(w["a"] - 2 * w["b"]) < 1e-12


def test_deterministic_and_not_candidate():
    r1, r2 = S.run(), S.run()
    assert r1 == r2
    r = S.run(("points_farm",))
    assert r["summary"]["lam=0.5"]["folds_dd_not_worse_than_EW"] != "3/3"  # отрицательный результат зафиксирован

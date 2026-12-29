"""Батарея #199 RSP — детерминизм, кап по форме, положительный контроль (плацебо хуже)."""
# LLM_FORBIDDEN
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
for _p in (str(ROOT), str(ROOT / "scripts")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import edge_risk_shape_prior_sizing as rsp  # noqa: E402


class RSP(unittest.TestCase):
    def test_deterministic(self):
        a, b = rsp.run_analysis(), rsp.run_analysis()
        self.assertEqual(a["res"]["RSP"]["apy"], b["res"]["RSP"]["apy"])

    def test_weights_sum_and_cap(self):
        _, _, meta = rsp._books()
        w = rsp.weights(meta, rsp.SHAPE_RANK)
        self.assertAlmostEqual(sum(w.values()), 1.0, places=9)
        by = {}
        for k, m in meta.items():
            by[m["risk_shape"]] = by.get(m["risk_shape"], 0) + w[k]
        self.assertTrue(all(v <= rsp.SHAPE_CAP + 1e-9 for v in by.values()))

    def test_placebo_is_worse_positive_control(self):
        r = rsp.run_analysis()["res"]
        self.assertGreater(r["RSP"]["calmar"], r["PLACEBO(reversed)"]["calmar"])

    def test_thin_book_excluded(self):
        self.assertNotIn("thin_new", rsp.run_analysis()["books"])

    def test_absolute_floor_not_beaten(self):
        # честный вердикт: APY ниже RWA-пола 3,4 % — не эдж
        self.assertFalse(rsp.run_analysis()["rsp_beats_floor"])


if __name__ == "__main__":
    unittest.main()

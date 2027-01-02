"""yearn_v3: доля в хранилище не оценивается по одной лишь цене базовой монеты.

Нет собственной цены доли ⇒ «не измерено» (а не «стабильно» по USDC); отвязка
USDC при этом тревогой остаётся. Прочие адаптеры правка не затрагивает.
"""
from __future__ import annotations

import tempfile
import unittest

from spa_core.monitoring.peg_monitor import PegStabilityMonitor


_ENTRY = {"yearn_v3": {"assets": ["USDC"], "chain": "ethereum"}}


def _monitor() -> PegStabilityMonitor:
    return PegStabilityMonitor(data_path=tempfile.mkdtemp(), use_alert_dispatcher=False)


class TestSharePricedAdapter(unittest.TestCase):

    def test_no_share_price_and_stable_underlying_is_unmeasured(self):
        st = _monitor().check_adapter("yearn_v3", _ENTRY, rtmr_prices={"USDC": 1.0})
        self.assertEqual(st.status, "UNMEASURED")
        self.assertIsNone(st.current_price)
        self.assertIsNone(st.deviation_pct)
        self.assertEqual(st.price_source, "underlying_only")

    def test_underlying_depeg_still_alarms(self):
        st = _monitor().check_adapter("yearn_v3", _ENTRY, rtmr_prices={"USDC": 0.97})
        self.assertNotIn(st.status, ("STABLE", "UNMEASURED"))
        self.assertEqual(st.price_source, "rtmr_quorum")
        self.assertAlmostEqual(st.current_price, 0.97)

    def test_no_prices_at_all_is_unmeasured_none(self):
        st = _monitor().check_adapter("yearn_v3", {}, rtmr_prices=None)
        self.assertEqual(st.status, "UNMEASURED")
        self.assertEqual(st.price_source, "none")

    def test_own_share_price_is_used(self):
        data = {"yearn_v3": {"assets": ["USDC"], "peg_price": 1.0, "chain": "ethereum"}}
        st = _monitor().check_adapter("yearn_v3", data, rtmr_prices={"USDC": 1.0})
        self.assertEqual(st.status, "STABLE")
        self.assertTrue(st.price_source.startswith("adapter"))

    def test_other_adapters_unchanged(self):
        for name in ("fluid_fusdc", "maple", "morpho_steakhouse", "aave_v3"):
            st = _monitor().check_adapter(name, {}, rtmr_prices={"USDC": 1.0})
            self.assertEqual(st.status, "STABLE", name)
            self.assertEqual(st.price_source, "rtmr_quorum", name)


if __name__ == "__main__":
    unittest.main()

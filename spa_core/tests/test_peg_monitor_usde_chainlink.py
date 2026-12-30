"""USDe (susde / ethena): цена только из Chainlink USDe/USD, без биржевого кворума.

Сбой источника ⇒ «не измерено»: 1.0 не подставляется, тревога и пуш не создаются.
Сеть в тестах не используется — чтение RPC подменено.
"""
from __future__ import annotations

import tempfile
import unittest
from unittest.mock import patch

from spa_core.monitoring.peg_monitor import PegStabilityMonitor
from spa_core.monitoring.sensors import oracle_providers as op
from spa_core.utils.errors import SourceError

NOW = 1_800_000_000.0


def _monitor() -> PegStabilityMonitor:
    m = PegStabilityMonitor(data_path=tempfile.mkdtemp(), use_alert_dispatcher=False)
    m.pushed = []
    m._push_peg_break = lambda status, title, message: m.pushed.append(title)
    return m


def _reader(value):
    def factory(address, decimals=8):
        def fn():
            if isinstance(value, Exception):
                raise value
            return value
        return fn
    return factory


class TestPegOnlyPrice(unittest.TestCase):

    def test_fresh_price_is_returned(self):
        with patch.object(op, "chainlink_reader", _reader((0.9997, NOW - 19 * 3600))):
            self.assertAlmostEqual(op.peg_only_price("USDe", now_s=NOW), 0.9997)

    def test_source_failure_is_none_not_one(self):
        with patch.object(op, "chainlink_reader", _reader(SourceError("chainlink", "all RPCs failed"))):
            self.assertIsNone(op.peg_only_price("USDe", now_s=NOW))

    def test_stale_answer_is_none(self):
        with patch.object(op, "chainlink_reader", _reader((1.0, NOW - 25 * 3600))):
            self.assertIsNone(op.peg_only_price("USDe", now_s=NOW))

    def test_non_positive_price_is_none(self):
        with patch.object(op, "chainlink_reader", _reader((0.0, NOW))):
            self.assertIsNone(op.peg_only_price("USDe", now_s=NOW))

    def test_unknown_asset_is_none(self):
        self.assertIsNone(op.peg_only_price("USDC", now_s=NOW))

    def test_usde_not_added_to_rtmr_oracle_feeds(self):
        self.assertNotIn("USDE", {k.upper() for k in op._FEEDS})


class TestMonitorUsde(unittest.TestCase):

    def test_chainlink_price_is_used(self):
        st = _monitor().check_adapter("susde", {}, rtmr_prices={}, oracle_prices={"USDE": 0.9997})
        self.assertEqual(st.status, "STABLE")
        self.assertEqual(st.price_source, "chainlink")
        self.assertAlmostEqual(st.current_price, 0.9997)

    def test_exchange_quorum_is_ignored_for_usde(self):
        st = _monitor().check_adapter("susde", {}, rtmr_prices={"USDE": 0.90}, oracle_prices={})
        self.assertEqual(st.status, "UNMEASURED")
        self.assertIsNone(st.current_price)
        self.assertEqual(st.price_source, "none")

    def test_source_failure_gives_unmeasured_without_alarm(self):
        m = _monitor()
        with patch.object(op, "chainlink_reader", _reader(SourceError("chainlink", "all RPCs failed"))):
            oracle = m.load_oracle_prices()
        self.assertEqual(oracle, {})
        st = m.check_adapter("susde", {}, rtmr_prices={"USDE": 0.90, "USDC": 1.0}, oracle_prices=oracle)
        self.assertEqual(st.status, "UNMEASURED")
        self.assertIsNone(st.deviation_pct)
        self.assertEqual(m._create_alerts([st]), 0)
        self.assertEqual(m.pushed, [])
        rep = m._build_report("2027-01-01T00:00:00+00:00", [st])
        self.assertNotIn(rep.overall_status, ("WARNING", "CRITICAL", "RED"))

    def test_real_depeg_from_chainlink_still_alarms(self):
        st = _monitor().check_adapter("susde", {}, rtmr_prices={}, oracle_prices={"USDE": 0.95})
        self.assertIn(st.status, ("WARNING", "CRITICAL"))

    def test_other_assets_keep_exchange_quorum(self):
        st = _monitor().check_adapter("aave_v3", {}, rtmr_prices={"USDC": 1.0}, oracle_prices={})
        self.assertEqual(st.price_source, "rtmr_quorum")


if __name__ == "__main__":
    unittest.main()

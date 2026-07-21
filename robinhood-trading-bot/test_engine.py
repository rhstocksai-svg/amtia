"""Offline test harness using simulated posts. No network/MCP calls."""

import unittest
from datetime import datetime, timedelta, timezone

import config
import engine


class FakeRobinhood:
    def __init__(self, account_value=100_000.0, price=100.0, volume_dollars=10_000_000.0):
        self.account_value = account_value
        self.price = price
        self.volume_dollars = volume_dollars
        self.orders = []

    def get_account_state(self):
        return {"account_value": self.account_value}

    def get_quote(self, ticker):
        return {"price": self.price, "todays_volume_dollars": self.volume_dollars}

    def place_order(self, ticker, dollars, side):
        self.orders.append((ticker, dollars, side))
        return {"fill_price": self.price}


def make_engine(**kwargs):
    robinhood = FakeRobinhood(**kwargs)
    risk = engine.RiskState(high_water_mark=robinhood.account_value)
    return engine.Engine(robinhood, x_client=None, risk_state=risk), robinhood


class ExclusionFilterTests(unittest.TestCase):
    def test_blocks_non_public_info_language(self):
        eng, robinhood = make_engine()
        eng.handle_post({"author": "@x", "text": "sources tell me $SPY is about to move"})
        self.assertEqual(eng.open_positions, {})
        self.assertEqual(robinhood.orders, [])

    def test_allows_clean_post(self):
        eng, robinhood = make_engine()
        eng.handle_post({"author": "@x", "text": "$SPY breaking out here"})
        self.assertIn("SPY", eng.open_positions)
        self.assertEqual(len(robinhood.orders), 1)


class SizingTests(unittest.TestCase):
    def test_position_size_is_liquidity_aware(self):
        dollars = engine.compute_position_size_dollars(account_value=100_000, todays_volume_dollars=1_000)
        self.assertAlmostEqual(dollars, 50.0)  # 5% of volume binds, not 8% of account

    def test_position_size_caps_at_account_pct(self):
        dollars = engine.compute_position_size_dollars(account_value=100_000, todays_volume_dollars=100_000_000)
        self.assertAlmostEqual(dollars, 8_000.0)


class FrequencyLimitTests(unittest.TestCase):
    def test_one_trade_per_ticker_per_day(self):
        eng, robinhood = make_engine()
        eng.handle_post({"author": "@x", "text": "$SPY breaking out"})
        eng.handle_post({"author": "@x", "text": "$SPY breaking out again"})
        self.assertEqual(len(robinhood.orders), 1)

    def test_max_concurrent_positions(self):
        config.ALLOWED_TICKERS |= {"AAA", "BBB", "CCC", "DDD"}
        try:
            eng, robinhood = make_engine()
            for ticker in ["AAA", "BBB", "CCC", "DDD"]:
                eng.handle_post({"author": "@x", "text": f"${ticker} moving"})
            self.assertEqual(len(eng.open_positions), config.MAX_CONCURRENT_POSITIONS)
        finally:
            config.ALLOWED_TICKERS -= {"AAA", "BBB", "CCC", "DDD"}


class ExitTests(unittest.TestCase):
    def test_stop_loss_exit(self):
        eng, robinhood = make_engine(price=100.0)
        eng.handle_post({"author": "@x", "text": "$SPY moving"})
        robinhood.price = 93.0  # -7%, past -6% stop
        eng.check_exits()
        self.assertNotIn("SPY", eng.open_positions)
        self.assertEqual(robinhood.orders[-1][2], "sell")

    def test_profit_target_exit(self):
        eng, robinhood = make_engine(price=100.0)
        eng.handle_post({"author": "@x", "text": "$SPY moving"})
        robinhood.price = 116.0  # +16%, past +15% target
        eng.check_exits()
        self.assertNotIn("SPY", eng.open_positions)

    def test_time_stop_exit(self):
        eng, robinhood = make_engine(price=100.0)
        eng.handle_post({"author": "@x", "text": "$SPY moving"})
        eng.open_positions["SPY"].opened_at = datetime.now(timezone.utc) - timedelta(hours=3)
        robinhood.price = 99.0  # flat/unfavorable
        eng.check_exits()
        self.assertNotIn("SPY", eng.open_positions)

    def test_no_exit_when_favorable_and_not_yet_at_target(self):
        eng, robinhood = make_engine(price=100.0)
        eng.handle_post({"author": "@x", "text": "$SPY moving"})
        robinhood.price = 103.0
        eng.check_exits()
        self.assertIn("SPY", eng.open_positions)


class RiskCircuitBreakerTests(unittest.TestCase):
    def test_daily_loss_halt_blocks_new_trades(self):
        eng, robinhood = make_engine(account_value=100_000)
        eng.risk.register_realized_pnl(-9_000, 100_000)  # -9%, past -8% halt
        eng.handle_post({"author": "@x", "text": "$SPY moving"})
        self.assertEqual(robinhood.orders, [])

    def test_drawdown_circuit_breaker_requires_manual_resume(self):
        eng, robinhood = make_engine(account_value=100_000)
        robinhood.account_value = 79_000  # -21% drawdown from 100k high-water mark
        eng.handle_post({"author": "@x", "text": "$SPY moving"})

        self.assertTrue(eng.risk.circuit_breaker_tripped)
        self.assertEqual(robinhood.orders, [])
        with self.assertRaises(PermissionError):
            eng.risk.resume_after_circuit_breaker(confirmed_by_user=False)
        eng.risk.resume_after_circuit_breaker(confirmed_by_user=True)
        self.assertFalse(eng.risk.circuit_breaker_tripped)


if __name__ == "__main__":
    unittest.main()

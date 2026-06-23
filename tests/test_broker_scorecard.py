from datetime import datetime, timezone
from decimal import Decimal
from unittest import TestCase

from trading_app.broker_scorecard.collector import BrokerScorecardCollector
from trading_app.broker_scorecard.report import summarize_spreads
from trading_app.mt5_gateway.fake import FakeMT5Gateway
from tests.fixtures import xauusd_specification, xauusd_tick


class BrokerScorecardTests(TestCase):
    def test_collector_builds_row_from_fake_mt5_responses(self) -> None:
        collected_at = datetime(2026, 6, 23, 8, 1, tzinfo=timezone.utc)
        gateway = FakeMT5Gateway(
            specifications={"XAUUSD": xauusd_specification()},
            ticks={"XAUUSD": [xauusd_tick()]},
        )
        collector = BrokerScorecardCollector(
            gateway=gateway,
            broker_name="Example Broker",
            broker_server="Example-Demo",
            clock=lambda: collected_at,
        )

        row = collector.collect("XAUUSD")

        self.assertEqual(row.collected_at, collected_at)
        self.assertEqual(row.account_type, "demo")
        self.assertEqual(row.spread.spread_points, Decimal("15"))
        self.assertEqual(
            gateway.calls[("get_symbol_specification", "XAUUSD")],
            1,
        )

    def test_report_computes_required_spread_percentiles(self) -> None:
        gateway = FakeMT5Gateway(
            specifications={"XAUUSD": xauusd_specification()},
            ticks={
                "XAUUSD": [
                    xauusd_tick(bid="2330.00", ask="2330.10", offset_seconds=1),
                    xauusd_tick(bid="2330.00", ask="2330.20", offset_seconds=2),
                    xauusd_tick(bid="2330.00", ask="2330.30", offset_seconds=3),
                ]
            },
        )
        collector = BrokerScorecardCollector(
            gateway=gateway,
            broker_name="Example Broker",
            broker_server="Example-Demo",
        )

        summary = summarize_spreads(collector.collect("XAUUSD") for _ in range(3))

        self.assertEqual(summary.count, 3)
        self.assertEqual(summary.median_points, Decimal("20"))
        self.assertEqual(summary.p90_points, Decimal("28.0"))
        self.assertEqual(summary.p99_points, Decimal("29.80"))
        self.assertEqual(summary.maximum_points, Decimal("30"))

    def test_collector_rejects_non_demo_account(self) -> None:
        with self.assertRaisesRegex(ValueError, "demo-only"):
            BrokerScorecardCollector(
                gateway=FakeMT5Gateway({}, {}),
                broker_name="Example Broker",
                broker_server="Example-Live",
                account_type="live",
            )

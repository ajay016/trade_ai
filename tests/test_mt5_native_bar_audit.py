"""Tests for native timeframe comparison without a real MT5 terminal."""

from __future__ import annotations

import json
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from tests.fixtures import xauusd_specification
from trading_app.config import HistoryOffsetMode, Settings
from trading_app.data_storage.bar_history import (
    prepare_dataset_request,
    summarize_bar_chunk,
    write_bar_chunk,
)
from trading_app.mt5_gateway.fake import FakeMT5Gateway
from trading_app.research.native_bar_comparison import compare_native_bars_to_m1
from trading_app.schemas import CanonicalSymbol, MarketBar
from trading_app.services.mt5_native_bar_audit import run_native_bar_audit

START = datetime(2025, 6, 23, tzinfo=UTC)


class NativeBarComparisonTests(TestCase):
    def test_reports_native_boundaries_source_counts_and_ohlc_match(self) -> None:
        m1 = [_m1(index) for index in range(240)]
        native = _aggregate(m1, "H4")

        result = compare_native_bars_to_m1(
            m1_bars=m1,
            native_bars=[native],
            timeframe="H4",
            requested_start=START,
            requested_end=START + timedelta(hours=4),
        )

        self.assertEqual(result.state, "OK")
        self.assertEqual(result.native_start_times_utc, ("00:00",))
        self.assertEqual(result.minimum_source_m1_count, 240)
        self.assertEqual(result.matching_ohlc_count, 1)

    def test_marks_changed_native_ohlc_for_review(self) -> None:
        m1 = [_m1(index) for index in range(240)]
        native = _aggregate(m1, "H4")
        changed = MarketBar(
            canonical_symbol=native.canonical_symbol,
            broker_symbol=native.broker_symbol,
            timeframe=native.timeframe,
            start_time=native.start_time,
            retrieved_at=native.retrieved_at,
            open=native.open,
            high=native.high + Decimal("1"),
            low=native.low,
            close=native.close,
            tick_volume=native.tick_volume,
            spread_points=native.spread_points,
            real_volume=native.real_volume,
        )

        result = compare_native_bars_to_m1(
            m1_bars=m1,
            native_bars=[changed],
            timeframe="H4",
            requested_start=START,
            requested_end=START + timedelta(hours=4),
        )

        self.assertEqual(result.state, "REVIEW")
        self.assertEqual(result.matching_ohlc_count, 0)


class NativeBarAuditServiceTests(TestCase):
    def test_writes_immutable_read_only_report_using_fake_mt5(self) -> None:
        with TemporaryDirectory() as name:
            data_dir = Path(name)
            settings = Settings(
                broker_name="ICMarkets",
                broker_server="ICMarkets-Demo",
                data_dir=data_dir,
                allow_real_mt5=True,
                mt5_history_time_offset_hours=3,
                mt5_history_offset_mode=HistoryOffsetMode.ICMARKETS_US_DST,
            )
            m1 = [_m1(index) for index in range(1440)]
            source = _write_source(data_dir, m1)
            h4 = [_aggregate(m1[index:index + 240], "H4") for index in range(0, 1440, 240)]
            d1 = [_aggregate(m1, "D1")]
            gateway = FakeMT5Gateway(
                specifications={"XAUUSD": xauusd_specification()},
                ticks={"XAUUSD": []},
                bars={
                    ("XAUUSD", "H4"): h4,
                    ("XAUUSD", "D1"): d1,
                },
            )

            output = run_native_bar_audit(
                settings,
                source_dataset=source,
                start_date=date(2025, 6, 23),
                end_date=date(2025, 6, 23),
                audit_id="fake-native-audit-01",
                gateway=gateway,
            )
            payload = json.loads(output.read_text(encoding="utf-8"))

            self.assertEqual([row["state"] for row in payload["comparisons"]], ["OK", "OK"])
            self.assertFalse(payload["orders_enabled"])
            self.assertFalse(payload["ml_training_performed"])
            with self.assertRaises(FileExistsError):
                run_native_bar_audit(
                    settings,
                    source_dataset=source,
                    start_date=date(2025, 6, 23),
                    end_date=date(2025, 6, 23),
                    audit_id="fake-native-audit-01",
                    gateway=gateway,
                )


def _m1(offset: int) -> MarketBar:
    value = Decimal("2300") + Decimal(offset) / Decimal("100")
    return MarketBar(
        canonical_symbol=CanonicalSymbol.XAUUSD,
        broker_symbol="XAUUSD",
        timeframe="M1",
        start_time=START + timedelta(minutes=offset),
        retrieved_at=START + timedelta(days=2),
        open=value,
        high=value + Decimal("0.20"),
        low=value - Decimal("0.10"),
        close=value + Decimal("0.05"),
        tick_volume=10,
        spread_points=10,
        real_volume=Decimal("0"),
    )


def _aggregate(rows: list[MarketBar], timeframe: str) -> MarketBar:
    return MarketBar(
        canonical_symbol=CanonicalSymbol.XAUUSD,
        broker_symbol="XAUUSD",
        timeframe=timeframe,
        start_time=rows[0].start_time,
        retrieved_at=rows[-1].retrieved_at,
        open=rows[0].open,
        high=max(row.high for row in rows),
        low=min(row.low for row in rows),
        close=rows[-1].close,
        tick_volume=sum(row.tick_volume for row in rows),
        spread_points=max(row.spread_points for row in rows),
        real_volume=Decimal("0"),
    )


def _write_source(data_dir: Path, bars: list[MarketBar]) -> Path:
    dataset_id = "fake-m1-source"
    request = {
        "source": "mt5_bar_history",
        "broker_name": "ICMarkets",
        "broker_server": "ICMarkets-Demo",
        "account_type": "demo",
        "canonical_symbol": "XAUUSD",
        "broker_symbol": "XAUUSD",
        "timeframe": "M1",
        "requested_start": START,
        "requested_end": START + timedelta(days=1),
        "chunk_days": 1,
        "history_time_offset_hours": 3,
        "history_time_offset_mode": "ICMARKETS_US_DST",
    }
    root = prepare_dataset_request(data_dir=data_dir, dataset_id=dataset_id, request=request)
    write_bar_chunk(
        dataset_root=root,
        dataset_id=dataset_id,
        chunk_id="20250623-20250624-m1",
        broker_name="ICMarkets",
        broker_server="ICMarkets-Demo",
        account_type="demo",
        bars=bars,
        quality=summarize_bar_chunk(
            bars,
            requested_start=START,
            requested_end=START + timedelta(days=1),
        ),
        requested_start=START,
        requested_end=START + timedelta(days=1),
        history_time_offset_hours=3,
        history_time_offset_mode="ICMARKETS_US_DST",
        specification=xauusd_specification(),
    )
    return root

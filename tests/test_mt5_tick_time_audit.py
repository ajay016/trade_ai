"""Tests for empirical MT5 tick timestamp normalization selection."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from tests.fixtures import xauusd_specification
from trading_app.config import BrokerPricingType, HistoryOffsetMode, Settings
from trading_app.schemas import CanonicalSymbol, HistoricalMarketTick, MarketBar
from trading_app.services.mt5_tick_time_audit import (
    TickTimeRule,
    _content_hash,
    audit_tick_time_normalization,
)


class _AuditGateway:
    def __init__(self, *, matching: bool) -> None:
        self.matching = matching

    def get_symbol_specification(self, _symbol: str):
        return xauusd_specification()

    def get_bars_range(self, symbol: str, timeframe: str, start: datetime, end: datetime):
        self.assert_m1 = timeframe
        return [_bar(symbol, start + timedelta(minutes=index)) for index in range(15)]

    def get_ticks_range(self, symbol: str, start: datetime, end: datetime):
        rows: list[HistoricalMarketTick] = []
        for index in range(15):
            minute = start + timedelta(minutes=index)
            base = Decimal("100") + Decimal(index) if self.matching else Decimal("200")
            for second, bid in (
                (1, base),
                (15, base + Decimal("0.03")),
                (30, base - Decimal("0.02")),
                (59, base + Decimal("0.01")),
            ):
                rows.append(
                    HistoricalMarketTick(
                        canonical_symbol=CanonicalSymbol.XAUUSD,
                        broker_symbol=symbol,
                        event_time=minute + timedelta(seconds=second),
                        retrieved_at=end + timedelta(hours=1),
                        bid=bid,
                        ask=bid + Decimal("0.10"),
                        flags=6,
                    )
                )
        return rows

    def get_latest_tick(self, _symbol: str):
        raise AssertionError("audit must not request latest ticks")


class TickTimeAuditTests(TestCase):
    def test_selects_native_utc_from_m1_ohlc_and_never_collects_bulk_ticks(self) -> None:
        with TemporaryDirectory() as name:
            root = Path(name)
            settings = _settings(root)
            probe = _write_probe(root)

            report_path = audit_tick_time_normalization(
                settings,
                probe_report=probe,
                audit_id="tick-time-audit-01",
                broker_offset_gateway=_AuditGateway(matching=False),
                native_utc_gateway=_AuditGateway(matching=True),
            )
            report = json.loads(report_path.read_text(encoding="utf-8"))

            self.assertEqual(
                report["summary"]["selected_tick_time_rule"],
                TickTimeRule.NATIVE_UTC.value,
            )
            self.assertEqual(report["summary"]["native_utc_match_rate"], 1.0)
            self.assertEqual(report["summary"]["broker_offset_match_rate"], 0.0)
            self.assertTrue(report["summary"]["safe_for_bulk_collection"])
            self.assertFalse(report["bulk_collection_performed"])
            self.assertFalse(report["orders_enabled"])
            with self.assertRaises(FileExistsError):
                audit_tick_time_normalization(
                    settings,
                    probe_report=probe,
                    audit_id="tick-time-audit-01",
                    broker_offset_gateway=_AuditGateway(matching=False),
                    native_utc_gateway=_AuditGateway(matching=True),
                )


def _bar(symbol: str, start: datetime) -> MarketBar:
    index = int((start.minute + start.hour * 60) % 60)
    base = Decimal("100") + Decimal(index)
    return MarketBar(
        canonical_symbol=CanonicalSymbol.XAUUSD,
        broker_symbol=symbol,
        timeframe="M1",
        start_time=start,
        retrieved_at=start + timedelta(days=1),
        open=base,
        high=base + Decimal("0.03"),
        low=base - Decimal("0.02"),
        close=base + Decimal("0.01"),
        tick_volume=4,
        spread_points=10,
        real_volume=Decimal("0"),
    )


def _write_probe(root: Path) -> Path:
    starts = (
        datetime(2026, 4, 6, 12, 0, tzinfo=UTC),
        datetime(2026, 5, 5, 12, 0, tzinfo=UTC),
    )
    payload = {
        "schema_version": 1,
        "source": "mt5_read_only_tick_history_probe",
        "broker_name": "ICMarkets",
        "broker_server": "ICMarkets-Demo",
        "broker_symbol": "XAUUSD",
        "broker_pricing_type": "STANDARD",
        "chunks_detail": [
            {
                "windows": [
                    {
                        "start": start.isoformat(),
                        "end": (start + timedelta(minutes=15)).isoformat(),
                        "status": "AVAILABLE",
                    }
                ]
            }
            for start in starts
        ],
    }
    payload["content_sha256"] = _content_hash(payload)
    path = root / "probe.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    return path


def _settings(root: Path) -> Settings:
    return Settings(
        broker_name="ICMarkets",
        broker_server="ICMarkets-Demo",
        broker_symbol="XAUUSD",
        broker_pricing_type=BrokerPricingType.STANDARD,
        data_dir=root,
        mt5_history_time_offset_hours=3,
        mt5_history_offset_mode=HistoryOffsetMode.ICMARKETS_US_DST,
    )

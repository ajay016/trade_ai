"""Tests for past-only prospective multi-timeframe context preparation."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from tests.test_mt5_tick_history_collect import _settings
from trading_app.data_storage.tick_history import (
    prepare_tick_dataset,
    summarize_ticks,
    write_tick_chunk,
)
from trading_app.data_storage.prospective_candidate_readiness import (
    write_prospective_candidate_readiness,
)
from trading_app.schemas import CanonicalSymbol, HistoricalMarketTick
from trading_app.services.prospective_multitimeframe_context import (
    _aggregate_prospective_m1,
    _prospective_rows,
    _validate_protocol_pair,
)

START = datetime(2026, 7, 6, 12, tzinfo=UTC)


class ProspectiveMultiTimeframeContextTests(TestCase):
    def test_aggregates_bid_ticks_into_completed_past_only_m1_bars(self) -> None:
        with TemporaryDirectory() as name:
            root = Path(name)
            ticks = [
                _tick(START + timedelta(seconds=1), "100.00", "100.02"),
                _tick(START + timedelta(seconds=20), "100.05", "100.08"),
                _tick(START + timedelta(minutes=1, seconds=1), "99.90", "99.91"),
            ]
            dataset = prepare_tick_dataset(
                root=root, dataset_id="prospective-01",
                request={"source": "test", "orders_enabled": False},
            )
            manifest = write_tick_chunk(
                dataset_root=dataset, chunk_id="2026-07-06", ticks=ticks,
                quality=summarize_ticks(ticks), requested_start=START,
                requested_end=START + timedelta(days=1),
            )

            bars = list(_aggregate_prospective_m1(
                [manifest], holdout_start=START, point=Decimal("0.01")
            ))

            self.assertEqual(len(bars), 2)
            self.assertEqual(bars[0].open, Decimal("100.00"))
            self.assertEqual(bars[0].high, Decimal("100.05"))
            self.assertEqual(bars[0].low, Decimal("100.00"))
            self.assertEqual(bars[0].close, Decimal("100.05"))
            self.assertEqual(bars[0].tick_volume, 2)
            self.assertEqual(bars[0].spread_points, 3)
            self.assertEqual(bars[1].open, Decimal("99.90"))

    def test_filters_checkpoints_before_prospective_boundary(self) -> None:
        rows = [
            {"checkpoint_time": (START - timedelta(minutes=1)).isoformat()},
            {"checkpoint_time": START.isoformat()},
            {"checkpoint_time": (START + timedelta(minutes=1)).isoformat()},
        ]
        selected = list(_prospective_rows(rows, start=START))
        self.assertEqual(len(selected), 2)
        self.assertEqual(selected[0]["checkpoint_time"], START.isoformat())

    def test_requires_matching_frozen_schema2_candidate(self) -> None:
        with TemporaryDirectory() as name:
            settings = _settings(Path(name))
            multifidelity = {
                "broker_name": "ICMarkets", "broker_server": "ICMarkets-Demo",
                "broker_symbol": "XAUUSD", "account_pricing_type": "STANDARD",
            }
            candidate = {
                "schema_version": 2, "broker_name": "ICMarkets",
                "broker_server": "ICMarkets-Demo", "broker_symbol": "XAUUSD",
                "account_pricing_type": "ICMARKETS_STANDARD",
                "holdout_file_opened": False, "orders_enabled": False,
            }
            _validate_protocol_pair(settings, multifidelity, candidate)
            candidate["schema_version"] = 1
            with self.assertRaisesRegex(ValueError, "schema-2"):
                _validate_protocol_pair(settings, multifidelity, candidate)

    def test_combined_readiness_writer_is_safe_and_immutable(self) -> None:
        with TemporaryDirectory() as name:
            root = Path(name)
            flags = {
                "future_outcomes_opened": False,
                "pnl_calculated": False,
                "ml_training_performed": False,
                "orders_enabled": False,
            }
            manifest = write_prospective_candidate_readiness(
                output_root=root, audit_id="progress-01",
                request={"source": "test", **flags},
                report={"combined_safe_windows": 64, **flags},
            )
            self.assertTrue(manifest.is_file())
            with self.assertRaises(FileExistsError):
                write_prospective_candidate_readiness(
                    output_root=root, audit_id="progress-01",
                    request={"source": "test", **flags}, report=flags,
                )
            with self.assertRaisesRegex(ValueError, "future_outcomes"):
                write_prospective_candidate_readiness(
                    output_root=root, audit_id="unsafe-01",
                    request={**flags, "future_outcomes_opened": True},
                    report=flags,
                )


def _tick(timestamp: datetime, bid: str, ask: str) -> HistoricalMarketTick:
    return HistoricalMarketTick(
        canonical_symbol=CanonicalSymbol.XAUUSD,
        broker_symbol="XAUUSD",
        event_time=timestamp,
        retrieved_at=timestamp + timedelta(days=1),
        bid=Decimal(bid),
        ask=Decimal(ask),
    )

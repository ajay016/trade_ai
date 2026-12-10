"""Tests for no-price/no-outcome quote-gap feasibility logic."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from trading_app.data_storage.multitimeframe_gap_feasibility import (
    write_gap_feasibility,
)
from trading_app.data_storage.tick_history import (
    prepare_tick_dataset,
    summarize_ticks,
    write_tick_chunk,
)
from trading_app.schemas import CanonicalSymbol, HistoricalMarketTick
from trading_app.services.multitimeframe_candidate_readiness import CoverageWindow
from trading_app.services.multitimeframe_quote_gap_audit import (
    _scan_gap_events,
    classify_gap,
)


class MultiTimeframeQuoteGapAuditTests(TestCase):
    def test_classifies_rollover_weekend_quiet_and_unexplained(self) -> None:
        rollover_start = datetime(2026, 4, 20, 20, 59, 59, tzinfo=UTC)
        self.assertEqual(
            classify_gap(rollover_start, datetime(2026, 4, 20, 22, 1, tzinfo=UTC)),
            "SCHEDULED_ROLLOVER",
        )
        friday = datetime(2026, 4, 24, 20, 59, tzinfo=UTC)
        self.assertEqual(
            classify_gap(friday, datetime(2026, 4, 26, 22, 1, tzinfo=UTC)),
            "WEEKEND_CLOSURE",
        )
        start = datetime(2026, 4, 20, 12, 0, tzinfo=UTC)
        self.assertEqual(classify_gap(start, start + timedelta(seconds=8)), "INTRADAY_QUIET")
        self.assertEqual(classify_gap(start, start + timedelta(seconds=120)), "UNEXPLAINED_OUTAGE")

    def test_scans_only_timestamps_and_compares_fixed_thresholds(self) -> None:
        with TemporaryDirectory() as name:
            root = Path(name)
            start = datetime(2026, 4, 20, 12, 0, tzinfo=UTC)
            ticks = [_tick(start + timedelta(seconds=value)) for value in (0, 1, 7, 20)]
            dataset = prepare_tick_dataset(
                root=root, dataset_id="ticks-01",
                request={"requested_start": start, "requested_end": start + timedelta(minutes=1)},
            )
            write_tick_chunk(
                dataset_root=dataset, chunk_id="chunk-01", ticks=ticks,
                quality=summarize_ticks(ticks), requested_start=start,
                requested_end=start + timedelta(minutes=1),
            )
            scan = _scan_gap_events(
                dataset,
                windows=[CoverageWindow(start, start, start + timedelta(seconds=20), "ALL_ALIGNED_LONG", "LONDON_NEW_YORK_OVERLAP")],
            )
            self.assertEqual(scan["window_safety_by_threshold_seconds"]["5"]["all_gaps"], 0)
            self.assertEqual(scan["window_safety_by_threshold_seconds"]["30"]["all_gaps"], 1)
            self.assertEqual(scan["gap_class_counts"]["AT_OR_BELOW_FROZEN_THRESHOLD"], 1)
            self.assertEqual(scan["gap_class_counts"]["INTRADAY_QUIET"], 2)
            self.assertEqual(scan["missing_coverage_windows"], 0)

    def test_writer_rejects_outcome_or_price_access_and_duplicate_ids(self) -> None:
        with TemporaryDirectory() as name:
            root = Path(name)
            safe = {
                "price_values_used": False, "outcome_files_opened": False,
                "holdout_file_opened": False, "prospective_outcomes_opened": False,
                "ml_training_performed": False, "orders_enabled": False,
            }
            manifest = write_gap_feasibility(
                output_root=root, audit_id="gap-01", request=safe, report=safe
            )
            self.assertTrue(manifest.is_file())
            with self.assertRaises(FileExistsError):
                write_gap_feasibility(
                    output_root=root, audit_id="gap-01", request=safe, report=safe
                )
            unsafe = {**safe, "price_values_used": True}
            with self.assertRaisesRegex(ValueError, "unsafe"):
                write_gap_feasibility(
                    output_root=root, audit_id="gap-02", request=unsafe, report=safe
                )


def _tick(timestamp: datetime) -> HistoricalMarketTick:
    return HistoricalMarketTick(
        canonical_symbol=CanonicalSymbol.XAUUSD, broker_symbol="XAUUSD",
        event_time=timestamp, retrieved_at=timestamp + timedelta(days=1),
        bid=Decimal("100"), ask=Decimal("100.02"),
    )

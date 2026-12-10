"""Tests for leakage-safe paired hybrid feature construction and storage."""

from __future__ import annotations

import json
import hashlib
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from trading_app.data_storage.hybrid_features import (
    load_paired_hybrid_feature_dataset,
    write_paired_hybrid_feature_dataset,
)
from trading_app.macro_data.schemas import AvailabilityBasis, MacroObservation
from trading_app.research.hybrid_features import (
    ContextBar,
    HybridFeatureStats,
    MACRO_SERIES,
    MARKET_SYMBOLS,
    MARKET_TIMEFRAMES_MINUTES,
    build_macro_states,
    build_market_series,
    generate_paired_hybrid_rows,
    hybrid_context_feature_names,
)
from trading_app.services.hybrid_feature_dataset import _validate_bindings


class PairedHybridFeatureTests(TestCase):
    def test_uses_only_completed_bars_and_available_macro_versions(self) -> None:
        checkpoint = datetime(2026, 1, 10, 1, 5, tzinfo=UTC)
        streams = {}
        for symbol in MARKET_SYMBOLS:
            for timeframe in MARKET_TIMEFRAMES_MINUTES:
                streams[(symbol, timeframe)] = [
                    _bar(symbol, timeframe, datetime(2026, 1, 10, 0, 0, tzinfo=UTC), 100),
                    # This bar starts at the checkpoint and is not complete yet.
                    _bar(symbol, timeframe, checkpoint, 200),
                ]
        observations = _macro_observations(checkpoint)
        stats = HybridFeatureStats()
        rows = list(
            generate_paired_hybrid_rows(
                base_rows=[
                    {
                        "checkpoint_time": checkpoint.isoformat(),
                        "quality_state": "OK",
                        "missing_feature_reasons": {},
                        "features": {"xau_feature": 7.0},
                    }
                ],
                market_series=build_market_series(streams),
                macro_states=build_macro_states(observations),
                development_start=checkpoint - timedelta(days=1),
                development_end_exclusive=checkpoint + timedelta(days=1),
                stats=stats,
            )
        )

        self.assertEqual(len(rows), 1)
        row = rows[0]
        self.assertEqual(row["control_features"], {"xau_feature": 7.0})
        self.assertEqual(
            row["context_provenance"]["market"]["XAGUSD:M5"]["bar_start_time"],
            "2026-01-10T00:00:00+00:00",
        )
        # The revision is available after the checkpoint, so the initial value wins.
        self.assertEqual(row["hybrid_context_features"]["dgs10_level"], 4.0)
        self.assertEqual(
            row["context_provenance"]["macro"]["DGS10"]["revision_identity"],
            "DGS10-initial",
        )
        self.assertEqual(tuple(row["hybrid_context_features"]), hybrid_context_feature_names())
        self.assertEqual(stats.counts["rows_written"], 1)

    def test_stale_values_become_null_but_keep_age_and_flags(self) -> None:
        checkpoint = datetime(2026, 1, 20, 12, 0, tzinfo=UTC)
        old_start = checkpoint - timedelta(hours=5)
        streams = {
            (symbol, timeframe): [_bar(symbol, timeframe, old_start, 100)]
            for symbol in MARKET_SYMBOLS
            for timeframe in MARKET_TIMEFRAMES_MINUTES
        }
        observations = [
            _observation(
                series_id,
                value=4.0,
                available_at=checkpoint - timedelta(days=9),
                identity=f"{series_id}-old",
            )
            for series_id in MACRO_SERIES
        ]
        stats = HybridFeatureStats()
        row = next(
            generate_paired_hybrid_rows(
                base_rows=[
                    {"checkpoint_time": checkpoint.isoformat(), "features": {"a": 1}}
                ],
                market_series=build_market_series(streams),
                macro_states=build_macro_states(observations),
                development_start=checkpoint - timedelta(days=1),
                development_end_exclusive=checkpoint + timedelta(days=1),
                stats=stats,
            )
        )

        context = row["hybrid_context_features"]
        self.assertEqual(context["xagusd_m5_stale"], 1)
        self.assertIsNone(context["xagusd_m5_return"])
        self.assertGreater(context["xagusd_m5_age_minutes"], 15)
        self.assertEqual(context["dtwexbgs_available"], 1)
        self.assertEqual(context["dtwexbgs_stale"], 1)
        self.assertIsNone(context["dtwexbgs_level"])
        self.assertGreater(context["dtwexbgs_age_days"], 8)

    def test_recent_revision_does_not_refresh_old_observation(self) -> None:
        checkpoint = datetime(2026, 1, 20, 12, 0, tzinfo=UTC)
        streams = {
            (symbol, timeframe): []
            for symbol in MARKET_SYMBOLS
            for timeframe in MARKET_TIMEFRAMES_MINUTES
        }
        observations = [
            _observation(
                series_id,
                value=4.0,
                available_at=checkpoint - timedelta(hours=1),
                observation_date=(
                    checkpoint.date() - timedelta(days=12)
                    if series_id == "DTWEXBGS"
                    else checkpoint.date() - timedelta(days=1)
                ),
                identity=f"{series_id}-recently-revised",
            )
            for series_id in MACRO_SERIES
        ]
        row = next(
            generate_paired_hybrid_rows(
                base_rows=[
                    {"checkpoint_time": checkpoint.isoformat(), "features": {"a": 1}}
                ],
                market_series=build_market_series(streams),
                macro_states=build_macro_states(observations),
                development_start=checkpoint - timedelta(days=1),
                development_end_exclusive=checkpoint + timedelta(days=1),
                stats=HybridFeatureStats(),
            )
        )

        context = row["hybrid_context_features"]
        self.assertEqual(context["dtwexbgs_stale"], 1)
        self.assertEqual(context["dtwexbgs_age_days"], 12.0)
        self.assertIsNone(context["dtwexbgs_level"])
        self.assertEqual(context["dgs10_stale"], 0)

    def test_rejects_non_chronological_base_rows(self) -> None:
        checkpoint = datetime(2026, 1, 10, 1, 5, tzinfo=UTC)
        streams = {
            (symbol, timeframe): []
            for symbol in MARKET_SYMBOLS
            for timeframe in MARKET_TIMEFRAMES_MINUTES
        }
        base = {"checkpoint_time": checkpoint.isoformat(), "features": {"a": 1}}
        with self.assertRaisesRegex(ValueError, "not strictly chronological"):
            list(
                generate_paired_hybrid_rows(
                    base_rows=[base, base],
                    market_series=build_market_series(streams),
                    macro_states=build_macro_states(_macro_observations(checkpoint)),
                    development_start=checkpoint - timedelta(days=1),
                    development_end_exclusive=checkpoint + timedelta(days=1),
                    stats=HybridFeatureStats(),
                )
            )


class PairedHybridStorageTests(TestCase):
    def test_writes_immutable_hash_bound_artifact_and_detects_tampering(self) -> None:
        with TemporaryDirectory() as name:
            root = Path(name)
            context_names = hybrid_context_feature_names()
            stats = HybridFeatureStats()
            stats.counts["rows_written"] = 1
            stats.trading_dates.update(date(2025, 1, 1) + timedelta(days=i) for i in range(252))
            row = {
                "checkpoint_time": "2026-01-10T01:05:00+00:00",
                "control_features": {"a": 1.0},
                "hybrid_context_features": {name: None for name in context_names},
            }
            manifest_path = write_paired_hybrid_feature_dataset(
                output_root=root,
                dataset_id="paired-01",
                request={"source": "test", "orders_enabled": False},
                rows=[row],
                control_feature_names=("a",),
                context_feature_names=context_names,
                stats=stats,
            )
            manifest = load_paired_hybrid_feature_dataset(manifest_path)

            self.assertEqual(
                manifest["status"],
                "PAIRED_FEATURE_QUALITY_PASSED_ABLATION_LOCK_ALLOWED",
            )
            self.assertTrue(manifest["paired_control_treatment_same_checkpoints"])
            self.assertFalse(manifest["ml_training_performed"])
            (manifest_path.parent / "quality_report.json").write_text(
                "{}\n", encoding="utf-8"
            )
            with self.assertRaisesRegex(ValueError, "quality hash mismatch"):
                load_paired_hybrid_feature_dataset(manifest_path)

    def test_legacy_base_manifest_uses_hash_bound_request_safety_flags(self) -> None:
        with TemporaryDirectory() as name:
            root = Path(name)
            context = root / "context"
            fred = root / "fred"
            macro = root / "macro"
            for directory in (context, fred, macro):
                directory.mkdir()
                (directory / "manifest.json").write_text("{}\n", encoding="utf-8")
            macro_hash = _sha256(macro / "manifest.json")
            protocol = {
                "evidence": {
                    "artifact_hashes": {
                        "mt5_quality_manifest_sha256": _sha256(
                            context / "manifest.json"
                        ),
                        "fred_v1_audit_manifest_sha256": _sha256(
                            fred / "manifest.json"
                        ),
                    }
                }
            }
            arguments = {
                "protocol": protocol,
                "context_quality": context,
                "context_report": {
                    "status": "MT5_QUALITY_GATE_PASSED_FRED_ASOF_AUDIT_REQUIRED"
                },
                "fred_asof_audit": fred,
                "fred_report": {
                    "status": "FRED_ASOF_QUALITY_GATE_FAILED_STOP_BEFORE_FEATURE_JOIN",
                    "fred_snapshot_manifest_sha256": macro_hash,
                    "fred_snapshot_collection_id": "macro-01",
                },
                "macro_snapshot": macro,
                "macro_manifest": {
                    "collection_id": "macro-01",
                    "ml_training_performed": False,
                    "orders_enabled": False,
                },
                # This legacy manifest intentionally has no capability flags.
                "base_manifest": {"source": "xauusd_m1_checkpoint_features"},
                "base_request": {
                    "ml_training_performed": False,
                    "orders_enabled": False,
                },
            }
            _validate_bindings(**arguments)
            arguments["base_request"] = {
                "ml_training_performed": True,
                "orders_enabled": False,
            }
            with self.assertRaisesRegex(ValueError, "performed ML training"):
                _validate_bindings(**arguments)


def _bar(
    symbol: str, timeframe: str, start: datetime, close: float
) -> ContextBar:
    return ContextBar(
        symbol=symbol,
        timeframe=timeframe,
        start_time=start,
        open=close - 1,
        high=close + 1,
        low=close - 2,
        close=close,
        tick_volume=10,
        spread_points=2,
    )


def _macro_observations(checkpoint: datetime) -> list[MacroObservation]:
    rows = [
        _observation(
            series_id,
            value=4.0,
            available_at=checkpoint - timedelta(days=1),
            identity=f"{series_id}-initial",
        )
        for series_id in MACRO_SERIES
    ]
    rows.append(
        _observation(
            "DGS10",
            value=99.0,
            available_at=checkpoint + timedelta(minutes=1),
            identity="DGS10-future-revision",
        )
    )
    return rows


def _observation(
    series_id: str,
    *,
    value: float,
    available_at: datetime,
    identity: str,
    observation_date: date | None = None,
) -> MacroObservation:
    return MacroObservation(
        series_id=series_id,
        observation_date=observation_date or available_at.date() - timedelta(days=1),
        value=value,
        retrieved_at=datetime(2026, 8, 1, tzinfo=UTC),
        available_at=available_at,
        availability_basis=AvailabilityBasis.FRED_REALTIME_DATE_NEXT_DAY,
        revision_identity=identity,
        source_url="https://example.invalid",
        vintage_date=available_at.date() - timedelta(days=1),
    )


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()

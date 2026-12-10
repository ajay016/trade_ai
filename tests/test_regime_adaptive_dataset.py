"""Tests for the no-training regime-adaptive dataset adapter."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from trading_app.data_storage.regime_adaptive_datasets import (
    load_regime_adaptive_dataset,
    write_regime_adaptive_dataset,
)
from trading_app.event_data.schemas import MacroRelease, MacroReleaseState
from trading_app.research.regime_adaptive_dataset import (
    ScheduleSnapshot,
    annotate_snapshots,
    assign_fold_role,
    build_fold_references,
    event_context_at,
)

FOLD = {
    "fold": "fold_1",
    "fit": ["2026-04-06T02:00:00+00:00", "2026-05-01T00:00:00+00:00"],
    "calibration": ["2026-05-01T00:00:00+00:00", "2026-05-16T00:00:00+00:00"],
    "validation": ["2026-05-16T00:00:00+00:00", "2026-06-01T00:00:00+00:00"],
}
FLAGS = {
    "development_outcomes_opened": False,
    "test_opened": False,
    "holdout_opened": False,
    "prospective_outcomes_opened": False,
    "ml_training_performed": False,
    "model_selected": False,
    "pnl_calculated": False,
    "shadow_mode_activated": False,
    "mt5_connected": False,
    "orders_enabled": False,
}


class RegimeAdaptiveDatasetTests(TestCase):
    def test_fold_assignment_purges_boundaries_and_excludes_partial_july(self) -> None:
        self.assertEqual(
            assign_fold_role(
                _time("2026-04-10T00:00:00+00:00"),
                horizon_minutes=60,
                fold=FOLD,
                purge_minutes=240,
            ),
            "FIT",
        )
        self.assertEqual(
            assign_fold_role(
                _time("2026-04-30T22:00:00+00:00"),
                horizon_minutes=60,
                fold=FOLD,
                purge_minutes=240,
            ),
            "PURGED",
        )
        self.assertEqual(
            assign_fold_role(
                _time("2026-07-01T00:00:00+00:00"),
                horizon_minutes=240,
                fold=FOLD,
                purge_minutes=240,
            ),
            "EXCLUDED",
        )

    def test_fit_only_reference_and_unknown_event_context_block_rows(self) -> None:
        snapshots = _fit_snapshots(180) + [_snapshot(_time("2026-05-02T12:00:00+00:00"), 999)]
        reference = build_fold_references(
            snapshots,
            fold=FOLD,
            horizon_minutes=60,
            purge_minutes=240,
            minimum_fit_checkpoints=10,
        )
        annotations = annotate_snapshots(
            snapshots,
            fold=FOLD,
            horizon_minutes=60,
            purge_minutes=240,
            reference=reference,
            schedules=(),
            drift_warning_threshold=0.10,
            drift_block_threshold=0.25,
        )
        calibration = annotations[-1]
        self.assertEqual(calibration["role"], "CALIBRATION")
        self.assertEqual(
            calibration["eligibility_reason"],
            "NO_TRADE_EVENT_CONTEXT_UNKNOWN",
        )
        self.assertFalse(calibration["model_row_eligible"])
        self.assertGreater(reference["fit_unique_checkpoints"], 100)

    def test_event_context_needs_both_sources_known_at_checkpoint(self) -> None:
        at = _time("2026-05-02T12:00:00+00:00")
        bls = _schedule("BLS_OFFICIAL", "CPI", "SCHEDULE_ONLY")
        fed = _schedule(
            "FEDERAL_RESERVE_OFFICIAL",
            "FOMC_STATEMENT",
            "TENTATIVE_STANDARD_1400_ET",
        )
        self.assertEqual(event_context_at(at, (bls,))["coverage"], "UNKNOWN")
        context = event_context_at(at, (bls, fed))
        self.assertEqual(context["coverage"], "KNOWN")
        self.assertEqual(context["regime"], "NORMAL")

    def test_immutable_storage_hash_verifies_and_rejects_tampering(self) -> None:
        annotation = {
            "record_type": "REGIME_ADAPTIVE_CHECKPOINT_ANNOTATION",
            "feature_checkpoint_time": "2026-04-06T02:00:00+00:00",
        }
        with TemporaryDirectory() as name:
            root = Path(name)
            manifest = write_regime_adaptive_dataset(
                output_root=root,
                dataset_id="adapter-01",
                request={**FLAGS},
                annotations=[annotation],
                support_reference={"fit_only": True},
                quality_report={**FLAGS},
            )
            loaded = load_regime_adaptive_dataset(manifest)
            self.assertEqual(loaded["files"]["checkpoint_annotations"]["row_count"], 1)
            (manifest.parent / "quality_report.json").write_text("{}", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "hash mismatch"):
                load_regime_adaptive_dataset(manifest)


def _fit_snapshots(count: int) -> list[dict[str, object]]:
    start = _time("2026-04-07T00:00:00+00:00")
    return [_snapshot(start + timedelta(minutes=5 * index), index) for index in range(count)]


def _snapshot(timestamp: datetime, index: int) -> dict[str, object]:
    return {
        "record_type": "MODEL_FEATURE_SNAPSHOT",
        "feature_checkpoint_time": timestamp.isoformat(),
        "context_features": {
            "session_asia": 1.0,
            "session_london": 0.0,
            "session_new_york": 0.0,
            "h1_range_ticks": 100.0 + index,
            "h1_efficiency_ratio": 0.01 + (index % 20) / 100.0,
            "h1_avg_spread_points": 5.0 + (index % 3),
        },
        "microstructure_features": {
            "tick_intensity_per_minute_15m": 100.0 + (index % 10),
            "mid_realized_volatility_15m": 0.001 + (index % 5) / 10000.0,
        },
    }


def _schedule(source_id: str, family: str, unit: str) -> ScheduleSnapshot:
    received = _time("2026-05-01T00:00:00+00:00")
    release = MacroRelease(
        event_id=f"{source_id}-event",
        provider="OFFICIAL",
        source_id=source_id,
        source_message_id=f"{source_id}-message",
        event_name=family,
        event_family=family,
        country="US",
        unit=unit,
        period="2026-05",
        state=MacroReleaseState.SCHEDULED,
        scheduled_at=_time("2026-05-03T12:00:00+00:00"),
        schedule_observed_at=received,
        source_published_at=None,
        system_received_at=received,
        processed_at=received,
        actual_first_release=None,
        consensus_as_known=None,
        consensus_provider=None,
        consensus_observed_at=None,
        previous_as_known=None,
        revised_previous=None,
        official_change_from_previous=None,
        consensus_surprise_normalized=None,
        source_url="https://example.com/schedule",
        source_payload_sha256="a" * 64,
        revision_id="v1",
    )
    return ScheduleSnapshot(
        source_id=source_id,
        received_at=received,
        releases=(release,),
        path=f"data/{source_id}",
        manifest_sha256="b" * 64,
    )


def _time(value: str) -> datetime:
    return datetime.fromisoformat(value).astimezone(UTC)

"""Tests for weekly rolling metadata feasibility with sealed targets."""

from __future__ import annotations

import gzip
import hashlib
import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from trading_app.data_storage.rolling_walk_forward_metadata import (
    load_rolling_walk_forward_metadata,
    write_rolling_walk_forward_metadata,
)
from trading_app.research.rolling_walk_forward_metadata import (
    assign_weekly_role,
    build_weekly_metadata,
)
from trading_app.services.rolling_walk_forward_metadata import (
    run_rolling_walk_forward_metadata,
)

FLAGS = {
    "source_feature_values_opened": True,
    "source_event_coverage_opened": True,
    "source_target_values_opened": False,
    "source_outcome_tables_opened": False,
    "development_outcomes_opened": False,
    "test_opened": False,
    "holdout_opened": False,
    "prospective_outcomes_opened": False,
    "ml_training_performed": False,
    "model_selected": False,
    "risk_variant_selected": False,
    "target_approved_for_trading": False,
    "pnl_calculated": False,
    "shadow_mode_activated": False,
    "mt5_connected": False,
    "orders_enabled": False,
}


class RollingWalkForwardMetadataTests(TestCase):
    def test_role_assignment_applies_purge_embargo_and_horizon_end(self) -> None:
        fold = _fold()
        self.assertEqual(
            assign_weekly_role(
                datetime(2026, 1, 3, 0, 30, tzinfo=UTC),
                horizon_minutes=60,
                fold=fold,
                purge_minutes=60,
                embargo_minutes=60,
            ),
            ("PURGED", "EMBARGO_AFTER_FIT"),
        )
        self.assertEqual(
            assign_weekly_role(
                datetime(2026, 1, 3, 2, 0, tzinfo=UTC),
                horizon_minutes=60,
                fold=fold,
                purge_minutes=60,
                embargo_minutes=60,
            )[0],
            "CALIBRATION",
        )
        self.assertEqual(
            assign_weekly_role(
                datetime(2026, 1, 4, 23, 30, tzinfo=UTC),
                horizon_minutes=60,
                fold=fold,
                purge_minutes=60,
                embargo_minutes=60,
            ),
            ("PURGED", "TARGET_MUST_FINISH_BEFORE_VALIDATION_END"),
        )

    def test_stable_weekly_metadata_passes_reduced_fixture_gate(self) -> None:
        snapshots, coverage = _series(5 * 24 * 12)
        annotations, references, report = build_weekly_metadata(
            snapshots,
            coverage,
            chronology=_chronology(),
            information_and_support=_support(minimum_regime=100),
            drift_rules=_drift_rules(minimum_reference=500, minimum_current=100),
            forecast_contract={"horizons_minutes": [60]},
            metadata_gates=_gates(fit=500, calibration=100, validation=100),
            evidence_audit_id="events-01",
            evidence_manifest_sha256="a" * 64,
        )
        self.assertEqual(len(annotations), len(snapshots))
        self.assertTrue(references["fold_support_references"])
        self.assertTrue(report["metadata_gate_passed"])
        self.assertGreaterEqual(report["eligible_by_role"]["CALIBRATION"], 100)
        self.assertEqual(
            report["interpretation"]["status"],
            "WEEKLY_ROLLING_METADATA_GATE_PASSED_TARGET_PROTOCOL_MAY_BE_LOCKED",
        )

    def test_missing_event_checkpoint_is_rejected(self) -> None:
        snapshots, coverage = _series(5 * 24 * 12)
        with self.assertRaisesRegex(ValueError, "does not match feature checkpoints"):
            build_weekly_metadata(
                snapshots,
                coverage[:-1],
                chronology=_chronology(),
                information_and_support=_support(minimum_regime=100),
                drift_rules=_drift_rules(minimum_reference=500, minimum_current=100),
                forecast_contract={"horizons_minutes": [60]},
                metadata_gates=_gates(fit=500, calibration=100, validation=100),
                evidence_audit_id="events-01",
                evidence_manifest_sha256="a" * 64,
            )

    def test_storage_is_immutable_hash_verified_and_target_sealed(self) -> None:
        with TemporaryDirectory() as name:
            root = Path(name)
            annotation = {
                "source": "xauusd_weekly_rolling_metadata_annotation",
                "feature_checkpoint_time": "2026-01-01T00:00:00+00:00",
            }
            manifest = write_rolling_walk_forward_metadata(
                output_root=root,
                dataset_id="weekly-metadata-01",
                request={**FLAGS},
                annotations=[annotation],
                references={"source": "fixture"},
                report={**FLAGS},
            )
            loaded = load_rolling_walk_forward_metadata(manifest)
            self.assertTrue(loaded["source_feature_values_opened"])
            self.assertFalse(loaded["source_target_values_opened"])
            with self.assertRaises(FileExistsError):
                write_rolling_walk_forward_metadata(
                    output_root=root,
                    dataset_id="weekly-metadata-01",
                    request={**FLAGS},
                    annotations=[annotation],
                    references={"source": "fixture"},
                    report={**FLAGS},
                )
            (manifest.parent / "report.json").write_text("{}", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "report hash mismatch"):
                load_rolling_walk_forward_metadata(manifest)

    def test_service_opens_only_bound_feature_and_event_files(self) -> None:
        with TemporaryDirectory() as name:
            root = Path(name)
            snapshots, coverage = _series(5 * 24 * 12)
            source = root / "source"
            event = root / "event"
            closed = root / "closed"
            revised_root = root / "revised"
            protocol_root = root / "protocol"
            for folder in (source, event, closed, revised_root, protocol_root):
                folder.mkdir()
            feature_path = source / "features.jsonl.gz"
            coverage_path = event / "coverage.jsonl.gz"
            _write_gzip(feature_path, snapshots)
            _write_gzip(coverage_path, coverage)
            source_manifest = {
                "files": {
                    "feature_snapshots": {
                        "path": feature_path.name,
                        "sha256": _sha256(feature_path),
                        "row_count": len(snapshots),
                    }
                }
            }
            _write_json(source / "manifest.json", source_manifest)
            event_manifest = {
                "audit_id": "events-01",
                "files": {
                    "checkpoint_coverage": {
                        "path": coverage_path.name,
                        "sha256": _sha256(coverage_path),
                        "row_count": len(coverage),
                    }
                },
            }
            _write_json(event / "manifest.json", event_manifest)
            _write_json(closed / "manifest.json", {"source": "fixture"})
            _write_json(
                closed / "request.json",
                {
                    "revised_drift_protocol": str(revised_root),
                },
            )
            _write_json(protocol_root / "manifest.json", {"source": "fixture"})
            protocol = {
                "protocol_sha256": "1" * 64,
                "source_dataset": str(source),
                "source_manifest_sha256": _sha256(source / "manifest.json"),
                "source_feature_snapshots_sha256": _sha256(feature_path),
                "event_evidence": str(event),
                "event_evidence_manifest_sha256": _sha256(event / "manifest.json"),
                "event_coverage_sha256": _sha256(coverage_path),
                "closed_branch_adapter": str(closed),
                "closed_branch_manifest_sha256": _sha256(closed / "manifest.json"),
                "chronology": _chronology(),
                "information_and_support": _support(minimum_regime=100),
                "forecast_contract": {"horizons_minutes": [60]},
                "gates": {"metadata_before_target_join": _gates(fit=500, calibration=100, validation=100)},
            }
            revised = {
                "protocol_sha256": "2" * 64,
                "replacement_drift": _drift_rules(
                    minimum_reference=500,
                    minimum_current=100,
                ),
            }
            with (
                patch(
                    "trading_app.services.rolling_walk_forward_metadata.load_rolling_walk_forward_adaptation_protocol",
                    return_value=protocol,
                ),
                patch(
                    "trading_app.services.rolling_walk_forward_metadata.load_historical_event_schedule_evidence",
                    return_value=event_manifest,
                ),
                patch(
                    "trading_app.services.rolling_walk_forward_metadata.load_regime_adaptive_dataset",
                    return_value={"dataset_id": "closed"},
                ),
                patch(
                    "trading_app.services.rolling_walk_forward_metadata.load_revised_regime_drift_protocol",
                    return_value=revised,
                ),
            ):
                manifest = run_rolling_walk_forward_metadata(
                    protocol_path=protocol_root,
                    dataset_id="weekly-metadata-01",
                    output_root=root / "output",
                )
            loaded = load_rolling_walk_forward_metadata(manifest)
            report = json.loads((manifest.parent / "report.json").read_text())
            self.assertTrue(report["metadata_gate_passed"])
            self.assertFalse(loaded["source_target_values_opened"])
            self.assertFalse(loaded["ml_training_performed"])
            self.assertFalse(loaded["orders_enabled"])


def _fold() -> dict[str, object]:
    return {
        "fold": "weekly_fold_1",
        "fit": ["2026-01-01T00:00:00+00:00", "2026-01-03T00:00:00+00:00"],
        "calibration": ["2026-01-03T00:00:00+00:00", "2026-01-04T00:00:00+00:00"],
        "validation": ["2026-01-04T00:00:00+00:00", "2026-01-05T00:00:00+00:00"],
    }


def _chronology() -> dict[str, object]:
    return {
        "folds": [_fold()],
        "purge_minutes_before_calibration_and_validation": 0,
        "embargo_minutes_after_calibration_and_validation_boundaries": 0,
    }


def _support(*, minimum_regime: int) -> dict[str, object]:
    return {
        "minimum_unique_fit_checkpoints_per_regime": minimum_regime,
        "drift_method": "SESSION_LEVEL_TRAILING_168H_FIT_QUINTILE_PSI_V1",
    }


def _gates(*, fit: int, calibration: int, validation: int) -> dict[str, object]:
    return {
        "minimum_eligible_fit_rows_per_fold_horizon": fit,
        "minimum_eligible_calibration_rows_per_fold_horizon": calibration,
        "minimum_eligible_validation_rows_per_fold_horizon": validation,
    }


def _drift_rules(*, minimum_reference: int, minimum_current: int) -> dict[str, object]:
    return {
        "method_id": "SESSION_LEVEL_TRAILING_168H_FIT_QUINTILE_PSI_V1",
        "features": [
            "h1_range_ticks", "h1_efficiency_ratio", "h1_avg_spread_points",
            "tick_intensity_per_minute_15m", "mid_realized_volatility_15m",
        ],
        "session_buckets": ["ASIA", "LONDON", "LONDON_NEW_YORK_OVERLAP", "NEW_YORK", "OTHER"],
        "minimum_reference_observations_per_session": minimum_reference,
        "minimum_current_observations": minimum_current,
        "maximum_current_age_hours": 168,
        "smoothing": {"pseudocount_per_bin": 0.5},
        "warning_threshold": 0.10,
        "block_threshold": 0.25,
    }


def _series(count: int) -> tuple[list[dict[str, object]], list[dict[str, object]]]:
    start = datetime(2026, 1, 1, tzinfo=UTC)
    snapshots = []
    coverage = []
    for index in range(count):
        timestamp = start + timedelta(minutes=5 * index)
        value = float(index % 12)
        snapshots.append(
            {
                "record_type": "MODEL_FEATURE_SNAPSHOT",
                "feature_checkpoint_time": timestamp.isoformat(),
                "context_features": {
                    "session_asia": 0.0,
                    "session_london": 1.0,
                    "session_new_york": 0.0,
                    "h1_range_ticks": 100.0 + value,
                    "h1_efficiency_ratio": 0.2 + value / 100,
                    "h1_avg_spread_points": 10.0 + value / 10,
                },
                "microstructure_features": {
                    "tick_intensity_per_minute_15m": 20.0 + value,
                    "mid_realized_volatility_15m": 0.5 + value / 100,
                },
            }
        )
        coverage.append(
            {
                "record_type": "HISTORICAL_EVENT_SCHEDULE_CHECKPOINT_COVERAGE",
                "feature_checkpoint_time": timestamp.isoformat(),
                "strict_asof_coverage": "KNOWN",
                "event_regime": "NORMAL",
                "active_event_ids": [],
                "eligibility_reason": "STRICT_ASOF_NORMAL",
            }
        )
    return snapshots, coverage


def _write_gzip(path: Path, rows: list[dict[str, object]]) -> None:
    with gzip.open(path, "wt", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, separators=(",", ":")) + "\n")


def _write_json(path: Path, value: dict[str, object]) -> None:
    path.write_text(json.dumps(value), encoding="utf-8")


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()

"""Tests for the sealed weekly rolling walk-forward protocol."""

from __future__ import annotations

import hashlib
import json
from copy import deepcopy
from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from trading_app.data_storage.rolling_walk_forward_adaptation_protocols import (
    load_rolling_walk_forward_adaptation_protocol,
    write_rolling_walk_forward_adaptation_protocol,
)
from trading_app.research.rolling_walk_forward_adaptation_protocol import (
    build_rolling_walk_forward_adaptation_protocol,
    validate_rolling_walk_forward_adaptation_protocol,
)
from trading_app.services.lock_rolling_walk_forward_adaptation_protocol import (
    lock_rolling_walk_forward_adaptation_protocol,
)


class RollingWalkForwardAdaptationProtocolTests(TestCase):
    def test_builder_freezes_materially_new_weekly_chronology_and_risk(self) -> None:
        protocol = build_rolling_walk_forward_adaptation_protocol(**_arguments())
        chronology = protocol["chronology"]
        self.assertEqual(len(chronology["folds"]), 7)
        self.assertEqual(chronology["training_lookback_days"], 28)
        self.assertEqual(chronology["refit_step_days"], 7)
        self.assertTrue(protocol["forecast_contract"]["long_and_short_models_are_independent"])
        self.assertTrue(protocol["risk_boundary"]["deterministic_risk_engine_owns_hard_stop_and_position_size"])
        self.assertFalse(protocol["source_target_values_opened"])
        self.assertFalse(protocol["ml_training_performed"])
        self.assertFalse(protocol["orders_enabled"])

    def test_rehashed_chronology_weakening_is_rejected(self) -> None:
        protocol = build_rolling_walk_forward_adaptation_protocol(**_arguments())
        changed = deepcopy(protocol)
        changed["chronology"]["training_lookback_days"] = 14
        changed["protocol_sha256"] = _content_hash(changed)
        with self.assertRaisesRegex(ValueError, "changed frozen chronology"):
            validate_rolling_walk_forward_adaptation_protocol(changed)

    def test_wrong_closed_branch_evidence_is_rejected(self) -> None:
        arguments = _arguments()
        arguments["measured_eligible_validation_rows"] = 23
        with self.assertRaisesRegex(ValueError, "closed-branch evidence changed"):
            build_rolling_walk_forward_adaptation_protocol(**arguments)

    def test_storage_is_immutable_and_hash_verified(self) -> None:
        with TemporaryDirectory() as name:
            root = Path(name)
            protocol = build_rolling_walk_forward_adaptation_protocol(**_arguments())
            manifest = write_rolling_walk_forward_adaptation_protocol(
                output_root=root,
                protocol=protocol,
            )
            loaded = load_rolling_walk_forward_adaptation_protocol(manifest)
            self.assertEqual(loaded["protocol_id"], "rolling-weekly-01")
            with self.assertRaises(FileExistsError):
                write_rolling_walk_forward_adaptation_protocol(
                    output_root=root,
                    protocol=protocol,
                )
            (manifest.parent / "protocol.json").write_text("{}", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "hash mismatch"):
                load_rolling_walk_forward_adaptation_protocol(manifest)

    def test_service_binds_closed_branch_features_and_event_evidence(self) -> None:
        with TemporaryDirectory() as name:
            root = Path(name)
            closed = root / "closed"
            revised_root = root / "revised"
            original_root = root / "original"
            source = root / "source"
            evidence_adapter = root / "evidence_adapter"
            event = root / "event"
            for folder in (closed, revised_root, original_root, source, evidence_adapter, event):
                folder.mkdir()

            feature_path = source / "feature_snapshots.jsonl.gz"
            feature_path.write_bytes(b"hash-bound-feature-fixture")
            source_manifest = {
                "source": "xauusd_dynamic_model_ready_dataset",
                "context_feature_names": _context_features(),
                "microstructure_feature_names": _microstructure_features(),
                "files": {
                    "feature_snapshots": {
                        "path": feature_path.name,
                        "sha256": _sha256(feature_path),
                        "row_count": 14130,
                        "first_time": "2026-04-06T02:00:00+00:00",
                        "last_time": "2026-07-02T20:55:00+00:00",
                    }
                },
            }
            _write_json(source / "manifest.json", source_manifest)

            coverage = event / "checkpoint_coverage.jsonl.gz"
            coverage.write_bytes(b"coverage-fixture")
            raw = event / "official-page.html"
            raw.write_bytes(b"official-page-fixture")
            event_manifest = {
                "source": "xauusd_historical_event_schedule_evidence_audit",
                "files": {
                    "raw_pages": {
                        "official-page.html": {
                            "path": raw.name,
                            "sha256": _sha256(raw),
                        }
                    },
                    "checkpoint_coverage": {
                        "path": coverage.name,
                        "sha256": _sha256(coverage),
                    }
                },
            }
            _write_json(event / "manifest.json", event_manifest)
            _write_json(evidence_adapter / "request.json", {"event_evidence": str(event)})

            revised = {
                "protocol_sha256": "9" * 64,
                "original_regime_protocol": str(original_root),
                "evidence_backed_adapter": str(evidence_adapter),
            }
            original = {
                "model_dataset": str(source),
                "dataset_manifest_sha256": _sha256(source / "manifest.json"),
            }
            _write_json(
                closed / "request.json",
                {
                    "revised_drift_protocol": str(revised_root),
                    "revised_drift_protocol_sha256": revised["protocol_sha256"],
                },
            )
            _write_json(closed / "manifest.json", {"source": "fixture"})
            _write_json(
                closed / "quality_report.json",
                {
                    "annotation_rows": 56520,
                    "evaluation_rows": 18820,
                    "eligible_by_role": {"FIT": 11024, "CALIBRATION": 0, "VALIDATION": 22},
                    "drift_states": {"BLOCK": 18336, "WARNING": 484},
                    "gate_survival": {"all_gates": 22},
                    "interpretation": {"status": "REVISED_DRIFT_CAPACITY_GATE_FAILED_BRANCH_CLOSED"},
                },
            )

            def adapter_loader(path: Path) -> dict[str, object]:
                return {"dataset_id": "closed" if Path(path) == closed else "evidence"}

            with (
                patch(
                    "trading_app.services.lock_rolling_walk_forward_adaptation_protocol.load_regime_adaptive_dataset",
                    side_effect=adapter_loader,
                ),
                patch(
                    "trading_app.services.lock_rolling_walk_forward_adaptation_protocol.load_revised_regime_drift_protocol",
                    return_value=revised,
                ),
                patch(
                    "trading_app.services.lock_rolling_walk_forward_adaptation_protocol.load_regime_adaptive_protocol",
                    return_value=original,
                ),
            ):
                manifest = lock_rolling_walk_forward_adaptation_protocol(
                    closed_adapter_path=closed,
                    protocol_id="rolling-weekly-01",
                    reviewed_at=datetime(2026, 8, 2, tzinfo=UTC),
                    output_root=root / "output",
                )
            protocol = load_rolling_walk_forward_adaptation_protocol(manifest)
            self.assertEqual(protocol["source_feature_rows"], 14130)
            self.assertEqual(protocol["event_coverage_sha256"], _sha256(coverage))
            self.assertFalse(protocol["source_feature_values_opened"])
            self.assertFalse(protocol["source_outcome_tables_opened"])


def _arguments() -> dict[str, object]:
    return {
        "protocol_id": "rolling-weekly-01",
        "reviewed_on": "2026-08-02T00:00:00+00:00",
        "closed_branch_adapter": "data/closed",
        "closed_branch_manifest_sha256": "a" * 64,
        "closed_branch_report_sha256": "b" * 64,
        "source_dataset": "data/source",
        "source_manifest_sha256": "c" * 64,
        "source_feature_snapshots_sha256": "d" * 64,
        "event_evidence": "data/events",
        "event_evidence_manifest_sha256": "e" * 64,
        "event_coverage_sha256": "f" * 64,
        "context_feature_names": _context_features(),
        "microstructure_feature_names": _microstructure_features(),
        "source_feature_rows": 14130,
        "source_first_time": "2026-04-06T02:00:00+00:00",
        "source_last_time": "2026-07-02T20:55:00+00:00",
        "measured_annotations": 56520,
        "measured_evaluation_rows": 18820,
        "measured_eligible_calibration_rows": 0,
        "measured_eligible_validation_rows": 22,
        "measured_drift_block_rows": 18336,
        "measured_all_gate_survivors": 22,
    }


def _context_features() -> list[str]:
    return [
        "session_asia", "session_london", "session_new_york",
        "h1_range_ticks", "h1_efficiency_ratio", "h1_avg_spread_points",
    ]


def _microstructure_features() -> list[str]:
    return ["tick_intensity_per_minute_15m", "mid_realized_volatility_15m"]


def _content_hash(protocol: dict[str, object]) -> str:
    content = deepcopy(protocol)
    content.pop("protocol_sha256", None)
    return hashlib.sha256(
        json.dumps(content, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _write_json(path: Path, value: dict[str, object]) -> None:
    path.write_text(json.dumps(value), encoding="utf-8")

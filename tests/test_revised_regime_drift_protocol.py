"""Tests for the frozen sample-capacity-aware regime drift protocol."""

from __future__ import annotations

import hashlib
import json
from copy import deepcopy
from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from trading_app.data_storage.regime_adaptive_datasets import (
    write_regime_adaptive_dataset,
)
from trading_app.data_storage.regime_adaptive_protocols import (
    write_regime_adaptive_protocol,
)
from trading_app.data_storage.regime_support_drift_audits import (
    write_regime_support_drift_audit,
)
from trading_app.data_storage.revised_regime_drift_protocols import (
    load_revised_regime_drift_protocol,
    write_revised_regime_drift_protocol,
)
from trading_app.research.regime_adaptive_protocol import (
    build_regime_adaptive_protocol,
)
from trading_app.research.revised_regime_drift_protocol import (
    build_revised_regime_drift_protocol,
    validate_revised_regime_drift_protocol,
)
from trading_app.services.lock_revised_regime_drift_protocol import (
    lock_revised_regime_drift_protocol,
)

ADAPTER_FLAGS = {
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
AUDIT_FLAGS = {
    "source_feature_values_opened": False,
    "source_outcome_tables_opened": False,
    "development_outcomes_opened": False,
    "test_opened": False,
    "holdout_opened": False,
    "prospective_outcomes_opened": False,
    "thresholds_changed": False,
    "ml_training_performed": False,
    "model_selected": False,
    "pnl_calculated": False,
    "shadow_mode_activated": False,
    "mt5_connected": False,
    "orders_enabled": False,
}


class RevisedRegimeDriftProtocolTests(TestCase):
    def test_builder_freezes_one_capacity_aware_method(self) -> None:
        protocol = build_revised_regime_drift_protocol(**_arguments())
        drift = protocol["replacement_drift"]
        self.assertEqual(drift["grouping"], "SESSION_BUCKET_ONLY")
        self.assertEqual(drift["maximum_current_age_hours"], 168)
        self.assertEqual(drift["minimum_current_observations"], 100)
        self.assertEqual(drift["warning_threshold"], 0.10)
        self.assertEqual(drift["block_threshold"], 0.25)
        self.assertFalse(protocol["thresholds_changed"])
        self.assertFalse(protocol["ml_training_performed"])
        self.assertFalse(protocol["orders_enabled"])

    def test_rehashed_weakening_is_rejected(self) -> None:
        protocol = build_revised_regime_drift_protocol(**_arguments())
        weakened = deepcopy(protocol)
        weakened["replacement_drift"]["minimum_current_observations"] = 25
        weakened["protocol_sha256"] = _content_hash(weakened)
        with self.assertRaisesRegex(ValueError, "changed frozen replacement_drift"):
            validate_revised_regime_drift_protocol(weakened)

    def test_wrong_diagnostic_evidence_is_rejected(self) -> None:
        arguments = _arguments()
        arguments["measured_drift_survivors"] = 1
        with self.assertRaisesRegex(ValueError, "diagnostic evidence changed"):
            build_revised_regime_drift_protocol(**arguments)

    def test_storage_is_immutable_and_hash_verified(self) -> None:
        with TemporaryDirectory() as name:
            root = Path(name)
            protocol = build_revised_regime_drift_protocol(**_arguments())
            manifest = write_revised_regime_drift_protocol(
                output_root=root,
                protocol=protocol,
            )
            loaded = load_revised_regime_drift_protocol(manifest)
            self.assertEqual(loaded["protocol_id"], "revised-drift-01")
            with self.assertRaises(FileExistsError):
                write_revised_regime_drift_protocol(
                    output_root=root,
                    protocol=protocol,
                )
            (manifest.parent / "protocol.json").write_text("{}", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "hash mismatch"):
                load_revised_regime_drift_protocol(manifest)

    def test_service_binds_reviewed_adapter_audit_and_original_protocol(self) -> None:
        with TemporaryDirectory() as name:
            root = Path(name)
            original = _write_original_protocol(root)
            adapter = _write_adapter(root)
            audit = _write_capacity_audit(root, original, adapter)
            manifest = lock_revised_regime_drift_protocol(
                adapter_path=adapter,
                capacity_audit_path=audit,
                protocol_id="revised-drift-01",
                reviewed_at=datetime(2026, 8, 2, tzinfo=UTC),
                output_root=root / "locked",
            )
            protocol = load_revised_regime_drift_protocol(manifest)
            self.assertEqual(protocol["diagnostic_basis"]["event_support_rows"], 8028)
            self.assertEqual(
                protocol["required_next_artifact"],
                "REVISED_DRIFT_CAPACITY_ADAPTER_RERUN_NO_TRAINING",
            )


def _arguments() -> dict[str, object]:
    return {
        "protocol_id": "revised-drift-01",
        "reviewed_on": "2026-08-02T00:00:00+00:00",
        "original_regime_protocol": "data/original",
        "original_regime_protocol_manifest_sha256": "a" * 64,
        "original_regime_protocol_sha256": "b" * 64,
        "evidence_backed_adapter": "data/adapter",
        "evidence_backed_adapter_manifest_sha256": "c" * 64,
        "evidence_backed_adapter_quality_sha256": "d" * 64,
        "capacity_audit": "data/audit",
        "capacity_audit_manifest_sha256": "e" * 64,
        "capacity_audit_report_sha256": "f" * 64,
        "measured_evaluation_rows": 18820,
        "measured_event_support_rows": 8028,
        "measured_drift_survivors": 0,
        "measured_psi_rows": 13978,
        "measured_median_current_sample": 9.0,
        "measured_maximum_current_sample": 38,
    }


def _write_original_protocol(root: Path) -> Path:
    protocol = build_regime_adaptive_protocol(
        protocol_id="original-regime-01",
        evidence_inventory="data/evidence",
        evidence_manifest_sha256="a" * 64,
        evidence_report_sha256="b" * 64,
        model_dataset="data/model",
        dataset_manifest_sha256="c" * 64,
        dataset_request_sha256="d" * 64,
        dataset_quality_report_sha256="e" * 64,
        source_contract_manifest_sha256="f" * 64,
        source_contract_sha256="1" * 64,
        context_feature_names=[
            "session_asia",
            "session_london",
            "session_new_york",
            "h1_range_ticks",
            "h1_efficiency_ratio",
            "h1_avg_spread_points",
        ],
        microstructure_feature_names=[
            "tick_intensity_per_minute_15m",
            "mid_realized_volatility_15m",
        ],
        source_row_counts={
            "feature_snapshots": 10,
            "entry_examples": 20,
            "continuation_examples": 30,
        },
        source_first_time="2026-04-06T02:00:00+00:00",
        source_last_time="2026-07-02T20:55:00+00:00",
    )
    return write_regime_adaptive_protocol(
        output_root=root / "original",
        protocol=protocol,
    ).parent


def _write_adapter(root: Path) -> Path:
    row = {
        "record_type": "REGIME_ADAPTIVE_CHECKPOINT_ANNOTATION",
        "feature_checkpoint_time": "2026-05-01T00:00:00+00:00",
    }
    return write_regime_adaptive_dataset(
        output_root=root / "adapter",
        dataset_id="adapter-01",
        request={**ADAPTER_FLAGS},
        annotations=[row],
        support_reference={"fit_only": True},
        quality_report={
            "interpretation": {
                "status": "BLOCKED_NO_ELIGIBLE_CALIBRATION_OR_VALIDATION_ROWS"
            },
            **ADAPTER_FLAGS,
        },
    ).parent


def _write_capacity_audit(root: Path, original: Path, adapter: Path) -> Path:
    original_protocol = json.loads(
        (original / "protocol.json").read_text(encoding="utf-8")
    )
    request = {
        "adapter_manifest_sha256": _sha256(adapter / "manifest.json"),
        "regime_protocol": str(original),
        "regime_protocol_sha256": original_protocol["protocol_sha256"],
        **AUDIT_FLAGS,
    }
    report = {
        "evaluation": {
            "rows": 18820,
            "gate_survival": {"event_and_support": 8028, "drift_only": 0},
            "drift": {
                "prior_window_rows": {
                    "count": 13978,
                    "median": 9.0,
                    "maximum": 38,
                }
            },
        },
        "interpretation": {
            "status": (
                "BLOCKED_DRIFT_GATE_HAS_ZERO_EVENT_NORMAL_EVALUATION_SURVIVORS"
            )
        },
        **AUDIT_FLAGS,
    }
    return write_regime_support_drift_audit(
        output_root=root / "audit",
        audit_id="audit-01",
        request=request,
        report=report,
    ).parent


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _content_hash(protocol: dict[str, object]) -> str:
    content = deepcopy(protocol)
    content.pop("protocol_sha256", None)
    return hashlib.sha256(
        json.dumps(content, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()

"""Tests for the locked revised regime drift metadata rerun."""

from __future__ import annotations

import gzip
import hashlib
import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from trading_app.data_storage.regime_adaptive_datasets import (
    load_regime_adaptive_dataset,
    write_regime_adaptive_dataset,
)
from trading_app.data_storage.regime_adaptive_protocols import (
    write_regime_adaptive_protocol,
)
from trading_app.data_storage.revised_regime_drift_protocols import (
    write_revised_regime_drift_protocol,
)
from trading_app.research.regime_adaptive_protocol import build_regime_adaptive_protocol
from trading_app.research.revised_regime_drift_adapter import (
    apply_revised_drift,
    summarize_revised_drift,
)
from trading_app.research.revised_regime_drift_protocol import (
    build_revised_regime_drift_protocol,
)
from trading_app.services.revised_regime_drift_adapter import (
    build_revised_regime_drift_adapter,
)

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


class RevisedRegimeDriftAdapterTests(TestCase):
    def test_stable_session_uses_strict_prior_window_and_passes(self) -> None:
        snapshots, annotations = _series(fit=500, calibration=120, validation=0)
        # The checkpoint's own extreme value must not enter its drift window.
        snapshots[-1] = _snapshot(
            datetime.fromisoformat(str(snapshots[-1]["feature_checkpoint_time"])),
            10000.0,
        )
        revised, references = apply_revised_drift(
            annotations,
            snapshots,
            drift_rules=_rules(),
        )
        self.assertTrue(references[1]["capacity_supported"])
        self.assertIn(revised[-1]["drift"]["state"], {"OK", "WARNING"})
        self.assertEqual(revised[-1]["eligibility_reason"], "ELIGIBLE")

    def test_shifted_session_blocks_after_enough_shifted_history(self) -> None:
        snapshots, annotations = _series(fit=500, calibration=500, validation=0)
        for index in range(500, len(snapshots)):
            timestamp = datetime.fromisoformat(str(snapshots[index]["feature_checkpoint_time"]))
            snapshots[index] = _snapshot(timestamp, 1000.0 + index)
        revised, _ = apply_revised_drift(
            annotations,
            snapshots,
            drift_rules=_rules(),
        )
        self.assertEqual(revised[-1]["drift"]["state"], "BLOCK")
        self.assertEqual(revised[-1]["eligibility_reason"], "NO_TRADE_REGIME_DRIFT")

    def test_insufficient_reference_fails_closed(self) -> None:
        snapshots, annotations = _series(fit=499, calibration=1, validation=0)
        revised, references = apply_revised_drift(
            annotations,
            snapshots,
            drift_rules=_rules(),
        )
        self.assertFalse(references[1]["capacity_supported"])
        self.assertEqual(revised[-1]["drift"]["state"], "CAPACITY_UNKNOWN")
        self.assertEqual(
            revised[-1]["eligibility_reason"],
            "NO_TRADE_DRIFT_CAPACITY_UNKNOWN",
        )

    def test_summary_enforces_every_fold_horizon_role_minimum(self) -> None:
        snapshots, annotations = _series(fit=500, calibration=120, validation=120)
        revised, references = apply_revised_drift(
            annotations,
            snapshots,
            drift_rules=_rules(),
        )
        report = summarize_revised_drift(
            revised,
            references,
            evaluation_rules=_evaluation_rules(),
        )
        self.assertFalse(report["capacity_gate_passed"])
        self.assertEqual(report["eligible_by_role"]["FIT"], 500)
        self.assertTrue(
            any(item["role"] == "CALIBRATION" for item in report["capacity_gate_failures"])
        )
        self.assertEqual(
            report["interpretation"]["status"],
            "REVISED_DRIFT_CAPACITY_GATE_FAILED_BRANCH_CLOSED",
        )

    def test_service_verifies_lineage_and_writes_closed_adapter(self) -> None:
        with TemporaryDirectory() as name:
            root = Path(name)
            snapshots, annotations = _series(fit=10, calibration=2, validation=2)
            source = _write_source(root, snapshots)
            original = _write_original(root, source, len(snapshots))
            adapter = _write_adapter(root, annotations)
            revised_protocol = _write_revised_protocol(root, original, adapter)
            manifest = build_revised_regime_drift_adapter(
                protocol_path=revised_protocol,
                dataset_id="revised-adapter-01",
                output_root=root / "output",
            )
            loaded = load_regime_adaptive_dataset(manifest.parent)
            report = json.loads(
                (manifest.parent / "quality_report.json").read_text(encoding="utf-8")
            )
            request = json.loads(
                (manifest.parent / "request.json").read_text(encoding="utf-8")
            )
            self.assertEqual(
                report["interpretation"]["status"],
                "REVISED_DRIFT_CAPACITY_GATE_FAILED_BRANCH_CLOSED",
            )
            self.assertTrue(request["source_feature_values_opened"])
            self.assertFalse(request["source_outcome_tables_opened"])
            self.assertFalse(loaded["ml_training_performed"])
            self.assertFalse(loaded["orders_enabled"])


def _series(
    *, fit: int, calibration: int, validation: int
) -> tuple[list[dict[str, object]], list[dict[str, object]]]:
    start = datetime(2026, 4, 6, 8, 0, tzinfo=UTC)
    snapshots: list[dict[str, object]] = []
    annotations: list[dict[str, object]] = []
    roles = ["FIT"] * fit + ["CALIBRATION"] * calibration + ["VALIDATION"] * validation
    for index, role in enumerate(roles):
        timestamp = start + timedelta(minutes=5 * index)
        snapshots.append(_snapshot(timestamp, float(index % 20)))
        annotations.append(_annotation(timestamp, role))
    return snapshots, annotations


def _snapshot(timestamp: datetime, value: float) -> dict[str, object]:
    return {
        "record_type": "MODEL_FEATURE_SNAPSHOT",
        "feature_checkpoint_time": timestamp.isoformat(),
        "context_features": {
            "session_asia": 0.0,
            "session_london": 1.0,
            "session_new_york": 0.0,
            "h1_range_ticks": 100.0 + value,
            "h1_efficiency_ratio": 0.25 + value / 1000,
            "h1_avg_spread_points": 10.0 + value / 10,
        },
        "microstructure_features": {
            "tick_intensity_per_minute_15m": 20.0 + value,
            "mid_realized_volatility_15m": 0.5 + value / 100,
        },
    }


def _annotation(timestamp: datetime, role: str) -> dict[str, object]:
    drift = (
        {"state": "REFERENCE_OR_NOT_EVALUATED", "rows": 0, "maximum_psi": None}
        if role == "FIT"
        else {"state": "BLOCK", "rows": 5, "maximum_psi": 9.0}
    )
    return {
        "schema_version": 1,
        "record_type": "REGIME_ADAPTIVE_CHECKPOINT_ANNOTATION",
        "feature_checkpoint_time": timestamp.isoformat(),
        "fold": "fold_1",
        "horizon_minutes": 60,
        "role": role,
        "session_regime": "LONDON",
        "regime_id": "LONDON|VOL_MID|EFF_MID",
        "regime_supported": True,
        "outside_support_features": [],
        "event_context": {"coverage": "KNOWN", "regime": "NORMAL"},
        "drift": drift,
        "model_row_eligible": role == "FIT",
        "eligibility_reason": "ELIGIBLE" if role == "FIT" else "NO_TRADE_REGIME_DRIFT",
    }


def _rules() -> dict[str, object]:
    return build_revised_regime_drift_protocol(**_protocol_arguments())["replacement_drift"]


def _evaluation_rules() -> dict[str, object]:
    return build_revised_regime_drift_protocol(**_protocol_arguments())["evaluation_rules"]


def _protocol_arguments() -> dict[str, object]:
    return {
        "protocol_id": "revised-01",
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


def _write_source(root: Path, snapshots: list[dict[str, object]]) -> Path:
    source = root / "source"
    source.mkdir()
    feature_path = source / "feature_snapshots.jsonl.gz"
    with gzip.open(feature_path, "wt", encoding="utf-8") as handle:
        for row in snapshots:
            handle.write(json.dumps(row, separators=(",", ":")) + "\n")
    manifest = {
        "source": "xauusd_dynamic_model_ready_dataset",
        "files": {
            "feature_snapshots": {
                "path": feature_path.name,
                "sha256": _sha256(feature_path),
                "row_count": len(snapshots),
            }
        },
    }
    (source / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    return source


def _write_original(root: Path, source: Path, rows: int) -> Path:
    protocol = build_regime_adaptive_protocol(
        protocol_id="original-01",
        evidence_inventory="data/evidence",
        evidence_manifest_sha256="a" * 64,
        evidence_report_sha256="b" * 64,
        model_dataset=str(source),
        dataset_manifest_sha256=_sha256(source / "manifest.json"),
        dataset_request_sha256="d" * 64,
        dataset_quality_report_sha256="e" * 64,
        source_contract_manifest_sha256="f" * 64,
        source_contract_sha256="1" * 64,
        context_feature_names=[
            "session_asia", "session_london", "session_new_york",
            "h1_range_ticks", "h1_efficiency_ratio", "h1_avg_spread_points",
        ],
        microstructure_feature_names=[
            "tick_intensity_per_minute_15m", "mid_realized_volatility_15m",
        ],
        source_row_counts={"feature_snapshots": rows, "entry_examples": 1, "continuation_examples": 1},
        source_first_time="2026-04-06T02:00:00+00:00",
        source_last_time="2026-07-02T20:55:00+00:00",
    )
    return write_regime_adaptive_protocol(
        output_root=root / "original",
        protocol=protocol,
    ).parent


def _write_adapter(root: Path, annotations: list[dict[str, object]]) -> Path:
    return write_regime_adaptive_dataset(
        output_root=root / "adapter",
        dataset_id="adapter-01",
        request={**FLAGS},
        annotations=annotations,
        support_reference={"fit_only": True, **FLAGS},
        quality_report={
            "interpretation": {"status": "BLOCKED_NO_ELIGIBLE_CALIBRATION_OR_VALIDATION_ROWS"},
            **FLAGS,
        },
    ).parent


def _write_revised_protocol(root: Path, original: Path, adapter: Path) -> Path:
    original_json = json.loads((original / "protocol.json").read_text(encoding="utf-8"))
    arguments = _protocol_arguments()
    arguments.update(
        {
            "original_regime_protocol": str(original),
            "original_regime_protocol_manifest_sha256": _sha256(original / "manifest.json"),
            "original_regime_protocol_sha256": original_json["protocol_sha256"],
            "evidence_backed_adapter": str(adapter),
            "evidence_backed_adapter_manifest_sha256": _sha256(adapter / "manifest.json"),
            "evidence_backed_adapter_quality_sha256": _sha256(adapter / "quality_report.json"),
        }
    )
    protocol = build_revised_regime_drift_protocol(**arguments)
    return write_revised_regime_drift_protocol(
        output_root=root / "revised_protocol",
        protocol=protocol,
    ).parent


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()

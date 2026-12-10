"""Tests for the outcome-free support and PSI drift diagnostic."""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from trading_app.data_storage.historical_event_schedule_evidence import (
    write_historical_event_schedule_evidence,
)
from trading_app.data_storage.regime_adaptive_datasets import (
    write_regime_adaptive_dataset,
)
from trading_app.data_storage.regime_adaptive_protocols import (
    write_regime_adaptive_protocol,
)
from trading_app.data_storage.regime_support_drift_audits import (
    load_regime_support_drift_audit,
    write_regime_support_drift_audit,
)
from trading_app.event_data.historical_schedules import HistoricalSchedulePage
from trading_app.research.regime_adaptive_protocol import (
    build_regime_adaptive_protocol,
)
from trading_app.research.regime_support_drift_audit import (
    audit_regime_support_and_drift,
)
from trading_app.services.regime_support_drift_audit import (
    run_regime_support_drift_audit,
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
EVIDENCE_FLAGS = {
    "network_called": True,
    "historical_payloads_downloaded": True,
    "checkpoint_annotations_opened": True,
    "price_values_used": False,
    **ADAPTER_FLAGS,
}


class RegimeSupportDriftAuditTests(TestCase):
    def test_audit_separates_support_drift_capacity_and_feature_drivers(self) -> None:
        rows = [
            _row("FIT", 0, drift_state="REFERENCE_OR_NOT_EVALUATED"),
            _row("CALIBRATION", 1, drift_state="OK", drift_rows=120),
            _row(
                "CALIBRATION",
                2,
                outside=["h1_range_ticks"],
                drift_state="OK",
                drift_rows=25,
            ),
            _row(
                "CALIBRATION",
                3,
                drift_state="BLOCK",
                drift_rows=8,
                psi={"h1_range_ticks": 0.40, "h1_efficiency_ratio": 0.12},
            ),
            _row("VALIDATION", 4, drift_state="UNKNOWN", drift_rows=0),
            _row("VALIDATION", 5, drift_state="OK", drift_rows=50, event="UNKNOWN"),
        ]
        report = audit_regime_support_and_drift(
            rows,
            warning_threshold=0.10,
            block_threshold=0.25,
        )
        evaluation = report["evaluation"]
        self.assertEqual(evaluation["gate_survival"]["all_frozen_gates"], 1)
        self.assertEqual(
            evaluation["support"]["outside_feature_counts"]["h1_range_ticks"],
            1,
        )
        self.assertEqual(
            evaluation["drift"]["feature_over_block_counts"]["h1_range_ticks"],
            1,
        )
        self.assertEqual(evaluation["drift"]["prior_window_capacity"]["below_10"], 1)
        self.assertEqual(
            evaluation["drift"]["unknown_breakdown"][
                "supported_regime_without_prior_rows"
            ],
            1,
        )
        self.assertEqual(
            report["interpretation"]["status"],
            "EVALUATION_ROWS_SURVIVE_FROZEN_SUPPORT_AND_DRIFT_GATES",
        )

    def test_zero_overlap_is_distinct_from_independent_gate_failure(self) -> None:
        rows = [
            _row("FIT", 0, drift_state="REFERENCE_OR_NOT_EVALUATED"),
            _row(
                "CALIBRATION",
                1,
                drift_state="BLOCK",
                psi={"h1_range_ticks": 0.40},
            ),
            _row(
                "VALIDATION",
                2,
                outside=["h1_efficiency_ratio"],
                drift_state="OK",
            ),
        ]
        report = audit_regime_support_and_drift(
            rows,
            warning_threshold=0.10,
            block_threshold=0.25,
        )
        gates = report["evaluation"]["gate_survival"]
        self.assertGreater(gates["event_and_support"], 0)
        self.assertGreater(gates["event_and_drift"], 0)
        self.assertEqual(gates["all_frozen_gates"], 0)
        self.assertEqual(
            report["interpretation"]["status"],
            "BLOCKED_SUPPORT_AND_DRIFT_PASS_SEPARATELY_WITH_ZERO_OVERLAP",
        )

    def test_storage_is_immutable_and_hash_verified(self) -> None:
        with TemporaryDirectory() as name:
            root = Path(name)
            manifest = write_regime_support_drift_audit(
                output_root=root,
                audit_id="audit-01",
                request={**AUDIT_FLAGS},
                report={**AUDIT_FLAGS},
            )
            loaded = load_regime_support_drift_audit(manifest)
            self.assertFalse(loaded["thresholds_changed"])
            with self.assertRaises(FileExistsError):
                write_regime_support_drift_audit(
                    output_root=root,
                    audit_id="audit-01",
                    request={**AUDIT_FLAGS},
                    report={**AUDIT_FLAGS},
                )
            (manifest.parent / "report.json").write_text("{}", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "report hash mismatch"):
                load_regime_support_drift_audit(manifest)

    def test_service_verifies_lineage_and_writes_diagnostic(self) -> None:
        with TemporaryDirectory() as name:
            root = Path(name)
            protocol = _write_protocol(root)
            base = _write_base(root, protocol)
            evidence = _write_evidence(root)
            adapter = _write_v3(root, base, evidence)
            manifest = run_regime_support_drift_audit(
                adapter_path=adapter,
                audit_id="audit-01",
                output_root=root / "audits",
            )
            loaded = load_regime_support_drift_audit(manifest)
            report = json.loads(
                (manifest.parent / "report.json").read_text(encoding="utf-8")
            )
            self.assertEqual(
                report["interpretation"]["status"],
                "BLOCKED_SUPPORT_AND_DRIFT_PASS_SEPARATELY_WITH_ZERO_OVERLAP",
            )
            self.assertFalse(report["source_feature_values_opened"])
            self.assertFalse(report["source_outcome_tables_opened"])
            self.assertFalse(loaded["ml_training_performed"])


def _write_protocol(root: Path) -> Path:
    protocol = build_regime_adaptive_protocol(
        protocol_id="regime-01",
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
        output_root=root / "protocol",
        protocol=protocol,
    ).parent


def _write_base(root: Path, protocol: Path) -> Path:
    protocol_json = json.loads((protocol / "protocol.json").read_text(encoding="utf-8"))
    rows = [_unknown(_row(role, index)) for index, role in enumerate(("FIT", "CALIBRATION", "VALIDATION"))]
    return write_regime_adaptive_dataset(
        output_root=root / "base",
        dataset_id="base-01",
        request={
            "protocol": str(protocol),
            "protocol_sha256": protocol_json["protocol_sha256"],
            **ADAPTER_FLAGS,
        },
        annotations=rows,
        support_reference={"fit_only": True, **ADAPTER_FLAGS},
        quality_report={**ADAPTER_FLAGS},
    ).parent


def _write_evidence(root: Path) -> Path:
    page = HistoricalSchedulePage(
        source_id="BLS_OFFICIAL",
        source_url="https://www.bls.gov/schedule/2026/04_sched.htm",
        payload=b"fixture",
        retrieved_at=datetime(2026, 8, 2, tzinfo=UTC),
    )
    return write_historical_event_schedule_evidence(
        output_root=root / "evidence",
        audit_id="evidence-01",
        request={**EVIDENCE_FLAGS},
        pages=[("bls_2026_04.html", page)],
        normalized_events=[
            {
                "source": "xauusd_historical_schedule_event",
                "record_type": "HISTORICAL_SCHEDULE_EVENT",
            }
        ],
        coverage_rows=[
            {
                "source": "xauusd_historical_event_schedule_checkpoint_coverage",
                "record_type": "HISTORICAL_EVENT_SCHEDULE_CHECKPOINT_COVERAGE",
            }
        ],
        report={**EVIDENCE_FLAGS},
    ).parent


def _write_v3(root: Path, base: Path, evidence: Path) -> Path:
    rows = [
        _row("FIT", 0, drift_state="REFERENCE_OR_NOT_EVALUATED"),
        _row(
            "CALIBRATION",
            1,
            drift_state="BLOCK",
            psi={"h1_range_ticks": 0.40},
        ),
        _row(
            "VALIDATION",
            2,
            outside=["h1_efficiency_ratio"],
            drift_state="OK",
        ),
    ]
    return write_regime_adaptive_dataset(
        output_root=root / "v3",
        dataset_id="v3-01",
        request={
            "base_adapter": str(base),
            "base_adapter_manifest_sha256": _sha256(base / "manifest.json"),
            "event_evidence": str(evidence),
            "event_evidence_manifest_sha256": _sha256(evidence / "manifest.json"),
            **ADAPTER_FLAGS,
        },
        annotations=rows,
        support_reference={"fit_only": True, **ADAPTER_FLAGS},
        quality_report={
            "interpretation": {
                "status": "BLOCKED_NO_ELIGIBLE_CALIBRATION_OR_VALIDATION_ROWS"
            },
            **ADAPTER_FLAGS,
        },
    ).parent


def _row(
    role: str,
    index: int,
    *,
    outside: list[str] | None = None,
    drift_state: str = "OK",
    drift_rows: int = 60,
    psi: dict[str, float] | None = None,
    event: str = "NORMAL",
) -> dict[str, object]:
    outside = outside or []
    values = {feature: 0.05 for feature in (
        "h1_range_ticks",
        "h1_efficiency_ratio",
        "h1_avg_spread_points",
        "tick_intensity_per_minute_15m",
        "mid_realized_volatility_15m",
    )}
    values.update(psi or {})
    if drift_state == "REFERENCE_OR_NOT_EVALUATED":
        drift = {"state": drift_state, "rows": 0, "maximum_psi": None}
    elif drift_state == "UNKNOWN":
        drift = {"state": drift_state, "rows": 0, "maximum_psi": None}
    else:
        drift = {
            "state": drift_state,
            "rows": drift_rows,
            "maximum_psi": max(values.values()),
            "psi_by_feature": values,
        }
    event_context = {
        "coverage": "UNKNOWN" if event == "UNKNOWN" else "KNOWN",
        "regime": None if event == "UNKNOWN" else event,
    }
    if event == "UNKNOWN":
        reason = "NO_TRADE_EVENT_CONTEXT_UNKNOWN"
    elif outside:
        reason = "NO_TRADE_OUTSIDE_TRAINING_SUPPORT"
    elif drift_state == "BLOCK":
        reason = "NO_TRADE_REGIME_DRIFT"
    elif drift_state == "UNKNOWN":
        reason = "NO_TRADE_REGIME_DRIFT_UNKNOWN"
    else:
        reason = "ELIGIBLE"
    return {
        "record_type": "REGIME_ADAPTIVE_CHECKPOINT_ANNOTATION",
        "feature_checkpoint_time": f"2026-05-01T00:{index:02d}:00+00:00",
        "fold": "fold_1",
        "horizon_minutes": 60,
        "role": role,
        "regime_id": "LONDON|VOL_MID|EFF_MID",
        "regime_supported": True,
        "outside_support_features": outside,
        "event_context": event_context,
        "drift": drift,
        "model_row_eligible": reason == "ELIGIBLE",
        "eligibility_reason": reason,
    }


def _unknown(row: dict[str, object]) -> dict[str, object]:
    value = dict(row)
    value["event_context"] = {"coverage": "UNKNOWN", "regime": None}
    value["model_row_eligible"] = False
    value["eligibility_reason"] = "NO_TRADE_EVENT_CONTEXT_UNKNOWN"
    return value


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    digest.update(path.read_bytes())
    return digest.hexdigest()

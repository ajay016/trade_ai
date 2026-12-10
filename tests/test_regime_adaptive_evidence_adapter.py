"""Tests for strict historical-event integration into the regime adapter."""

from __future__ import annotations

import gzip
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
    load_regime_adaptive_dataset,
    write_regime_adaptive_dataset,
)
from trading_app.event_data.historical_schedules import HistoricalSchedulePage
from trading_app.research.regime_adaptive_dataset import (
    integrate_historical_event_coverage,
)
from trading_app.services.regime_adaptive_evidence_adapter import (
    build_regime_adaptive_evidence_adapter,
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
EVIDENCE_FLAGS = {
    "network_called": True,
    "historical_payloads_downloaded": True,
    "checkpoint_annotations_opened": True,
    "price_values_used": False,
    **ADAPTER_FLAGS,
}


class RegimeAdaptiveEvidenceAdapterTests(TestCase):
    def test_integration_changes_only_event_dependent_fields(self) -> None:
        annotations = [
            _annotation("2026-04-10T12:00:00+00:00", outside=[]),
            _annotation("2026-04-10T12:05:00+00:00", outside=[]),
            _annotation("2026-04-10T12:10:00+00:00", outside=[]),
            _annotation(
                "2026-04-10T12:15:00+00:00",
                outside=["h1_range_ticks"],
            ),
        ]
        coverage = [
            _coverage("2026-04-10T12:00:00+00:00", "NORMAL"),
            _coverage("2026-04-10T12:05:00+00:00", "LOCKOUT"),
            _coverage("2026-04-10T12:10:00+00:00", "UNKNOWN"),
            _coverage("2026-04-10T12:15:00+00:00", "NORMAL"),
        ]
        integrated = integrate_historical_event_coverage(
            annotations,
            coverage,
            evidence_audit_id="evidence-01",
            evidence_manifest_sha256="a" * 64,
        )
        self.assertEqual(
            [row["eligibility_reason"] for row in integrated],
            [
                "ELIGIBLE",
                "NO_TRADE_EVENT_LOCKOUT",
                "NO_TRADE_EVENT_CONTEXT_UNKNOWN",
                "NO_TRADE_OUTSIDE_TRAINING_SUPPORT",
            ],
        )
        self.assertTrue(integrated[0]["model_row_eligible"])
        self.assertEqual(integrated[0]["regime_id"], annotations[0]["regime_id"])
        self.assertEqual(
            integrated[1]["event_context"]["active_event_ids"],
            ["BLS:HIST:CPI:2026-04-10T12:05:00+00:00"],
        )

    def test_missing_or_inconsistent_coverage_fails_closed(self) -> None:
        annotation = _annotation("2026-04-10T12:00:00+00:00", outside=[])
        with self.assertRaisesRegex(ValueError, "missing checkpoint"):
            integrate_historical_event_coverage(
                [annotation],
                [_coverage("2026-04-10T12:05:00+00:00", "NORMAL")],
                evidence_audit_id="evidence-01",
                evidence_manifest_sha256="a" * 64,
            )
        broken = _coverage("2026-04-10T12:00:00+00:00", "LOCKOUT")
        broken["active_event_ids"] = []
        with self.assertRaisesRegex(ValueError, "internally inconsistent"):
            integrate_historical_event_coverage(
                [annotation],
                [broken],
                evidence_audit_id="evidence-01",
                evidence_manifest_sha256="a" * 64,
            )

    def test_service_binds_evidence_and_writes_eligible_adapter(self) -> None:
        with TemporaryDirectory() as name:
            root = Path(name)
            base = _write_base_adapter(root)
            evidence = _write_evidence(root, base)
            manifest_path = build_regime_adaptive_evidence_adapter(
                base_adapter_path=base,
                event_evidence_path=evidence,
                dataset_id="adapter-v2",
                output_root=root / "output",
            )
            manifest = load_regime_adaptive_dataset(manifest_path)
            report = json.loads(
                (manifest_path.parent / "quality_report.json").read_text(
                    encoding="utf-8"
                )
            )
            request = json.loads(
                (manifest_path.parent / "request.json").read_text(encoding="utf-8")
            )
            rows = _read_rows(manifest_path.parent / "checkpoint_annotations.jsonl.gz")
            self.assertEqual(report["model_row_eligible_annotations"], 1)
            self.assertEqual(report["event_lockout_annotations"], 1)
            self.assertEqual(report["event_context_unknown_annotations"], 1)
            self.assertEqual(
                report["interpretation"]["status"],
                "BLOCKED_NO_ELIGIBLE_CALIBRATION_OR_VALIDATION_ROWS",
            )
            self.assertEqual(
                report["eligible_by_role"],
                {"FIT": 1, "CALIBRATION": 0, "VALIDATION": 0},
            )
            self.assertFalse(request["source_feature_values_opened"])
            self.assertFalse(report["source_outcome_tables_opened"])
            self.assertFalse(manifest["ml_training_performed"])
            self.assertEqual(rows[0]["eligibility_reason"], "ELIGIBLE")
            with self.assertRaises(FileExistsError):
                build_regime_adaptive_evidence_adapter(
                    base_adapter_path=base,
                    event_evidence_path=evidence,
                    dataset_id="adapter-v2",
                    output_root=root / "output",
                )


def _write_base_adapter(root: Path) -> Path:
    rows = [
        _annotation("2026-04-10T12:00:00+00:00", outside=[]),
        _annotation("2026-04-10T12:05:00+00:00", outside=[]),
        _annotation("2026-04-10T12:10:00+00:00", outside=[]),
        _annotation(
            "2026-04-10T12:15:00+00:00", outside=["h1_range_ticks"]
        ),
    ]
    manifest = write_regime_adaptive_dataset(
        output_root=root / "base",
        dataset_id="adapter-v1",
        request={**ADAPTER_FLAGS},
        annotations=rows,
        support_reference={
            "dataset_id": "adapter-v1",
            "fit_only": True,
            "references": [{"fold": "fold_1", "horizon_minutes": 60}],
            **ADAPTER_FLAGS,
        },
        quality_report={
            "usable_chronology_annotations": 4,
            "event_context_unknown_annotations": 4,
            **ADAPTER_FLAGS,
        },
    )
    return manifest.parent


def _write_evidence(root: Path, base: Path) -> Path:
    page = HistoricalSchedulePage(
        source_id="BLS_OFFICIAL",
        source_url="https://www.bls.gov/schedule/2026/04_sched.htm",
        payload=b"official fixture",
        retrieved_at=datetime(2026, 8, 2, tzinfo=UTC),
    )
    coverage = [
        _coverage("2026-04-10T12:00:00+00:00", "NORMAL"),
        _coverage("2026-04-10T12:05:00+00:00", "LOCKOUT"),
        _coverage("2026-04-10T12:10:00+00:00", "UNKNOWN"),
        _coverage("2026-04-10T12:15:00+00:00", "NORMAL"),
    ]
    manifest = write_historical_event_schedule_evidence(
        output_root=root / "evidence",
        audit_id="evidence-01",
        request={
            "blocked_adapter_manifest_sha256": _sha256(base / "manifest.json"),
            **EVIDENCE_FLAGS,
        },
        pages=[("bls_2026_04.html", page)],
        normalized_events=[
            {
                "source": "xauusd_historical_schedule_event",
                "record_type": "HISTORICAL_SCHEDULE_EVENT",
                "event_id": "fixture",
            }
        ],
        coverage_rows=coverage,
        report={
            "interpretation": {
                "status": "PARTIAL_STRICT_ASOF_EVENT_COVERAGE_AVAILABLE"
            },
            **EVIDENCE_FLAGS,
        },
    )
    return manifest.parent


def _annotation(
    timestamp: str, *, outside: list[str]
) -> dict[str, object]:
    return {
        "schema_version": 1,
        "source": "xauusd_regime_adaptive_checkpoint_annotation",
        "record_type": "REGIME_ADAPTIVE_CHECKPOINT_ANNOTATION",
        "feature_checkpoint_time": timestamp,
        "fold": "fold_1",
        "horizon_minutes": 60,
        "role": "FIT",
        "session_regime": "LONDON",
        "regime_id": "LONDON|VOL_MID|EFF_MID",
        "regime_fit_unique_checkpoints": 1000,
        "regime_supported": True,
        "outside_support_features": outside,
        "event_context": {
            "coverage": "UNKNOWN",
            "regime": None,
            "blocks_new_entries": True,
            "missing_schedule_sources": ["BLS_OFFICIAL"],
        },
        "drift": {
            "state": "REFERENCE_OR_NOT_EVALUATED",
            "rows": 0,
            "maximum_psi": None,
        },
        "model_row_eligible": False,
        "eligibility_reason": "NO_TRADE_EVENT_CONTEXT_UNKNOWN",
    }


def _coverage(timestamp: str, state: str) -> dict[str, object]:
    common = {
        "schema_version": 1,
        "source": "xauusd_historical_event_schedule_checkpoint_coverage",
        "record_type": "HISTORICAL_EVENT_SCHEDULE_CHECKPOINT_COVERAGE",
        "feature_checkpoint_time": timestamp,
        "fomc_coverage": "KNOWN",
    }
    if state == "UNKNOWN":
        return {
            **common,
            "bls_coverage": "UNKNOWN",
            "strict_asof_coverage": "UNKNOWN",
            "event_regime": None,
            "active_event_ids": [],
            "entry_context_eligible": False,
            "eligibility_reason": "NO_TRADE_EVENT_CONTEXT_UNKNOWN",
        }
    if state == "LOCKOUT":
        return {
            **common,
            "bls_coverage": "KNOWN",
            "strict_asof_coverage": "KNOWN",
            "event_regime": "PRE_EVENT_LOCKOUT",
            "active_event_ids": [f"BLS:HIST:CPI:{timestamp}"],
            "entry_context_eligible": False,
            "eligibility_reason": "NO_TRADE_EVENT_LOCKOUT",
        }
    return {
        **common,
        "bls_coverage": "KNOWN",
        "strict_asof_coverage": "KNOWN",
        "event_regime": "NORMAL",
        "active_event_ids": [],
        "entry_context_eligible": True,
        "eligibility_reason": "STRICT_ASOF_NORMAL",
    }


def _read_rows(path: Path) -> list[dict[str, object]]:
    with gzip.open(path, "rt", encoding="utf-8") as handle:
        return [json.loads(line) for line in handle if line.strip()]


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    digest.update(path.read_bytes())
    return digest.hexdigest()

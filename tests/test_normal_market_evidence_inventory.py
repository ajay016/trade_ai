"""Tests for the read-only normal-market evidence inventory."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from trading_app.data_storage.normal_market_evidence_inventories import (
    load_normal_market_evidence_inventory,
)
from trading_app.research.normal_market_evidence import (
    build_normal_market_inventory,
    inspect_normal_market_artifact,
)
from trading_app.services.normal_market_evidence_inventory import (
    run_normal_market_evidence_inventory,
)


class NormalMarketEvidenceInventoryTests(TestCase):
    def test_extracts_exact_failed_checks_from_rejected_model(self) -> None:
        with TemporaryDirectory() as name:
            root = Path(name)
            artifact = _artifact(root, "linear", _linear_report())
            evidence = inspect_normal_market_artifact(artifact)
            self.assertEqual(evidence.decision, "REJECTED")
            self.assertIn(
                "CONFIRMATION_BEATS_BEST_CONSTANT",
                evidence.reason_codes,
            )
            self.assertEqual(
                evidence.evidence["confirmation_utility_mean_ticks_per_row"],
                20.0,
            )

    def test_full_inventory_recommends_regime_adaptive_protocol_only(self) -> None:
        with TemporaryDirectory() as name:
            root = Path(name)
            records = (
                inspect_normal_market_artifact(
                    _artifact(root, "linear", _linear_report())
                ),
                inspect_normal_market_artifact(
                    _artifact(root, "dynamic", _dynamic_report())
                ),
                inspect_normal_market_artifact(
                    _artifact(root, "stability", _stability_report())
                ),
                inspect_normal_market_artifact(
                    _artifact(root, "target", _target_report())
                ),
            )
            report = build_normal_market_inventory(records)
            self.assertEqual(
                report["current_trading_model_status"],
                "NO_MODEL_APPROVED_FOR_TRADING",
            )
            self.assertEqual(report["rejected_model_count"], 2)
            self.assertEqual(
                report["next_experiment"]["protocol_family"],
                "REGIME_ADAPTIVE_TWO_SIDED_FORECAST",
            )
            self.assertFalse(report["ml_training_performed_by_inventory"])
            self.assertFalse(report["orders_enabled"])

    def test_tampered_or_future_evidence_artifact_fails_closed(self) -> None:
        with TemporaryDirectory() as name:
            root = Path(name)
            tampered = _artifact(root, "tampered", _linear_report())
            (tampered / "report.json").write_text("{}", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "hash mismatch"):
                inspect_normal_market_artifact(tampered)

            unsafe_report = _linear_report()
            unsafe_report["test_opened"] = True
            unsafe = _artifact(root, "unsafe", unsafe_report)
            with self.assertRaisesRegex(ValueError, "test_opened"):
                inspect_normal_market_artifact(unsafe)

            wrong_source_report = _linear_report()
            wrong_source_report["source"] = "unrelated_source"
            wrong_source = _artifact_with_manifest_source(
                root,
                "wrong-source",
                wrong_source_report,
                "xauusd_two_sided_linear_baseline",
            )
            with self.assertRaisesRegex(ValueError, "source does not match"):
                inspect_normal_market_artifact(wrong_source)

    def test_reviewed_dynamic_report_source_alias_is_supported(self) -> None:
        with TemporaryDirectory() as name:
            root = Path(name)
            report = _dynamic_report()
            report["source"] = "xauusd_dynamic_baseline_research_report"
            artifact = _artifact_with_manifest_source(
                root,
                "dynamic-legacy",
                report,
                "xauusd_dynamic_baseline_research",
            )
            evidence = inspect_normal_market_artifact(artifact)
            self.assertEqual(evidence.decision, "REJECTED")

    def test_service_writes_hash_verified_immutable_inventory(self) -> None:
        with TemporaryDirectory() as name:
            root = Path(name)
            artifacts = (
                _artifact(root, "linear", _linear_report()),
                _artifact(root, "dynamic", _dynamic_report()),
                _artifact(root, "stability", _stability_report()),
                _artifact(root, "target", _target_report()),
            )
            output = root / "inventories"
            manifest = run_normal_market_evidence_inventory(
                artifact_paths=artifacts,
                output_root=output,
                inventory_id="inventory-01",
            )
            loaded = load_normal_market_evidence_inventory(manifest)
            self.assertEqual(loaded["report"]["artifact_count"], 4)
            self.assertFalse(loaded["manifest"]["orders_enabled"])
            with self.assertRaises(FileExistsError):
                run_normal_market_evidence_inventory(
                    artifact_paths=artifacts,
                    output_root=output,
                    inventory_id="inventory-01",
                )

    def test_stored_inventory_tamper_is_detected(self) -> None:
        with TemporaryDirectory() as name:
            root = Path(name)
            artifacts = (
                _artifact(root, "linear", _linear_report()),
                _artifact(root, "dynamic", _dynamic_report()),
                _artifact(root, "stability", _stability_report()),
                _artifact(root, "target", _target_report()),
            )
            manifest = run_normal_market_evidence_inventory(
                artifact_paths=artifacts,
                output_root=root / "inventories",
                inventory_id="inventory-tamper",
            )
            (manifest.parent / "report.json").write_text("{}", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "hash mismatch"):
                load_normal_market_evidence_inventory(manifest)


def _artifact(root: Path, name: str, report: dict[str, object]) -> Path:
    return _artifact_with_manifest_source(
        root,
        name,
        report,
        str(report["source"]),
    )


def _artifact_with_manifest_source(
    root: Path,
    name: str,
    report: dict[str, object],
    manifest_source: str,
) -> Path:
    artifact = root / name
    artifact.mkdir()
    request = {"source": report["source"]}
    request_path = artifact / "request.json"
    report_path = artifact / "report.json"
    request_path.write_text(json.dumps(request), encoding="utf-8")
    report_path.write_text(json.dumps(report), encoding="utf-8")
    manifest = {
        "schema_version": 1,
        "source": manifest_source,
        "research_id": f"{name}-01",
        "files": {
            "request": _record(request_path),
            "report": _record(report_path),
        },
        "test_opened": False,
        "holdout_opened": False,
        "prospective_outcomes_opened": False,
        "ml_training_performed": "audit" not in str(report["source"]),
        "pnl_calculated": False,
        "orders_enabled": False,
    }
    (artifact / "manifest.json").write_text(
        json.dumps(manifest),
        encoding="utf-8",
    )
    return artifact


def _record(path: Path) -> dict[str, object]:
    return {
        "path": path.name,
        "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "bytes": path.stat().st_size,
    }


def _base(source: str) -> dict[str, object]:
    return {
        "source": source,
        "test_opened": False,
        "holdout_opened": False,
        "prospective_outcomes_opened": False,
        "pnl_calculated": False,
        "orders_enabled": False,
    }


def _linear_report() -> dict[str, object]:
    return {
        **_base("xauusd_two_sided_linear_baseline"),
        "development_gate": {
            "checks": {
                "calibration_positive_vs_no_trade": True,
                "confirmation_beats_best_constant": False,
            },
            "passed": False,
            "status": "PROMOTION_NOT_ALLOWED",
            "reason": "TWO_SIDED_LINEAR_DEVELOPMENT_GATE_FAILED",
        },
        "selection": {"metrics": {"utility_mean_ticks_per_row": 100.0}},
        "confirmation": {
            "metrics": {
                "utility_mean_ticks_per_row": 20.0,
                "references": {"best_constant_mean_ticks_per_row": 200.0},
            }
        },
    }


def _dynamic_report() -> dict[str, object]:
    return {
        **_base("xauusd_dynamic_baseline_research"),
        "model_group_summary": {"total": 20, "passed": 0, "rejected": 20},
        "coherent_branches": [{"passed": False}],
        "interpretation": {
            "status": "NO_COHERENT_DYNAMIC_BASELINE_PASSED_VALIDATION",
            "what_is_proven": "NO_BRANCH_PASSED_ALL_GROUPS",
        },
    }


def _stability_report() -> dict[str, object]:
    return {
        **_base("xauusd_two_sided_stability_audit"),
        "comparison_summary": {
            "2026-06": {
                "relationship_sign_flip_fraction": 0.59,
                "severe_distribution_shift_count": 20,
            }
        },
        "interpretation": {
            "status": "DISTRIBUTION_AND_RELATIONSHIP_INSTABILITY_DETECTED",
            "model_promotion_allowed": False,
        },
    }


def _target_report() -> dict[str, object]:
    return {
        **_base("xauusd_two_sided_target_formulation_audit"),
        "aggregate_diagnostics": {
            "pair_count": 6,
            "normalization_helped_fraction": 0.33,
            "high_giveback_fraction_of_pairs": 1.0,
            "high_stopped_winner_fraction_of_pairs": 1.0,
        },
        "interpretation": {
            "status": "FIXED_HORIZON_CLOSE_LOSES_PATH_INFORMATION",
            "target_approved": False,
        },
    }

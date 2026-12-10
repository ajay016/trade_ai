"""Tests for the locked 240-minute multi-timeframe LONG protocol."""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from trading_app.data_storage.multitimeframe_candidate_protocols import (
    load_multitimeframe_candidate_protocol,
    write_multitimeframe_candidate_protocol,
)
from trading_app.research.multitimeframe_candidate_protocol import (
    MultiTimeframeCandidateConfig,
    build_multitimeframe_candidate_protocol,
    supersede_with_execution_aware_gap_policy,
    validate_multitimeframe_candidate_protocol,
)
from trading_app.services.lock_multitimeframe_candidate_protocol import main
from trading_app.services.lock_multitimeframe_gap_policy import lock_gap_policy


class MultiTimeframeCandidateProtocolTests(TestCase):
    def test_locks_long_rule_risk_gate_and_no_execution(self) -> None:
        with TemporaryDirectory() as name:
            root = Path(name)
            protocol = build_multitimeframe_candidate_protocol(
                _source_audit(root),
                protocol_id="mtf-candidate-01",
                created_at=datetime(2026, 7, 11, tzinfo=UTC),
            )
            manifest = write_multitimeframe_candidate_protocol(
                output_root=root / "protocols", protocol=protocol
            )
            loaded = load_multitimeframe_candidate_protocol(manifest.parent)

            self.assertEqual(loaded["candidate"]["side"], "LONG")
            self.assertEqual(
                loaded["candidate"]["entry_rule"]["required_trend_directions"],
                {
                    "h1_trend_direction": 1,
                    "h4_trend_direction": 1,
                    "d1_trend_direction": 1,
                },
            )
            self.assertFalse(
                loaded["candidate"]["protective_stop"]["may_widen_after_entry"]
            )
            self.assertFalse(
                loaded["candidate"]["exit_rule_for_first_evaluation"][
                    "fixed_profit_target_enabled"
                ]
            )
            self.assertTrue(
                loaded["one_time_acceptance_gate"][
                    "stressed_cost_net_expectancy_ticks_must_be_positive"
                ]
            )
            self.assertFalse(loaded["holdout_file_opened"])
            self.assertFalse(loaded["prospective_outcomes_opened"])
            self.assertFalse(loaded["orders_enabled"])
            self.assertEqual(
                loaded["execution_assumptions"]["max_quote_gap_seconds"], 5.0
            )
            with self.assertRaises(FileExistsError):
                write_multitimeframe_candidate_protocol(
                    output_root=root / "protocols", protocol=protocol
                )

    def test_rejects_missing_repeatable_evidence_and_tampering(self) -> None:
        with TemporaryDirectory() as name:
            root = Path(name)
            audit = _source_audit(root)
            report_path = audit / "report.json"
            report = json.loads(report_path.read_text())
            report["repeatable_positive_trend_cells"] = []
            report_path.write_text(json.dumps(report), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "hash mismatch"):
                build_multitimeframe_candidate_protocol(
                    audit, protocol_id="mtf-candidate-01"
                )

    def test_rejects_unsafe_configuration(self) -> None:
        with self.assertRaisesRegex(ValueError, "minimum independent"):
            MultiTimeframeCandidateConfig(minimum_independent_positions=10)

    def test_cli_writes_once_and_duplicate_fails_closed(self) -> None:
        with TemporaryDirectory() as name:
            root = Path(name)
            arguments = [
                "--regime-audit", str(_source_audit(root)),
                "--protocol-id", "mtf-cli-01",
                "--output-root", str(root / "protocols"),
            ]
            self.assertEqual(main(arguments), 0)
            self.assertEqual(main(arguments), 2)

    def test_supersedes_with_execution_aware_gap_policy_without_lowering_gate(self) -> None:
        with TemporaryDirectory() as name:
            root = Path(name)
            base = build_multitimeframe_candidate_protocol(
                _source_audit(root),
                protocol_id="mtf-candidate-02",
                created_at=datetime(2026, 7, 11, tzinfo=UTC),
            )
            report = {
                "interpretation": {"status": "OPERATIONAL_GAP_EVIDENCE_ONLY"},
                "window_safety_by_threshold_seconds": {
                    "10": {"excluding_scheduled_closures": 46},
                    "30": {"excluding_scheduled_closures": 76},
                    "60": {"excluding_scheduled_closures": 77},
                },
            }
            amended = supersede_with_execution_aware_gap_policy(
                base,
                protocol_id="mtf-candidate-03",
                gap_audit="gap-audit-01",
                gap_manifest_sha256="a" * 64,
                gap_report_sha256="b" * 64,
                gap_report=report,
                created_at=datetime(2026, 7, 12, tzinfo=UTC),
            )

            policy = amended["execution_assumptions"]["gap_policy"]
            self.assertEqual(amended["supersedes_protocol_id"], "mtf-candidate-02")
            self.assertEqual(policy["entry_quote_freshness_seconds"], 5)
            self.assertEqual(policy["in_position_max_unobserved_seconds"], 30)
            self.assertEqual(
                amended["one_time_acceptance_gate"]["minimum_independent_positions"],
                100,
            )
            self.assertFalse(amended["orders_enabled"])
            tampered = json.loads(json.dumps(amended))
            tampered["execution_assumptions"]["gap_policy"][
                "in_position_max_unobserved_seconds"
            ] = 60
            with self.assertRaisesRegex(ValueError, "hash mismatch"):
                validate_multitimeframe_candidate_protocol(tampered)

    def test_gap_policy_service_accepts_verified_legacy_operational_artifact(self) -> None:
        with TemporaryDirectory() as name:
            root = Path(name)
            base = build_multitimeframe_candidate_protocol(
                _source_audit(root), protocol_id="mtf-candidate-02"
            )
            base_manifest = write_multitimeframe_candidate_protocol(
                output_root=root / "protocols", protocol=base
            )
            gap_root = root / "gaps" / "gap-audit-01"
            gap_root.mkdir(parents=True)
            report_path = _write_json(gap_root / "report.json", {
                "protocol_id": "mtf-candidate-02",
                "interpretation": {"status": "OPERATIONAL_GAP_EVIDENCE_ONLY"},
                "window_safety_by_threshold_seconds": {
                    "10": {"excluding_scheduled_closures": 46},
                    "30": {"excluding_scheduled_closures": 76},
                    "60": {"excluding_scheduled_closures": 77},
                },
            })
            # This reproduces the inspected real artifact's legacy manifest:
            # hashes exist, but explicit provenance flags do not.
            _write_json(gap_root / "manifest.json", {
                "source": "xauusd_multitimeframe_quote_gap_feasibility",
                "files": {
                    "report.json": {
                        "path": "report.json", "sha256": _sha256(report_path),
                    },
                },
            })

            successor_manifest = lock_gap_policy(
                base_protocol_path=base_manifest.parent,
                gap_audit=gap_root,
                output_root=root / "protocols",
                protocol_id="mtf-candidate-03",
            )
            successor = load_multitimeframe_candidate_protocol(
                successor_manifest.parent
            )
            self.assertEqual(successor["schema_version"], 2)
            self.assertEqual(
                successor["source_gap_provenance"],
                "LEGACY_EXPLICIT_FLAGS_UNAVAILABLE",
            )


def _source_audit(root: Path) -> Path:
    context = _dataset(
        root / "context",
        request={
            "broker_name": "ICMarkets",
            "broker_server": "ICMarkets-Demo",
            "broker_symbol": "XAUUSD",
            "holdout_opened": False,
            "ml_training_performed": False,
            "orders_enabled": False,
        },
    )
    paths = _dataset(
        root / "paths",
        request={
            "slippage_points_per_side": "1",
            "commission_per_lot_per_side": "0",
            "account_pricing_type": "ICMARKETS_STANDARD",
            "orders_enabled": False,
            "ml_training_performed": False,
        },
    )
    split = _dataset(
        root / "split",
        request={
            "boundaries": {"holdout_start": "2026-04-18T02:12:06+00:00"},
            "orders_enabled": False,
            "ml_training_performed": False,
        },
    )
    audit = root / "audit"
    audit.mkdir()
    request = {
        "context_dataset": str(context),
        "context_manifest_sha256": _sha256(context / "manifest.json"),
        "path_label_dataset": str(paths),
        "path_manifest_sha256": _sha256(paths / "manifest.json"),
        "split_reference": str(split),
        "split_reference_manifest_sha256": _sha256(split / "manifest.json"),
        "holdout_file_opened": False,
        "prospective_outcomes_opened": False,
        "ml_training_performed": False,
        "orders_enabled": False,
    }
    report = {
        "repeatable_positive_trend_cells": [
            {"horizon_minutes": 240, "trend_regime": "ALL_ALIGNED_LONG"},
            {"horizon_minutes": 240, "trend_regime": "HIGHER_ALIGNED_LONG"},
        ],
        "interpretation": {"promotion_allowed": False},
        "holdout_file_opened": False,
        "prospective_outcomes_opened": False,
        "ml_training_performed": False,
        "orders_enabled": False,
    }
    request_path = _write_json(audit / "request.json", request)
    report_path = _write_json(audit / "report.json", report)
    _write_json(audit / "manifest.json", {
        "source": "xauusd_multitimeframe_regime_audit",
        "files": {
            "request": {"path": request_path.name, "sha256": _sha256(request_path)},
            "report": {"path": report_path.name, "sha256": _sha256(report_path)},
        },
        "holdout_file_opened": False,
        "ml_training_performed": False,
        "orders_enabled": False,
    })
    return audit


def _dataset(path: Path, *, request: dict[str, object]) -> Path:
    path.mkdir()
    _write_json(path / "request.json", request)
    _write_json(path / "manifest.json", {"schema_version": 1})
    return path


def _write_json(path: Path, payload: dict[str, object]) -> Path:
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return path


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    digest.update(path.read_bytes())
    return digest.hexdigest()

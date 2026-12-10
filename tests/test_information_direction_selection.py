"""Tests for selecting a materially different information direction."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from trading_app.data_storage.information_direction_decisions import (
    load_information_direction_decision,
    write_information_direction_decision,
)
from trading_app.research.information_direction_selection import (
    evaluate_information_directions,
)
from trading_app.services.select_information_direction import (
    select_information_direction,
)

FLAGS = {
    "source_metadata_opened": True,
    "prior_development_reports_opened": True,
    "source_feature_values_opened": False,
    "source_target_values_opened": False,
    "source_outcome_tables_opened": False,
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


class InformationDirectionSelectionTests(TestCase):
    def test_current_evidence_selects_cross_asset_probe_not_model_training(self) -> None:
        result = evaluate_information_directions(_evidence())

        self.assertEqual(
            result["status"],
            "NO_NEW_MODEL_BRANCH_READY_CROSS_ASSET_PROBE_SELECTED",
        )
        self.assertEqual(result["selected_direction"], "INTRADAY_CROSS_ASSET_CONTEXT")
        self.assertEqual(result["selected_scope"], "FEASIBILITY_PROBE_ONLY")
        self.assertFalse(result["decision"]["new_model_branch_ready"])
        self.assertFalse(result["decision"]["new_model_training_allowed"])
        self.assertEqual(
            result["decision"]["next_action"],
            "BUILD_READ_ONLY_MT5_CROSS_ASSET_AVAILABILITY_PROBE",
        )

    def test_sufficient_new_event_microstructure_can_unlock_protocol_only(self) -> None:
        evidence = _evidence()
        evidence["tick_microstructure"].update(
            {
                "row_count": 50_000,
                "first_time": "2026-01-01T00:00:00+00:00",
                "last_time": "2026-07-01T00:00:00+00:00",
            }
        )
        evidence["historical_event_coverage"]["strict_known_fraction"] = 0.97

        result = evaluate_information_directions(evidence)

        self.assertEqual(result["status"], "NEW_INFORMATION_BRANCH_READY_FOR_PROTOCOL")
        self.assertEqual(
            result["selected_direction"],
            "LONGER_POINT_IN_TIME_EVENT_MICROSTRUCTURE",
        )
        # Even readiness only authorizes locking a protocol, never immediate training.
        self.assertFalse(result["decision"]["new_model_training_allowed"])

    def test_opened_prospective_outcomes_or_unclosed_branch_is_rejected(self) -> None:
        evidence = _evidence()
        evidence["prospective_execution"]["future_outcomes_opened"] = True
        with self.assertRaisesRegex(ValueError, "prospective outcomes"):
            evaluate_information_directions(evidence)

        evidence = _evidence()
        evidence["closed_weekly_branch"]["status"] = "OPEN"
        with self.assertRaisesRegex(ValueError, "formally closed"):
            evaluate_information_directions(evidence)

    def test_storage_is_immutable_hash_verified_and_training_sealed(self) -> None:
        with TemporaryDirectory() as name:
            root = Path(name)
            selection = evaluate_information_directions(_evidence())
            request = {
                "source": "xauusd_information_direction_decision",
                "decision_id": "direction-01",
                **FLAGS,
            }
            report = {
                "source": "xauusd_information_direction_decision",
                "decision_id": "direction-01",
                **selection,
                **FLAGS,
            }
            manifest = write_information_direction_decision(
                output_root=root,
                decision_id="direction-01",
                request=request,
                report=report,
            )
            loaded = load_information_direction_decision(manifest)
            self.assertFalse(loaded["ml_training_performed"])
            with self.assertRaises(FileExistsError):
                write_information_direction_decision(
                    output_root=root,
                    decision_id="direction-01",
                    request=request,
                    report=report,
                )
            (manifest.parent / "report.json").write_text("{}\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "hash mismatch"):
                load_information_direction_decision(manifest)

    def test_service_uses_metadata_and_prior_reports_without_feature_values(self) -> None:
        with TemporaryDirectory() as name:
            root = Path(name)
            paths = {key: root / key for key in (
                "closeout", "event", "tick", "m1", "macro", "inventory",
                "macro_model", "prospective", "cross_asset",
            )}
            for key, path in paths.items():
                if key != "cross_asset":
                    path.mkdir()
            _write(paths["closeout"] / "manifest.json", {"source": "fixture"})
            _write(paths["closeout"] / "report.json", {
                "decision": {"status": "WEEKLY_ROLLING_BRANCH_CLOSED"}
            })
            _write(paths["event"] / "manifest.json", {"source": "fixture"})
            _write(paths["event"] / "report.json", {
                "checkpoint_rows": 14_130,
                "strict_known_fraction": 0.80,
            })
            tick_file = _bytes(paths["tick"] / "features.bin")
            _write(paths["tick"] / "manifest.json", {
                "source": "xauusd_tick_microstructure_features",
                "features": {
                    "path": "features.bin", "sha256": tick_file,
                    "row_count": 17_490,
                    "first_checkpoint_time": "2026-04-06T00:00:00+00:00",
                    "last_checkpoint_time": "2026-07-02T23:55:00+00:00",
                },
                "holdout_opened": False,
                "ml_training_performed": False,
                "orders_enabled": False,
            })
            m1_file = _bytes(paths["m1"] / "features.bin")
            _write(paths["m1"] / "manifest.json", {
                "source": "xauusd_m1_checkpoint_features",
                "row_count": 706_799,
                "first_checkpoint_time": "2024-06-30T22:01:00+00:00",
                "last_checkpoint_time": "2026-06-30T00:00:00+00:00",
                "files": {"features": {"path": "features.bin", "sha256": m1_file}},
            })
            _write(paths["macro"] / "manifest.json", {
                "source": "xauusd_point_in_time_macro_features",
                "row_count": 91_567,
                "ml_training_performed": False,
                "orders_enabled": False,
            })
            _write(paths["inventory"] / "manifest.json", {"source": "fixture"})
            macro_report = {
                "promotion_summary": {"status": "PROMOTION_NOT_ALLOWED"}
            }
            _artifact(paths["macro_model"], macro_report)
            prospective_report = {
                "prospective_safe_windows": 6,
                "minimum_required_windows": 100,
                "future_outcomes_opened": False,
                "prospective_tick_scan": {
                    "last_tick_time": "2026-07-13T23:59:59+00:00",
                    "all_chunk_hashes_verified": True,
                },
            }
            _artifact(paths["prospective"], prospective_report)
            inventory = {
                "manifest": {"source": "fixture"},
                "request": {},
                "report": {
                    "artifacts": [{"decision": "REJECTED"}],
                    "development_outcomes_opened_by_inventory": False,
                },
            }
            with (
                patch(
                    "trading_app.services.select_information_direction.load_rolling_walk_forward_closeout",
                    return_value={"source": "fixture"},
                ),
                patch(
                    "trading_app.services.select_information_direction.load_historical_event_schedule_evidence",
                    return_value={"source": "fixture"},
                ),
                patch(
                    "trading_app.services.select_information_direction.load_normal_market_evidence_inventory",
                    return_value=inventory,
                ),
            ):
                manifest = select_information_direction(
                    decision_id="service-direction-01",
                    closeout_path=paths["closeout"],
                    event_evidence_path=paths["event"],
                    tick_microstructure_path=paths["tick"],
                    m1_features_path=paths["m1"],
                    macro_features_path=paths["macro"],
                    prior_inventory_path=paths["inventory"],
                    prior_macro_model_path=paths["macro_model"],
                    prospective_readiness_path=paths["prospective"],
                    cross_asset_root=paths["cross_asset"],
                    output_root=root / "output",
                )
            report = json.loads((manifest.parent / "report.json").read_text())
            self.assertEqual(
                report["decision"]["next_action"],
                "BUILD_READ_ONLY_MT5_CROSS_ASSET_AVAILABILITY_PROBE",
            )
            self.assertTrue(report["source_metadata_opened"])
            self.assertFalse(report["source_feature_values_opened"])
            self.assertFalse(report["ml_training_performed"])
            self.assertFalse(report["orders_enabled"])


def _evidence() -> dict[str, dict[str, object]]:
    return {
        "closed_weekly_branch": {"status": "WEEKLY_ROLLING_BRANCH_CLOSED"},
        "tick_microstructure": {
            "row_count": 17_490,
            "first_time": "2026-04-06T00:00:00+00:00",
            "last_time": "2026-07-02T23:55:00+00:00",
        },
        "historical_event_coverage": {
            "checkpoint_rows": 14_130,
            "strict_known_fraction": 0.7998,
        },
        "prospective_execution": {
            "safe_windows": 6,
            "minimum_required_windows": 100,
            "last_tick_time": "2026-07-13T23:59:59+00:00",
            "all_chunk_hashes_verified": True,
            "future_outcomes_opened": False,
        },
        "two_year_bars": {
            "row_count": 706_799,
            "first_time": "2024-06-30T22:01:00+00:00",
            "last_time": "2026-06-30T00:00:00+00:00",
        },
        "two_year_macro": {"row_count": 91_567},
        "prior_research": {
            "price_microstructure_rejected_branch_count": 8,
            "macro_branch_rejected": True,
            "inventory_opened_outcomes": False,
        },
        "cross_asset_intraday": {"artifact_count": 0},
    }


def _artifact(root: Path, report: object) -> None:
    _write(root / "request.json", {})
    _write(root / "report.json", report)
    _bytes(root / "models.bin")
    files = {}
    for name in ("request.json", "report.json", "models.bin"):
        path = root / name
        files[name] = {"path": name, "sha256": _sha256(path)}
    _write(root / "manifest.json", {"source": "fixture", "files": files})


def _bytes(path: Path) -> str:
    path.write_bytes(b"fixture")
    return _sha256(path)


def _write(path: Path, value: object) -> None:
    path.write_text(json.dumps(value) + "\n", encoding="utf-8")


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()

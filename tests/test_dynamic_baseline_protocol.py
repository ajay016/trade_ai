from __future__ import annotations

import gzip
import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from trading_app.data_storage.dynamic_baseline_protocols import (
    load_dynamic_baseline_protocol,
)
from trading_app.research.dynamic_baseline_protocol import (
    build_dynamic_baseline_protocol,
    validate_dynamic_baseline_protocol,
)
from trading_app.services.lock_dynamic_baseline_protocol import (
    lock_dynamic_baseline_protocol,
)


class DynamicBaselineProtocolTests(unittest.TestCase):
    def test_protocol_separates_path_stop_and_continuation_models(self) -> None:
        protocol = _protocol()

        self.assertEqual(len(protocol["model_tasks"]["ENTRY_PATH"]), 4)
        self.assertEqual(len(protocol["model_tasks"]["ENTRY_HARD_STOP"]), 8)
        self.assertEqual(len(protocol["model_tasks"]["CONTINUATION_PATH"]), 8)
        path = protocol["model_tasks"]["ENTRY_PATH"][0]
        self.assertEqual(len(path["source_probe_ids"]), 2)
        self.assertTrue(path["duplicate_target_values_must_match"])
        self.assertFalse(protocol["algorithm"]["probability_threshold_search"])
        self.assertFalse(protocol["ml_training_performed"])
        self.assertFalse(protocol["orders_enabled"])

    def test_continuation_rows_receive_equal_total_weight_per_entry(self) -> None:
        protocol = _protocol()

        weighting = protocol["imbalance_and_repeated_rows"]
        self.assertEqual(
            weighting["continuation_base_weight"],
            "ONE_DIVIDED_BY_ENTRY_CHECKPOINT_COUNT",
        )
        for group in protocol["model_tasks"]["CONTINUATION_PATH"]:
            self.assertEqual(group["group_key"], "entry_id")
            self.assertEqual(group["per_entry_total_base_weight"], 1.0)

    def test_protocol_keeps_all_future_and_execution_evidence_sealed(self) -> None:
        protocol = _protocol()

        self.assertEqual(protocol["chronology"]["fit_roles"], ["TRAIN"])
        self.assertEqual(protocol["chronology"]["evaluation_roles"], ["VALIDATION"])
        self.assertTrue(protocol["chronology"]["test_remains_sealed_until_gate"])
        self.assertEqual(
            protocol["coherent_branch_gate"][
                "maximum_branches_eligible_for_one_time_test"
            ],
            1,
        )
        self.assertFalse(protocol["test_opened"])
        self.assertFalse(protocol["holdout_opened"])
        self.assertFalse(protocol["prospective_outcomes_opened"])
        self.assertFalse(protocol["target_approved_for_trading"])

    def test_tampered_protocol_is_rejected(self) -> None:
        protocol = _protocol()
        protocol["orders_enabled"] = True

        with self.assertRaisesRegex(ValueError, "unsafe"):
            validate_dynamic_baseline_protocol(protocol)

    def test_service_verifies_dataset_and_writes_immutable_protocol(self) -> None:
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            dataset = _write_fake_dataset(root / "dataset")
            output = root / "protocols"

            manifest = lock_dynamic_baseline_protocol(
                model_dataset=dataset,
                protocol_id="baseline-v1",
                output_root=output,
            )
            loaded = load_dynamic_baseline_protocol(manifest.parent)

            self.assertEqual(loaded["status"], "LOCKED_BEFORE_BASELINE_FIT")
            self.assertEqual(
                loaded["source_row_counts"],
                {
                    "continuation_examples": 1,
                    "entry_examples": 1,
                    "feature_snapshots": 1,
                },
            )
            with self.assertRaises(FileExistsError):
                lock_dynamic_baseline_protocol(
                    model_dataset=dataset,
                    protocol_id="baseline-v1",
                    output_root=output,
                )


def _protocol() -> dict[str, object]:
    return build_dynamic_baseline_protocol(
        protocol_id="baseline-v1",
        model_dataset="dataset",
        model_dataset_manifest_sha256="a" * 64,
        model_dataset_request_sha256="b" * 64,
        model_dataset_quality_report_sha256="c" * 64,
        context_feature_names=["h1_return"],
        microstructure_feature_names=["spread_ticks"],
        risk_boundary_probe_ids=[
            "h1_range_60m_x1",
            "h1_range_60m_x1.5",
            "h4_range_240m_x1",
            "h4_range_240m_x1.5",
        ],
        source_row_counts={
            "feature_snapshots": 1,
            "entry_examples": 1,
            "continuation_examples": 1,
        },
    )


def _write_fake_dataset(root: Path) -> Path:
    root.mkdir(parents=True)
    flags = {
        "development_outcomes_opened": True,
        "microstructure_features_opened": True,
        "holdout_opened": False,
        "prospective_outcomes_opened": False,
        "ml_training_performed": False,
        "risk_variant_selection_performed": False,
        "target_approved_for_trading": False,
        "pnl_calculated": False,
        "shadow_mode_activated": False,
        "orders_enabled": False,
    }
    request = {
        "source": "xauusd_dynamic_model_ready_dataset",
        "risk_boundary_probe_ids": [
            "h1_range_60m_x1",
            "h1_range_60m_x1.5",
            "h4_range_240m_x1",
            "h4_range_240m_x1.5",
        ],
        **flags,
    }
    report = {
        "source": "xauusd_dynamic_model_ready_dataset_quality",
        "interpretation": {
            "status": "DYNAMIC_MODEL_DATASET_READY_FOR_BASELINE_PROTOCOL"
        },
        **flags,
    }
    (root / "request.json").write_text(json.dumps(request), encoding="utf-8")
    (root / "quality_report.json").write_text(json.dumps(report), encoding="utf-8")
    files: dict[str, object] = {}
    for name in ("feature_snapshots", "entry_examples", "continuation_examples"):
        path = root / f"{name}.jsonl.gz"
        with gzip.open(path, "wt", encoding="utf-8") as handle:
            handle.write("{}\n")
        files[name] = {
            "path": path.name,
            "sha256": _sha256(path),
            "row_count": 1,
        }
    manifest = {
        "source": "xauusd_dynamic_model_ready_dataset",
        "request_sha256": _sha256(root / "request.json"),
        "quality_report_sha256": _sha256(root / "quality_report.json"),
        "context_feature_names": ["h1_return"],
        "microstructure_feature_names": ["spread_ticks"],
        "files": files,
        **flags,
    }
    (root / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    return root


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


if __name__ == "__main__":
    unittest.main()

from __future__ import annotations

import gzip
import hashlib
import json
import tempfile
import unittest
from datetime import UTC, datetime, timedelta
from pathlib import Path

import numpy as np

from trading_app.data_storage.dynamic_baseline_protocols import (
    write_dynamic_baseline_protocol,
)
from trading_app.research.dynamic_baseline_protocol import (
    build_dynamic_baseline_protocol,
)
from trading_app.research.dynamic_baseline_training import (
    ModelGroupRows,
    fit_and_score_group,
)
from trading_app.services.dynamic_baseline_research import (
    run_dynamic_baseline_research,
)


class DynamicBaselineTrainingTests(unittest.TestCase):
    def test_fits_multiclass_group_on_train_and_scores_both_validations(self) -> None:
        protocol = _training_protocol()
        values: list[list[float]] = []
        targets: list[int] = []
        roles: list[list[int]] = []
        entries: list[str] = []
        for index in range(180):
            target = index % 3
            values.append([float(target * 5), float(index % 7)])
            targets.append(target)
            roles.append(
                [1, 1] if index < 60 else ([2, 1] if index < 120 else [0, 2])
            )
            entries.append(f"entry-{index}")
        rows = ModelGroupRows(
            values=np.asarray(values, dtype=np.float32),
            targets=np.asarray(targets, dtype=np.int8),
            fold_roles=np.asarray(roles, dtype=np.int8),
            entry_ids=tuple(entries),
            feature_names=("signal", "noise"),
            class_names=("FAVORABLE", "ADVERSE", "NONE"),
        )

        report, arrays = fit_and_score_group(
            rows, task="ENTRY_PATH", protocol=protocol
        )

        self.assertEqual(report["status"], "PASS")
        self.assertEqual(set(report["candidates"]["c_1"]["folds"]), {"fold_1", "fold_2"})
        self.assertTrue(arrays)
        self.assertGreater(
            report["candidates"]["c_1"]["folds"]["fold_2"]["metrics"][
                "favorable_top_decile_lift"
            ],
            1.0,
        )

    def test_end_to_end_service_fits_all_groups_and_keeps_later_evidence_sealed(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            dataset = _write_dataset(root / "dataset")
            protocol = _write_protocol(root / "protocols", dataset)

            manifest = run_dynamic_baseline_research(
                protocol_path=protocol.parent,
                research_id="dynamic-research-01",
                output_root=root / "models",
            )
            report = json.loads(
                (manifest.parent / "report.json").read_text(encoding="utf-8")
            )
            saved = json.loads(manifest.read_text(encoding="utf-8"))

            self.assertEqual(report["model_group_summary"]["total"], 20)
            self.assertTrue(report["ml_training_performed"])
            self.assertFalse(report["test_opened"])
            self.assertFalse(report["holdout_opened"])
            self.assertFalse(report["prospective_outcomes_opened"])
            self.assertFalse(report["pnl_calculated"])
            self.assertFalse(report["orders_enabled"])
            self.assertTrue(saved["ml_training_performed"])
            self.assertFalse(saved["orders_enabled"])
            self.assertTrue((manifest.parent / "models.npz").is_file())
            with self.assertRaises(FileExistsError):
                run_dynamic_baseline_research(
                    protocol_path=protocol.parent,
                    research_id="dynamic-research-01",
                    output_root=root / "models",
                )


def _training_protocol() -> dict[str, object]:
    protocol = build_dynamic_baseline_protocol(
        protocol_id="training-test",
        model_dataset="dataset",
        model_dataset_manifest_sha256="a" * 64,
        model_dataset_request_sha256="b" * 64,
        model_dataset_quality_report_sha256="c" * 64,
        context_feature_names=["context"],
        microstructure_feature_names=["micro"],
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
    protocol["algorithm"]["regularization_c_grid"] = [1.0]
    protocol["algorithm"]["maximum_iterations"] = 100
    gate = protocol["rejection_gates"]["multiclass_each_fold"]
    gate.update(
        {
            "minimum_validation_rows": 20,
            "minimum_validation_rows_per_class": 5,
            "minimum_macro_f1_gain_over_prior_argmax": 0.0,
            "minimum_balanced_accuracy": 0.3,
            "maximum_log_loss_ratio_to_prior": 1.1,
            "maximum_brier_ratio_to_prior": 1.1,
            "maximum_expected_calibration_error": 1.0,
            "minimum_favorable_top_decile_lift": 1.0,
        }
    )
    _rehash(protocol)
    return protocol


def _write_protocol(output: Path, dataset: Path) -> Path:
    manifest = json.loads((dataset / "manifest.json").read_text(encoding="utf-8"))
    protocol = build_dynamic_baseline_protocol(
        protocol_id="dynamic-protocol-01",
        model_dataset=str(dataset),
        model_dataset_manifest_sha256=_sha256(dataset / "manifest.json"),
        model_dataset_request_sha256=manifest["request_sha256"],
        model_dataset_quality_report_sha256=manifest["quality_report_sha256"],
        context_feature_names=["context"],
        microstructure_feature_names=["micro"],
        risk_boundary_probe_ids=[
            "h1_range_60m_x1",
            "h1_range_60m_x1.5",
            "h4_range_240m_x1",
            "h4_range_240m_x1.5",
        ],
        source_row_counts={
            key: value["row_count"] for key, value in manifest["files"].items()
        },
    )
    protocol["algorithm"]["regularization_c_grid"] = [0.1]
    protocol["algorithm"]["maximum_iterations"] = 20
    _rehash(protocol)
    return write_dynamic_baseline_protocol(output_root=output, protocol=protocol)


def _write_dataset(root: Path) -> Path:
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
    probes = (
        "h1_range_60m_x1",
        "h1_range_60m_x1.5",
        "h4_range_240m_x1",
        "h4_range_240m_x1.5",
    )
    feature_rows: list[dict[str, object]] = []
    entry_rows: list[dict[str, object]] = []
    continuation_rows: list[dict[str, object]] = []
    start = datetime(2026, 4, 1, tzinfo=UTC)
    for index in range(30):
        timestamp = (start + timedelta(minutes=index * 5)).isoformat()
        roles = (
            {"fold_1": "TRAIN", "fold_2": "TRAIN"}
            if index < 10
            else (
                {"fold_1": "VALIDATION", "fold_2": "TRAIN"}
                if index < 20
                else {"fold_1": "EXCLUDED", "fold_2": "VALIDATION"}
            )
        )
        path_class = (
            "FAVORABLE_FIRST_OR_ONLY"
            if index % 3 == 0
            else (
                "ADVERSE_FIRST_OR_ONLY" if index % 3 == 1 else "NO_PROBE_REACHED"
            )
        )
        feature_rows.append(
            {
                "record_type": "MODEL_FEATURE_SNAPSHOT",
                "feature_checkpoint_time": timestamp,
                "context_features": {"context": float(index % 3)},
                "microstructure_features": {"micro": float(index % 5)},
            }
        )
        for side in ("LONG", "SHORT"):
            for probe in probes:
                horizon = 60 if probe.startswith("h1_") else 240
                multiplier = 1.5 if probe.endswith("x1.5") else 1.0
                entry_id = f"{timestamp}|{side}|{probe}"
                geometry = {
                    "entry_fill_ticks": 300000.0,
                    "estimated_round_trip_cost_ticks": 10.0,
                    "pre_entry_volatility_ticks": 100.0,
                    "hard_stop_distance_ticks": 100.0 * multiplier,
                    "favorable_probe_distance_ticks": 100.0,
                    "adverse_probe_distance_ticks": 100.0,
                }
                entry_rows.append(
                    {
                        "record_type": "ENTRY_MODEL_EXAMPLE",
                        "entry_id": entry_id,
                        "feature_checkpoint_time": timestamp,
                        "side": side,
                        "risk_boundary_probe_id": probe,
                        "maximum_horizon_minutes": horizon,
                        "fold_roles": roles,
                        "known_geometry": geometry,
                        "future_targets": {
                            "opportunity_class": path_class,
                            "hard_stop_touched": index % 2 == 0,
                        },
                    }
                )
                continuation_rows.append(
                    {
                        "record_type": "CONTINUATION_MODEL_EXAMPLE",
                        "entry_id": entry_id,
                        "feature_checkpoint_time": timestamp,
                        "side": side,
                        "risk_boundary_probe_id": probe,
                        "maximum_horizon_minutes": horizon,
                        "fold_roles": roles,
                        "known_position_state": {
                            "checkpoint_minutes": 5,
                            "immediate_executable_close_net_ticks": float(index - 15),
                            "hard_stop_headroom_ticks": 80.0,
                        },
                        "future_targets": {"remaining_path_class": path_class},
                    }
                )
    files = {
        "feature_snapshots": _write_rows(root / "features.jsonl.gz", feature_rows),
        "entry_examples": _write_rows(root / "entries.jsonl.gz", entry_rows),
        "continuation_examples": _write_rows(
            root / "continuations.jsonl.gz", continuation_rows
        ),
    }
    request = {
        "risk_boundary_probe_ids": list(probes),
        **flags,
    }
    report = {
        "interpretation": {
            "status": "DYNAMIC_MODEL_DATASET_READY_FOR_BASELINE_PROTOCOL"
        },
        **flags,
    }
    (root / "request.json").write_text(json.dumps(request), encoding="utf-8")
    (root / "quality_report.json").write_text(json.dumps(report), encoding="utf-8")
    manifest = {
        "source": "xauusd_dynamic_model_ready_dataset",
        "dataset_id": "fake-dynamic-dataset",
        "request_sha256": _sha256(root / "request.json"),
        "quality_report_sha256": _sha256(root / "quality_report.json"),
        "context_feature_names": ["context"],
        "microstructure_feature_names": ["micro"],
        "files": files,
        **flags,
    }
    (root / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    return root


def _write_rows(path: Path, rows: list[dict[str, object]]) -> dict[str, object]:
    with gzip.open(path, "wt", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row) + "\n")
    return {"path": path.name, "sha256": _sha256(path), "row_count": len(rows)}


def _rehash(protocol: dict[str, object]) -> None:
    protocol.pop("protocol_sha256", None)
    protocol["protocol_sha256"] = hashlib.sha256(
        json.dumps(protocol, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


if __name__ == "__main__":
    unittest.main()

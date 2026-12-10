"""Tests for two-sided target scale and path diagnostics."""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

import numpy as np

from trading_app.data_storage.two_sided_forecast_datasets import (
    write_two_sided_forecast_dataset,
)
from trading_app.research.two_sided_target_formulation import (
    TargetAuditConfig,
    TargetSeries,
    audit_target_formulations,
)
from trading_app.services.two_sided_target_formulation_audit import (
    run_two_sided_target_formulation_audit,
)


class TargetFormulationResearchTests(TestCase):
    def test_config_rejects_overlapping_complete_and_partial_months(self) -> None:
        with self.assertRaisesRegex(ValueError, "overlap"):
            TargetAuditConfig(("2026-04", "2026-05"), ("2026-05",))

    def test_detects_scale_sensitivity_and_fixed_close_giveback(self) -> None:
        months = np.asarray(
            ["2026-04"] * 100 + ["2026-05"] * 100 + ["2026-06"] * 100
        )
        scales = np.repeat(np.asarray([10.0, 20.0, 30.0]), 100)
        pattern = np.tile(np.asarray([-1.0, 3.0]), 150)
        close = scales * pattern
        mfe = scales * 4.0
        series = {
            (horizon, side): TargetSeries(
                close_net_ticks=close,
                best_exit_net_ticks=mfe,
                mfe_ticks=mfe,
                mae_ticks=scales,
                round_trip_cost_ticks=np.ones(300),
                volatility_scale_ticks=scales,
                stop_distance_ticks={
                    1.5: scales * 1.5,
                    2.0: scales * 2.0,
                },
                stop_touched={
                    1.5: np.ones(300, dtype=np.bool_),
                    2.0: np.ones(300, dtype=np.bool_),
                },
            )
            for horizon in (15, 60, 240)
            for side in ("LONG", "SHORT")
        }
        result = audit_target_formulations(
            months=months,
            series=series,
            horizons=(15, 60, 240),
            stop_multipliers=(1.5, 2.0),
            config=TargetAuditConfig(("2026-04", "2026-05", "2026-06")),
        )
        aggregate = result["aggregate_diagnostics"]
        self.assertEqual(aggregate["normalization_helped_count"], 6)
        self.assertEqual(aggregate["high_giveback_count"], 6)
        self.assertEqual(
            result["interpretation"]["status"],
            "SCALE_AND_FIXED_CLOSE_PATH_SENSITIVITY_DETECTED",
        )


class TargetFormulationServiceTests(TestCase):
    def test_writes_diagnostic_without_training_or_target_selection(self) -> None:
        with TemporaryDirectory() as name:
            root = Path(name)
            dataset = _write_dataset(root)
            stability = _write_stability_reference(
                root / "stability", _sha256(dataset / "manifest.json")
            )
            manifest_path = run_two_sided_target_formulation_audit(
                dataset=dataset,
                stability_artifact=stability,
                output_root=root / "audits",
                audit_id="target-audit-01",
            )
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            report = json.loads(
                (manifest_path.parent / "report.json").read_text(encoding="utf-8")
            )
            self.assertEqual(report["data_loading"]["rows"], 120)
            self.assertTrue(manifest["development_outcomes_opened"])
            self.assertFalse(manifest["ml_training_performed"])
            self.assertFalse(manifest["target_selection_performed"])
            self.assertFalse(manifest["target_approved"])
            self.assertFalse(manifest["prospective_outcomes_opened"])
            self.assertFalse(manifest["pnl_calculated"])
            self.assertFalse(manifest["orders_enabled"])
            with self.assertRaises(FileExistsError):
                run_two_sided_target_formulation_audit(
                    dataset=dataset,
                    stability_artifact=stability,
                    output_root=root / "audits",
                    audit_id="target-audit-01",
                )


def _write_dataset(root: Path) -> Path:
    feature_names = ["m15_range_ticks", "h1_range_ticks", "h4_range_ticks"]
    context = root / "context"
    context.mkdir()
    context_manifest = {
        "schema_version": 1,
        "source": "xauusd_multitimeframe_context",
        "feature_names": feature_names,
    }
    context_path = context / "manifest.json"
    context_path.write_text(json.dumps(context_manifest), encoding="utf-8")
    context_hash = _sha256(context_path)
    rows = []
    for month, scale in ((4, 10.0), (5, 20.0), (6, 30.0)):
        start = datetime(2026, month, 10, tzinfo=UTC)
        for index in range(40):
            direction = -1.0 if index % 2 == 0 else 3.0
            rows.append(
                _row(
                    start + timedelta(minutes=5 * index),
                    scale=scale,
                    direction=direction,
                )
            )
    flags = {
        "holdout_opened": False,
        "prospective_outcomes_opened": False,
        "ml_training_performed": False,
        "pnl_calculated": False,
        "orders_enabled": False,
    }
    manifest_path = write_two_sided_forecast_dataset(
        output_root=root / "datasets",
        dataset_id="source-01",
        request={
            "source": "xauusd_two_sided_tick_forecast_dataset",
            "multitimeframe_context": str(context),
            "multitimeframe_manifest_sha256": context_hash,
            "development_start": "2026-04-01T00:00:00+00:00",
            "development_end_exclusive": "2026-07-01T00:00:00+00:00",
            "prospective_holdout_start": "2026-07-06T00:00:00+00:00",
            "forecast_horizons_minutes": [15, 60, 240],
            "stop_range_multipliers": [1.5, 2.0],
            **flags,
        },
        quality_report={"source": "quality", **flags},
        rows=rows,
    )
    return manifest_path.parent


def _row(checkpoint: datetime, *, scale: float, direction: float) -> dict[str, object]:
    close = scale * direction
    horizons = {
        str(horizon): {
            "horizon_close_net_ticks": close,
            "best_exit_net_ticks": scale * 4,
            "worst_exit_net_ticks": -scale,
            "mfe_ticks": scale * 4,
            "mae_ticks": scale,
            "protective_stop_paths": [
                {"distance_ticks": scale * 1.5, "touched": True},
                {"distance_ticks": scale * 2.0, "touched": True},
            ],
        }
        for horizon in (15, 60, 240)
    }
    return {
        "checkpoint_time": checkpoint.isoformat(),
        "features": {
            "m15_range_ticks": scale,
            "h1_range_ticks": scale,
            "h4_range_ticks": scale,
        },
        "estimated_round_trip_cost_ticks": 1.0,
        "long": {"horizons": horizons},
        "short": {"horizons": horizons},
        "fold_roles": {
            str(horizon): {"fold_1": "TRAIN", "fold_2": "TRAIN"}
            for horizon in (15, 60, 240)
        },
    }


def _write_stability_reference(root: Path, dataset_hash: str) -> Path:
    root.mkdir()
    request = {"dataset_manifest_sha256": dataset_hash}
    report = {
        "dataset_manifest_sha256": dataset_hash,
        "interpretation": {
            "status": "DISTRIBUTION_AND_RELATIONSHIP_INSTABILITY_DETECTED"
        },
    }
    (root / "request.json").write_text(json.dumps(request), encoding="utf-8")
    (root / "report.json").write_text(json.dumps(report), encoding="utf-8")
    files = {
        name: {"path": path.name, "sha256": _sha256(path)}
        for name, path in {
            "request": root / "request.json",
            "report": root / "report.json",
        }.items()
    }
    manifest = {
        "source": "xauusd_two_sided_stability_audit",
        "audit_id": "stability-01",
        "files": files,
        "holdout_opened": False,
        "prospective_outcomes_opened": False,
        "ml_training_performed": False,
        "feature_selection_performed": False,
        "candidate_selected": False,
        "pnl_calculated": False,
        "orders_enabled": False,
    }
    (root / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    return root


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()

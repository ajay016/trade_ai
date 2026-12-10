"""Tests for the development-only two-sided stability audit."""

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
from trading_app.research.two_sided_stability import (
    StabilityAuditConfig,
    audit_two_sided_stability,
)
from trading_app.services.two_sided_stability_audit import (
    run_two_sided_stability_audit,
)


class TwoSidedStabilityResearchTests(TestCase):
    def test_config_rejects_invalid_threshold_order(self) -> None:
        with self.assertRaisesRegex(ValueError, "ordered"):
            StabilityAuditConfig("2026-04", moderate_psi=0.3, severe_psi=0.2)

    def test_detects_feature_shift_and_reversed_outcome_relationship(self) -> None:
        base = np.linspace(-1, 1, 300)
        values = np.column_stack(
            (
                np.concatenate((base, base, base)),
                np.concatenate((base, base, base + 4)),
            )
        )
        months = np.asarray(["2026-04"] * 300 + ["2026-05"] * 300 + ["2026-06"] * 300)
        reference_target = 100 * base
        long_target = np.concatenate((reference_target, reference_target, -reference_target))
        targets = {}
        for horizon in (15, 60, 240):
            targets[(horizon, "LONG")] = long_target
            targets[(horizon, "SHORT")] = -long_target
        result = audit_two_sided_stability(
            feature_names=("relationship_signal", "distribution_shift"),
            values=values,
            months=months,
            targets=targets,
            horizons=(15, 60, 240),
            config=StabilityAuditConfig("2026-04"),
        )
        june = result["comparison_summary"]["2026-06"]
        self.assertGreater(june["severe_distribution_shift_count"], 0)
        self.assertGreaterEqual(june["relationship_sign_flip_fraction"], 0.25)
        self.assertEqual(
            result["interpretation"]["status"],
            "DISTRIBUTION_AND_RELATIONSHIP_INSTABILITY_DETECTED",
        )


class TwoSidedStabilityServiceTests(TestCase):
    def test_writes_diagnostic_without_training_selection_or_prospective_access(self) -> None:
        with TemporaryDirectory() as name:
            root = Path(name)
            dataset = _write_dataset(root)
            dataset_hash = _sha256(dataset / "manifest.json")
            linear = _write_rejected_model(
                root / "linear",
                "linear-01",
                dataset_hash,
                "xauusd_two_sided_linear_baseline",
            )
            boosted = _write_rejected_model(
                root / "boosted",
                "boosted-01",
                dataset_hash,
                "xauusd_two_sided_boosted_baseline",
            )
            manifest_path = run_two_sided_stability_audit(
                dataset=dataset,
                linear_artifact=linear,
                boosted_artifact=boosted,
                output_root=root / "audits",
                audit_id="stability-01",
            )
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            report = json.loads(
                (manifest_path.parent / "report.json").read_text(encoding="utf-8")
            )
            self.assertEqual(
                report["month_row_counts"],
                {"2026-04": 120, "2026-05": 120, "2026-06": 120},
            )
            self.assertTrue(manifest["development_outcomes_opened"])
            self.assertFalse(manifest["prospective_outcomes_opened"])
            self.assertFalse(manifest["ml_training_performed"])
            self.assertFalse(manifest["feature_selection_performed"])
            self.assertFalse(manifest["candidate_selected"])
            self.assertFalse(manifest["pnl_calculated"])
            self.assertFalse(manifest["orders_enabled"])
            with self.assertRaises(FileExistsError):
                run_two_sided_stability_audit(
                    dataset=dataset,
                    linear_artifact=linear,
                    boosted_artifact=boosted,
                    output_root=root / "audits",
                    audit_id="stability-01",
                )


def _write_dataset(root: Path) -> Path:
    context = root / "context"
    context.mkdir()
    context_manifest = {
        "schema_version": 1,
        "source": "xauusd_multitimeframe_context",
        "feature_names": ["signal"],
    }
    context_manifest_path = context / "manifest.json"
    context_manifest_path.write_text(json.dumps(context_manifest), encoding="utf-8")
    context_hash = _sha256(context_manifest_path)
    rows = []
    for month in (4, 5, 6):
        start = datetime(2026, month, 10, tzinfo=UTC)
        for index in range(120):
            signal = -1.0 if index % 2 == 0 else 1.0
            long_ticks = 8.0 if signal > 0 else -4.0
            short_ticks = -4.0 if signal > 0 else 8.0
            rows.append(
                {
                    "checkpoint_time": (start + timedelta(minutes=5 * index)).isoformat(),
                    "features": {"signal": signal},
                    "estimated_round_trip_cost_ticks": 2.0,
                    "long": {
                        "horizons": {
                            str(horizon): {"horizon_close_net_ticks": long_ticks}
                            for horizon in (15, 60, 240)
                        }
                    },
                    "short": {
                        "horizons": {
                            str(horizon): {"horizon_close_net_ticks": short_ticks}
                            for horizon in (15, 60, 240)
                        }
                    },
                    "fold_roles": {
                        str(horizon): {"fold_1": "TRAIN", "fold_2": "TRAIN"}
                        for horizon in (15, 60, 240)
                    },
                }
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
            **flags,
        },
        quality_report={"source": "quality", **flags},
        rows=rows,
    )
    return manifest_path.parent


def _write_rejected_model(
    root: Path,
    research_id: str,
    dataset_hash: str,
    source: str,
) -> Path:
    root.mkdir()
    request = {"dataset_manifest_sha256": dataset_hash}
    report = {
        "development_gate": {"status": "PROMOTION_NOT_ALLOWED"},
        "confirmation": {"metrics": {"utility_mean_ticks_per_row": -1.0}},
    }
    (root / "request.json").write_text(json.dumps(request), encoding="utf-8")
    (root / "report.json").write_text(json.dumps(report), encoding="utf-8")
    (root / "models.bin").write_bytes(b"trusted-test-placeholder")
    files = {
        name: {"path": path.name, "sha256": _sha256(path)}
        for name, path in {
            "request": root / "request.json",
            "report": root / "report.json",
            "models": root / "models.bin",
        }.items()
    }
    manifest = {
        "source": source,
        "research_id": research_id,
        "files": files,
        "holdout_opened": False,
        "prospective_outcomes_opened": False,
        "orders_enabled": False,
    }
    (root / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    return root


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()

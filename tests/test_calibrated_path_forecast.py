"""Tests for forecast-first calibrated LONG/SHORT path research."""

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
from trading_app.research.calibrated_path_forecast import (
    fit_calibrated_binary_candidates,
)
from trading_app.research.calibrated_path_forecast_protocol import (
    build_calibrated_path_forecast_protocol,
    validate_calibrated_path_forecast_protocol,
)
from trading_app.services.calibrated_path_forecast_research import (
    run_calibrated_path_forecast_research,
)
from trading_app.services.lock_calibrated_path_forecast_protocol import (
    lock_calibrated_path_forecast_protocol,
)


class CalibratedPathForecastTests(TestCase):
    def test_protocol_is_forecast_first_and_hash_bound(self) -> None:
        protocol = _protocol()
        self.assertFalse(
            protocol["target_contract"]["stop_or_take_profit_selected_before_forecast"]
        )
        self.assertEqual(protocol["excluded_input_fields"], ["close_price"])
        altered = json.loads(json.dumps(protocol))
        altered["test_opened"] = True
        with self.assertRaises(ValueError):
            validate_calibrated_path_forecast_protocol(altered)

    def test_later_train_calibrates_without_validation_selection(self) -> None:
        rng = np.random.default_rng(1729)
        values = rng.normal(size=(900, 3))
        probability = 1.0 / (1.0 + np.exp(-1.4 * values[:, 0]))
        target = (rng.random(900) < probability).astype(np.int8)
        report, model = fit_calibrated_binary_candidates(
            fit_values=values[:500],
            fit_target=target[:500],
            calibration_values=values[500:700],
            calibration_target=target[500:700],
            validation_values=values[700:],
            validation_target=target[700:],
            full_train_target=target[:700],
            ranker_config={
                "max_iter": 50,
                "learning_rate": 0.05,
                "max_leaf_nodes": 7,
                "min_samples_leaf": 20,
                "l2_regularization": 1.0,
                "random_seed": 1729,
                "early_stopping": False,
            },
            gates={
                "minimum_validation_rows": 100,
                "minimum_positive_and_negative_rows": 20,
                "minimum_roc_auc": 0.55,
                "minimum_top_decile_lift": 1.05,
                "maximum_brier_ratio_to_train_prior": 1.0,
                "maximum_log_loss_ratio_to_train_prior": 1.0,
                "maximum_expected_calibration_error": 0.15,
            },
        )
        predicted = model.predict_probability(values[700:])
        self.assertTrue(np.all((predicted > 0) & (predicted < 1)))
        self.assertFalse(report["validation_used_for_variant_selection"])
        self.assertEqual(
            report["variant_selected_using"],
            "LATER_TRAIN_CALIBRATED_BRIER_ONLY",
        )

    def test_end_to_end_keeps_later_evidence_and_trading_closed(self) -> None:
        with TemporaryDirectory() as name:
            root = Path(name)
            dataset = _write_dataset(root)
            protocol_manifest = lock_calibrated_path_forecast_protocol(
                dataset=dataset,
                protocol_id="path-protocol-01",
                output_root=root / "protocols",
            )
            artifact_manifest = run_calibrated_path_forecast_research(
                protocol_path=protocol_manifest.parent,
                research_id="path-research-01",
                output_root=root / "models",
            )
            report = json.loads(
                (artifact_manifest.parent / "report.json").read_text(encoding="utf-8")
            )
            manifest = json.loads(artifact_manifest.read_text(encoding="utf-8"))
            self.assertEqual(report["model_group_summary"]["total"], 6)
            self.assertFalse(report["test_opened"])
            self.assertFalse(report["holdout_opened"])
            self.assertFalse(report["prospective_outcomes_opened"])
            self.assertFalse(report["trade_plan_created"])
            self.assertFalse(report["orders_enabled"])
            self.assertTrue(report["ml_training_performed"])
            self.assertEqual(
                manifest["files"]["report"]["sha256"],
                _sha256(artifact_manifest.parent / "report.json"),
            )
            with self.assertRaises(FileExistsError):
                run_calibrated_path_forecast_research(
                    protocol_path=protocol_manifest.parent,
                    research_id="path-research-01",
                    output_root=root / "models",
                )


def _protocol() -> dict[str, object]:
    return build_calibrated_path_forecast_protocol(
        protocol_id="protocol-01",
        dataset="data/example",
        dataset_manifest_sha256="a" * 64,
        dataset_request_sha256="b" * 64,
        dataset_quality_report_sha256="c" * 64,
        feature_names=(
            "close_price",
            "signal",
            "m15_range_ticks",
            "h1_range_ticks",
            "h4_range_ticks",
        ),
        source_row_count=100,
    )


def _write_dataset(root: Path) -> Path:
    context = root / "context"
    context.mkdir()
    context_manifest = {
        "feature_names": [
            "close_price",
            "signal",
            "m15_range_ticks",
            "h1_range_ticks",
            "h4_range_ticks",
        ]
    }
    context_manifest_path = context / "manifest.json"
    context_manifest_path.write_text(
        json.dumps(context_manifest) + "\n", encoding="utf-8"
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
        dataset_id="forecast-01",
        request={
            "source": "xauusd_two_sided_tick_forecast_dataset",
            "multitimeframe_context": str(context),
            "multitimeframe_manifest_sha256": _sha256(context_manifest_path),
            **flags,
        },
        quality_report={
            "source": "xauusd_two_sided_tick_forecast_quality",
            "interpretation": {"status": "DEVELOPMENT_TARGETS_READY"},
            **flags,
        },
        rows=_rows(),
    )
    return manifest_path.parent


def _rows() -> list[dict[str, object]]:
    start = datetime(2026, 1, 1, tzinfo=UTC)
    result: list[dict[str, object]] = []
    for index in range(120):
        checkpoint = start + timedelta(hours=6 * index)
        long_positive = index % 2 == 0
        result.append(
            {
                "checkpoint_time": checkpoint.isoformat(),
                "features": {
                    "close_price": 3000 + index,
                    "signal": 1.0 if long_positive else -1.0,
                    "m15_range_ticks": 10.0,
                    "h1_range_ticks": 20.0,
                    "h4_range_ticks": 40.0,
                },
                "estimated_round_trip_cost_ticks": 2.0,
                "long": {
                    "horizons": {
                        str(horizon): _target(long_positive, horizon)
                        for horizon in (15, 60, 240)
                    }
                },
                "short": {
                    "horizons": {
                        str(horizon): _target(not long_positive, horizon)
                        for horizon in (15, 60, 240)
                    }
                },
                "fold_roles": {
                    str(horizon): {
                        "fold_1": (
                            "TRAIN"
                            if index < 60
                            else "VALIDATION"
                            if index < 90
                            else "EXCLUDED"
                        ),
                        "fold_2": "TRAIN" if index < 90 else "VALIDATION",
                    }
                    for horizon in (15, 60, 240)
                },
            }
        )
    return result


def _target(positive: bool, horizon: int) -> dict[str, float]:
    scale = horizon / 15
    return {
        "horizon_close_net_ticks": (8.0 if positive else -8.0) * scale,
        "mfe_ticks": (20.0 if positive else 3.0) * scale,
        "mae_ticks": (3.0 if positive else 20.0) * scale,
    }


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()

"""Tests for the paired full-path plus microstructure information set."""

from __future__ import annotations

import gzip
import hashlib
import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from trading_app.data_storage.calibrated_path_forecast_datasets import (
    write_calibrated_path_forecast_dataset,
)
from trading_app.data_storage.tick_microstructure import (
    write_tick_microstructure_dataset,
)
from trading_app.data_storage.two_sided_forecast_datasets import (
    write_two_sided_forecast_dataset,
)
from trading_app.services.calibrated_path_forecast_dataset import (
    build_calibrated_path_forecast_dataset,
)
from trading_app.services.lock_calibrated_path_forecast_protocol import (
    lock_calibrated_path_forecast_protocol,
)


class CalibratedPathForecastDatasetTests(TestCase):
    def test_join_is_paired_checkpoint_exclusive_and_immutable(self) -> None:
        with TemporaryDirectory() as name:
            root = Path(name)
            forecast = _write_forecast(root)
            micro = _write_microstructure(root)
            manifest_path = build_calibrated_path_forecast_dataset(
                forecast_dataset=forecast,
                microstructure_dataset=micro,
                dataset_id="paired-01",
                output_root=root / "paired",
            )
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            report = json.loads(
                (manifest_path.parent / "quality_report.json").read_text(
                    encoding="utf-8"
                )
            )
            self.assertEqual(manifest["files"]["forecast_rows"]["row_count"], 3)
            self.assertEqual(
                report["build_counts"]["skipped_missing_or_degraded_microstructure"],
                1,
            )
            with gzip.open(
                manifest_path.parent / "forecast_rows.jsonl.gz",
                "rt",
                encoding="utf-8",
            ) as handle:
                row = json.loads(next(handle))
            self.assertEqual(
                row["microstructure_latest_allowed_tick_time_exclusive"],
                row["checkpoint_time"],
            )
            self.assertIn("micro_signal", row["features"])
            self.assertEqual(
                row["long"]["horizons"]["15"]["horizon_close_net_ticks"], 8.0
            )
            with self.assertRaises(FileExistsError):
                build_calibrated_path_forecast_dataset(
                    forecast_dataset=forecast,
                    microstructure_dataset=micro,
                    dataset_id="paired-01",
                    output_root=root / "paired",
                )

    def test_same_rows_lock_context_and_enriched_protocols(self) -> None:
        with TemporaryDirectory() as name:
            root = Path(name)
            paired = build_calibrated_path_forecast_dataset(
                forecast_dataset=_write_forecast(root),
                microstructure_dataset=_write_microstructure(root),
                dataset_id="paired-01",
                output_root=root / "paired",
            ).parent
            context_manifest = lock_calibrated_path_forecast_protocol(
                dataset=paired,
                protocol_id="context-01",
                feature_set="SOURCE_CONTEXT",
                output_root=root / "protocols",
            )
            enriched_manifest = lock_calibrated_path_forecast_protocol(
                dataset=paired,
                protocol_id="enriched-01",
                feature_set="CONTEXT_PLUS_MICROSTRUCTURE",
                output_root=root / "protocols",
            )
            context = json.loads(
                (context_manifest.parent / "protocol.json").read_text(encoding="utf-8")
            )
            enriched = json.loads(
                (enriched_manifest.parent / "protocol.json").read_text(
                    encoding="utf-8"
                )
            )
            self.assertEqual(context["source_row_count"], enriched["source_row_count"])
            self.assertEqual(context["information_set"], "CONTEXT_ONLY")
            self.assertEqual(
                enriched["information_set"], "CONTEXT_PLUS_MICROSTRUCTURE"
            )
            self.assertEqual(
                len(enriched["feature_names"]),
                len(context["feature_names"]) + 1,
            )

    def test_writer_rejects_feature_drift_and_nonchronology(self) -> None:
        flags = {
            "holdout_opened": False,
            "prospective_outcomes_opened": False,
            "ml_training_performed": False,
            "pnl_calculated": False,
            "orders_enabled": False,
        }
        with TemporaryDirectory() as name:
            root = Path(name)
            with self.assertRaisesRegex(ValueError, "feature inventory"):
                write_calibrated_path_forecast_dataset(
                    output_root=root,
                    dataset_id="feature-drift",
                    request=flags,
                    quality_report=flags,
                    rows=[
                        {
                            "checkpoint_time": "2026-04-01T00:00:00+00:00",
                            "features": {"context": 1.0},
                        }
                    ],
                    context_feature_names=("context",),
                    microstructure_feature_names=("micro",),
                )
            with self.assertRaisesRegex(ValueError, "uniquely chronological"):
                write_calibrated_path_forecast_dataset(
                    output_root=root,
                    dataset_id="duplicate-time",
                    request=flags,
                    quality_report=flags,
                    rows=[
                        {
                            "checkpoint_time": "2026-04-01T00:00:00+00:00",
                            "features": {"context": 1.0, "micro": 2.0},
                        },
                        {
                            "checkpoint_time": "2026-04-01T00:00:00+00:00",
                            "features": {"context": 3.0, "micro": 4.0},
                        },
                    ],
                    context_feature_names=("context",),
                    microstructure_feature_names=("micro",),
                )


def _write_forecast(root: Path) -> Path:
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
    manifest = write_two_sided_forecast_dataset(
        output_root=root / "forecast",
        dataset_id="forecast-01",
        request={
            "source": "xauusd_two_sided_tick_forecast_dataset",
            "protocol_manifest_sha256": "a" * 64,
            "tick_request_sha256": "b" * 64,
            "multitimeframe_context": str(context),
            "multitimeframe_manifest_sha256": _sha256(context_manifest_path),
            **flags,
        },
        quality_report={
            "source": "xauusd_two_sided_tick_forecast_quality",
            "interpretation": {"status": "DEVELOPMENT_TARGETS_READY"},
            **flags,
        },
        rows=_forecast_rows(),
    )
    return manifest.parent


def _write_microstructure(root: Path) -> Path:
    flags = {
        "holdout_opened": False,
        "ml_training_performed": False,
        "orders_enabled": False,
    }
    return write_tick_microstructure_dataset(
        output_root=root / "micro",
        dataset_id="micro-01",
        request={
            "source": "xauusd_generation2_tick_microstructure_features",
            "protocol_manifest_sha256": "a" * 64,
            "tick_request_sha256": "b" * 64,
            "barrier_labels_opened": False,
            "lifecycle_labels_opened": False,
            **flags,
        },
        report={
            "source": "xauusd_generation2_tick_microstructure_quality",
            "quality_counts": {"OK": 3, "DEGRADED": 1},
            **flags,
        },
        rows=_micro_rows(),
        feature_names=("micro_signal",),
    ).parent


def _forecast_rows() -> list[dict[str, object]]:
    start = datetime(2026, 4, 1, tzinfo=UTC)
    rows: list[dict[str, object]] = []
    for index in range(4):
        checkpoint = start + timedelta(hours=index)
        target = {
            "horizon_close_net_ticks": 8.0 if index % 2 == 0 else -8.0,
            "mfe_ticks": 20.0,
            "mae_ticks": 3.0,
        }
        rows.append(
            {
                "checkpoint_time": checkpoint.isoformat(),
                "features": {
                    "close_price": 3000.0 + index,
                    "signal": float(index),
                    "m15_range_ticks": 10.0,
                    "h1_range_ticks": 20.0,
                    "h4_range_ticks": 40.0,
                },
                "estimated_round_trip_cost_ticks": 2.0,
                "long": {
                    "horizons": {
                        str(horizon): dict(target) for horizon in (15, 60, 240)
                    }
                },
                "short": {
                    "horizons": {
                        str(horizon): dict(target) for horizon in (15, 60, 240)
                    }
                },
                "fold_roles": {
                    str(horizon): {
                        "fold_1": "TRAIN",
                        "fold_2": "TRAIN",
                    }
                    for horizon in (15, 60, 240)
                },
            }
        )
    return rows


def _micro_rows() -> list[dict[str, object]]:
    start = datetime(2026, 4, 1, tzinfo=UTC)
    result = []
    for index in range(4):
        checkpoint = start + timedelta(hours=index)
        result.append(
            {
                "checkpoint_time": checkpoint.isoformat(),
                "latest_allowed_tick_time_exclusive": checkpoint.isoformat(),
                "quality_state": "DEGRADED" if index == 1 else "OK",
                "features": {"micro_signal": float(index)},
                "fold_roles": {"fold_1": "TRAIN", "fold_2": "TRAIN"},
            }
        )
    return result


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()

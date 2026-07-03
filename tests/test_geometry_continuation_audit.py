"""Tests for the no-model fixed-barrier geometry and continuation audit."""

from __future__ import annotations

import gzip
import hashlib
import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from trading_app.data_storage.barrier_labels import write_barrier_label_dataset
from trading_app.data_storage.model_dataset import write_model_dataset
from trading_app.services.geometry_continuation_audit import (
    run_geometry_continuation_audit,
)

START = datetime(2024, 1, 1, tzinfo=UTC)
SOURCE_FIELDS = {
    "source_dataset": "shared-m1-source",
    "source_request_sha256": "source-request-hash",
    "source_chunk_manifest_sha256": {"chunk": "chunk-hash"},
    "broker_name": "ICMarkets",
    "broker_server": "ICMarkets-Demo",
    "broker_symbol": "XAUUSD",
}


class GeometryContinuationAuditTests(TestCase):
    def test_measures_cost_noise_and_continuation_without_opening_holdout(self) -> None:
        with TemporaryDirectory() as name:
            root = Path(name)
            barrier = _write_barrier_dataset(root)
            model = _write_model_dataset(root, barrier)
            paths = _write_path_dataset(root)
            model_manifest = json.loads((model / "manifest.json").read_text(encoding="utf-8"))
            # If the audit accidentally opens HOLDOUT this invalid gzip causes a failure.
            (model / model_manifest["files"]["HOLDOUT"]["path"]).write_bytes(b"not gzip")

            manifest_path = run_geometry_continuation_audit(
                model_dataset=model,
                path_label_dataset=paths,
                barrier_label_dataset=barrier,
                output_root=root / "audits",
                diagnostic_id="geometry-audit-01",
            )
            report = json.loads(
                (manifest_path.parent / "report.json").read_text(encoding="utf-8")
            )
            request = json.loads(
                (manifest_path.parent / "request.json").read_text(encoding="utf-8")
            )
            candidate = report["candidates"]["volatility_15m_stop1_target15_h60"]
            continuation = candidate["continuation_after_target"]["LONG"]["240"]

            self.assertEqual(report["row_count"], 6)
            self.assertEqual(candidate["estimated_cost_to_target_ratio"]["p50"], 0.5)
            self.assertEqual(continuation["continued_after_target_rate"], 1.0)
            self.assertEqual(continuation["additional_mfe_ticks"]["p50"], 10.0)
            self.assertFalse(request["holdout_file_opened"])
            self.assertFalse(report["holdout_file_opened"])
            self.assertFalse(report["ml_training_performed"])
            with self.assertRaises(FileExistsError):
                run_geometry_continuation_audit(
                    model_dataset=model,
                    path_label_dataset=paths,
                    barrier_label_dataset=barrier,
                    output_root=root / "audits",
                    diagnostic_id="geometry-audit-01",
                )


def _write_barrier_dataset(root: Path) -> Path:
    output = root / "barrier"
    write_barrier_label_dataset(
        output_root=output,
        dataset_id="barrier-01",
        request={
            **SOURCE_FIELDS,
            "point": "0.01",
            "tick_size": "0.01",
            "tick_value_per_lot": "1",
            "slippage_points_per_side": "1",
            "commission_per_lot_per_side": "1",
            "candidates": [
                {
                    "candidate_id": "volatility_15m_stop1_target15_h60",
                    "lookback_minutes": 15,
                },
                {
                    "candidate_id": "volatility_60m_stop1_target2_h240",
                    "lookback_minutes": 60,
                },
            ],
        },
        rows=[
            {
                "checkpoint_time": START.isoformat(),
                "candidate_id": "dummy",
                "censor_reason": "COMPLETE",
                "best_action": "NO_EDGE",
                "long": {"outcome": "TIMEOUT"},
                "short": {"outcome": "TIMEOUT"},
            }
        ],
    )
    return output / "barrier-01"


def _write_model_dataset(root: Path, barrier: Path) -> Path:
    output = root / "model"
    rows = []
    offset = 0
    for split in ("TRAIN", "VALIDATION", "TEST", "HOLDOUT"):
        for candidate_id in (
            "volatility_15m_stop1_target15_h60",
            "volatility_60m_stop1_target2_h240",
        ):
            rows.append(_model_row(split, candidate_id, START + timedelta(hours=offset)))
        offset += 1
    request = {
        "barrier_manifest_sha256": _sha256(barrier / "manifest.json"),
        "boundaries": {"holdout_start": (START + timedelta(days=10)).isoformat()},
        "orders_enabled": False,
        "ml_training_performed": False,
    }
    write_model_dataset(
        output_root=output,
        dataset_id="model-01",
        request=request,
        rows=rows,
        feature_names=(
            "close_price",
            "spread_points",
            "high_low_range_1m",
            "avg_range_15m",
            "avg_range_60m",
            "session_asia",
            "session_london",
            "session_new_york",
        ),
        quality_filter_counts={},
    )
    return output / "model-01"


def _model_row(split: str, candidate_id: str, checkpoint: datetime) -> dict[str, object]:
    return {
        "checkpoint_time": checkpoint.isoformat(),
        "split": split,
        "candidate_id": candidate_id,
        "max_horizon_minutes": 60 if "15m" in candidate_id else 240,
        "features": {
            "close_price": 100.0,
            "spread_points": 1,
            "high_low_range_1m": 0.001,
            "avg_range_15m": 0.001,
            "avg_range_60m": 0.002,
            "session_asia": 1,
            "session_london": 0,
            "session_new_york": 0,
        },
        "stop_distance_ticks": 10,
        "target_distance_ticks": 10,
        "target_action": "GOOD_LONG",
        "long": {
            "outcome": "TARGET_FIRST",
            "event_time_minutes": 5,
            "net_price_ticks": "7",
        },
        "short": {
            "outcome": "STOP_FIRST",
            "event_time_minutes": 4,
            "net_price_ticks": "-12",
        },
    }


def _write_path_dataset(root: Path) -> Path:
    target = root / "paths"
    target.mkdir()
    (target / "request.json").write_text(
        json.dumps({"schema_version": 1, **SOURCE_FIELDS}, indent=2) + "\n",
        encoding="utf-8",
    )
    files = {}
    for horizon in (60, 240, 1440):
        path = target / f"labels_{horizon}m.jsonl.gz"
        with gzip.open(path, "wt", encoding="utf-8") as handle:
            for offset in range(4):
                row = {
                    "checkpoint_time": (START + timedelta(hours=offset)).isoformat(),
                    "horizon_minutes": horizon,
                    "censor_reason": "COMPLETE",
                    "long": {
                        "net_price_ticks": "15",
                        "mfe_ticks": "20",
                        "mae_ticks": "4",
                        "mfe_time_minutes": 20,
                        "mae_time_minutes": 3,
                    },
                    "short": {
                        "net_price_ticks": "-10",
                        "mfe_ticks": "2",
                        "mae_ticks": "15",
                        "mfe_time_minutes": 2,
                        "mae_time_minutes": 10,
                    },
                }
                handle.write(json.dumps(row) + "\n")
        files[str(horizon)] = {"path": path.name, "sha256": _sha256(path)}
    (target / "manifest.json").write_text(
        json.dumps(
            {
                "schema_version": 1,
                "source": "xauusd_m1_bar_path_labels",
                "files": files,
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    return target


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()

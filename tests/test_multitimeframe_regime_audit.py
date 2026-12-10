"""Tests for the development-only multi-timeframe regime audit."""

from __future__ import annotations

import gzip
import hashlib
import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from trading_app.data_storage.features import write_feature_dataset
from trading_app.research.multitimeframe_regimes import classify_regimes
from trading_app.services.multitimeframe_regime_audit import run_multitimeframe_regime_audit

START = datetime(2025, 1, 1, tzinfo=UTC)
BROKER = {
    "broker_name": "ICMarkets",
    "broker_server": "ICMarkets-Demo",
    "broker_symbol": "XAUUSD",
}


class MultiTimeframeRegimeAuditTests(TestCase):
    def test_classifies_aligned_and_cost_context(self) -> None:
        features = _features(1, spread=3, volatility=20)
        regimes = classify_regimes(
            features,
            volatility_thresholds=(10, 30),
            spread_thresholds=(2, 5),
        )
        self.assertEqual(regimes["trend_regime"], "ALL_ALIGNED_LONG")
        self.assertEqual(regimes["volatility_regime"], "MEDIUM")
        self.assertEqual(regimes["spread_regime"], "MEDIUM")

    def test_writes_immutable_report_without_opening_holdout_or_training(self) -> None:
        with TemporaryDirectory() as name:
            root = Path(name)
            context = _write_context(root)
            paths = _write_paths(root)
            split = _write_split_reference(root)
            manifest_path = run_multitimeframe_regime_audit(
                context_dataset=context,
                path_label_dataset=paths,
                split_reference=split,
                output_root=root / "audits",
                diagnostic_id="regimes-01",
                sample_interval_minutes=15,
            )
            report = json.loads((manifest_path.parent / "report.json").read_text())
            request = json.loads((manifest_path.parent / "request.json").read_text())
            manifest = json.loads(manifest_path.read_text())

            self.assertEqual(report["joined_label_rows_by_period"], {
                "CALIBRATION": 800,
                "CONFIRMATION": 800,
            })
            self.assertEqual(len(report["repeatable_positive_trend_cells"]), 2)
            self.assertEqual(
                report["interpretation"]["status"],
                "REPEATABLE_REGIME_REFERENCE_FOUND",
            )
            selected = report["periods"]["CONFIRMATION"]["240"]["trend_regime"][
                "ALL_ALIGNED_LONG"
            ]
            self.assertEqual(
                selected["trend_reference_rate_by_minimum_net_ticks"]["0"], 1.0
            )
            self.assertFalse(request["holdout_file_opened"])
            self.assertFalse(report["prospective_outcomes_opened"])
            self.assertFalse(manifest["ml_training_performed"])
            self.assertFalse(manifest["orders_enabled"])
            with self.assertRaises(FileExistsError):
                run_multitimeframe_regime_audit(
                    context_dataset=context,
                    path_label_dataset=paths,
                    split_reference=split,
                    output_root=root / "audits",
                    diagnostic_id="regimes-01",
                )


def _write_context(root: Path) -> Path:
    rows = []
    for index in range(400):
        checkpoint = START + timedelta(minutes=15 * index)
        rows.append(_context_row(checkpoint, 1))
    for index in range(400, 800):
        checkpoint = START + timedelta(minutes=15 * index)
        rows.append(_context_row(checkpoint, 1))
    output = root / "context"
    write_feature_dataset(
        output_root=output,
        dataset_id="context-01",
        request={
            **BROKER,
            "holdout_opened": False,
            "ml_training_performed": False,
            "orders_enabled": False,
        },
        rows=rows,
        feature_names=tuple(_features(1).keys()),
        source="xauusd_multitimeframe_context",
    )
    return output / "context-01"


def _context_row(checkpoint: datetime, direction: int) -> dict[str, object]:
    return {
        "checkpoint_time": checkpoint.isoformat(),
        "quality_state": "OK",
        "missing_feature_reasons": {},
        "features": _features(direction),
    }


def _features(direction: int, *, spread: int = 3, volatility: int = 20) -> dict[str, object]:
    values: dict[str, object] = {
        "spread_points": spread,
        "h1_avg_m1_range_ticks": volatility,
        "session_asia": 0,
        "session_london": 1,
        "session_new_york": 1,
    }
    for timeframe in ("m15", "m30", "h1", "h4", "d1"):
        values[f"{timeframe}_trend_direction"] = direction
    return values


def _write_paths(root: Path) -> Path:
    target = root / "paths"
    target.mkdir()
    (target / "request.json").write_text(
        json.dumps({**BROKER, "orders_enabled": False}), encoding="utf-8"
    )
    files = {}
    for horizon in (60, 240):
        path = target / f"labels_{horizon}.jsonl.gz"
        with gzip.open(path, "wt", encoding="utf-8") as handle:
            for index in range(800):
                checkpoint = START + timedelta(minutes=15 * index)
                handle.write(json.dumps({
                    "checkpoint_time": checkpoint.isoformat(),
                    "censor_reason": "COMPLETE",
                    "long": {"net_price_ticks": "10"},
                    "short": {"net_price_ticks": "-12"},
                }) + "\n")
        files[str(horizon)] = {"path": path.name, "sha256": _sha256(path)}
    (target / "manifest.json").write_text(json.dumps({
        "source": "xauusd_m1_bar_path_labels", "files": files,
    }), encoding="utf-8")
    return target


def _write_split_reference(root: Path) -> Path:
    target = root / "split"
    target.mkdir()
    (target / "request.json").write_text(json.dumps({
        "boundaries": {
            "test_start": (START + timedelta(minutes=15 * 400)).isoformat(),
            "holdout_start": (START + timedelta(days=20)).isoformat(),
        }
    }), encoding="utf-8")
    (target / "manifest.json").write_text(json.dumps({
        "files": {"HOLDOUT": {"path": "holdout.jsonl.gz", "sha256": "unopened"}}
    }), encoding="utf-8")
    (target / "holdout.jsonl.gz").write_bytes(b"not gzip")
    return target


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    digest.update(path.read_bytes())
    return digest.hexdigest()

"""Audit cost-clearing XAUUSD movement by multi-timeframe regime, without ML."""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import sys
from contextlib import ExitStack
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Iterator, Mapping

from trading_app.data_storage.diagnostic_reports import write_diagnostic_report
from trading_app.research.multitimeframe_regimes import (
    DEFAULT_NET_THRESHOLDS,
    quantile_pair,
    summarize_regime_rows,
)

DEFAULT_HORIZONS = (60, 240)


def run_multitimeframe_regime_audit(
    *,
    context_dataset: Path,
    path_label_dataset: Path,
    split_reference: Path,
    output_root: Path,
    diagnostic_id: str,
    horizons: tuple[int, ...] = DEFAULT_HORIZONS,
    sample_interval_minutes: int = 15,
) -> Path:
    """Write a development-only audit; no model or HOLDOUT file is opened."""

    context_manifest, context_request = _manifest_request(context_dataset)
    path_manifest, path_request = _manifest_request(path_label_dataset)
    _, split_request = _manifest_request(split_reference)
    _validate_sources(context_manifest, context_request, path_manifest, path_request)
    if sample_interval_minutes <= 0:
        raise ValueError("sample interval must be positive")
    selected_horizons = tuple(sorted(set(horizons)))
    if not selected_horizons or any(str(value) not in path_manifest["files"] for value in selected_horizons):
        raise ValueError("requested horizon is missing from path labels")

    context_path = _verified_file(context_dataset, context_manifest["files"]["features"])
    path_paths = {
        horizon: _verified_file(path_label_dataset, path_manifest["files"][str(horizon)])
        for horizon in selected_horizons
    }
    test_start = datetime.fromisoformat(split_request["boundaries"]["test_start"])
    holdout_start = datetime.fromisoformat(split_request["boundaries"]["holdout_start"])
    volatility, spreads, calibration_count = _calibration_values(
        context_path,
        test_start=test_start,
        sample_interval_minutes=sample_interval_minutes,
    )
    volatility_thresholds = quantile_pair(volatility)
    spread_thresholds = quantile_pair(spreads)
    summary = summarize_regime_rows(
        _joined_rows(
            context_path=context_path,
            path_paths=path_paths,
            test_start=test_start,
            holdout_start=holdout_start,
            sample_interval_minutes=sample_interval_minutes,
        ),
        volatility_thresholds=volatility_thresholds,
        spread_thresholds=spread_thresholds,
    )
    repeated = summary["repeatable_positive_trend_cells"]
    report = {
        "schema_version": 1,
        "diagnostic_id": diagnostic_id,
        "purpose": "MEASURE_COST_CLEARING_MOVEMENT_BY_PREDECLARED_MULTITIMEFRAME_REGIME",
        "calibration_context_rows": calibration_count,
        "test_start": test_start.isoformat(),
        "holdout_start": holdout_start.isoformat(),
        "sample_interval_minutes": sample_interval_minutes,
        "horizons_minutes": list(selected_horizons),
        "net_opportunity_thresholds_ticks": list(DEFAULT_NET_THRESHOLDS),
        "calibration_thresholds": {
            "h1_avg_m1_range_ticks_tertiles": list(volatility_thresholds),
            "spread_points_tertiles": list(spread_thresholds),
        },
        **summary,
        "interpretation": {
            "status": (
                "REPEATABLE_REGIME_REFERENCE_FOUND"
                if repeated else "NO_REPEATABLE_REGIME_REFERENCE_FOUND"
            ),
            "promotion_allowed": False,
            "reason": "NO_TRAINING_DIAGNOSTIC_ONLY",
            "hindsight_oracle_is_tradeable": False,
        },
        "holdout_file_opened": False,
        "prospective_outcomes_opened": False,
        "ml_training_performed": False,
        "orders_enabled": False,
    }
    request = {
        "schema_version": 1,
        "source": "xauusd_multitimeframe_regime_audit",
        "diagnostic_id": diagnostic_id,
        "context_dataset": str(context_dataset),
        "context_manifest_sha256": _sha256(context_dataset / "manifest.json"),
        "path_label_dataset": str(path_label_dataset),
        "path_manifest_sha256": _sha256(path_label_dataset / "manifest.json"),
        "split_reference": str(split_reference),
        "split_reference_manifest_sha256": _sha256(split_reference / "manifest.json"),
        "development_periods_opened": ["TRAIN", "VALIDATION", "TEST"],
        "holdout_file_opened": False,
        "prospective_outcomes_opened": False,
        "ml_training_performed": False,
        "orders_enabled": False,
    }
    return write_diagnostic_report(
        output_root=output_root,
        diagnostic_id=diagnostic_id,
        request=request,
        report=report,
        artifact_source="xauusd_multitimeframe_regime_audit",
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--context", type=Path, required=True)
    parser.add_argument("--path-labels", type=Path, required=True)
    parser.add_argument("--split-reference", type=Path, required=True)
    parser.add_argument("--diagnostic-id", required=True)
    parser.add_argument("--horizons", default="60,240")
    parser.add_argument("--sample-interval-minutes", type=int, default=15)
    parser.add_argument(
        "--output-root", type=Path,
        default=Path("data/research/xauusd/multitimeframe_regimes"),
    )
    args = parser.parse_args(argv)
    try:
        path = run_multitimeframe_regime_audit(
            context_dataset=args.context,
            path_label_dataset=args.path_labels,
            split_reference=args.split_reference,
            output_root=args.output_root,
            diagnostic_id=args.diagnostic_id,
            horizons=tuple(int(value.strip()) for value in args.horizons.split(",") if value.strip()),
            sample_interval_minutes=args.sample_interval_minutes,
        )
        report = json.loads((path.parent / "report.json").read_text(encoding="utf-8"))
    except (FileExistsError, KeyError, OSError, TypeError, ValueError, json.JSONDecodeError) as exc:
        print(f"multi-timeframe regime audit failed safely: {exc}", file=sys.stderr)
        return 2
    print(
        f"regime audit calibration_rows={report['calibration_context_rows']} "
        f"joined={report['joined_label_rows_by_period']}"
    )
    print(
        f"status={report['interpretation']['status']} "
        f"repeatable_cells={len(report['repeatable_positive_trend_cells'])} "
        "holdout_opened=False training=False orders=False"
    )
    for cell in report["repeatable_positive_trend_cells"]:
        print(
            f"horizon={cell['horizon_minutes']} regime={cell['trend_regime']} "
            f"calibration_net={cell['calibration_mean_net_ticks']} "
            f"confirmation_net={cell['confirmation_mean_net_ticks']}"
        )
    print(f"wrote multi-timeframe regime audit {path.parent}")
    return 0


def _calibration_values(
    path: Path, *, test_start: datetime, sample_interval_minutes: int,
) -> tuple[list[float], list[float], int]:
    volatility: list[float] = []
    spreads: list[float] = []
    for row in _gzip_rows(path):
        checkpoint = datetime.fromisoformat(str(row["checkpoint_time"]))
        if checkpoint >= test_start:
            break
        if row.get("quality_state") != "OK" or checkpoint.minute % sample_interval_minutes:
            continue
        features = row["features"]
        volatility.append(float(features["h1_avg_m1_range_ticks"]))
        spreads.append(float(features["spread_points"]))
    return volatility, spreads, len(volatility)


def _joined_rows(
    *, context_path: Path, path_paths: Mapping[int, Path], test_start: datetime,
    holdout_start: datetime, sample_interval_minutes: int,
) -> Iterator[tuple[str, int, Mapping[str, Any], Mapping[str, Any]]]:
    """Stream exact timestamp joins and stop before any HOLDOUT outcome."""

    with ExitStack() as stack:
        iterators = {
            horizon: (json.loads(line) for line in stack.enter_context(gzip.open(path, "rt", encoding="utf-8")))
            for horizon, path in path_paths.items()
        }
        current = {horizon: next(rows, None) for horizon, rows in iterators.items()}
        for context in _gzip_rows(context_path):
            checkpoint_text = str(context["checkpoint_time"])
            checkpoint = datetime.fromisoformat(checkpoint_text)
            if checkpoint >= holdout_start:
                break
            if context.get("quality_state") != "OK" or checkpoint.minute % sample_interval_minutes:
                continue
            period = "CALIBRATION" if checkpoint < test_start else "CONFIRMATION"
            for horizon, rows in iterators.items():
                while current[horizon] is not None and str(current[horizon]["checkpoint_time"]) < checkpoint_text:
                    current[horizon] = next(rows, None)
                # Purging protects the HOLDOUT boundary from future horizon leakage.
                if checkpoint + timedelta(minutes=horizon) >= holdout_start:
                    continue
                label = current[horizon]
                if (
                    label is not None
                    and str(label["checkpoint_time"]) == checkpoint_text
                    and label.get("censor_reason") == "COMPLETE"
                    and label.get("long", {}).get("net_price_ticks") is not None
                    and label.get("short", {}).get("net_price_ticks") is not None
                ):
                    yield period, horizon, context["features"], label


def _validate_sources(
    context_manifest: Mapping[str, Any], context_request: Mapping[str, Any],
    path_manifest: Mapping[str, Any], path_request: Mapping[str, Any],
) -> None:
    if context_manifest.get("source") != "xauusd_multitimeframe_context":
        raise ValueError("context dataset has the wrong source type")
    if path_manifest.get("source") != "xauusd_m1_bar_path_labels":
        raise ValueError("path-label dataset has the wrong source type")
    for field in ("broker_name", "broker_server", "broker_symbol"):
        if context_request.get(field) != path_request.get(field):
            raise ValueError(f"context/path-label broker identity differs: {field}")
    if context_request.get("holdout_opened") is not False or context_request.get("orders_enabled") is not False:
        raise ValueError("context dataset safety flags are invalid")
    if path_request.get("orders_enabled") is not False:
        raise ValueError("path-label dataset has orders enabled")


def _manifest_request(dataset: Path) -> tuple[dict[str, Any], dict[str, Any]]:
    manifest = dataset / "manifest.json"
    request = dataset / "request.json"
    if not manifest.is_file() or not request.is_file():
        raise ValueError(f"dataset is missing manifest/request: {dataset}")
    return json.loads(manifest.read_text(encoding="utf-8")), json.loads(request.read_text(encoding="utf-8"))


def _verified_file(dataset: Path, record: Mapping[str, Any]) -> Path:
    path = dataset / str(record["path"])
    if not path.is_file() or _sha256(path) != record["sha256"]:
        raise ValueError(f"dataset file is missing or has a hash mismatch: {path}")
    return path


def _gzip_rows(path: Path) -> Iterator[dict[str, Any]]:
    with gzip.open(path, "rt", encoding="utf-8") as handle:
        for line in handle:
            yield json.loads(line)


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


if __name__ == "__main__":
    raise SystemExit(main())

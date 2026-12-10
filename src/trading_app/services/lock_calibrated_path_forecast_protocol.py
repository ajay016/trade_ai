"""Lock the forecast-first calibrated XAUUSD development experiment."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Any, Mapping

from trading_app.data_storage.calibrated_path_forecast_protocols import (
    write_calibrated_path_forecast_protocol,
)
from trading_app.research.calibrated_path_forecast_protocol import (
    build_calibrated_path_forecast_protocol,
)


def lock_calibrated_path_forecast_protocol(
    *,
    dataset: Path,
    protocol_id: str,
    feature_set: str = "SOURCE_CONTEXT",
    output_root: Path = Path("data/research_protocols/xauusd/path_forecasts"),
) -> Path:
    """Bind the frozen forecast design to one verified full-path dataset."""

    root = dataset if dataset.is_dir() else dataset.parent
    manifest_path = root / "manifest.json"
    request_path = root / "request.json"
    quality_path = root / "quality_report.json"
    manifest = _read_json(manifest_path)
    request = _read_json(request_path)
    quality = _read_json(quality_path)
    source = str(manifest.get("source"))
    if source not in {
        "xauusd_two_sided_tick_forecast_dataset",
        "xauusd_calibrated_path_forecast_v2_dataset",
    }:
        raise ValueError("unsupported calibrated path source dataset")
    if manifest.get("request_sha256") != _sha256(request_path):
        raise ValueError("calibrated path source request hash mismatch")
    if manifest.get("quality_report_sha256") != _sha256(quality_path):
        raise ValueError("calibrated path source quality hash mismatch")
    for payload in (manifest, request, quality):
        _require_safe_source(payload)
    expected_status = (
        "DEVELOPMENT_TARGETS_READY"
        if source == "xauusd_two_sided_tick_forecast_dataset"
        else "PAIRED_FORECAST_INFORMATION_SETS_READY"
    )
    if quality.get("interpretation", {}).get("status") != expected_status:
        raise ValueError("calibrated path source quality gate did not pass")
    record = manifest.get("files", {}).get("forecast_rows")
    if not isinstance(record, Mapping):
        raise ValueError("calibrated path source rows are missing")
    rows_path = root / str(record["path"])
    if _sha256(rows_path) != record["sha256"]:
        raise ValueError("calibrated path source rows hash mismatch")
    if source == "xauusd_two_sided_tick_forecast_dataset":
        if feature_set != "SOURCE_CONTEXT":
            raise ValueError("original forecast source supports context features only")
        context_root = Path(str(request["multitimeframe_context"]))
        context_manifest_path = context_root / "manifest.json"
        if _sha256(context_manifest_path) != request["multitimeframe_manifest_sha256"]:
            raise ValueError("calibrated path context manifest changed")
        context_manifest = _read_json(context_manifest_path)
        feature_names = context_manifest["feature_names"]
        information_set = "CONTEXT_ONLY"
    elif feature_set == "SOURCE_CONTEXT":
        feature_names = manifest["context_feature_names"]
        information_set = "CONTEXT_ONLY"
    elif feature_set == "CONTEXT_PLUS_MICROSTRUCTURE":
        feature_names = manifest["feature_names"]
        information_set = "CONTEXT_PLUS_MICROSTRUCTURE"
    else:
        raise ValueError("calibrated path feature set is invalid")
    protocol = build_calibrated_path_forecast_protocol(
        protocol_id=protocol_id,
        dataset=str(root),
        dataset_manifest_sha256=_sha256(manifest_path),
        dataset_request_sha256=manifest["request_sha256"],
        dataset_quality_report_sha256=manifest["quality_report_sha256"],
        feature_names=feature_names,
        source_row_count=int(record["row_count"]),
        information_set=information_set,
    )
    return write_calibrated_path_forecast_protocol(
        output_root=output_root, protocol=protocol
    )


def _require_safe_source(payload: Mapping[str, Any]) -> None:
    for key in (
        "holdout_opened",
        "prospective_outcomes_opened",
        "ml_training_performed",
        "pnl_calculated",
        "orders_enabled",
    ):
        if payload.get(key) is not False:
            raise ValueError(f"unsafe calibrated path source flag: {key}")


def _read_json(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError(f"JSON document is not an object: {path}")
    return value


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, required=True)
    parser.add_argument("--protocol-id", required=True)
    parser.add_argument(
        "--feature-set",
        choices=("SOURCE_CONTEXT", "CONTEXT_PLUS_MICROSTRUCTURE"),
        default="SOURCE_CONTEXT",
    )
    args = parser.parse_args(argv)
    try:
        manifest = lock_calibrated_path_forecast_protocol(
            dataset=args.dataset,
            protocol_id=args.protocol_id,
            feature_set=args.feature_set,
        )
    except (FileExistsError, KeyError, OSError, TypeError, ValueError) as exc:
        print(f"calibrated path protocol failed safely: {exc}", file=sys.stderr)
        return 2
    print("status=LOCKED_BEFORE_CALIBRATED_PATH_FIT")
    print("targets binary=2 regression=3 sides=2 horizons=3 folds=2")
    information_set = (
        "CONTEXT_PLUS_MICROSTRUCTURE"
        if args.feature_set == "CONTEXT_PLUS_MICROSTRUCTURE"
        else "CONTEXT_ONLY"
    )
    print(f"information_set={information_set}")
    print("training=False test=False holdout=False prospective=False orders=False")
    print(f"wrote calibrated path protocol {manifest.parent}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

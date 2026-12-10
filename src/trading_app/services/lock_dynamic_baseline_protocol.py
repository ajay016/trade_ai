"""Lock the first dynamic entry/risk/continuation baseline experiment."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Any, Mapping

from trading_app.data_storage.dynamic_baseline_protocols import (
    write_dynamic_baseline_protocol,
)
from trading_app.research.dynamic_baseline_protocol import (
    build_dynamic_baseline_protocol,
)

_SAFE_FLAGS = {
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


def lock_dynamic_baseline_protocol(
    *,
    model_dataset: Path,
    protocol_id: str,
    output_root: Path = Path("data/research_protocols/xauusd/dynamic_models"),
) -> Path:
    """Bind the predeclared experiment to one verified model-ready dataset."""

    root = model_dataset if model_dataset.is_dir() else model_dataset.parent
    manifest = _read_json(root / "manifest.json")
    request = _read_json(root / "request.json")
    report = _read_json(root / "quality_report.json")
    if manifest.get("source") != "xauusd_dynamic_model_ready_dataset":
        raise ValueError("unexpected dynamic model-ready dataset source")
    if manifest.get("request_sha256") != _sha256(root / "request.json"):
        raise ValueError("dynamic model-ready request hash mismatch")
    if manifest.get("quality_report_sha256") != _sha256(root / "quality_report.json"):
        raise ValueError("dynamic model-ready quality report hash mismatch")
    for source in (manifest, request, report):
        _require_safe_source(source)
    if report.get("interpretation", {}).get("status") != (
        "DYNAMIC_MODEL_DATASET_READY_FOR_BASELINE_PROTOCOL"
    ):
        raise ValueError("dynamic model-ready quality gate did not pass")
    files = manifest.get("files", {})
    for name in ("feature_snapshots", "entry_examples", "continuation_examples"):
        record = files.get(name)
        if not isinstance(record, Mapping):
            raise ValueError(f"dynamic model-ready dataset is missing {name}")
        path = root / str(record["path"])
        if _sha256(path) != record["sha256"]:
            raise ValueError(f"dynamic model-ready {name} hash mismatch")
        if int(record.get("row_count", 0)) <= 0:
            raise ValueError(f"dynamic model-ready {name} is empty")
    source_counts = {
        key: int(record["row_count"]) for key, record in files.items()
    }
    protocol = build_dynamic_baseline_protocol(
        protocol_id=protocol_id,
        model_dataset=str(root),
        model_dataset_manifest_sha256=_sha256(root / "manifest.json"),
        model_dataset_request_sha256=manifest["request_sha256"],
        model_dataset_quality_report_sha256=manifest["quality_report_sha256"],
        context_feature_names=manifest["context_feature_names"],
        microstructure_feature_names=manifest["microstructure_feature_names"],
        risk_boundary_probe_ids=request["risk_boundary_probe_ids"],
        source_row_counts=source_counts,
    )
    return write_dynamic_baseline_protocol(output_root=output_root, protocol=protocol)


def _require_safe_source(source: Mapping[str, Any]) -> None:
    for key, expected in _SAFE_FLAGS.items():
        if source.get(key) is not expected:
            raise ValueError(f"unsafe dynamic model-ready flag: {key}")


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
    parser.add_argument("--model-dataset", type=Path, required=True)
    parser.add_argument("--protocol-id", required=True)
    args = parser.parse_args(argv)
    try:
        manifest = lock_dynamic_baseline_protocol(
            model_dataset=args.model_dataset,
            protocol_id=args.protocol_id,
        )
    except (FileExistsError, KeyError, OSError, TypeError, ValueError) as exc:
        print(f"dynamic baseline protocol failed safely: {exc}", file=sys.stderr)
        return 2
    print("status=LOCKED_BEFORE_BASELINE_FIT")
    print("models entry_path=4 entry_stop=8 continuation_path=8")
    print("training=False test=False holdout=False prospective=False orders=False")
    print(f"wrote dynamic baseline protocol {manifest.parent}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

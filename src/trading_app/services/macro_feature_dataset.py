"""Build leakage-safe macro features for lifecycle development checkpoints."""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Sequence

from trading_app.data_storage.macro_features import write_macro_feature_dataset
from trading_app.data_storage.macro_snapshots import load_macro_snapshot
from trading_app.research.macro_features import (
    MACRO_FEATURE_NAMES,
    MacroFeatureStats,
    generate_macro_feature_rows,
)

_SPLITS = ("TRAIN", "VALIDATION", "TEST")


def build_macro_feature_dataset(
    *,
    macro_snapshot: Path,
    lifecycle_dataset: Path,
    asof_audit: Path,
    output_root: Path,
    dataset_id: str,
) -> Path:
    """Verify the passed coverage gate and create development-only features."""

    macro_observations, macro_manifest = load_macro_snapshot(macro_snapshot)
    macro_manifest_path = macro_snapshot / "manifest.json"
    lifecycle_manifest_path = lifecycle_dataset / "manifest.json"
    lifecycle_manifest = _read_json(lifecycle_manifest_path)
    audit = _read_json(asof_audit)
    _validate_sources(
        macro_manifest=macro_manifest,
        macro_manifest_path=macro_manifest_path,
        lifecycle_manifest=lifecycle_manifest,
        lifecycle_manifest_path=lifecycle_manifest_path,
        audit=audit,
    )
    checkpoints_by_split = {
        split: _load_unique_checkpoints(lifecycle_dataset, lifecycle_manifest, split)
        for split in _SPLITS
    }
    stats = MacroFeatureStats()
    rows = generate_macro_feature_rows(
        observations=macro_observations,
        checkpoints_by_split=checkpoints_by_split,
        stats=stats,
    )
    request = {
        "source": "xauusd_point_in_time_macro_features",
        "dataset_id": dataset_id,
        "macro_snapshot": str(macro_snapshot),
        "macro_manifest_sha256": _sha256(macro_manifest_path),
        "lifecycle_dataset": str(lifecycle_dataset),
        "lifecycle_manifest_sha256": _sha256(lifecycle_manifest_path),
        "asof_audit": str(asof_audit),
        "asof_audit_sha256": _sha256(asof_audit),
        "input_splits_opened": list(_SPLITS),
        "holdout_file_opened": False,
        "feature_names": list(MACRO_FEATURE_NAMES),
        "release_lags": [1, 5],
        "feature_policy": (
            "LATEST_VERSION_AVAILABLE_AT_CHECKPOINT_WITH_PAST_RELEASE_CHANGES"
        ),
        "ml_training_performed": False,
        "orders_enabled": False,
    }
    return write_macro_feature_dataset(
        output_root=output_root,
        dataset_id=dataset_id,
        request=request,
        rows=rows,
        feature_names=MACRO_FEATURE_NAMES,
        stats=stats,
    )


def _validate_sources(
    *,
    macro_manifest: dict[str, Any],
    macro_manifest_path: Path,
    lifecycle_manifest: dict[str, Any],
    lifecycle_manifest_path: Path,
    audit: dict[str, Any],
) -> None:
    if macro_manifest.get("source") != "point_in_time_macro_snapshot":
        raise ValueError("unsupported macro snapshot source")
    if lifecycle_manifest.get("source") != "xauusd_position_lifecycle_dataset":
        raise ValueError("unsupported lifecycle dataset source")
    for document in (macro_manifest, lifecycle_manifest, audit):
        if document.get("holdout_file_opened") is not False:
            raise ValueError("source HOLDOUT safety flag is invalid")
        if document.get("ml_training_performed") is not False:
            raise ValueError("source unexpectedly performed ML training")
        if document.get("orders_enabled") is not False:
            raise ValueError("source unexpectedly enabled orders")
    if audit.get("source") != "xauusd_macro_asof_availability_audit":
        raise ValueError("unsupported macro as-of audit")
    if audit.get("macro_manifest_sha256") != _sha256(macro_manifest_path):
        raise ValueError("as-of audit macro manifest hash mismatch")
    if audit.get("lifecycle_manifest_sha256") != _sha256(lifecycle_manifest_path):
        raise ValueError("as-of audit lifecycle manifest hash mismatch")
    if audit.get("interpretation", {}).get("safe_for_retraining") is not True:
        raise ValueError("macro as-of audit did not pass the coverage gate")
    for split in _SPLITS:
        coverage = audit.get("splits", {}).get(split, {}).get(
            "all_series_strict_coverage_fraction"
        )
        if coverage != 1.0:
            raise ValueError(f"macro strict coverage is incomplete for {split}")


def _load_unique_checkpoints(
    lifecycle_dataset: Path, manifest: dict[str, Any], split: str
) -> list[datetime]:
    record = manifest["files"][split]
    path = lifecycle_dataset / str(record["path"])
    if _sha256(path) != record["sha256"]:
        raise ValueError(f"lifecycle {split} hash mismatch")
    checkpoints: set[datetime] = set()
    with gzip.open(path, "rt", encoding="utf-8") as handle:
        for line in handle:
            if not line.strip():
                continue
            value = datetime.fromisoformat(json.loads(line)["state_checkpoint_time"])
            if value.tzinfo is None:
                raise ValueError("lifecycle checkpoint is not timezone-aware")
            checkpoints.add(value.astimezone(UTC))
    return sorted(checkpoints)


def _read_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--macro-snapshot", type=Path, required=True)
    parser.add_argument("--lifecycle-dataset", type=Path, required=True)
    parser.add_argument("--asof-audit", type=Path, required=True)
    parser.add_argument("--dataset-id", required=True)
    parser.add_argument(
        "--output-root",
        type=Path,
        default=Path("data/features/xauusd/macro_context"),
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        manifest_path = build_macro_feature_dataset(
            macro_snapshot=args.macro_snapshot,
            lifecycle_dataset=args.lifecycle_dataset,
            asof_audit=args.asof_audit,
            output_root=args.output_root,
            dataset_id=args.dataset_id,
        )
        manifest = _read_json(manifest_path)
    except (FileExistsError, KeyError, OSError, TypeError, ValueError) as error:
        print(f"macro feature dataset failed safely: {error}", file=sys.stderr)
        return 1
    counts = manifest["split_counts"]
    print(
        f"wrote macro feature dataset {manifest_path.parent} "
        f"train={counts.get('TRAIN', 0)} validation={counts.get('VALIDATION', 0)} "
        f"test={counts.get('TEST', 0)} features={len(manifest['feature_names'])} "
        "holdout_opened=False ml_training=False"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

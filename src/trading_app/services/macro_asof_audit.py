"""Audit point-in-time macro availability against lifecycle checkpoints."""

from __future__ import annotations

import argparse
import bisect
import gzip
import hashlib
import json
import re
import sys
from collections import defaultdict
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any, Iterable, Sequence

from trading_app.data_storage.macro_snapshots import load_macro_snapshot
from trading_app.macro_data.schemas import MacroObservation

_SAFE_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")
_SPLITS = ("TRAIN", "VALIDATION", "TEST")


def run_macro_asof_audit(
    *,
    macro_snapshot: Path,
    lifecycle_dataset: Path,
    output_root: Path,
    audit_id: str,
) -> Path:
    """Prove which external values were actually available at each checkpoint."""

    if not _SAFE_ID.fullmatch(audit_id):
        raise ValueError("macro audit ID contains unsupported characters")
    output_path = output_root / f"{audit_id}.json"
    if output_path.exists():
        raise FileExistsError(f"macro as-of audit already exists: {output_path}")
    observations, macro_manifest = load_macro_snapshot(macro_snapshot)
    lifecycle_manifest_path = lifecycle_dataset / "manifest.json"
    lifecycle_manifest = json.loads(lifecycle_manifest_path.read_text(encoding="utf-8"))
    if lifecycle_manifest.get("source") != "xauusd_position_lifecycle_dataset":
        raise ValueError("unsupported lifecycle dataset source")
    if lifecycle_manifest.get("holdout_file_opened") is not False:
        raise ValueError("lifecycle dataset HOLDOUT safety flag is invalid")
    checkpoints_by_split = {
        split: _load_checkpoints(lifecycle_dataset, lifecycle_manifest, split)
        for split in _SPLITS
    }
    series_ids = tuple(sorted(macro_manifest["series_counts"]))
    split_reports = {
        split: _audit_checkpoints(observations, checkpoints, series_ids=series_ids)
        for split, checkpoints in checkpoints_by_split.items()
    }
    report = {
        "schema_version": 1,
        "source": "xauusd_macro_asof_availability_audit",
        "audit_id": audit_id,
        "macro_snapshot": str(macro_snapshot),
        "macro_manifest_sha256": _sha256(macro_snapshot / "manifest.json"),
        "lifecycle_dataset": str(lifecycle_dataset),
        "lifecycle_manifest_sha256": _sha256(lifecycle_manifest_path),
        "series_ids": list(series_ids),
        "splits": split_reports,
        "interpretation": {
            "strict_coverage_uses_available_at": True,
            "observation_date_only_is_unsafe_counterfactual": True,
            "historical_latest_vintage_backfill_allowed": False,
            "safe_for_retraining": all(
                item["all_series_strict_coverage_fraction"] == 1.0
                for item in split_reports.values()
            ),
        },
        "holdout_file_opened": False,
        "ml_training_performed": False,
        "orders_enabled": False,
    }
    output_root.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return output_path


def _load_checkpoints(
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
            checkpoint = datetime.fromisoformat(json.loads(line)["state_checkpoint_time"])
            if checkpoint.tzinfo is None:
                raise ValueError("lifecycle checkpoint is not timezone-aware")
            checkpoints.add(checkpoint.astimezone(UTC))
    return sorted(checkpoints)


def _audit_checkpoints(
    observations: Iterable[MacroObservation],
    checkpoints: Sequence[datetime],
    *,
    series_ids: Sequence[str],
) -> dict[str, object]:
    per_series: dict[str, dict[str, object]] = {}
    strict_masks: list[list[bool]] = []
    observations_by_series: dict[str, list[MacroObservation]] = defaultdict(list)
    for observation in observations:
        observations_by_series[observation.series_id].append(observation)
    for series_id in series_ids:
        values = observations_by_series[series_id]
        strict_mask = _strict_coverage_mask(values, checkpoints)
        naive_dates = sorted(item.observation_date for item in values)
        naive_mask = [bisect.bisect_right(naive_dates, point.date()) > 0 for point in checkpoints]
        strict_count = sum(strict_mask)
        naive_count = sum(naive_mask)
        strict_masks.append(strict_mask)
        per_series[series_id] = {
            "strict_available_count": strict_count,
            "strict_coverage_fraction": _fraction(strict_count, len(checkpoints)),
            "observation_date_only_count_unsafe": naive_count,
            "blocked_by_availability_count": sum(
                naive and not strict for naive, strict in zip(naive_mask, strict_mask, strict=True)
            ),
        }
    all_covered = sum(
        all(mask[index] for mask in strict_masks)
        for index in range(len(checkpoints))
    ) if strict_masks else 0
    return {
        "unique_checkpoint_count": len(checkpoints),
        "first_checkpoint": checkpoints[0].isoformat() if checkpoints else None,
        "last_checkpoint": checkpoints[-1].isoformat() if checkpoints else None,
        "all_series_strict_available_count": all_covered,
        "all_series_strict_coverage_fraction": _fraction(all_covered, len(checkpoints)),
        "per_series": per_series,
    }


def _strict_coverage_mask(
    observations: Sequence[MacroObservation], checkpoints: Sequence[datetime]
) -> list[bool]:
    # Process availability events chronologically. The separate sorted date list
    # lets revisions become visible only after retrieval while still choosing an
    # observation whose economic date is not in the checkpoint's future.
    events = sorted(observations, key=lambda item: (item.available_at, item.observation_date))
    available_dates: list[date] = []
    event_index = 0
    mask: list[bool] = []
    for checkpoint in checkpoints:
        while (
            event_index < len(events)
            and events[event_index].available_at.astimezone(UTC) <= checkpoint
        ):
            bisect.insort(available_dates, events[event_index].observation_date)
            event_index += 1
        mask.append(bisect.bisect_right(available_dates, checkpoint.date()) > 0)
    return mask


def _fraction(numerator: int, denominator: int) -> float:
    return numerator / denominator if denominator else 0.0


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
    parser.add_argument("--audit-id", required=True)
    parser.add_argument(
        "--output-root",
        type=Path,
        default=Path("data/research/xauusd/macro_asof_audits"),
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        output_path = run_macro_asof_audit(
            macro_snapshot=args.macro_snapshot,
            lifecycle_dataset=args.lifecycle_dataset,
            output_root=args.output_root,
            audit_id=args.audit_id,
        )
    except (OSError, ValueError, KeyError, FileExistsError) as error:
        print(f"macro as-of audit failed safely: {error}", file=sys.stderr)
        return 1
    report = json.loads(output_path.read_text(encoding="utf-8"))
    print("macro as-of availability audit")
    for split in _SPLITS:
        result = report["splits"][split]
        print(
            f"{split} checkpoints={result['unique_checkpoint_count']} "
            f"all_series_strict_coverage="
            f"{result['all_series_strict_coverage_fraction']:.6f}"
        )
    print(
        f"safe_for_retraining={report['interpretation']['safe_for_retraining']} "
        f"holdout_opened={report['holdout_file_opened']}"
    )
    print(f"wrote macro as-of audit {output_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

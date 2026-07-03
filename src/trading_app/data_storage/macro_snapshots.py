"""Immutable, hash-verified storage for external macro snapshots."""

from __future__ import annotations

import hashlib
import json
import re
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any, Iterable, Mapping

from trading_app.macro_data.schemas import MacroObservation

_SAFE_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")


def write_macro_snapshot(
    *,
    output_root: Path,
    collection_id: str,
    request: Mapping[str, Any],
    observations: Iterable[MacroObservation],
) -> Path:
    """Atomically write one retrieval snapshot and refuse ID reuse."""

    if not _SAFE_ID.fullmatch(collection_id):
        raise ValueError("macro collection ID contains unsupported characters")
    target = output_root / collection_id
    if target.exists():
        raise FileExistsError(f"macro snapshot already exists: {target}")
    ordered = sorted(
        observations,
        key=lambda item: (
            item.series_id,
            item.observation_date,
            item.available_at,
            item.revision_identity,
        ),
    )
    if not ordered:
        raise ValueError("macro snapshot contains no observations")
    output_root.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".partial-", dir=output_root) as temporary_name:
        temporary = Path(temporary_name)
        request_path = temporary / "request.json"
        request_path.write_text(
            json.dumps({"schema_version": 1, **dict(request)}, indent=2) + "\n",
            encoding="utf-8",
        )
        observations_path = temporary / "observations.jsonl"
        with observations_path.open("w", encoding="utf-8", newline="\n") as handle:
            for observation in ordered:
                handle.write(json.dumps(observation.to_dict(), separators=(",", ":")) + "\n")
        counts = Counter(item.series_id for item in ordered)
        unique_observations = Counter(
            (item.series_id, item.observation_date) for item in ordered
        )
        report = {
            "schema_version": 1,
            "source": "point_in_time_macro_snapshot_quality",
            "collection_id": collection_id,
            "observation_count": len(ordered),
            "series_counts": dict(sorted(counts.items())),
            "series_unique_observation_counts": {
                series_id: sum(
                    1 for key in unique_observations if key[0] == series_id
                )
                for series_id in sorted(counts)
            },
            "series_revision_version_counts": {
                series_id: counts[series_id]
                - sum(1 for key in unique_observations if key[0] == series_id)
                for series_id in sorted(counts)
            },
            "first_observation_dates": {
                series_id: min(
                    item.observation_date for item in ordered if item.series_id == series_id
                ).isoformat()
                for series_id in sorted(counts)
            },
            "last_observation_dates": {
                series_id: max(
                    item.observation_date for item in ordered if item.series_id == series_id
                ).isoformat()
                for series_id in sorted(counts)
            },
            "availability_bases": sorted({item.availability_basis.value for item in ordered}),
            "first_available_at": min(item.available_at for item in ordered).isoformat(),
            "last_available_at": max(item.available_at for item in ordered).isoformat(),
            "orders_enabled": False,
            "ml_training_performed": False,
        }
        report_path = temporary / "quality_report.json"
        report_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        manifest = {
            "schema_version": 1,
            "source": "point_in_time_macro_snapshot",
            "collection_id": collection_id,
            "observation_count": len(ordered),
            "series_counts": dict(sorted(counts.items())),
            "files": {
                "request": _file_record(request_path),
                "observations": _file_record(observations_path),
                "quality_report": _file_record(report_path),
            },
            "orders_enabled": False,
            "ml_training_performed": False,
            "holdout_file_opened": False,
        }
        (temporary / "manifest.json").write_text(
            json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
        )
        temporary.replace(target)
    return target / "manifest.json"


def load_macro_snapshot(snapshot_root: Path) -> tuple[list[MacroObservation], dict[str, Any]]:
    """Verify every recorded hash before returning stored observations."""

    manifest_path = snapshot_root / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if manifest.get("source") != "point_in_time_macro_snapshot":
        raise ValueError("unsupported macro snapshot source")
    for name in ("request", "observations", "quality_report"):
        record = manifest["files"][name]
        path = snapshot_root / str(record["path"])
        if _sha256(path) != record["sha256"]:
            raise ValueError(f"macro snapshot {name} hash mismatch")
    observations_path = snapshot_root / str(manifest["files"]["observations"]["path"])
    observations = [
        MacroObservation.from_dict(json.loads(line))
        for line in observations_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    if len(observations) != manifest["observation_count"]:
        raise ValueError("macro snapshot observation count mismatch")
    return observations, manifest


def _file_record(path: Path) -> dict[str, object]:
    return {"path": path.name, "sha256": _sha256(path), "bytes": path.stat().st_size}


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()

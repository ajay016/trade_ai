"""Join development M1, microstructure, and executable entry outcomes."""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import math
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Mapping, Sequence

from trading_app.data_storage.microstructure_model_dataset import (
    write_microstructure_model_dataset,
)

_GENERATION_SOURCE = "xauusd_generation2_multifidelity_development_dataset"
_MICRO_REQUEST_SOURCE = "xauusd_generation2_tick_microstructure_features"
_MICRO_MANIFEST_SOURCE = "xauusd_tick_microstructure_features"


def build_generation2_microstructure_model_dataset(
    *,
    generation2_dataset: Path,
    microstructure_dataset: Path,
    output_root: Path,
    dataset_id: str,
) -> Path:
    """Create an immutable paired dataset without fitting or selecting a model."""

    generation_manifest_path = generation2_dataset / "manifest.json"
    generation_request_path = generation2_dataset / "request.json"
    micro_manifest_path = microstructure_dataset / "manifest.json"
    micro_request_path = microstructure_dataset / "request.json"
    generation_manifest = _read_json(generation_manifest_path)
    generation_request = _read_json(generation_request_path)
    micro_manifest = _read_json(micro_manifest_path)
    micro_request = _read_json(micro_request_path)
    _validate_sources(
        generation_manifest=generation_manifest,
        generation_request=generation_request,
        generation_manifest_path=generation_manifest_path,
        generation_request_path=generation_request_path,
        micro_manifest=micro_manifest,
        micro_request=micro_request,
        micro_manifest_path=micro_manifest_path,
        micro_request_path=micro_request_path,
    )

    m1_names = _feature_names(generation_request, "feature_names", "M1")
    micro_names = _feature_names(micro_manifest, "feature_names", "microstructure")
    if tuple(micro_request.get("feature_names", ())) != micro_names:
        raise ValueError("microstructure feature names differ between request and manifest")
    candidates = tuple(
        str(item["candidate_id"]) for item in generation_request["barrier_candidates"]
    )
    if not candidates or len(candidates) != len(set(candidates)):
        raise ValueError("generation-two barrier candidate IDs are invalid")

    m1_path = _verified_generation_file(
        generation2_dataset, generation_manifest, "features"
    )
    barrier_path = _verified_generation_file(
        generation2_dataset, generation_manifest, "barrier_labels"
    )
    micro_path = _verified_micro_file(microstructure_dataset, micro_manifest)
    m1, m1_counts = _load_features(m1_path, names=m1_names, kind="M1")
    micro, micro_counts = _load_features(
        micro_path,
        names=micro_names,
        kind="microstructure",
        require_window_end=True,
    )
    joined, join_counts, candidate_counts, fold_counts = _join_barriers(
        barrier_path,
        m1=m1,
        micro=micro,
        candidates=candidates,
    )

    request = {
        "schema_version": 1,
        "source": "xauusd_generation2_microstructure_model_dataset",
        "dataset_id": dataset_id,
        "generation2_dataset": str(generation2_dataset),
        "generation2_manifest_sha256": _sha256(generation_manifest_path),
        "generation2_request_sha256": _sha256(generation_request_path),
        "generation2_feature_sha256": generation_manifest["files"]["features"]["sha256"],
        "generation2_barrier_sha256": generation_manifest["files"]["barrier_labels"]["sha256"],
        "microstructure_dataset": str(microstructure_dataset),
        "microstructure_manifest_sha256": _sha256(micro_manifest_path),
        "microstructure_request_sha256": _sha256(micro_request_path),
        "microstructure_feature_sha256": micro_manifest["features"]["sha256"],
        "protocol_manifest_sha256": generation_request["protocol_manifest_sha256"],
        "m1_feature_names": list(m1_names),
        "microstructure_feature_names": list(micro_names),
        "candidate_ids": list(candidates),
        "join_key": ["checkpoint_time", "candidate_id"],
        "quality_filter": "M1_OK_AND_MICROSTRUCTURE_OK_AND_BOTH_SIDES_COMPLETE",
        "development_barrier_labels_opened": True,
        "lifecycle_labels_opened": False,
        "holdout_opened": False,
        "ml_training_performed": False,
        "orders_enabled": False,
    }
    report = {
        "schema_version": 1,
        "source": "xauusd_generation2_microstructure_model_dataset_quality",
        "dataset_id": dataset_id,
        "m1_loading": dict(sorted(m1_counts.items())),
        "microstructure_loading": dict(sorted(micro_counts.items())),
        "join_counts": dict(sorted(join_counts.items())),
        "rows_by_candidate": dict(sorted(candidate_counts.items())),
        "rows_by_fold_role": {
            fold: dict(sorted(counts.items()))
            for fold, counts in sorted(fold_counts.items())
        },
        "output_row_count": len(joined),
        "m1_feature_count": len(m1_names),
        "microstructure_feature_count": len(micro_names),
        "total_feature_count": len(m1_names) + len(micro_names),
        "comparison_rule": "PAIRED_IDENTICAL_ROWS_FOR_M1_ONLY_AND_M1_PLUS_MICROSTRUCTURE",
        "interpretation": "DATA_ALIGNMENT_ONLY_NO_MODEL_OR_EDGE_CONCLUSION",
        "development_barrier_labels_opened": True,
        "lifecycle_labels_opened": False,
        "holdout_opened": False,
        "ml_training_performed": False,
        "orders_enabled": False,
    }
    return write_microstructure_model_dataset(
        output_root=output_root,
        dataset_id=dataset_id,
        request=request,
        report=report,
        rows=joined,
        m1_feature_names=m1_names,
        microstructure_feature_names=micro_names,
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--generation2-dataset", type=Path, required=True)
    parser.add_argument("--microstructure-dataset", type=Path, required=True)
    parser.add_argument("--dataset-id", required=True)
    parser.add_argument(
        "--output-root",
        type=Path,
        default=Path("data/features/xauusd/microstructure_model_ready"),
    )
    args = parser.parse_args(argv)
    try:
        manifest_path = build_generation2_microstructure_model_dataset(
            generation2_dataset=args.generation2_dataset,
            microstructure_dataset=args.microstructure_dataset,
            output_root=args.output_root,
            dataset_id=args.dataset_id,
        )
        manifest = _read_json(manifest_path)
        report = _read_json(manifest_path.parent / "quality_report.json")
    except (FileExistsError, KeyError, OSError, TypeError, ValueError) as exc:
        print(f"microstructure model dataset failed safely: {exc}", file=sys.stderr)
        return 2
    print(
        f"microstructure model rows={manifest['rows']['row_count']} "
        f"m1_features={len(manifest['m1_feature_names'])} "
        f"microstructure_features={len(manifest['microstructure_feature_names'])}"
    )
    print(f"rows_by_candidate={report['rows_by_candidate']}")
    print(
        "development_labels_opened=True holdout_opened=False "
        "ml_training=False orders=False"
    )
    print(f"wrote microstructure model dataset {manifest_path.parent}")
    return 0


def _validate_sources(
    *,
    generation_manifest: Mapping[str, Any],
    generation_request: Mapping[str, Any],
    generation_manifest_path: Path,
    generation_request_path: Path,
    micro_manifest: Mapping[str, Any],
    micro_request: Mapping[str, Any],
    micro_manifest_path: Path,
    micro_request_path: Path,
) -> None:
    if generation_manifest.get("source") != _GENERATION_SOURCE:
        raise ValueError("unsupported generation-two manifest source")
    if generation_request.get("source") != _GENERATION_SOURCE:
        raise ValueError("unsupported generation-two request source")
    if generation_manifest.get("request_sha256") != _sha256(generation_request_path):
        raise ValueError("generation-two request hash mismatch")
    _verify_report_hash(generation_manifest_path.parent, generation_manifest, "generation-two")
    if micro_manifest.get("source") != _MICRO_MANIFEST_SOURCE:
        raise ValueError("unsupported microstructure manifest source")
    if micro_request.get("source") != _MICRO_REQUEST_SOURCE:
        raise ValueError("unsupported microstructure request source")
    if micro_manifest.get("request_sha256") != _sha256(micro_request_path):
        raise ValueError("microstructure request hash mismatch")
    _verify_report_hash(micro_manifest_path.parent, micro_manifest, "microstructure")
    if micro_request.get("generation2_manifest_sha256") != _sha256(
        generation_manifest_path
    ):
        raise ValueError("microstructure features use a different generation-two manifest")
    if micro_request.get("generation2_request_sha256") != _sha256(
        generation_request_path
    ):
        raise ValueError("microstructure features use a different generation-two request")
    if micro_request.get("protocol_manifest_sha256") != generation_request.get(
        "protocol_manifest_sha256"
    ):
        raise ValueError("generation-two and microstructure protocol hashes differ")
    # Every input must be a development-only, non-trading artifact. The joined
    # output intentionally opens development barriers, never prospective labels.
    for name, source in (
        ("generation manifest", generation_manifest),
        ("generation request", generation_request),
        ("microstructure manifest", micro_manifest),
        ("microstructure request", micro_request),
    ):
        for flag in ("holdout_opened", "ml_training_performed", "orders_enabled"):
            if source.get(flag) is not False:
                raise ValueError(f"{name} safety flag is invalid: {flag}")
    if micro_request.get("barrier_labels_opened") is not False:
        raise ValueError("microstructure feature build unexpectedly opened barriers")
    if micro_request.get("lifecycle_labels_opened") is not False:
        raise ValueError("microstructure feature build unexpectedly opened lifecycle labels")


def _load_features(
    path: Path,
    *,
    names: Sequence[str],
    kind: str,
    require_window_end: bool = False,
) -> tuple[dict[str, tuple[dict[str, float], Mapping[str, str]]], Counter[str]]:
    values: dict[str, tuple[dict[str, float], Mapping[str, str]]] = {}
    counts: Counter[str] = Counter()
    previous: str | None = None
    with gzip.open(path, "rt", encoding="utf-8") as handle:
        for line in handle:
            row = json.loads(line)
            checkpoint = str(row["checkpoint_time"])
            if previous is not None and checkpoint <= previous:
                raise ValueError(f"{kind} feature rows are not uniquely chronological")
            previous = checkpoint
            state = str(row.get("quality_state"))
            counts[f"quality:{state}"] += 1
            if state != "OK":
                continue
            if require_window_end and row.get("latest_allowed_tick_time_exclusive") != checkpoint:
                raise ValueError("microstructure row violates checkpoint-exclusive chronology")
            raw = row.get("features")
            roles = row.get("fold_roles")
            if not isinstance(raw, Mapping) or not isinstance(roles, Mapping):
                raise ValueError(f"{kind} feature row is missing features or fold roles")
            vector = {name: _finite(raw.get(name), f"{kind}:{name}") for name in names}
            values[checkpoint] = (vector, dict(roles))
            counts["rows_indexed_ok"] += 1
    if not values:
        raise ValueError(f"{kind} feature source has no quality-OK rows")
    counts["rows_read"] = sum(value for key, value in counts.items() if key.startswith("quality:"))
    return values, counts


def _join_barriers(
    path: Path,
    *,
    m1: Mapping[str, tuple[dict[str, float], Mapping[str, str]]],
    micro: Mapping[str, tuple[dict[str, float], Mapping[str, str]]],
    candidates: Sequence[str],
) -> tuple[list[dict[str, Any]], Counter[str], Counter[str], dict[str, Counter[str]]]:
    rows: list[dict[str, Any]] = []
    counts: Counter[str] = Counter()
    candidate_counts: Counter[str] = Counter()
    fold_counts: dict[str, Counter[str]] = defaultdict(Counter)
    seen: set[tuple[str, str]] = set()
    previous_key: tuple[str, str] | None = None
    with gzip.open(path, "rt", encoding="utf-8") as handle:
        for line in handle:
            source = json.loads(line)
            counts["barrier_rows_read"] += 1
            checkpoint = str(source["checkpoint_time"])
            if source.get("feature_checkpoint_time") != checkpoint:
                raise ValueError("barrier feature checkpoint differs from outcome checkpoint")
            candidate = str(source["candidate_id"])
            if candidate not in candidates:
                raise ValueError(f"unknown barrier candidate: {candidate}")
            key = (checkpoint, candidate)
            if key in seen:
                raise ValueError("duplicate checkpoint/candidate barrier row")
            if previous_key is not None and key <= previous_key:
                raise ValueError("barrier rows are not uniquely chronological")
            seen.add(key)
            previous_key = key
            m1_item, micro_item = m1.get(checkpoint), micro.get(checkpoint)
            if m1_item is None:
                counts["skipped_missing_quality_ok_m1"] += 1
                continue
            if micro_item is None:
                counts["skipped_missing_quality_ok_microstructure"] += 1
                continue
            if dict(m1_item[1]) != dict(micro_item[1]):
                raise ValueError("M1 and microstructure feature fold roles differ")
            long_ticks = _side_net_ticks(source, "long")
            short_ticks = _side_net_ticks(source, "short")
            if long_ticks is None or short_ticks is None:
                counts["skipped_incomplete_side_outcome"] += 1
                continue
            best_action = _best_action(long_ticks, short_ticks)
            stored = str(source.get("best_action"))
            if stored != best_action:
                raise ValueError("stored best action disagrees with executable net ticks")
            roles = _fold_roles(source.get("fold_roles"))
            for fold, role in roles.items():
                fold_counts[fold][role] += 1
            rows.append(
                {
                    "schema_version": 1,
                    "source": "xauusd_generation2_microstructure_model_row",
                    "checkpoint_time": checkpoint,
                    "candidate_id": candidate,
                    "max_horizon_minutes": int(source["max_horizon_minutes"]),
                    "stop_distance_ticks": _finite(source["stop_distance_ticks"], "stop"),
                    "target_distance_ticks": _finite(source["target_distance_ticks"], "target"),
                    "fold_roles": roles,
                    "m1_features": m1_item[0],
                    "microstructure_features": micro_item[0],
                    "outcomes": {
                        "long_net_ticks": long_ticks,
                        "short_net_ticks": short_ticks,
                        "best_action": best_action,
                    },
                }
            )
            counts["rows_joined"] += 1
            candidate_counts[candidate] += 1
    if not rows:
        raise ValueError("no complete quality-OK model rows survived the join")
    return rows, counts, candidate_counts, fold_counts


def _fold_roles(value: object) -> dict[str, str]:
    if not isinstance(value, Mapping) or not value:
        raise ValueError("barrier row has no fold roles")
    roles = {str(key): str(role) for key, role in value.items()}
    if any(role not in {"TRAIN", "VALIDATION", "EXCLUDED"} for role in roles.values()):
        raise ValueError("barrier row has an unknown fold role")
    return roles


def _side_net_ticks(row: Mapping[str, Any], side: str) -> float | None:
    value = row.get(side)
    if not isinstance(value, Mapping) or value.get("net_ticks") is None:
        return None
    return _finite(value["net_ticks"], f"{side} net ticks")


def _best_action(long_ticks: float, short_ticks: float) -> str:
    if long_ticks <= 0 and short_ticks <= 0:
        return "NO_EDGE"
    return "GOOD_LONG" if long_ticks >= short_ticks else "GOOD_SHORT"


def _feature_names(source: Mapping[str, Any], key: str, kind: str) -> tuple[str, ...]:
    value = tuple(str(name) for name in source.get(key, ()))
    if not value or len(value) != len(set(value)):
        raise ValueError(f"{kind} feature names are empty or duplicated")
    return value


def _verified_generation_file(
    root: Path, manifest: Mapping[str, Any], name: str
) -> Path:
    record = manifest["files"][name]
    path = root / str(record["path"])
    if _sha256(path) != str(record["sha256"]):
        raise ValueError(f"generation-two {name} hash mismatch")
    return path


def _verified_micro_file(root: Path, manifest: Mapping[str, Any]) -> Path:
    record = manifest["features"]
    path = root / str(record["path"])
    if _sha256(path) != str(record["sha256"]):
        raise ValueError("microstructure feature hash mismatch")
    return path


def _verify_report_hash(root: Path, manifest: Mapping[str, Any], kind: str) -> None:
    expected = manifest.get("quality_report_sha256")
    if not isinstance(expected, str) or _sha256(root / "quality_report.json") != expected:
        raise ValueError(f"{kind} quality report hash mismatch")


def _finite(value: object, name: str) -> float:
    try:
        parsed = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{name} is not numeric") from exc
    if not math.isfinite(parsed):
        raise ValueError(f"{name} is not finite")
    return parsed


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


if __name__ == "__main__":
    raise SystemExit(main())

"""Immutable storage for paired hybrid-ablation M1 path targets."""

from __future__ import annotations

import gzip
import hashlib
import io
import json
import re
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any, Iterable, Iterator, Mapping

from trading_app.research.hybrid_ablation_targets import HybridTargetStats

_SAFE_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")
_SEALED_FLAGS = (
    "test_opened",
    "holdout_opened",
    "prospective_outcomes_opened",
    "ml_training_performed",
    "model_selected",
    "pnl_calculated",
    "trade_plan_created",
    "shadow_mode_activated",
    "orders_enabled",
)


def write_hybrid_ablation_target_dataset(
    *,
    output_root: Path,
    dataset_id: str,
    request: Mapping[str, Any],
    rows: Iterable[Mapping[str, Any]],
    protocol: Mapping[str, Any],
    stats: HybridTargetStats,
) -> Path:
    """Atomically persist shared targets and the pre-training quality audit."""

    if not _SAFE_ID.fullmatch(dataset_id):
        raise ValueError("hybrid target dataset ID contains unsupported characters")
    target = output_root / dataset_id
    if target.exists():
        raise FileExistsError(f"hybrid target dataset already exists: {target}")
    output_root.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".partial-", dir=output_root) as name:
        temporary = Path(name)
        request_path = temporary / "request.json"
        _write_json(request_path, {"schema_version": 1, **dict(request)})
        rows_path = temporary / "targets.jsonl.gz"
        written = 0
        first: str | None = None
        last: str | None = None
        with _deterministic_gzip_text(rows_path) as handle:
            for row in rows:
                if row.get("shared_by_control_and_treatment") is not True:
                    raise ValueError("target row is not shared by both ablation arms")
                checkpoint = str(row["checkpoint_time"])
                first = first or checkpoint
                last = checkpoint
                handle.write(
                    json.dumps(dict(row), allow_nan=False, separators=(",", ":"))
                    + "\n"
                )
                written += 1
        if written == 0 or written != stats.counts["target_rows_written"]:
            raise ValueError("hybrid target writer and generator row counts differ")

        quality = build_hybrid_target_quality_report(
            dataset_id=dataset_id,
            protocol=protocol,
            stats=stats,
        )
        quality_path = temporary / "quality_report.json"
        _write_json(quality_path, quality)
        manifest = {
            "schema_version": 1,
            "source": "xauusd_paired_m1_path_screening_target_dataset",
            "dataset_id": dataset_id,
            "status": quality["status"],
            "row_count": written,
            "trading_date_count": len(stats.trading_dates),
            "first_checkpoint_time": first,
            "last_checkpoint_time": last,
            "request_sha256": _sha256(request_path),
            "quality_report_sha256": _sha256(quality_path),
            "files": {
                "targets": {
                    "path": rows_path.name,
                    "sha256": _sha256(rows_path),
                    "compressed_bytes": rows_path.stat().st_size,
                }
            },
            "shared_targets_for_control_and_treatment": True,
            "development_targets_opened": True,
            "development_outcomes_opened": True,
            "m1_price_values_opened": True,
            "test_opened": False,
            "holdout_opened": False,
            "prospective_outcomes_opened": False,
            "ml_training_performed": False,
            "model_selected": False,
            "pnl_calculated": False,
            "trade_plan_created": False,
            "shadow_mode_activated": False,
            "orders_enabled": False,
        }
        _write_json(temporary / "manifest.json", manifest)
        temporary.replace(target)
    return target / "manifest.json"


def build_hybrid_target_quality_report(
    *,
    dataset_id: str,
    protocol: Mapping[str, Any],
    stats: HybridTargetStats,
) -> dict[str, Any]:
    """Summarize path completeness and frozen fold/class support gates."""

    horizons = tuple(int(value) for value in protocol["target_contract"]["horizons_minutes"])
    folds = tuple(str(row["fold_id"]) for row in protocol["chronology"]["folds"])
    gate = protocol["gates"]["binary_fold_absolute"]
    minimum_rows = int(gate["minimum_validation_rows"])
    minimum_each_class = int(gate["minimum_positive_and_negative_rows"])
    selected = int(stats.counts["selected_checkpoints"])

    horizon_quality: dict[str, Any] = {}
    fold_support: dict[str, Any] = {}
    eligible_packages: dict[str, list[int]] = {"LONG": [], "SHORT": []}
    for horizon in horizons:
        key = str(horizon)
        complete = int(stats.horizon_status[f"{key}:OK"])
        censors = {
            item.split(":", 2)[2]: int(count)
            for item, count in stats.horizon_status.items()
            if item.startswith(f"{key}:CENSORED:")
        }
        horizon_quality[key] = {
            "selected_checkpoints": selected,
            "complete_paths": complete,
            "censored_paths": selected - complete,
            "completeness_ratio": _ratio(complete, selected),
            "censor_reason_counts": dict(sorted(censors.items())),
        }
        fold_support[key] = {}
        for side in ("LONG", "SHORT"):
            side_passed = True
            fold_support[key][side] = {}
            for fold_id in folds:
                targets: dict[str, Any] = {}
                for target_name in ("POSITIVE_ENDPOINT", "MEANINGFUL_FAVORABLE_PATH"):
                    prefix = f"{fold_id}:{side}:{horizon}:{target_name}:VALIDATION"
                    positive = int(stats.fold_counts[f"{prefix}:POSITIVE"])
                    negative = int(stats.fold_counts[f"{prefix}:NEGATIVE"])
                    total = positive + negative
                    passed = (
                        total >= minimum_rows
                        and positive >= minimum_each_class
                        and negative >= minimum_each_class
                    )
                    side_passed = side_passed and passed
                    targets[target_name] = {
                        "rows": total,
                        "positive": positive,
                        "negative": negative,
                        "positive_rate": _ratio(positive, total),
                        "support_passed": passed,
                    }
                fold_support[key][side][fold_id] = targets
            if side_passed:
                eligible_packages[side].append(horizon)

    branch_support = bool(eligible_packages["LONG"] and eligible_packages["SHORT"])
    status = (
        "PAIRED_M1_TARGET_QUALITY_PASSED_MODEL_FIT_ALLOWED"
        if branch_support
        else "PAIRED_M1_TARGET_QUALITY_FAILED_STOP_BEFORE_MODEL_FIT"
    )
    return {
        "schema_version": 1,
        "source": "xauusd_paired_m1_path_screening_target_quality",
        "dataset_id": dataset_id,
        "status": status,
        "selected_checkpoint_count": selected,
        "target_row_count": int(stats.counts["target_rows_written"]),
        "trading_date_count": len(stats.trading_dates),
        "selection_counts": dict(sorted(stats.counts.items())),
        "selected_checkpoints_by_month": dict(sorted(stats.selected_months.items())),
        "selected_checkpoints_by_session": dict(sorted(stats.selected_sessions.items())),
        "complete_paths_by_month": _nested_counts(stats.complete_months),
        "complete_paths_by_session": _nested_counts(stats.complete_sessions),
        "horizon_quality": horizon_quality,
        "overall_binary_class_counts": _class_counts(stats.class_counts),
        "fold_validation_support": fold_support,
        "minimum_validation_rows": minimum_rows,
        "minimum_positive_and_negative_rows": minimum_each_class,
        "eligible_side_horizon_packages": eligible_packages,
        "branch_has_pretraining_support": branch_support,
        "interpretation": {
            "targets_are_shared_by_both_arms": True,
            "path_missingness_was_not_filled": True,
            "scheduled_closures_were_censored_without_prices": True,
            "fold_boundary_crossing_labels_are_excluded": True,
            "quality_pass_is_predictive_or_profitable_evidence": False,
            "next_action": (
                "RUN_LOCKED_PAIRED_CONTROL_TREATMENT_MODELS"
                if branch_support
                else "STOP_HYBRID_BRANCH_BEFORE_MODEL_FIT"
            ),
        },
        "development_targets_opened": True,
        "development_outcomes_opened": True,
        "test_opened": False,
        "holdout_opened": False,
        "prospective_outcomes_opened": False,
        "ml_training_performed": False,
        "model_selected": False,
        "pnl_calculated": False,
        "trade_plan_created": False,
        "shadow_mode_activated": False,
        "orders_enabled": False,
    }


def load_hybrid_ablation_target_dataset(path: Path) -> dict[str, Any]:
    """Verify target hashes and enforce the pre-training safety boundary."""

    root = path.parent if path.name == "manifest.json" else path
    manifest = _load(root / "manifest.json")
    if manifest.get("source") != "xauusd_paired_m1_path_screening_target_dataset":
        raise ValueError("unsupported hybrid target dataset")
    if _sha256(root / "request.json") != manifest.get("request_sha256"):
        raise ValueError("hybrid target request hash mismatch")
    if _sha256(root / "quality_report.json") != manifest.get("quality_report_sha256"):
        raise ValueError("hybrid target quality hash mismatch")
    record = manifest["files"]["targets"]
    if _sha256(root / _safe_relative(record["path"])) != record["sha256"]:
        raise ValueError("hybrid target row hash mismatch")
    if manifest.get("shared_targets_for_control_and_treatment") is not True:
        raise ValueError("hybrid targets are not paired across experiment arms")
    if manifest.get("development_targets_opened") is not True:
        raise ValueError("hybrid target provenance is incomplete")
    for key in _SEALED_FLAGS:
        if manifest.get(key) is not False:
            raise ValueError(f"unsafe hybrid target flag: {key}")
    return manifest


def iter_verified_hybrid_ablation_targets(path: Path) -> Iterator[dict[str, Any]]:
    """Stream hash-verified target rows for the later locked model runner."""

    root = path.parent if path.name == "manifest.json" else path
    manifest = load_hybrid_ablation_target_dataset(root)
    record = manifest["files"]["targets"]
    seen = 0
    with gzip.open(root / _safe_relative(record["path"]), "rt", encoding="utf-8") as handle:
        for raw in handle:
            if raw.strip():
                seen += 1
                yield json.loads(raw)
    if seen != int(manifest["row_count"]):
        raise ValueError("hybrid target row count mismatch")


def _nested_counts(values: Mapping[str, int]) -> dict[str, dict[str, int]]:
    result: dict[str, dict[str, int]] = {}
    for key, value in values.items():
        outer, inner = key.split(":", 1)
        result.setdefault(outer, {})[inner] = int(value)
    return {key: dict(sorted(value.items())) for key, value in sorted(result.items())}


def _class_counts(values: Mapping[str, int]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, count in values.items():
        side, horizon, target, label = key.split(":")
        target_row = result.setdefault(horizon, {}).setdefault(side, {}).setdefault(target, {})
        target_row[label.lower()] = int(count)
    for horizon in result.values():
        for side in horizon.values():
            for target in side.values():
                total = target.get("positive", 0) + target.get("negative", 0)
                target["rows"] = total
                target["positive_rate"] = _ratio(target.get("positive", 0), total)
    return result


def _ratio(numerator: int, denominator: int) -> float | None:
    return round(numerator / denominator, 8) if denominator else None


@contextmanager
def _deterministic_gzip_text(path: Path) -> Iterator[io.TextIOWrapper]:
    with path.open("wb") as raw:
        with gzip.GzipFile(filename="", mode="wb", fileobj=raw, mtime=0) as compressed:
            with io.TextIOWrapper(compressed, encoding="utf-8", newline="\n") as text:
                yield text


def _safe_relative(value: object) -> Path:
    path = Path(str(value))
    if path.is_absolute() or ".." in path.parts:
        raise ValueError("unsafe relative path in hybrid target artifact")
    return path


def _write_json(path: Path, payload: Mapping[str, Any]) -> None:
    path.write_text(
        json.dumps(dict(payload), allow_nan=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )


def _load(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError(f"JSON object required: {path}")
    return value


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()

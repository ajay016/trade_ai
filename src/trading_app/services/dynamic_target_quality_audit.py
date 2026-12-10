"""Audit real dynamic targets and point-in-time microstructure coverage."""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import sys
from pathlib import Path
from typing import Any, Iterable, Mapping

from trading_app.data_storage.dynamic_target_quality_artifacts import (
    write_dynamic_target_quality_artifact,
)
from trading_app.research.dynamic_target_quality import (
    DynamicTargetQualityConfig,
    audit_dynamic_target_quality,
)


def run_dynamic_target_quality_audit(
    *,
    dynamic_dataset: Path,
    microstructure_dataset: Path,
    audit_id: str,
    output_root: Path = Path("data/research/xauusd/dynamic_target_quality"),
) -> Path:
    """Verify inputs, audit development labels, and select no model or probe."""

    dynamic_request, dynamic_manifest, paths = _verified_dynamic_dataset(
        dynamic_dataset
    )
    micro_request, micro_manifest, micro_path = _verified_microstructure(
        microstructure_dataset
    )
    _validate_binding(dynamic_request, micro_request)
    micro_quality, micro_counts = _load_microstructure_quality(micro_path)
    probe_ids = tuple(
        str(value["probe_id"]) for value in dynamic_request["risk_boundary_probes"]
    )
    config = DynamicTargetQualityConfig(expected_probe_ids=probe_ids)
    result = audit_dynamic_target_quality(
        feature_rows=_gzip_rows(paths["features"]),
        entry_rows=_gzip_rows(paths["entry_targets"]),
        continuation_rows=_gzip_rows(paths["continuation_targets"]),
        microstructure_quality=micro_quality,
        config=config,
    )
    expected_counts = {
        "feature_rows": dynamic_manifest["files"]["features"]["row_count"],
        "entry_rows": dynamic_manifest["files"]["entry_targets"]["row_count"],
        "continuation_rows": dynamic_manifest["files"]["continuation_targets"]["row_count"],
    }
    for key, expected in expected_counts.items():
        if result["integrity"][key] != expected:
            raise ValueError(f"dynamic target {key} differs from manifest")
    flags = {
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
    request = {
        "schema_version": 1,
        "source": "xauusd_dynamic_target_quality_audit",
        "audit_id": audit_id,
        "dynamic_target_dataset": str(dynamic_dataset),
        "dynamic_target_manifest_sha256": _sha256(dynamic_dataset / "manifest.json"),
        "dynamic_target_request_sha256": dynamic_manifest["request_sha256"],
        "dynamic_target_report_sha256": dynamic_manifest["quality_report_sha256"],
        "microstructure_dataset": str(microstructure_dataset),
        "microstructure_manifest_sha256": _sha256(
            microstructure_dataset / "manifest.json"
        ),
        "microstructure_request_sha256": micro_manifest["request_sha256"],
        "microstructure_report_sha256": micro_manifest["quality_report_sha256"],
        "risk_probe_ids": list(probe_ids),
        "diagnostic_thresholds": {
            "maximum_acceptable_stop_rate": config.maximum_acceptable_stop_rate,
            "maximum_acceptable_missing_path_rate": config.maximum_acceptable_missing_path_rate,
            "maximum_acceptable_group_missing_path_rate": config.maximum_acceptable_group_missing_path_rate,
            "minimum_microstructure_ok_coverage": config.minimum_microstructure_ok_coverage,
            "maximum_same_minute_ambiguity_rate": config.maximum_same_minute_ambiguity_rate,
        },
        "thresholds_select_no_trading_policy": True,
        **flags,
    }
    report = {
        **result,
        "audit_id": audit_id,
        "microstructure_source_counts": micro_counts,
        **flags,
    }
    return write_dynamic_target_quality_artifact(
        output_root=output_root,
        audit_id=audit_id,
        request=request,
        report=report,
    )


def _verified_dynamic_dataset(
    root: Path,
) -> tuple[dict[str, Any], dict[str, Any], dict[str, Path]]:
    request = _read_json(root / "request.json")
    report = _read_json(root / "quality_report.json")
    manifest = _read_json(root / "manifest.json")
    if manifest.get("source") not in {
        "xauusd_dynamic_target_development_dataset_v2",
        "xauusd_dynamic_target_development_dataset_v3",
    }:
        raise ValueError("unexpected dynamic target dataset source")
    if _sha256(root / "request.json") != manifest["request_sha256"]:
        raise ValueError("dynamic target request hash mismatch")
    if _sha256(root / "quality_report.json") != manifest["quality_report_sha256"]:
        raise ValueError("dynamic target quality report hash mismatch")
    _require_safe_source(request, allow_development=True)
    _require_safe_source(report, allow_development=True)
    _require_safe_source(manifest, allow_development=True)
    paths = {}
    for name, record in manifest["files"].items():
        path = root / str(record["path"])
        if _sha256(path) != record["sha256"]:
            raise ValueError(f"dynamic target {name} hash mismatch")
        paths[name] = path
    return request, manifest, paths


def _verified_microstructure(
    root: Path,
) -> tuple[dict[str, Any], dict[str, Any], Path]:
    request = _read_json(root / "request.json")
    report = _read_json(root / "quality_report.json")
    manifest = _read_json(root / "manifest.json")
    if manifest.get("source") != "xauusd_tick_microstructure_features":
        raise ValueError("unexpected microstructure dataset source")
    if _sha256(root / "request.json") != manifest["request_sha256"]:
        raise ValueError("microstructure request hash mismatch")
    if _sha256(root / "quality_report.json") != manifest["quality_report_sha256"]:
        raise ValueError("microstructure report hash mismatch")
    for source in (request, report, manifest):
        for flag in ("holdout_opened", "ml_training_performed", "orders_enabled"):
            if source.get(flag) is not False:
                raise ValueError(f"microstructure source has unsafe flag: {flag}")
    if request.get("barrier_labels_opened") is not False:
        raise ValueError("microstructure source opened barrier labels")
    if request.get("lifecycle_labels_opened") is not False:
        raise ValueError("microstructure source opened lifecycle labels")
    record = manifest["features"]
    path = root / str(record["path"])
    if _sha256(path) != record["sha256"]:
        raise ValueError("microstructure feature hash mismatch")
    return request, manifest, path


def _validate_binding(
    dynamic: Mapping[str, Any], microstructure: Mapping[str, Any]
) -> None:
    pairs = (
        ("tick_source", "tick_source"),
        ("tick_request_sha256", "tick_request_sha256"),
        ("development_start", "development_start"),
        ("development_end_exclusive", "development_end_exclusive"),
        ("protocol_sha256", "protocol_sha256"),
    )
    for dynamic_key, micro_key in pairs:
        if dynamic.get(dynamic_key) != microstructure.get(micro_key):
            raise ValueError(f"dynamic and microstructure sources differ: {dynamic_key}")


def _load_microstructure_quality(
    path: Path,
) -> tuple[dict[str, str], dict[str, Any]]:
    quality: dict[str, str] = {}
    counts: dict[str, int] = {"rows": 0, "point_in_time_violations": 0}
    previous: str | None = None
    with gzip.open(path, "rt", encoding="utf-8") as handle:
        for line in handle:
            row = json.loads(line)
            checkpoint = str(row["checkpoint_time"])
            if previous is not None and checkpoint <= previous:
                raise ValueError("microstructure rows are not uniquely chronological")
            if row.get("latest_allowed_tick_time_exclusive") != checkpoint:
                counts["point_in_time_violations"] += 1
            state = str(row.get("quality_state"))
            if state not in {"OK", "DEGRADED"}:
                raise ValueError("microstructure row has an unknown quality state")
            quality[checkpoint] = state
            counts[state] = counts.get(state, 0) + 1
            counts["rows"] += 1
            previous = checkpoint
    if counts["point_in_time_violations"]:
        raise ValueError("microstructure chronology rule was violated")
    return quality, counts


def _require_safe_source(source: Mapping[str, Any], *, allow_development: bool) -> None:
    if source.get("development_outcomes_opened") is not allow_development:
        raise ValueError("dynamic target development provenance is invalid")
    for flag in (
        "holdout_opened",
        "prospective_outcomes_opened",
        "ml_training_performed",
        "risk_variant_selection_performed",
        "target_approved_for_trading",
        "pnl_calculated",
        "shadow_mode_activated",
        "orders_enabled",
    ):
        if source.get(flag) is not False:
            raise ValueError(f"dynamic target source has unsafe flag: {flag}")


def _gzip_rows(path: Path) -> Iterable[dict[str, Any]]:
    with gzip.open(path, "rt", encoding="utf-8") as handle:
        for line in handle:
            yield json.loads(line)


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
    parser.add_argument("--dynamic-dataset", type=Path, required=True)
    parser.add_argument("--microstructure-dataset", type=Path, required=True)
    parser.add_argument("--audit-id", required=True)
    args = parser.parse_args(argv)
    try:
        manifest_path = run_dynamic_target_quality_audit(
            dynamic_dataset=args.dynamic_dataset,
            microstructure_dataset=args.microstructure_dataset,
            audit_id=args.audit_id,
        )
        report = _read_json(manifest_path.parent / "report.json")
    except (FileExistsError, KeyError, OSError, TypeError, ValueError, json.JSONDecodeError) as exc:
        print(f"dynamic target quality audit failed safely: {exc}", file=sys.stderr)
        return 2
    print(f"status={report['interpretation']['status']}")
    print(f"integrity={report['integrity']}")
    print(f"missing_path={report['missing_path_bias']['overall']}")
    print(f"microstructure={report['microstructure_coverage']}")
    print(f"gates={report['diagnostic_gates']}")
    print("training=False selection=False pnl=False shadow=False orders=False")
    print(f"wrote dynamic target quality audit {manifest_path.parent}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

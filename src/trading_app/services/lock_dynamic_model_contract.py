"""Freeze the v3 entry/continuation model-dataset contract without training."""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Mapping

from trading_app.data_storage.dynamic_model_contracts import (
    write_dynamic_model_contract,
)
from trading_app.research.dynamic_model_rows import (
    CONTINUATION_FUTURE_TARGET_FIELDS,
    CONTINUATION_KNOWN_STATE_FIELDS,
    ENTRY_FUTURE_TARGET_FIELDS,
    ENTRY_KNOWN_GEOMETRY_FIELDS,
)


def lock_dynamic_model_contract(
    *,
    dynamic_target_dataset: Path,
    dynamic_target_quality_audit: Path,
    microstructure_dataset: Path,
    contract_id: str,
    output_root: Path = Path("data/research_protocols/xauusd/dynamic_models"),
) -> Path:
    """Bind exact features/tasks to the passed v3 quality gate."""

    dynamic_request, dynamic_manifest, dynamic_paths = _verified_dynamic(
        dynamic_target_dataset
    )
    audit_manifest, audit_report = _verified_audit(dynamic_target_quality_audit)
    micro_request, micro_manifest, _micro_path = _verified_microstructure(
        microstructure_dataset
    )
    if audit_report.get("interpretation", {}).get("status") != (
        "TARGET_QUALITY_SUPPORTS_BASELINE_DESIGN"
    ):
        raise ValueError("dynamic target quality does not support baseline design")
    audit_request = _read_json(dynamic_target_quality_audit / "request.json")
    if audit_request.get("dynamic_target_manifest_sha256") != _sha256(
        dynamic_target_dataset / "manifest.json"
    ):
        raise ValueError("quality audit is bound to a different dynamic dataset")
    _validate_binding(dynamic_request, micro_request)

    first_feature = _first_gzip_row(dynamic_paths["features"])
    raw_context = first_feature.get("features")
    if not isinstance(raw_context, Mapping):
        raise ValueError("dynamic feature snapshot has no context mapping")
    # Raw absolute gold price is deliberately excluded. The remaining context
    # fields are past-only and either normalized, range-scaled, or timing state.
    context_names = tuple(name for name in raw_context if name != "close_price")
    micro_names = tuple(str(name) for name in micro_manifest["feature_names"])
    probes = tuple(
        str(value["probe_id"]) for value in dynamic_request["risk_boundary_probes"]
    )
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
    contract: dict[str, Any] = {
        "schema_version": 1,
        "source": "xauusd_dynamic_model_dataset_contract",
        "contract_id": contract_id,
        "status": "LOCKED_MODEL_DATASET_ONLY",
        "created_at": datetime.now(tz=UTC).isoformat(),
        "dynamic_target_dataset": str(dynamic_target_dataset),
        "dynamic_target_manifest_sha256": _sha256(dynamic_target_dataset / "manifest.json"),
        "dynamic_target_request_sha256": dynamic_manifest["request_sha256"],
        "dynamic_target_quality_audit": str(dynamic_target_quality_audit),
        "dynamic_target_quality_manifest_sha256": _sha256(
            dynamic_target_quality_audit / "manifest.json"
        ),
        "dynamic_target_quality_report_sha256": audit_manifest["files"]["report"]["sha256"],
        "microstructure_dataset": str(microstructure_dataset),
        "microstructure_manifest_sha256": _sha256(microstructure_dataset / "manifest.json"),
        "microstructure_request_sha256": micro_manifest["request_sha256"],
        "context_feature_names": list(context_names),
        "excluded_context_features": ["close_price"],
        "microstructure_feature_names": list(micro_names),
        "risk_boundary_probe_ids": list(probes),
        "all_risk_variants_retained": True,
        "tasks": {
            "ENTRY_PATH": {
                "sides": ["LONG", "SHORT"],
                "known_geometry_fields": list(ENTRY_KNOWN_GEOMETRY_FIELDS),
                "future_target_fields": [*ENTRY_FUTURE_TARGET_FIELDS, "opportunity_class"],
                "output_is_trade_decision": False,
            },
            "CONTINUATION_PATH": {
                "sides": ["LONG", "SHORT"],
                "known_position_state_fields": list(CONTINUATION_KNOWN_STATE_FIELDS),
                "future_target_fields": [
                    *CONTINUATION_FUTURE_TARGET_FIELDS,
                    "remaining_path_class",
                ],
                "recommended_action_target": False,
                "output_is_trade_decision": False,
            },
        },
        "normalized_storage": {
            "feature_snapshot_join_key": "feature_checkpoint_time",
            "features_stored_once_per_checkpoint": True,
            "entry_and_continuation_tables_reference_features": True,
        },
        "allowed_fold_roles": ["TRAIN", "VALIDATION", "EXCLUDED"],
        "test_holdout_and_prospective_remain_sealed": True,
        **flags,
    }
    contract["contract_sha256"] = hashlib.sha256(
        json.dumps(contract, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    return write_dynamic_model_contract(output_root=output_root, contract=contract)


def _verified_dynamic(root: Path) -> tuple[dict[str, Any], dict[str, Any], dict[str, Path]]:
    request = _read_json(root / "request.json")
    report = _read_json(root / "quality_report.json")
    manifest = _read_json(root / "manifest.json")
    if manifest.get("source") != "xauusd_dynamic_target_development_dataset_v3":
        raise ValueError("dynamic model contract requires v3 targets")
    if manifest.get("request_sha256") != _sha256(root / "request.json"):
        raise ValueError("dynamic target request hash mismatch")
    if manifest.get("quality_report_sha256") != _sha256(root / "quality_report.json"):
        raise ValueError("dynamic target report hash mismatch")
    _safe_dynamic_sources(request, report, manifest)
    paths: dict[str, Path] = {}
    for name, record in manifest["files"].items():
        path = root / str(record["path"])
        if _sha256(path) != record["sha256"]:
            raise ValueError(f"dynamic target {name} hash mismatch")
        paths[name] = path
    return request, manifest, paths


def _verified_audit(root: Path) -> tuple[dict[str, Any], dict[str, Any]]:
    manifest = _read_json(root / "manifest.json")
    report = _read_json(root / "report.json")
    if manifest.get("source") != "xauusd_dynamic_target_quality_audit":
        raise ValueError("unexpected dynamic target quality audit")
    record = manifest["files"]["report"]
    if _sha256(root / str(record["path"])) != record["sha256"]:
        raise ValueError("dynamic target quality audit hash mismatch")
    _safe_audit_sources(manifest, report)
    return manifest, report


def _verified_microstructure(root: Path) -> tuple[dict[str, Any], dict[str, Any], Path]:
    request = _read_json(root / "request.json")
    report = _read_json(root / "quality_report.json")
    manifest = _read_json(root / "manifest.json")
    if manifest.get("source") != "xauusd_tick_microstructure_features":
        raise ValueError("unexpected microstructure source")
    if manifest.get("request_sha256") != _sha256(root / "request.json"):
        raise ValueError("microstructure request hash mismatch")
    if manifest.get("quality_report_sha256") != _sha256(root / "quality_report.json"):
        raise ValueError("microstructure report hash mismatch")
    for source in (request, report, manifest):
        for flag in ("holdout_opened", "ml_training_performed", "orders_enabled"):
            if source.get(flag) is not False:
                raise ValueError(f"unsafe microstructure flag: {flag}")
    record = manifest["features"]
    path = root / str(record["path"])
    if _sha256(path) != record["sha256"]:
        raise ValueError("microstructure features hash mismatch")
    return request, manifest, path


def _validate_binding(dynamic: Mapping[str, Any], micro: Mapping[str, Any]) -> None:
    for key in (
        "tick_source",
        "tick_request_sha256",
        "development_start",
        "development_end_exclusive",
        "protocol_sha256",
    ):
        if dynamic.get(key) != micro.get(key):
            raise ValueError(f"dynamic and microstructure sources differ: {key}")


def _safe_dynamic_sources(*sources: Mapping[str, Any]) -> None:
    for source in sources:
        if source.get("development_outcomes_opened") is not True:
            raise ValueError("dynamic development provenance is invalid")
        for flag in (
            "holdout_opened",
            "prospective_outcomes_opened",
            "ml_training_performed",
            "risk_variant_selection_performed",
            "orders_enabled",
        ):
            if source.get(flag) is not False:
                raise ValueError(f"unsafe dynamic source flag: {flag}")


def _safe_audit_sources(*sources: Mapping[str, Any]) -> None:
    for source in sources:
        if source.get("development_outcomes_opened") is not True:
            raise ValueError("quality audit development provenance is invalid")
        if source.get("microstructure_features_opened") is not True:
            raise ValueError("quality audit microstructure provenance is invalid")
        for flag in (
            "holdout_opened",
            "prospective_outcomes_opened",
            "ml_training_performed",
            "risk_variant_selection_performed",
            "orders_enabled",
        ):
            if source.get(flag) is not False:
                raise ValueError(f"unsafe quality audit flag: {flag}")


def _first_gzip_row(path: Path) -> dict[str, Any]:
    with gzip.open(path, "rt", encoding="utf-8") as handle:
        return json.loads(handle.readline())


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
    parser.add_argument("--dynamic-target-dataset", type=Path, required=True)
    parser.add_argument("--dynamic-target-quality-audit", type=Path, required=True)
    parser.add_argument("--microstructure-dataset", type=Path, required=True)
    parser.add_argument("--contract-id", required=True)
    args = parser.parse_args(argv)
    try:
        manifest = lock_dynamic_model_contract(
            dynamic_target_dataset=args.dynamic_target_dataset,
            dynamic_target_quality_audit=args.dynamic_target_quality_audit,
            microstructure_dataset=args.microstructure_dataset,
            contract_id=args.contract_id,
        )
    except (FileExistsError, KeyError, OSError, TypeError, ValueError) as exc:
        print(f"dynamic model contract failed safely: {exc}", file=sys.stderr)
        return 2
    print("status=LOCKED_MODEL_DATASET_ONLY tasks=ENTRY_PATH,CONTINUATION_PATH")
    print("training=False selection=False holdout=False prospective=False orders=False")
    print(f"wrote dynamic model contract {manifest.parent}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

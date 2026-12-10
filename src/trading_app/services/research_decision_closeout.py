"""Consolidate immutable ICMarkets research artifacts into one close-out report."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Any, Mapping

from trading_app.data_storage.research_decision_artifacts import (
    write_research_decision_artifact,
)

_REGISTRY_SOURCE = "xauusd_icmarkets_standard_research_registry"


def build_research_decision_closeout(
    *,
    registry_path: Path,
    output_root: Path,
    report_id: str,
) -> Path:
    """Verify each declared artifact and write the consolidated decision.

    This is reporting, not another experiment. It opens only already-inspected
    development reports and their manifests; prospective outcome files are not
    accepted as inputs and no model is fitted.
    """

    registry = _read_json(registry_path)
    _validate_registry(registry)

    verified_branches: list[dict[str, Any]] = []
    seen_paths: set[Path] = set()
    for declaration in registry["branches"]:
        artifact = Path(str(declaration["artifact_path"]))
        canonical = artifact.resolve()
        if canonical in seen_paths:
            raise ValueError(f"duplicate research artifact: {artifact}")
        seen_paths.add(canonical)
        verified_branches.append(_verify_branch(declaration, artifact))

    holdout_opened = any(item["safety"]["holdout_opened"] for item in verified_branches)
    orders_enabled = any(item["safety"]["orders_enabled"] for item in verified_branches)
    if holdout_opened:
        raise ValueError("close-out failed: a declared branch opened/evaluated HOLDOUT")
    if orders_enabled:
        raise ValueError("close-out failed: a declared branch enabled orders/execution")

    rejected = sum(item["declared_decision"] == "REJECTED" for item in verified_branches)
    trained = sum(item["safety"]["ml_training_performed"] for item in verified_branches)
    report = {
        "schema_version": 1,
        "source": "xauusd_research_decision_closeout",
        "report_id": report_id,
        "scope": registry["scope"],
        "instrument": registry["instrument"],
        "broker": registry["broker"],
        "pricing_type": registry["pricing_type"],
        "branch_count": len(verified_branches),
        "rejected_branch_count": rejected,
        "ml_trained_branch_count": trained,
        "branches": verified_branches,
        "final_decision": dict(registry["final_decision"]),
        "prospective_status": {
            "raw_collection_may_continue": True,
            "outcome_labels_may_be_opened": False,
            "models_may_be_scored": False,
            "holdout_opened": False,
            "reason": "NO_DEVELOPMENT_CANDIDATE_EARNED_PROSPECTIVE_OUTCOME_ACCESS",
        },
        "safety": {
            "all_declared_artifacts_verified": True,
            "holdout_opened": False,
            "ml_training_performed_by_this_report": False,
            "orders_enabled": False,
            "shadow_mode_enabled": False,
            "demo_execution_enabled": False,
            "live_execution_enabled": False,
        },
    }
    request = {
        "schema_version": 1,
        "source": "xauusd_research_decision_closeout",
        "report_id": report_id,
        "registry_path": str(registry_path),
        "registry_sha256": _sha256(registry_path),
        "artifact_paths": [str(item["artifact_path"]) for item in registry["branches"]],
        "holdout_opened": False,
        "ml_training_performed": False,
        "orders_enabled": False,
    }
    return write_research_decision_artifact(
        output_root=output_root,
        report_id=report_id,
        request=request,
        report=report,
    )


def _verify_branch(declaration: Mapping[str, Any], artifact: Path) -> dict[str, Any]:
    manifest_path = artifact / "manifest.json"
    report_path = artifact / "report.json"
    manifest = _read_json(manifest_path)
    report = _read_json(report_path)
    verified_files = _verify_manifest_files(artifact, manifest)

    actual_id = report.get("research_id", report.get("audit_id"))
    expected_id = declaration["artifact_id"]
    if actual_id != expected_id:
        raise ValueError(
            f"artifact ID mismatch for {artifact}: expected {expected_id}, got {actual_id}"
        )

    holdout_opened = _holdout_opened(report) or _holdout_opened(manifest)
    orders_enabled = _any_true(
        report,
        manifest,
        keys=(
            "orders_enabled",
            "shadow_mode_enabled",
            "demo_execution_enabled",
            "live_execution_enabled",
        ),
    )
    training = bool(
        report.get("ml_training_performed", manifest.get("ml_training_performed", False))
    )
    observed_gate = _observed_gate(report)
    # A declaration may explain an old artifact that predates standardized gate
    # fields, but it may never override a saved gate that allowed promotion.
    if observed_gate["promotion_allowed"] is True:
        raise ValueError(f"declared rejected branch has a promotion-allowed gate: {artifact}")

    return {
        "branch_id": declaration["branch_id"],
        "title": declaration["title"],
        "category": declaration["category"],
        "artifact_id": actual_id,
        "artifact_path": str(artifact),
        "artifact_manifest_sha256": _sha256(manifest_path),
        "artifact_report_sha256": _sha256(report_path),
        "verified_manifest_file_count": verified_files,
        "declared_decision": declaration["decision"],
        "declared_reason": declaration["reason"],
        "observed_gate": observed_gate,
        "safety": {
            "holdout_opened": holdout_opened,
            "ml_training_performed": training,
            "orders_enabled": orders_enabled,
        },
    }


def _verify_manifest_files(root: Path, manifest: Mapping[str, Any]) -> int:
    files = manifest.get("files")
    if not isinstance(files, Mapping) or not files:
        raise ValueError(f"artifact manifest has no file records: {root}")
    verified = 0
    for name, record in files.items():
        if not isinstance(record, Mapping):
            raise ValueError(f"invalid manifest file record {name}: {root}")
        relative = Path(str(record.get("path", "")))
        if relative.is_absolute() or ".." in relative.parts or not relative.parts:
            raise ValueError(f"unsafe manifest file path {relative}: {root}")
        path = root / relative
        if not path.is_file():
            raise FileNotFoundError(f"manifest file is missing: {path}")
        if _sha256(path) != record.get("sha256"):
            raise ValueError(f"manifest hash mismatch: {path}")
        verified += 1
    return verified


def _observed_gate(report: Mapping[str, Any]) -> dict[str, Any]:
    promotion = report.get("promotion_summary")
    if isinstance(promotion, Mapping):
        return {
            "status": promotion.get("status"),
            "reason": promotion.get("reason"),
            "promotion_allowed": promotion.get("status") == "REQUIRES_PROSPECTIVE_HOLDOUT",
        }
    gate = report.get("promotion_gate")
    if isinstance(gate, Mapping):
        allowed = gate.get("automatic_promotion_allowed")
        return {
            "status": "PROMOTION_ALLOWED" if allowed else "PROMOTION_NOT_ALLOWED",
            "reason": "STANDARDIZED_REASON_NOT_PRESENT_IN_LEGACY_ARTIFACT",
            "promotion_allowed": bool(allowed),
        }
    interpretation = report.get("interpretation")
    if isinstance(interpretation, Mapping):
        return {
            "status": interpretation.get("status"),
            "reason": interpretation.get("reason"),
            "promotion_allowed": False,
        }
    return {
        "status": "LEGACY_ARTIFACT_NO_STANDARD_GATE",
        "reason": "USE_DECLARED_DECISION_WITH_VERIFIED_IMMUTABLE_REPORT",
        "promotion_allowed": None,
    }


def _holdout_opened(payload: Mapping[str, Any]) -> bool:
    if bool(payload.get("holdout_opened", payload.get("holdout_file_opened", False))):
        return True
    holdout = payload.get("holdout")
    if not isinstance(holdout, Mapping):
        return False
    return any(bool(holdout.get(key, False)) for key in ("opened", "file_opened", "evaluated"))


def _any_true(*payloads: Mapping[str, Any], keys: tuple[str, ...]) -> bool:
    return any(bool(payload.get(key, False)) for payload in payloads for key in keys)


def _validate_registry(registry: Mapping[str, Any]) -> None:
    if registry.get("schema_version") != 1 or registry.get("source") != _REGISTRY_SOURCE:
        raise ValueError("unsupported research-decision registry")
    for field in ("scope", "instrument", "broker", "pricing_type", "final_decision"):
        if not registry.get(field):
            raise ValueError(f"research-decision registry is missing {field}")
    branches = registry.get("branches")
    if not isinstance(branches, list) or not branches:
        raise ValueError("research-decision registry has no branches")
    ids: set[str] = set()
    for item in branches:
        if not isinstance(item, Mapping):
            raise ValueError("research-decision branch must be an object")
        for field in ("branch_id", "title", "category", "artifact_id", "artifact_path", "decision", "reason"):
            if not item.get(field):
                raise ValueError(f"research-decision branch is missing {field}")
        if item["decision"] != "REJECTED":
            raise ValueError("this close-out accepts only rejected development branches")
        if item["branch_id"] in ids:
            raise ValueError(f"duplicate branch ID: {item['branch_id']}")
        ids.add(str(item["branch_id"]))


def _read_json(path: Path) -> dict[str, Any]:
    if not path.is_file():
        raise FileNotFoundError(f"required JSON file is missing: {path}")
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError(f"JSON root must be an object: {path}")
    return value


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--registry", type=Path, required=True)
    parser.add_argument("--report-id", required=True)
    parser.add_argument(
        "--output-root",
        type=Path,
        default=Path("data/research/xauusd/research_decisions"),
    )
    args = parser.parse_args(argv)
    try:
        manifest_path = build_research_decision_closeout(
            registry_path=args.registry,
            output_root=args.output_root,
            report_id=args.report_id,
        )
        report = _read_json(manifest_path.parent / "report.json")
        print(
            "research close-out "
            f"branches={report['branch_count']} rejected={report['rejected_branch_count']} "
            f"trained={report['ml_trained_branch_count']}"
        )
        print(
            "final decision="
            f"{report['final_decision']['status']} "
            f"reason={report['final_decision']['reason']}"
        )
        print("holdout opened=False outcomes_opened=False orders=False")
        print(f"wrote research-decision report {manifest_path.parent}")
        return 0
    except (OSError, ValueError, json.JSONDecodeError) as error:
        print(f"research close-out failed safely: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())

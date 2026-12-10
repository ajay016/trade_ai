"""Lock the regime-adaptive two-sided experiment before dataset work or fit."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Any, Mapping

from trading_app.data_storage.normal_market_evidence_inventories import (
    load_normal_market_evidence_inventory,
)
from trading_app.data_storage.regime_adaptive_protocols import (
    write_regime_adaptive_protocol,
)
from trading_app.research.regime_adaptive_protocol import (
    build_regime_adaptive_protocol,
)

DEFAULT_EVIDENCE = Path(
    "data/research/xauusd/normal_market_evidence/"
    "icmarkets-xauusd-normal-market-evidence-20260730-01"
)
DEFAULT_DATASET = Path(
    "data/features/xauusd/dynamic_model_ready/"
    "icmarkets-xauusd-dynamic-model-ready-v1-20260717-01"
)


def lock_regime_adaptive_protocol(
    *,
    evidence_inventory: Path,
    model_dataset: Path,
    protocol_id: str,
    output_root: Path = Path(
        "data/research_protocols/xauusd/regime_adaptive"
    ),
) -> Path:
    """Verify metadata/provenance and persist a no-training protocol."""

    evidence_root = (
        evidence_inventory
        if evidence_inventory.is_dir()
        else evidence_inventory.parent
    )
    evidence = load_normal_market_evidence_inventory(evidence_root)
    evidence_report = evidence["report"]
    if evidence_report.get("current_trading_model_status") != (
        "NO_MODEL_APPROVED_FOR_TRADING"
    ):
        raise ValueError("evidence inventory does not reject current model branch")
    conclusion = evidence_report.get("cross_artifact_conclusion", {})
    recommendation = evidence_report.get("next_experiment", {})
    if conclusion.get("status") != "CURRENT_NORMAL_MARKET_MODEL_BRANCH_REJECTED":
        raise ValueError("evidence inventory conclusion is not reviewed")
    if recommendation.get("protocol_family") != (
        "REGIME_ADAPTIVE_TWO_SIDED_FORECAST"
    ):
        raise ValueError("evidence inventory recommends another protocol family")

    dataset_root = model_dataset if model_dataset.is_dir() else model_dataset.parent
    manifest_path = dataset_root / "manifest.json"
    request_path = dataset_root / "request.json"
    quality_path = dataset_root / "quality_report.json"
    manifest = _load(manifest_path)
    request = _load(request_path)
    quality = _load(quality_path)
    if manifest.get("source") != "xauusd_dynamic_model_ready_dataset":
        raise ValueError("unsupported regime-adaptive model dataset")
    if manifest.get("request_sha256") != _sha256(request_path):
        raise ValueError("regime-adaptive dataset request hash mismatch")
    if manifest.get("quality_report_sha256") != _sha256(quality_path):
        raise ValueError("regime-adaptive dataset quality hash mismatch")
    for payload in (manifest, request, quality):
        _require_safe(payload)
    if quality.get("interpretation", {}).get("status") != (
        "DYNAMIC_MODEL_DATASET_READY_FOR_BASELINE_PROTOCOL"
    ):
        raise ValueError("regime-adaptive source dataset quality is not ready")
    files = manifest.get("files")
    if not isinstance(files, Mapping):
        raise ValueError("regime-adaptive dataset file index is missing")
    row_counts: dict[str, int] = {}
    first_times: list[str] = []
    last_times: list[str] = []
    for role in ("feature_snapshots", "entry_examples", "continuation_examples"):
        record = files.get(role)
        if not isinstance(record, Mapping):
            raise ValueError(f"regime-adaptive source table is missing: {role}")
        path = dataset_root / str(record["path"])
        if _sha256(path) != record.get("sha256"):
            raise ValueError(f"regime-adaptive source table hash mismatch: {role}")
        row_counts[role] = int(record["row_count"])
        first_times.append(str(record["first_time"]))
        last_times.append(str(record["last_time"]))

    protocol = build_regime_adaptive_protocol(
        protocol_id=protocol_id,
        evidence_inventory=str(evidence_root),
        evidence_manifest_sha256=_sha256(evidence_root / "manifest.json"),
        evidence_report_sha256=_sha256(evidence_root / "report.json"),
        model_dataset=str(dataset_root),
        dataset_manifest_sha256=_sha256(manifest_path),
        dataset_request_sha256=_sha256(request_path),
        dataset_quality_report_sha256=_sha256(quality_path),
        source_contract_manifest_sha256=str(request["contract_manifest_sha256"]),
        source_contract_sha256=str(request["contract_sha256"]),
        context_feature_names=manifest["context_feature_names"],
        microstructure_feature_names=manifest["microstructure_feature_names"],
        source_row_counts=row_counts,
        source_first_time=min(first_times),
        source_last_time=max(last_times),
    )
    return write_regime_adaptive_protocol(
        output_root=output_root,
        protocol=protocol,
    )


def _require_safe(payload: Mapping[str, Any]) -> None:
    for key in (
        "holdout_opened",
        "prospective_outcomes_opened",
        "ml_training_performed",
        "risk_variant_selection_performed",
        "target_approved_for_trading",
        "pnl_calculated",
        "shadow_mode_activated",
        "orders_enabled",
    ):
        if payload.get(key) is not False:
            raise ValueError(f"unsafe regime-adaptive source flag: {key}")


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _load(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError(f"JSON object required: {path}")
    return value


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--protocol-id", required=True)
    parser.add_argument("--evidence-inventory", type=Path, default=DEFAULT_EVIDENCE)
    parser.add_argument("--model-dataset", type=Path, default=DEFAULT_DATASET)
    args = parser.parse_args(argv)
    try:
        manifest = lock_regime_adaptive_protocol(
            evidence_inventory=args.evidence_inventory,
            model_dataset=args.model_dataset,
            protocol_id=args.protocol_id,
        )
    except (
        FileExistsError,
        KeyError,
        OSError,
        TypeError,
        ValueError,
        json.JSONDecodeError,
    ) as exc:
        print(f"regime-adaptive protocol failed safely: {exc}", file=sys.stderr)
        return 2
    print("status=LOCKED_BEFORE_REGIME_ADAPTIVE_DATASET_OR_FIT")
    print("folds=2 sides=2 tasks=3 horizons=60,240 partial_july=EXCLUDED")
    print(
        "support=TRAIN_ONLY event_entry=NORMAL_ONLY "
        "unsupported=NO_TRADE drift_block=NO_TRADE"
    )
    print(
        "outcomes=False test=False holdout=False prospective=False "
        "training=False selection=False pnl=False shadow=False mt5=False orders=False"
    )
    print(f"wrote regime-adaptive protocol {manifest.parent}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

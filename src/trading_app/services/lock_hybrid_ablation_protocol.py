"""Lock the paired XAUUSD price-only versus hybrid-context experiment."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Callable, Sequence

from trading_app.data_storage.hybrid_ablation_protocols import (
    write_hybrid_ablation_protocol,
)
from trading_app.data_storage.hybrid_features import (
    load_paired_hybrid_feature_dataset,
)
from trading_app.research.hybrid_ablation_protocol import (
    build_hybrid_ablation_protocol,
)


def lock_hybrid_ablation_protocol(
    *,
    feature_dataset: Path,
    protocol_id: str,
    output_root: Path,
    clock: Callable[[], datetime] = lambda: datetime.now(tz=UTC),
) -> Path:
    """Bind the exact feature artifact and freeze the later comparison."""

    manifest = load_paired_hybrid_feature_dataset(feature_dataset)
    root = feature_dataset.parent if feature_dataset.name == "manifest.json" else feature_dataset
    request = _load(root / "request.json")
    quality = _load(root / "quality_report.json")
    _validate_feature_source(manifest, request, quality)
    protocol = build_hybrid_ablation_protocol(
        protocol_id=protocol_id,
        created_at=clock(),
        feature_dataset=str(root),
        feature_manifest_sha256=_sha256(root / "manifest.json"),
        feature_request_sha256=manifest["request_sha256"],
        feature_quality_sha256=manifest["quality_report_sha256"],
        source_protocol_sha256=str(request["protocol_sha256"]),
        source_row_count=int(manifest["row_count"]),
        source_trading_date_count=int(manifest["trading_date_count"]),
        first_checkpoint_time=str(manifest["first_checkpoint_time"]),
        last_checkpoint_time=str(manifest["last_checkpoint_time"]),
        control_feature_names=manifest["control_feature_names"],
        context_feature_names=manifest["hybrid_context_feature_names"],
    )
    return write_hybrid_ablation_protocol(output_root=output_root, protocol=protocol)


def _validate_feature_source(
    manifest: dict[str, Any], request: dict[str, Any], quality: dict[str, Any]
) -> None:
    if manifest.get("status") != "PAIRED_FEATURE_QUALITY_PASSED_ABLATION_LOCK_ALLOWED":
        raise ValueError("paired hybrid feature quality did not authorize protocol lock")
    if quality.get("status") != manifest.get("status"):
        raise ValueError("paired hybrid manifest and quality statuses differ")
    interpretation = quality.get("interpretation", {})
    if interpretation.get("next_action") != "LOCK_PAIRED_ABLATION_EVALUATION_PROTOCOL":
        raise ValueError("paired hybrid quality does not authorize this next action")
    if manifest.get("paired_control_treatment_same_checkpoints") is not True:
        raise ValueError("paired hybrid source does not guarantee identical checkpoints")
    if request.get("same_checkpoints_required") is not True:
        raise ValueError("paired hybrid request does not require identical checkpoints")
    if request.get("treatment") != "CONTROL_PLUS_HYBRID_CONTEXT_FEATURE_MAPPING":
        raise ValueError("paired hybrid treatment definition changed")
    for document in (manifest, request, quality):
        for key in (
            "source_target_values_opened",
            "source_outcome_tables_opened",
            "test_opened",
            "holdout_opened",
            "prospective_outcomes_opened",
            "ml_training_performed",
            "model_selected",
            "pnl_calculated",
            "shadow_mode_activated",
            "orders_enabled",
        ):
            # Legacy/request documents may omit model_selected, but any value
            # that is present must remain explicitly false.
            if key in document and document[key] is not False:
                raise ValueError(f"unsafe paired hybrid source flag: {key}")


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


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--features", type=Path, required=True)
    parser.add_argument("--protocol-id", required=True)
    parser.add_argument(
        "--output-root",
        type=Path,
        default=Path("data/research_protocols/xauusd/hybrid_ablation"),
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        manifest_path = lock_hybrid_ablation_protocol(
            feature_dataset=args.features,
            protocol_id=args.protocol_id,
            output_root=args.output_root,
        )
        protocol = _load(manifest_path.parent / "protocol.json")
    except (FileExistsError, KeyError, OSError, TypeError, ValueError) as error:
        print(f"hybrid ablation protocol failed safely: {error}", file=sys.stderr)
        return 1
    arms = protocol["experiment_arms"]
    print(
        f"locked hybrid ablation protocol {manifest_path.parent} "
        f"folds={len(protocol['chronology']['folds'])} "
        f"control_features={len(arms['control']['features'])} "
        f"treatment_features={len(arms['treatment']['features'])}"
    )
    print(
        "targets_opened=False outcomes_opened=False test_opened=False "
        "holdout_opened=False training=False pnl=False orders=False"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

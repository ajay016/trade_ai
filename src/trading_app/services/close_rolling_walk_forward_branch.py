"""Record the failed weekly rolling branch as closed before target joining."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Any

from trading_app.data_storage.rolling_walk_forward_adaptation_protocols import (
    load_rolling_walk_forward_adaptation_protocol,
)
from trading_app.data_storage.rolling_walk_forward_closeouts import (
    write_rolling_walk_forward_closeout,
)
from trading_app.data_storage.rolling_walk_forward_metadata import (
    load_rolling_walk_forward_metadata,
)
from trading_app.research.rolling_walk_forward_closeout import (
    build_rolling_walk_forward_closeout,
)

DEFAULT_PROTOCOL = Path(
    "data/research_protocols/xauusd/rolling_walk_forward_adaptation/"
    "icmarkets-xauusd-weekly-rolling-adaptation-v1-20260802-01"
)
DEFAULT_METADATA = Path(
    "data/features/xauusd/rolling_walk_forward_metadata/"
    "icmarkets-xauusd-weekly-rolling-metadata-v1-20260802-01"
)
DEFAULT_OUTPUT_ROOT = Path("data/research/xauusd/rolling_walk_forward_closeouts")
_FLAGS = {
    "source_feature_values_opened": False,
    "source_target_values_opened": False,
    "source_outcome_tables_opened": False,
    "development_outcomes_opened": False,
    "test_opened": False,
    "holdout_opened": False,
    "prospective_outcomes_opened": False,
    "ml_training_performed": False,
    "model_selected": False,
    "risk_variant_selected": False,
    "target_approved_for_trading": False,
    "pnl_calculated": False,
    "shadow_mode_activated": False,
    "mt5_connected": False,
    "orders_enabled": False,
}


def close_rolling_walk_forward_branch(
    *,
    closeout_id: str,
    protocol_path: Path = DEFAULT_PROTOCOL,
    metadata_path: Path = DEFAULT_METADATA,
    output_root: Path = DEFAULT_OUTPUT_ROOT,
) -> Path:
    """Hash-verify the two branch artifacts and persist the closure decision."""

    protocol_root = protocol_path if protocol_path.is_dir() else protocol_path.parent
    metadata_root = metadata_path if metadata_path.is_dir() else metadata_path.parent
    protocol_manifest_path = protocol_root / "manifest.json"
    metadata_manifest_path = metadata_root / "manifest.json"
    protocol = load_rolling_walk_forward_adaptation_protocol(protocol_root)
    metadata_manifest = load_rolling_walk_forward_metadata(metadata_root)
    protocol_manifest = _load(protocol_manifest_path)
    metadata_request = _load(metadata_root / "request.json")
    metadata_report_path = metadata_root / "report.json"
    metadata_report = _load(metadata_report_path)
    protocol_manifest_sha256 = _sha256(protocol_manifest_path)
    metadata_manifest_sha256 = _sha256(metadata_manifest_path)
    metadata_report_sha256 = _sha256(metadata_report_path)
    report = build_rolling_walk_forward_closeout(
        closeout_id=closeout_id,
        protocol=protocol,
        protocol_manifest=protocol_manifest,
        protocol_manifest_sha256=protocol_manifest_sha256,
        metadata_request=metadata_request,
        metadata_report=metadata_report,
        metadata_manifest=metadata_manifest,
        metadata_manifest_sha256=metadata_manifest_sha256,
        metadata_report_sha256=metadata_report_sha256,
    )
    request = {
        "schema_version": 1,
        "source": "xauusd_weekly_rolling_branch_closeout",
        "closeout_id": closeout_id,
        "protocol": str(protocol_root),
        "protocol_manifest_sha256": protocol_manifest_sha256,
        "protocol_sha256": protocol["protocol_sha256"],
        "metadata": str(metadata_root),
        "metadata_manifest_sha256": metadata_manifest_sha256,
        "metadata_report_sha256": metadata_report_sha256,
        **_FLAGS,
    }
    return write_rolling_walk_forward_closeout(
        output_root=output_root,
        closeout_id=closeout_id,
        request=request,
        report=report,
    )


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


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--closeout-id", required=True)
    parser.add_argument("--protocol", type=Path, default=DEFAULT_PROTOCOL)
    parser.add_argument("--metadata", type=Path, default=DEFAULT_METADATA)
    parser.add_argument("--output-root", type=Path, default=DEFAULT_OUTPUT_ROOT)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        manifest = close_rolling_walk_forward_branch(
            closeout_id=args.closeout_id,
            protocol_path=args.protocol,
            metadata_path=args.metadata,
            output_root=args.output_root,
        )
        report = _load(manifest.parent / "report.json")
    except (FileExistsError, KeyError, OSError, TypeError, ValueError, json.JSONDecodeError) as error:
        print(f"weekly rolling closeout failed safely: {error}", file=sys.stderr)
        return 2
    print(f"status={report['decision']['status']}")
    print(
        f"protocol={report['branch']['protocol_id']} "
        f"metadata={report['branch']['metadata_dataset_id']}"
    )
    print(
        f"gate_failures={report['verified_failure']['gate_failure_count']} "
        f"eligible={report['verified_failure']['eligible_annotations_across_fold_horizon_copies']}"
    )
    print(
        "features=False targets=False outcomes=False test=False holdout=False "
        "prospective=False training=False pnl=False mt5=False orders=False"
    )
    print(f"next_action={report['future_research_boundary']['next_action']}")
    print(f"wrote weekly rolling closeout {manifest.parent}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

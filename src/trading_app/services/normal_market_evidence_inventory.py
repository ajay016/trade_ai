"""Create a read-only inventory of reviewed normal-market research evidence."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from trading_app.data_storage.normal_market_evidence_inventories import (
    load_normal_market_evidence_inventory,
    write_normal_market_evidence_inventory,
)
from trading_app.research.normal_market_evidence import (
    build_normal_market_inventory,
    inspect_normal_market_artifact,
)

DEFAULT_ARTIFACTS = (
    Path(
        "data/models/xauusd/two_sided_linear/"
        "icmarkets-xauusd-two-sided-linear-20260714-01"
    ),
    Path(
        "data/models/xauusd/two_sided_boosted/"
        "icmarkets-xauusd-two-sided-boosted-20260714-01"
    ),
    Path(
        "data/research/xauusd/two_sided_stability/"
        "icmarkets-xauusd-two-sided-stability-20260714-01"
    ),
    Path(
        "data/research/xauusd/two_sided_target_formulation/"
        "icmarkets-xauusd-two-sided-target-formulation-20260714-01"
    ),
    Path(
        "data/models/xauusd/dynamic_baseline/"
        "icmarkets-xauusd-dynamic-baseline-research-v1-20260717-01"
    ),
    Path(
        "data/models/xauusd/calibrated_path_forecast/"
        "icmarkets-xauusd-calibrated-path-forecast-research-v1-20260717-01"
    ),
    Path(
        "data/models/xauusd/calibrated_path_forecast/"
        "icmarkets-xauusd-calibrated-path-v2-paired-context-research-20260717-01"
    ),
    Path(
        "data/models/xauusd/calibrated_path_forecast/"
        "icmarkets-xauusd-calibrated-path-v2-microstructure-research-20260717-01"
    ),
)

_FLAGS = {
    "development_outcomes_opened_by_inventory": False,
    "test_opened": False,
    "holdout_opened": False,
    "prospective_outcomes_opened": False,
    "ml_training_performed_by_inventory": False,
    "model_selected_by_inventory": False,
    "pnl_calculated": False,
    "shadow_mode_activated": False,
    "mt5_connected": False,
    "orders_enabled": False,
}


def run_normal_market_evidence_inventory(
    *,
    artifact_paths: tuple[Path, ...],
    output_root: Path,
    inventory_id: str,
) -> Path:
    """Verify source artifacts, synthesize conclusions, and persist them."""

    records = tuple(
        inspect_normal_market_artifact(path) for path in artifact_paths
    )
    report = {
        "source": "xauusd_normal_market_evidence_inventory",
        "inventory_id": inventory_id,
        **build_normal_market_inventory(records),
    }
    request = {
        "schema_version": 1,
        "source": "xauusd_normal_market_evidence_inventory",
        "inventory_id": inventory_id,
        "input_role": "HASH_VERIFIED_NORMAL_MARKET_DEVELOPMENT_ARTIFACTS_ONLY",
        "artifact_paths": [str(path) for path in artifact_paths],
        "artifact_count": len(artifact_paths),
        "default_reviewed_catalog_used": artifact_paths == DEFAULT_ARTIFACTS,
        **_FLAGS,
    }
    return write_normal_market_evidence_inventory(
        output_root=output_root,
        inventory_id=inventory_id,
        request=request,
        report=report,
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inventory-id", required=True)
    parser.add_argument(
        "--artifact",
        action="append",
        type=Path,
        default=None,
        help="Artifact directory; repeat to override the reviewed default catalog.",
    )
    parser.add_argument(
        "--output-root",
        type=Path,
        default=Path("data/research/xauusd/normal_market_evidence"),
    )
    args = parser.parse_args(argv)
    artifacts = tuple(args.artifact) if args.artifact else DEFAULT_ARTIFACTS
    try:
        manifest = run_normal_market_evidence_inventory(
            artifact_paths=artifacts,
            output_root=args.output_root,
            inventory_id=args.inventory_id,
        )
        report = load_normal_market_evidence_inventory(manifest)["report"]
    except (
        FileExistsError,
        KeyError,
        OSError,
        TypeError,
        ValueError,
        json.JSONDecodeError,
    ) as exc:
        print(f"normal-market evidence inventory failed safely: {exc}", file=sys.stderr)
        return 2
    print(
        f"artifacts={report['artifact_count']} "
        f"models={report['model_experiment_count']} "
        f"rejected={report['rejected_model_count']} "
        f"promoted={report['promoted_model_count']} "
        f"diagnostics={report['diagnostic_count']}"
    )
    print(
        f"model_status={report['current_trading_model_status']} "
        f"next={report['next_experiment']['protocol_family']} "
        f"next_status={report['next_experiment']['status']}"
    )
    print(
        "inventory_only=True source_hashes_verified=True outcomes=False "
        "test=False holdout=False prospective=False training=False pnl=False "
        "shadow=False mt5=False orders=False"
    )
    print(f"wrote normal-market evidence inventory {manifest.parent}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

"""Close the rejected hybrid branch and lock the corrected XAUUSD decision design."""

from __future__ import annotations

import argparse
import hashlib
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Callable, Sequence

from trading_app.data_storage.end_to_end_decision_protocols import (
    write_end_to_end_decision_protocol,
)
from trading_app.data_storage.hybrid_ablation_model_artifacts import (
    load_hybrid_ablation_model_artifact,
)
from trading_app.research.end_to_end_decision_protocol import (
    build_end_to_end_decision_protocol,
)


def lock_end_to_end_decision_protocol(
    *,
    rejected_artifact: Path,
    blueprint: Path,
    protocol_id: str,
    output_root: Path,
    clock: Callable[[], datetime] = lambda: datetime.now(tz=UTC),
) -> Path:
    """Verify the negative result and lock a no-training research reset."""

    manifest, report = load_hybrid_ablation_model_artifact(rejected_artifact)
    _validate_rejected_result(manifest, report)
    root = rejected_artifact.parent if rejected_artifact.name == "manifest.json" else rejected_artifact
    if not blueprint.is_file():
        raise FileNotFoundError(f"authoritative blueprint is missing: {blueprint}")
    protocol = build_end_to_end_decision_protocol(
        protocol_id=protocol_id,
        created_at=clock(),
        blueprint_path=str(blueprint),
        blueprint_sha256=_sha256(blueprint),
        rejected_artifact=str(root),
        rejected_manifest_sha256=_sha256(root / "manifest.json"),
        rejected_report_sha256=_sha256(root / "report.json"),
        rejected_status=str(report["status"]),
    )
    return write_end_to_end_decision_protocol(
        output_root=output_root,
        protocol=protocol,
    )


def _validate_rejected_result(manifest: dict, report: dict) -> None:
    if report.get("status") != "HYBRID_CONTEXT_ABLATION_REJECTED_ON_DEVELOPMENT":
        raise ValueError("hybrid result is not the required rejected development result")
    branch = report.get("branch_summary", {})
    if branch.get("status") != "REJECT":
        raise ValueError("hybrid branch summary is not rejected")
    if branch.get("passed_long_packages") or branch.get("passed_short_packages"):
        raise ValueError("rejected hybrid branch unexpectedly contains passed packages")
    # The reset can inspect the prior development report but may not inherit any
    # capability that exposed later evidence or authorized trading.
    for key in (
        "test_opened",
        "holdout_opened",
        "prospective_outcomes_opened",
        "model_selected",
        "pnl_calculated",
        "shadow_mode_activated",
        "orders_enabled",
    ):
        if manifest.get(key) is not False:
            raise ValueError(f"unsafe rejected hybrid artifact flag: {key}")


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rejected-artifact", type=Path, required=True)
    parser.add_argument(
        "--blueprint",
        type=Path,
        default=Path("docs/trading_system_blueprint.tex"),
    )
    parser.add_argument("--protocol-id", required=True)
    parser.add_argument(
        "--output-root",
        type=Path,
        default=Path("data/research_protocols/xauusd/end_to_end_decision"),
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        manifest_path = lock_end_to_end_decision_protocol(
            rejected_artifact=args.rejected_artifact,
            blueprint=args.blueprint,
            protocol_id=args.protocol_id,
            output_root=args.output_root,
        )
    except (FileExistsError, KeyError, OSError, TypeError, ValueError) as error:
        print(f"end-to-end decision protocol failed safely: {error}", file=sys.stderr)
        return 1
    print(f"locked end-to-end decision protocol {manifest_path.parent}")
    print(
        "next=BUILD_DECISION_EPISODE_DATASET_CONTRACT_WITHOUT_TRAINING "
        "training=False test=False holdout=False pnl=False shadow=False orders=False"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

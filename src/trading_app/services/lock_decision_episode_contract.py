"""Lock the no-row XAUUSD entry and position-supervision dataset contract."""

from __future__ import annotations

import argparse
import hashlib
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Callable, Sequence

from trading_app.data_storage.decision_episode_contracts import (
    write_decision_episode_contract,
)
from trading_app.data_storage.end_to_end_decision_protocols import (
    load_end_to_end_decision_protocol,
)
from trading_app.research.decision_episode_contract import (
    build_decision_episode_contract,
)


def lock_decision_episode_contract(
    *,
    reset_protocol: Path,
    contract_id: str,
    output_root: Path,
    clock: Callable[[], datetime] = lambda: datetime.now(tz=UTC),
) -> Path:
    """Bind the reset metadata and freeze row/label rules without reading rows."""

    reset = load_end_to_end_decision_protocol(reset_protocol)
    _validate_reset(reset)
    root = reset_protocol.parent if reset_protocol.name == "manifest.json" else reset_protocol
    contract = build_decision_episode_contract(
        contract_id=contract_id,
        created_at=clock(),
        reset_protocol=str(root),
        reset_manifest_sha256=_sha256(root / "manifest.json"),
        reset_protocol_file_sha256=_sha256(root / "protocol.json"),
        reset_protocol_sha256=str(reset["protocol_sha256"]),
    )
    return write_decision_episode_contract(output_root=output_root, contract=contract)


def _validate_reset(reset: dict) -> None:
    if reset.get("status") != "LOCKED_RESET_BEFORE_DECISION_EPISODE_DATASET":
        raise ValueError("decision-episode contract requires the locked reset")
    boundary = reset.get("implementation_boundary", {})
    if boundary.get("this_artifact_authorizes") != "DECISION_EPISODE_DATASET_CONTRACT_ONLY":
        raise ValueError("reset does not authorize the decision-episode contract")
    if boundary.get("next_action") != "BUILD_DECISION_EPISODE_DATASET_CONTRACT_WITHOUT_TRAINING":
        raise ValueError("reset next action does not match this contract")
    for key in (
        "source_market_rows_opened",
        "new_target_values_opened",
        "test_opened",
        "holdout_opened",
        "prospective_outcomes_opened",
        "ml_training_performed",
        "model_selected",
        "pnl_calculated",
        "shadow_mode_activated",
        "mt5_connected",
        "orders_enabled",
    ):
        if reset.get(key) is not False:
            raise ValueError(f"unsafe end-to-end reset flag: {key}")


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reset-protocol", type=Path, required=True)
    parser.add_argument("--contract-id", required=True)
    parser.add_argument(
        "--output-root",
        type=Path,
        default=Path("data/research_protocols/xauusd/decision_episode_contract"),
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        manifest_path = lock_decision_episode_contract(
            reset_protocol=args.reset_protocol,
            contract_id=args.contract_id,
            output_root=args.output_root,
        )
    except (FileExistsError, KeyError, OSError, TypeError, ValueError) as error:
        print(f"decision-episode contract failed safely: {error}", file=sys.stderr)
        return 1
    print(f"locked decision-episode dataset contract {manifest_path.parent}")
    print(
        "next=AUDIT_DECISION_EPISODE_SOURCE_CAPACITY_WITHOUT_TARGETS "
        "rows=False targets=False training=False test=False holdout=False "
        "pnl=False shadow=False orders=False"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

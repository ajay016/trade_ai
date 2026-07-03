"""CLI for minimum-run-gated prospective fixed-rule evaluation."""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import asdict
from datetime import datetime
from decimal import Decimal
from enum import Enum
from pathlib import Path
from typing import Any

from trading_app.config import load_settings
from trading_app.research.holdout import (
    ProspectiveHoldoutReport,
    evaluate_prospective_holdout,
)
from trading_app.research.protocol import load_and_verify_protocol
from trading_app.simulator.multi_run import discover_replay_datasets

_SAFE_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Evaluate the frozen rule only after enough unseen runs exist."
    )
    parser.add_argument("--env-file", default=".env")
    parser.add_argument("--protocol", type=Path, required=True)
    parser.add_argument("--history-root", type=Path, required=True)
    parser.add_argument("--evaluation-id", required=True)
    args = parser.parse_args(argv)

    try:
        settings = load_settings(env_file=args.env_file)
        protocol = load_and_verify_protocol(args.protocol)
        datasets = discover_replay_datasets(
            args.history_root,
            run_prefix=str(protocol["holdout_run_prefix"]),
            require_complete_bars=True,
        )
        report = evaluate_prospective_holdout(
            protocol,
            datasets,
            evaluation_id=args.evaluation_id,
        )
        output_path = _write_report(settings.data_dir, report)
    except (FileExistsError, OSError, ValueError) as exc:
        print(f"prospective holdout evaluation failed safely: {exc}", file=sys.stderr)
        return 2

    summary = report.aggregate_summary
    print(
        "prospective holdout result "
        f"protocol={report.protocol_id} "
        f"baseline={report.selected_baseline.value} "
        f"runs={len(report.source_run_ids)} "
        f"cost_x={report.cost_multiplier} "
        f"plans={summary.total_plans} "
        f"completed={summary.completed} "
        f"censored={summary.censored} "
        f"wins={summary.wins} "
        f"losses={summary.losses} "
        f"net_pnl={summary.total_net_pnl} "
        f"expectancy={summary.expectancy} "
        f"profit_factor={summary.profit_factor} "
        f"max_drawdown={summary.max_drawdown} "
        f"output={output_path}"
    )
    return 0


def _write_report(data_dir: Path, report: ProspectiveHoldoutReport) -> Path:
    if not _SAFE_ID.fullmatch(report.evaluation_id):
        raise ValueError("evaluation_id contains unsupported characters")
    path = (
        data_dir
        / "simulations"
        / "xauusd"
        / "prospective_holdout"
        / f"{report.evaluation_id}.json"
    )
    if path.exists():
        raise FileExistsError(f"prospective holdout report already exists: {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "schema_version": 1,
        "research_kind": "prospective_fixed_rule_holdout",
        "rule_changes_allowed": False,
        "ml_training_performed": False,
        "report": asdict(report),
    }
    path.write_text(json.dumps(_json_safe(payload), indent=2) + "\n", encoding="utf-8")
    return path


def _json_safe(value: Any) -> Any:
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, Decimal):
        return format(value, "f")
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, dict):
        return {key: _json_safe(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_safe(item) for item in value]
    return value


if __name__ == "__main__":
    raise SystemExit(main())

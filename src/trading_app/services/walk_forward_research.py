"""CLI for leakage-safe walk-forward selection over fixed XAUUSD baselines."""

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
from trading_app.simulator import (
    BaselineConfig,
    SimulationCosts,
    WalkForwardConfig,
    build_walk_forward_report,
    discover_replay_datasets,
    evaluate_multi_run_baselines,
)

_SAFE_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Select fixed XAUUSD baselines on training runs only."
    )
    parser.add_argument("--env-file", default=".env")
    parser.add_argument("--history-root", type=Path, required=True)
    parser.add_argument("--run-prefix", required=True)
    parser.add_argument("--research-id", required=True)
    parser.add_argument("--lookback-bars", type=int, default=5)
    parser.add_argument("--decision-interval-minutes", type=int, default=5)
    parser.add_argument("--volume", type=Decimal, required=True)
    parser.add_argument("--stop-distance", type=Decimal, required=True)
    parser.add_argument("--target-distance", type=Decimal, required=True)
    parser.add_argument("--latency-ms", type=int, required=True)
    parser.add_argument("--slippage-points", type=Decimal, required=True)
    parser.add_argument("--commission-per-lot-per-side", type=Decimal, required=True)
    parser.add_argument("--max-quote-gap-seconds", type=Decimal, required=True)
    parser.add_argument("--cost-multipliers", default="1,1.5,2")
    parser.add_argument("--minimum-training-runs", type=int, default=3)
    parser.add_argument("--validation-runs", type=int, default=1)
    parser.add_argument("--test-runs", type=int, default=1)
    parser.add_argument("--selection-cost-multiplier", type=Decimal, default=Decimal("2"))
    args = parser.parse_args(argv)

    try:
        settings = load_settings(env_file=args.env_file)
        datasets = discover_replay_datasets(
            args.history_root,
            run_prefix=args.run_prefix,
            require_complete_bars=True,
        )
        baseline_config = BaselineConfig(
            lookback_bars=args.lookback_bars,
            decision_interval_minutes=args.decision_interval_minutes,
            volume=args.volume,
            stop_distance=args.stop_distance,
            target_distance=args.target_distance,
            latency_ms=args.latency_ms,
        )
        costs = SimulationCosts(
            slippage_points=args.slippage_points,
            commission_per_lot_per_side=args.commission_per_lot_per_side,
            max_quote_gap_seconds=args.max_quote_gap_seconds,
        )
        multipliers = _parse_multipliers(args.cost_multipliers)
        multi_run = evaluate_multi_run_baselines(
            datasets,
            research_id=f"{args.research_id}-source",
            config=baseline_config,
            base_costs=costs,
            cost_multipliers=multipliers,
        )
        walk_forward = build_walk_forward_report(
            multi_run,
            WalkForwardConfig(
                minimum_training_runs=args.minimum_training_runs,
                validation_runs=args.validation_runs,
                test_runs=args.test_runs,
                selection_cost_multiplier=args.selection_cost_multiplier,
            ),
        )
        output_path = _write_report(
            settings.data_dir,
            args.research_id,
            baseline_config,
            costs,
            multi_run,
            walk_forward,
        )
    except (FileExistsError, OSError, ValueError) as exc:
        print(f"walk-forward research failed safely: {exc}", file=sys.stderr)
        return 2

    print(format_walk_forward_table(walk_forward))
    print(f"wrote walk-forward report {output_path}")
    return 0


def format_walk_forward_table(report) -> str:
    rows = []
    for fold in report.folds:
        rows.append(
            {
                "fold": str(fold.fold_number),
                "selected": fold.selected_baseline.value,
                "train_runs": str(len(fold.training_run_ids)),
                "validation_runs": str(len(fold.validation_run_ids)),
                "test_runs": str(len(fold.test_run_ids)),
                "train_exp": _optional_text(fold.training_summary.expectancy),
                "validation_exp": _optional_text(fold.validation_summary.expectancy),
                "test_exp": _optional_text(fold.test_summary.expectancy),
                "train_net": _text(fold.training_summary.total_net_pnl),
                "validation_net": _text(fold.validation_summary.total_net_pnl),
                "test_net": _text(fold.test_summary.total_net_pnl),
            }
        )
    headers = list(rows[0])
    widths = {
        header: max(len(header), *(len(row[header]) for row in rows)) for header in headers
    }
    lines = [
        "  ".join(header.ljust(widths[header]) for header in headers),
        "  ".join("-" * widths[header] for header in headers),
    ]
    lines.extend(
        "  ".join(row[header].ljust(widths[header]) for header in headers) for row in rows
    )
    return "\n".join(lines)


def _write_report(data_dir, research_id, baseline_config, costs, multi_run, walk_forward):
    if not _SAFE_ID.fullmatch(research_id):
        raise ValueError("research_id contains unsupported characters")
    path = data_dir / "simulations" / "xauusd" / "walk_forward" / f"{research_id}.json"
    if path.exists():
        raise FileExistsError(f"walk-forward report already exists: {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "schema_version": 1,
        "research_kind": "engineering_walk_forward_fixed_baselines",
        "untouched_final_holdout": False,
        "baseline_config": asdict(baseline_config),
        "base_costs": asdict(costs),
        "multi_run_report": asdict(multi_run),
        "walk_forward_report": asdict(walk_forward),
    }
    path.write_text(json.dumps(_json_safe(payload), indent=2) + "\n", encoding="utf-8")
    return path


def _parse_multipliers(value: str) -> tuple[Decimal, ...]:
    values = tuple(Decimal(item.strip()) for item in value.split(",") if item.strip())
    if not values:
        raise ValueError("at least one cost multiplier is required")
    return values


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


def _text(value: Decimal) -> str:
    return format(value.quantize(Decimal("0.0001")).normalize(), "f")


def _optional_text(value: Decimal | None) -> str:
    return "-" if value is None else _text(value)


if __name__ == "__main__":
    raise SystemExit(main())

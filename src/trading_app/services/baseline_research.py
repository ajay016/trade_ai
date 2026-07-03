"""Offline deterministic XAUUSD baseline generation and evaluation CLI."""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import asdict, is_dataclass
from datetime import datetime
from decimal import Decimal
from enum import Enum
from pathlib import Path
from typing import Any

from trading_app.config import load_settings
from trading_app.simulator import (
    BaselineConfig,
    BaselineName,
    SimulationCosts,
    generate_baseline_plans,
    load_replay_dataset,
    simulate_batch,
    summarize_batch_results,
)

_SAFE_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Generate and evaluate simple XAUUSD baselines fully offline."
    )
    parser.add_argument("--env-file", default=".env", help="dotenv file; defaults to .env")
    parser.add_argument("--input", type=Path, required=True, help="normalized history run")
    parser.add_argument("--research-id", required=True, help="unique immutable report ID")
    parser.add_argument("--lookback-bars", type=int, default=5)
    parser.add_argument("--decision-interval-minutes", type=int, default=5)
    parser.add_argument("--volume", type=Decimal, required=True)
    parser.add_argument("--stop-distance", type=Decimal, required=True)
    parser.add_argument("--target-distance", type=Decimal, required=True)
    parser.add_argument("--latency-ms", type=int, required=True)
    parser.add_argument("--slippage-points", type=Decimal, required=True)
    parser.add_argument("--commission-per-lot-per-side", type=Decimal, required=True)
    parser.add_argument("--max-quote-gap-seconds", type=Decimal, required=True)
    parser.add_argument(
        "--cost-multipliers",
        default="1,1.5,2",
        help="comma-separated slippage/commission multipliers; defaults to 1,1.5,2",
    )
    args = parser.parse_args(argv)

    try:
        settings = load_settings(env_file=args.env_file)
        dataset = load_replay_dataset(args.input)
        config = BaselineConfig(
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
        evaluations = _evaluate_baselines(dataset, config, costs, multipliers)
        report = {
            "schema_version": 1,
            "research_kind": "deterministic_baselines",
            "research_id": args.research_id,
            "source_run_id": dataset.source_run_id,
            "broker_name": dataset.broker_name,
            "broker_server": dataset.broker_server,
            "config": asdict(config),
            "base_costs": asdict(costs),
            "evaluations": evaluations,
        }
        output_path = _write_report(settings.data_dir, args.research_id, report)
    except (FileExistsError, OSError, ValueError) as exc:
        print(f"offline baseline research failed safely: {exc}", file=sys.stderr)
        return 2

    print(format_baseline_table(evaluations))
    print(f"wrote offline baseline report {output_path}")
    return 0


def _evaluate_baselines(dataset, config, costs, multipliers):
    evaluations = []
    for baseline in BaselineName:
        plans = generate_baseline_plans(dataset, baseline, config)
        if plans:
            scenarios = simulate_batch(
                dataset,
                plans,
                batch_id=f"baseline-{baseline.value.lower()}",
                base_costs=costs,
                cost_multipliers=multipliers,
            ).scenarios
        else:
            scenarios = tuple(
                summarize_batch_results((), cost_multiplier=multiplier)
                for multiplier in multipliers
            )
        evaluations.append(
            {
                "baseline": baseline.value,
                "generated_plan_count": len(plans),
                "plans": plans,
                "scenarios": scenarios,
            }
        )
    return evaluations


def format_baseline_table(evaluations) -> str:
    rows = []
    for evaluation in evaluations:
        for scenario in evaluation["scenarios"]:
            rows.append(
                {
                    "baseline": evaluation["baseline"],
                    "cost_x": _text(scenario.cost_multiplier),
                    "plans": str(scenario.total_plans),
                    "done": str(scenario.completed),
                    "censored": str(scenario.censored),
                    "wins": str(scenario.wins),
                    "losses": str(scenario.losses),
                    "net_pnl": _text(scenario.total_net_pnl),
                    "expectancy": _optional_text(scenario.expectancy),
                    "profit_factor": _optional_text(scenario.profit_factor),
                    "max_drawdown": _text(scenario.max_drawdown),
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


def _write_report(data_dir: Path, research_id: str, report: dict[str, Any]) -> Path:
    if not _SAFE_ID.fullmatch(research_id):
        raise ValueError("research_id must use letters, numbers, dot, underscore, and hyphen")
    path = data_dir / "simulations" / "xauusd" / "baselines" / f"{research_id}.json"
    if path.exists():
        raise FileExistsError(f"baseline research report already exists: {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(_json_safe(report), indent=2) + "\n", encoding="utf-8")
    return path


def _parse_multipliers(value: str) -> tuple[Decimal, ...]:
    try:
        values = tuple(Decimal(item.strip()) for item in value.split(",") if item.strip())
    except ValueError as exc:
        raise ValueError("cost multipliers must be comma-separated numbers") from exc
    if not values:
        raise ValueError("at least one cost multiplier is required")
    return values


def _json_safe(value: Any) -> Any:
    if is_dataclass(value) and not isinstance(value, type):
        return _json_safe(asdict(value))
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

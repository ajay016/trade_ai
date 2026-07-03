"""CLI for chronological deterministic baselines across multiple history runs."""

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
    MultiRunBaselineReport,
    SimulationCosts,
    discover_replay_datasets,
    evaluate_multi_run_baselines,
)

_SAFE_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Evaluate fixed XAUUSD baselines across chronological history runs."
    )
    parser.add_argument("--env-file", default=".env", help="dotenv file; defaults to .env")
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
    args = parser.parse_args(argv)

    try:
        settings = load_settings(env_file=args.env_file)
        datasets = discover_replay_datasets(
            args.history_root,
            run_prefix=args.run_prefix,
            require_complete_bars=True,
        )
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
        report = evaluate_multi_run_baselines(
            datasets,
            research_id=args.research_id,
            config=config,
            base_costs=costs,
            cost_multipliers=_parse_multipliers(args.cost_multipliers),
        )
        output_path = _write_report(settings.data_dir, report, config, costs)
    except (FileExistsError, OSError, ValueError) as exc:
        print(f"multi-run baseline research failed safely: {exc}", file=sys.stderr)
        return 2

    print(f"selected chronological runs={len(report.source_run_ids)}")
    for run_id in report.source_run_ids:
        print(f"  {run_id}")
    print("\naggregate results")
    print(format_aggregate_table(report))
    print("\nbase-cost daily results")
    print(format_daily_table(report))
    print(f"wrote multi-run baseline report {output_path}")
    return 0


def format_aggregate_table(report: MultiRunBaselineReport) -> str:
    rows = []
    for evaluation in report.evaluations:
        for scenario in evaluation.aggregate_scenarios:
            rows.append(
                _metric_row(
                    baseline=evaluation.baseline.value,
                    cost_multiplier=scenario.cost_multiplier,
                    scenario=scenario,
                )
            )
    return _format_table(rows)


def format_daily_table(report: MultiRunBaselineReport) -> str:
    rows = []
    for evaluation in report.evaluations:
        for run in evaluation.runs:
            scenario = run.scenarios[0]
            rows.append(
                {
                    "date": run.requested_start.date().isoformat(),
                    **_metric_row(
                        baseline=evaluation.baseline.value,
                        cost_multiplier=scenario.cost_multiplier,
                        scenario=scenario,
                    ),
                }
            )
    return _format_table(rows)


def _metric_row(*, baseline, cost_multiplier, scenario) -> dict[str, str]:
    return {
        "baseline": str(baseline),
        "cost_x": _text(cost_multiplier),
        "plans": str(scenario.total_plans),
        "done": str(scenario.completed),
        "censored": str(scenario.censored),
        "no_fill": str(scenario.no_fill),
        "wins": str(scenario.wins),
        "losses": str(scenario.losses),
        "net_pnl": _text(scenario.total_net_pnl),
        "expectancy": _optional_text(scenario.expectancy),
        "profit_factor": _optional_text(scenario.profit_factor),
        "max_drawdown": _text(scenario.max_drawdown),
    }


def _format_table(rows: list[dict[str, str]]) -> str:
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


def _write_report(
    data_dir: Path,
    report: MultiRunBaselineReport,
    config: BaselineConfig,
    costs: SimulationCosts,
) -> Path:
    if not _SAFE_ID.fullmatch(report.research_id):
        raise ValueError("research_id must use letters, numbers, dot, underscore, and hyphen")
    path = (
        data_dir
        / "simulations"
        / "xauusd"
        / "multi_run_baselines"
        / f"{report.research_id}.json"
    )
    if path.exists():
        raise FileExistsError(f"multi-run baseline report already exists: {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "schema_version": 1,
        "research_kind": "chronological_multi_run_baselines",
        "config": asdict(config),
        "base_costs": asdict(costs),
        "report": asdict(report),
    }
    path.write_text(json.dumps(_json_safe(payload), indent=2) + "\n", encoding="utf-8")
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

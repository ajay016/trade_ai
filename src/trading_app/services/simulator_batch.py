"""CLI for offline batch replay and cost-stress reports."""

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
    BatchSimulationReport,
    SimulationCosts,
    load_replay_dataset,
    load_trade_plans,
    simulate_batch,
)

_SAFE_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Batch-replay explicit XAUUSD plans offline; never connects to MT5."
    )
    parser.add_argument("--env-file", default=".env", help="dotenv file; defaults to .env")
    parser.add_argument("--input", type=Path, required=True, help="normalized history run")
    parser.add_argument("--plans", type=Path, required=True, help="JSONL hypothetical plans")
    parser.add_argument("--batch-id", required=True, help="unique immutable batch ID")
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
        plans = load_trade_plans(args.plans, source_run_id=dataset.source_run_id)
        report = simulate_batch(
            dataset,
            plans,
            batch_id=args.batch_id,
            base_costs=SimulationCosts(
                slippage_points=args.slippage_points,
                commission_per_lot_per_side=args.commission_per_lot_per_side,
                max_quote_gap_seconds=args.max_quote_gap_seconds,
            ),
            cost_multipliers=_parse_multipliers(args.cost_multipliers),
        )
        output_path = _write_report(settings.data_dir, report)
    except (FileExistsError, OSError, ValueError) as exc:
        print(f"offline batch simulator failed safely: {exc}", file=sys.stderr)
        return 2

    print(format_batch_table(report))
    print(f"wrote offline batch report {output_path}")
    return 0


def format_batch_table(report: BatchSimulationReport) -> str:
    rows = []
    for scenario in report.scenarios:
        rows.append(
            {
                "cost_x": _text(scenario.cost_multiplier),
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


def _write_report(data_dir: Path, report: BatchSimulationReport) -> Path:
    if not _SAFE_ID.fullmatch(report.batch_id):
        raise ValueError("batch_id must use letters, numbers, dot, underscore, and hyphen")
    path = data_dir / "simulations" / "xauusd" / "batches" / f"{report.batch_id}.json"
    if path.exists():
        raise FileExistsError(f"batch simulation report already exists: {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(_json_safe(asdict(report)), indent=2) + "\n",
        encoding="utf-8",
    )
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

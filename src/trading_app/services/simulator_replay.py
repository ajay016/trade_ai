"""CLI for one explicit offline XAUUSD trade-plan replay."""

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
    SimulationCosts,
    SimulationResult,
    TradePlan,
    TradeSide,
    load_replay_dataset,
    simulate_trade,
)

_SAFE_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Replay one offline XAUUSD plan; never connects to MT5 or sends orders."
    )
    parser.add_argument("--env-file", default=".env", help="dotenv file; defaults to .env")
    parser.add_argument(
        "--input",
        type=Path,
        required=True,
        help="normalized history run directory",
    )
    parser.add_argument("--simulation-id", required=True, help="unique local simulation result ID")
    parser.add_argument(
        "--signal-time",
        required=True,
        help="timezone-aware historical signal time",
    )
    parser.add_argument("--side", choices=("long", "short"), required=True)
    parser.add_argument("--volume", type=Decimal, required=True)
    parser.add_argument("--stop-distance", type=Decimal, required=True)
    parser.add_argument("--target-distance", type=Decimal, required=True)
    parser.add_argument("--latency-ms", type=int, default=250)
    parser.add_argument("--slippage-points", type=Decimal, required=True)
    parser.add_argument(
        "--commission-per-lot-per-side",
        type=Decimal,
        required=True,
    )
    parser.add_argument("--max-quote-gap-seconds", type=Decimal, required=True)
    args = parser.parse_args(argv)

    try:
        settings = load_settings(env_file=args.env_file)
        dataset = load_replay_dataset(args.input)
        plan = TradePlan(
            simulation_id=args.simulation_id,
            source_run_id=dataset.source_run_id,
            signal_time=_parse_datetime(args.signal_time),
            side=TradeSide(args.side.upper()),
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
        result = simulate_trade(dataset, plan, costs)
        output_path = _write_result(
            settings.data_dir,
            dataset.broker_name,
            dataset.broker_server,
            plan,
            costs,
            result,
        )
    except (FileExistsError, OSError, ValueError) as exc:
        print(f"offline simulator failed safely: {exc}", file=sys.stderr)
        return 2

    print(
        "offline simulation "
        f"id={result.simulation_id} "
        f"status={result.status.value} "
        f"exit_reason={result.exit_reason.value} "
        f"entry={_text(result.entry_price)} "
        f"exit={_text(result.exit_price)} "
        f"net_pnl={_text(result.net_pnl)} "
        f"output={output_path}"
    )
    return 0


def _write_result(
    data_dir: Path,
    broker_name: str,
    broker_server: str,
    plan: TradePlan,
    costs: SimulationCosts,
    result: SimulationResult,
) -> Path:
    if not _SAFE_ID.fullmatch(plan.simulation_id):
        raise ValueError("simulation_id must use letters, numbers, dot, underscore, and hyphen")
    output_path = data_dir / "simulations" / "xauusd" / f"{plan.simulation_id}.json"
    if output_path.exists():
        raise FileExistsError(f"simulation result already exists: {output_path}")
    output_path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "schema_version": 1,
        "simulation_kind": "offline_tick_replay",
        "broker_name": broker_name,
        "broker_server": broker_server,
        "plan": _json_safe(asdict(plan)),
        "costs": _json_safe(asdict(costs)),
        "result": _json_safe(asdict(result)),
    }
    output_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return output_path


def _json_safe(value: Any) -> Any:
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, Decimal):
        return format(value, "f")
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, dict):
        return {key: _json_safe(item) for key, item in value.items()}
    return value


def _parse_datetime(value: str) -> datetime:
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError("signal-time must include a timezone offset")
    return parsed


def _text(value: Decimal | None) -> str:
    return "-" if value is None else format(value, "f")


if __name__ == "__main__":
    raise SystemExit(main())

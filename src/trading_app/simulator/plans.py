"""JSONL input for explicit offline batch trade plans."""

from __future__ import annotations

import json
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from typing import Any, Mapping

from trading_app.simulator.models import TradePlan, TradeSide


def load_trade_plans(path: Path, *, source_run_id: str) -> list[TradePlan]:
    """Load, validate, and chronologically order explicit JSONL plans."""

    if not path.is_file():
        raise ValueError(f"batch plan file does not exist: {path}")
    plans: list[TradePlan] = []
    with path.open("r", encoding="utf-8") as handle:
        for line_number, raw_line in enumerate(handle, 1):
            if not raw_line.strip():
                continue
            try:
                plans.append(_plan_from_payload(json.loads(raw_line), source_run_id))
            except (KeyError, TypeError, ValueError, json.JSONDecodeError) as exc:
                raise ValueError(f"invalid batch plan {path}:{line_number}: {exc}") from exc
    if not plans:
        raise ValueError("batch plan file contains no plans")
    if len({plan.simulation_id for plan in plans}) != len(plans):
        raise ValueError("batch plan simulation_id values must be unique")
    return sorted(plans, key=lambda plan: (plan.signal_time, plan.simulation_id))


def _plan_from_payload(payload: Mapping[str, Any], source_run_id: str) -> TradePlan:
    return TradePlan(
        simulation_id=str(payload["simulation_id"]),
        source_run_id=source_run_id,
        signal_time=datetime.fromisoformat(str(payload["signal_time"]).replace("Z", "+00:00")),
        side=TradeSide(str(payload["side"]).upper()),
        volume=Decimal(str(payload["volume"])),
        stop_distance=Decimal(str(payload["stop_distance"])),
        target_distance=Decimal(str(payload["target_distance"])),
        latency_ms=int(payload.get("latency_ms", 0)),
    )

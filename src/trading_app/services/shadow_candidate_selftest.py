"""Run fake-context shadow plumbing; real shadow activation is impossible here."""

from __future__ import annotations

import argparse
import json
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from trading_app.data_storage.multitimeframe_candidate_protocols import (
    load_multitimeframe_candidate_protocol,
)
from trading_app.data_storage.shadow_decisions import write_shadow_selftest
from trading_app.research.shadow_candidate import decide_shadow
from trading_app.services.prospective_readiness_manager import _verified_progress


def run_shadow_selftest(
    *, protocol_path: Path, progress_path: Path, output_root: Path, run_id: str,
) -> Path:
    """Exercise decision/rejection paths using built-in fake contexts only."""

    protocol = load_multitimeframe_candidate_protocol(protocol_path)
    _, progress = _verified_progress(progress_path)
    if progress.get("candidate_protocol_id") != protocol.get("protocol_id"):
        raise ValueError("shadow self-test progress belongs to another candidate")
    contexts = _synthetic_contexts()
    decisions = [
        decide_shadow(value, protocol=protocol, progress=progress)
        for value in contexts
    ]
    counts: dict[str, int] = {}
    for value in decisions:
        counts[value.delivery_state] = counts.get(value.delivery_state, 0) + 1
    request = {
        "schema_version": 1,
        "source": "xauusd_synthetic_shadow_candidate_selftest",
        "input_role": "SYNTHETIC_CONTEXT_ONLY",
        "protocol": str(protocol_path),
        "progress": str(progress_path),
        "synthetic_context_count": len(contexts),
        "real_context_files_opened": False,
        "real_shadow_activated": False,
        "future_outcomes_opened": False,
        "pnl_calculated": False,
        "orders_enabled": False,
    }
    report = {
        "schema_version": 1,
        "run_id": run_id,
        "decision_count": len(decisions),
        "intended_long_count": sum(value.intended_action == "LONG" for value in decisions),
        "no_trade_count": sum(value.intended_action == "NO_TRADE" for value in decisions),
        "delivery_state_counts": dict(sorted(counts.items())),
        "safe_windows": int(progress["combined_safe_windows"]),
        "minimum_windows": int(progress["minimum_required_windows"]),
        "real_shadow_activated": False,
        "future_outcomes_opened": False,
        "pnl_calculated": False,
        "orders_enabled": False,
    }
    return write_shadow_selftest(
        output_root=output_root, run_id=run_id, request=request, report=report,
        decisions=(value.json() for value in decisions),
    )


def _synthetic_contexts() -> list[dict[str, Any]]:
    start = datetime(2026, 1, 5, 12, tzinfo=UTC)
    base = {
        "h1_trend_direction": 1, "h4_trend_direction": 1,
        "d1_trend_direction": 1, "spread_points": 2,
    }
    return [
        {"checkpoint_time": start.isoformat(), "quality_state": "OK", "features": dict(base)},
        {"checkpoint_time": (start + timedelta(minutes=15)).isoformat(), "quality_state": "OK", "features": {**base, "spread_points": 9}},
        {"checkpoint_time": (start + timedelta(minutes=30)).isoformat(), "quality_state": "OK", "features": {**base, "h4_trend_direction": -1}},
    ]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--protocol", type=Path, required=True)
    parser.add_argument("--progress", type=Path, required=True)
    parser.add_argument("--run-id", required=True)
    parser.add_argument(
        "--output-root", type=Path,
        default=Path("data/simulations/xauusd/shadow_selftests"),
    )
    args = parser.parse_args(argv)
    try:
        manifest = run_shadow_selftest(
            protocol_path=args.protocol, progress_path=args.progress,
            output_root=args.output_root, run_id=args.run_id,
        )
        report = json.loads((manifest.parent / "report.json").read_text(encoding="utf-8"))
    except (FileExistsError, KeyError, OSError, TypeError, ValueError, json.JSONDecodeError) as exc:
        print(f"shadow candidate self-test failed safely: {exc}", file=sys.stderr)
        return 2
    print(
        f"synthetic_decisions={report['decision_count']} "
        f"intended_long={report['intended_long_count']} "
        f"no_trade={report['no_trade_count']} states={report['delivery_state_counts']}"
    )
    print(
        f"readiness={report['safe_windows']}/{report['minimum_windows']} "
        "real_shadow=False outcomes=False pnl=False orders=False"
    )
    print(f"wrote synthetic shadow self-test {manifest.parent}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

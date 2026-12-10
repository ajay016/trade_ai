"""Exercise the frozen position lifecycle with built-in fake quotes only."""

from __future__ import annotations

import argparse
import json
import sys
from copy import deepcopy
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any

from trading_app.data_storage.multitimeframe_candidate_protocols import (
    load_multitimeframe_candidate_protocol,
)
from trading_app.data_storage.shadow_position_ledgers import (
    write_shadow_position_selftest,
)
from trading_app.research.shadow_candidate import decide_shadow
from trading_app.research.shadow_position_state import (
    ShadowPositionRun,
    SyntheticQuote,
    run_synthetic_position_lifecycle,
)
from trading_app.services.prospective_readiness_manager import _verified_progress


def run_shadow_position_selftest(
    *, protocol_path: Path, progress_path: Path, output_root: Path, run_id: str
) -> Path:
    """Run six synthetic paths without opening real contexts, ticks, or outcomes."""

    protocol = load_multitimeframe_candidate_protocol(protocol_path)
    _, progress = _verified_progress(progress_path)
    if progress.get("candidate_protocol_id") != protocol.get("protocol_id"):
        raise ValueError("shadow position progress belongs to another candidate")
    if protocol.get("shadow_mode_allowed") is not False:
        raise ValueError("self-test expects real shadow mode to remain disabled")

    # The harness temporarily opens only its fake delivery gate. The stored
    # protocol is never edited and real readiness is still reported unchanged.
    harness_protocol = deepcopy(protocol)
    harness_protocol["shadow_mode_allowed"] = True
    minimum = int(protocol["one_time_acceptance_gate"]["minimum_independent_positions"])
    context = _synthetic_context()
    decision = decide_shadow(
        context,
        protocol=harness_protocol,
        progress={"combined_safe_windows": minimum},
    )
    runs = [
        (scenario_id, run_synthetic_position_lifecycle(
            decision=decision,
            features=context["features"],
            protocol=protocol,
            quotes=quotes,
            point=Decimal("0.01"),
            tick_size=Decimal("0.01"),
            input_role="SYNTHETIC_TICKS_ONLY",
        ))
        for scenario_id, quotes in _synthetic_scenarios().items()
    ]
    final_counts: dict[str, int] = {}
    reason_counts: dict[str, int] = {}
    for _, value in runs:
        final_counts[value.final_state] = final_counts.get(value.final_state, 0) + 1
        reason_counts[value.final_reason] = reason_counts.get(value.final_reason, 0) + 1
    flags = {
        "real_context_files_opened": False,
        "real_ticks_opened": False,
        "real_shadow_activated": False,
        "future_outcomes_opened": False,
        "pnl_calculated": False,
        "orders_enabled": False,
    }
    request = {
        "schema_version": 1,
        "source": "xauusd_synthetic_shadow_position_selftest",
        "input_role": "SYNTHETIC_TICKS_ONLY",
        "protocol": str(protocol_path),
        "progress": str(progress_path),
        "synthetic_scenario_count": len(runs),
        "synthetic_gate_override": True,
        **flags,
    }
    report = {
        "schema_version": 1,
        "run_id": run_id,
        "scenario_count": len(runs),
        "event_count": sum(len(value.events) for _, value in runs),
        "final_state_counts": dict(sorted(final_counts.items())),
        "final_reason_counts": dict(sorted(reason_counts.items())),
        "actual_safe_windows": int(progress["combined_safe_windows"]),
        "minimum_windows": minimum,
        "real_readiness_gate_passed": int(progress["combined_safe_windows"]) >= minimum,
        "synthetic_hash_chained_ledger": True,
        **flags,
    }
    return write_shadow_position_selftest(
        output_root=output_root,
        run_id=run_id,
        request=request,
        report=report,
        events=_event_rows(runs),
    )


def _event_rows(runs: list[tuple[str, ShadowPositionRun]]):
    for scenario_id, run in runs:
        for event in run.events:
            yield {"scenario_id": scenario_id, **event.json()}


def _synthetic_context() -> dict[str, Any]:
    return {
        "checkpoint_time": datetime(2026, 1, 5, 12, tzinfo=UTC).isoformat(),
        "quality_state": "OK",
        "features": {
            "h1_trend_direction": 1,
            "h4_trend_direction": 1,
            "d1_trend_direction": 1,
            "spread_points": 2,
            "h1_distance_from_low_ticks": 10,
            "h1_avg_m1_range_ticks": 4,
        },
    }


def _synthetic_scenarios() -> dict[str, list[SyntheticQuote]]:
    start = datetime(2026, 1, 5, 12, tzinfo=UTC)

    def quote(seconds: float, bid: str, ask: str) -> SyntheticQuote:
        return SyntheticQuote(start + timedelta(seconds=seconds), Decimal(bid), Decimal(ask))

    # A valid maximum-hold path needs regular observations. Jumping straight
    # across four hours would correctly exercise the uncertainty censor instead.
    maximum_hold = [
        quote(0.25 + 30 * index, "3301.00", "3301.02")
        for index in range(481)
    ]
    maximum_hold[0] = quote(0.25, "3300.00", "3300.02")
    return {
        "maximum_hold": maximum_hold,
        "protective_stop": [quote(0.25, "3300.00", "3300.02"), quote(1, "3299.80", "3299.82")],
        "gap_through_stop": [quote(0.25, "3300.00", "3300.02"), quote(31, "3299.70", "3299.72")],
        "stale_entry": [quote(6, "3300.00", "3300.02")],
        "wide_spread": [quote(0.25, "3300.00", "3300.10")],
        "untrusted_gap": [quote(0.25, "3300.00", "3300.02"), quote(31, "3300.10", "3300.12")],
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--protocol", type=Path, required=True)
    parser.add_argument("--progress", type=Path, required=True)
    parser.add_argument("--run-id", required=True)
    parser.add_argument(
        "--output-root",
        type=Path,
        default=Path("data/simulations/xauusd/shadow_position_selftests"),
    )
    args = parser.parse_args(argv)
    try:
        manifest = run_shadow_position_selftest(
            protocol_path=args.protocol,
            progress_path=args.progress,
            output_root=args.output_root,
            run_id=args.run_id,
        )
        report = json.loads((manifest.parent / "report.json").read_text(encoding="utf-8"))
    except (FileExistsError, KeyError, OSError, TypeError, ValueError, json.JSONDecodeError) as exc:
        print(f"shadow position self-test failed safely: {exc}", file=sys.stderr)
        return 2
    print(
        f"synthetic_scenarios={report['scenario_count']} events={report['event_count']} "
        f"states={report['final_state_counts']} reasons={report['final_reason_counts']}"
    )
    print(
        f"real_readiness={report['actual_safe_windows']}/{report['minimum_windows']} "
        "real_shadow=False outcomes=False pnl=False orders=False"
    )
    print(f"wrote synthetic shadow position self-test {manifest.parent}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

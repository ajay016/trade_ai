"""Fake-only restart, recovery, and duplicate-event position self-test."""

from __future__ import annotations

import argparse
import json
import sys
from copy import deepcopy
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path

from trading_app.data_storage.multitimeframe_candidate_protocols import (
    load_multitimeframe_candidate_protocol,
)
from trading_app.data_storage.shadow_position_recoveries import (
    write_shadow_recovery_selftest,
)
from trading_app.research.shadow_candidate import decide_shadow
from trading_app.research.shadow_position_recovery import (
    apply_recovery_transition,
    load_shadow_position_events,
    recover_synthetic_position,
)
from trading_app.research.shadow_position_state import (
    SyntheticQuote,
    run_synthetic_position_lifecycle,
)
from trading_app.services.prospective_readiness_manager import _verified_progress


def run_shadow_recovery_selftest(
    *, protocol_path: Path, progress_path: Path, output_root: Path, run_id: str
) -> Path:
    protocol = load_multitimeframe_candidate_protocol(protocol_path)
    _, progress = _verified_progress(progress_path)
    if progress.get("candidate_protocol_id") != protocol.get("protocol_id"):
        raise ValueError("shadow recovery progress belongs to another candidate")
    if protocol.get("shadow_mode_allowed") is not False:
        raise ValueError("real shadow mode must remain disabled")

    harness_protocol = deepcopy(protocol)
    harness_protocol["shadow_mode_allowed"] = True
    minimum = int(protocol["one_time_acceptance_gate"]["minimum_independent_positions"])
    context = _context()
    decision = decide_shadow(
        context, protocol=harness_protocol,
        progress={"combined_safe_windows": minimum},
    )
    entry = SyntheticQuote(
        decision.checkpoint_time + timedelta(milliseconds=250),
        Decimal("3300.00"), Decimal("3300.02"),
    )
    partial = run_synthetic_position_lifecycle(
        decision=decision,
        features=context["features"],
        protocol=protocol,
        quotes=[entry],
        point=Decimal("0.01"),
        tick_size=Decimal("0.01"),
        input_role="SYNTHETIC_TICKS_ONLY",
        preserve_open_at_end=True,
    )

    # JSON round-trip represents process death and loading a durable checkpoint.
    persisted_rows = json.loads(json.dumps([value.json() for value in partial.events]))
    loaded = load_shadow_position_events(persisted_rows)
    recovered = recover_synthetic_position(
        position_id="synthetic-position-01",
        events=loaded,
        input_role="SYNTHETIC_TICKS_ONLY",
    )
    actions = []
    recovered, action = apply_recovery_transition(
        recovered,
        event_key="synthetic-recovery-safe-shutdown-01",
        event_time=entry.event_time + timedelta(seconds=1),
        final_state="CENSORED",
        reason="SYNTHETIC_RECOVERY_FAIL_SAFE",
        input_role="SYNTHETIC_TICKS_ONLY",
    )
    actions.append(action)
    recovered, duplicate = apply_recovery_transition(
        recovered,
        event_key="synthetic-recovery-safe-shutdown-01",
        event_time=entry.event_time + timedelta(seconds=2),
        final_state="CENSORED",
        reason="DUPLICATE_MUST_NOT_APPLY",
        input_role="SYNTHETIC_TICKS_ONLY",
    )
    actions.append(duplicate)
    recovered, terminal = apply_recovery_transition(
        recovered,
        event_key="synthetic-late-event-02",
        event_time=entry.event_time + timedelta(seconds=3),
        final_state="CLOSED",
        reason="TERMINAL_MUST_NOT_REOPEN",
        input_role="SYNTHETIC_TICKS_ONLY",
    )
    actions.append(terminal)

    flags = {
        "real_context_files_opened": False,
        "real_ticks_opened": False,
        "broker_state_queried": False,
        "real_shadow_activated": False,
        "future_outcomes_opened": False,
        "pnl_calculated": False,
        "orders_enabled": False,
    }
    request = {
        "schema_version": 1,
        "source": "xauusd_synthetic_shadow_position_recovery_selftest",
        "input_role": "SYNTHETIC_TICKS_ONLY",
        "protocol": str(protocol_path),
        "progress": str(progress_path),
        "synthetic_gate_override": True,
        **flags,
    }
    report = {
        "schema_version": 1,
        "run_id": run_id,
        "checkpoint_state": partial.final_state,
        "recovered_state": "OPEN",
        "final_state": recovered.run.final_state,
        "event_count": len(recovered.run.events),
        "action_dispositions": [value.disposition for value in actions],
        "duplicate_events_ignored": sum(value.disposition == "DUPLICATE_IGNORED" for value in actions),
        "terminal_events_ignored": sum(value.disposition == "TERMINAL_STATE_IGNORED" for value in actions),
        "actual_safe_windows": int(progress["combined_safe_windows"]),
        "minimum_windows": minimum,
        "real_readiness_gate_passed": int(progress["combined_safe_windows"]) >= minimum,
        **flags,
    }
    return write_shadow_recovery_selftest(
        output_root=output_root,
        run_id=run_id,
        request=request,
        report=report,
        events=(value.json() for value in recovered.run.events),
        actions=(value.json() for value in actions),
    )


def _context() -> dict[str, object]:
    return {
        "checkpoint_time": datetime(2026, 1, 5, 12, tzinfo=UTC).isoformat(),
        "quality_state": "OK",
        "features": {
            "h1_trend_direction": 1, "h4_trend_direction": 1,
            "d1_trend_direction": 1, "spread_points": 2,
            "h1_distance_from_low_ticks": 10, "h1_avg_m1_range_ticks": 4,
        },
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--protocol", type=Path, required=True)
    parser.add_argument("--progress", type=Path, required=True)
    parser.add_argument("--run-id", required=True)
    parser.add_argument(
        "--output-root", type=Path,
        default=Path("data/simulations/xauusd/shadow_recovery_selftests"),
    )
    args = parser.parse_args(argv)
    try:
        manifest = run_shadow_recovery_selftest(
            protocol_path=args.protocol,
            progress_path=args.progress,
            output_root=args.output_root,
            run_id=args.run_id,
        )
        report = json.loads((manifest.parent / "report.json").read_text(encoding="utf-8"))
    except (FileExistsError, KeyError, OSError, TypeError, ValueError, json.JSONDecodeError) as exc:
        print(f"shadow recovery self-test failed safely: {exc}", file=sys.stderr)
        return 2
    print(
        f"checkpoint={report['checkpoint_state']} recovered={report['recovered_state']} "
        f"final={report['final_state']} events={report['event_count']}"
    )
    print(
        f"actions={report['action_dispositions']} readiness="
        f"{report['actual_safe_windows']}/{report['minimum_windows']}"
    )
    print("real_shadow=False outcomes=False pnl=False orders=False")
    print(f"wrote synthetic recovery self-test {manifest.parent}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

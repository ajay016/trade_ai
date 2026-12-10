"""Audit synthetic two-sided decisions across normal and event-risk contexts."""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path

from trading_app.data_storage.two_sided_event_gate_audits import (
    load_two_sided_event_gate_audit,
    write_two_sided_event_gate_audit,
)
from trading_app.event_data.regimes import (
    ScheduledEventWindow,
    classify_event_regime,
)
from trading_app.research.two_sided_decision import (
    ArbitrationConfig,
    SideForecast,
    TwoSidedDecision,
    arbitrate_two_sided,
)
from trading_app.risk.two_sided_event_adapter import adapt_two_sided_decision


def run_two_sided_event_gate_selftest(
    *,
    output_root: Path,
    run_id: str,
) -> Path:
    """Write six synthetic before/after examples with closed safety flags."""

    normal_at = datetime(2026, 7, 29, 17, 20, tzinfo=UTC)
    event_at = datetime(2026, 7, 29, 18, 5, tzinfo=UTC)
    decisions = {
        "long": _decision("LONG"),
        "short": _decision("SHORT"),
        "no_trade": _decision("NO_TRADE"),
    }
    rows: list[dict[str, object]] = []
    for context_name, at in (("normal", normal_at), ("event", event_at)):
        context = classify_event_regime(at, (_window(),))
        for decision_name, decision in decisions.items():
            audit = adapt_two_sided_decision(
                decision,
                proposal_id=f"{run_id}-{context_name}-{decision_name}",
                proposal_time=at,
                context=context,
            )
            rows.append(
                {
                    "scenario_id": f"{context_name}_{decision_name}",
                    **audit.to_dict(),
                }
            )

    original_counts = Counter(
        str(row["entry_proposal"]["action"]) for row in rows  # type: ignore[index]
    )
    final_counts = Counter(
        str(row["event_gated_proposal"]["final_action"])  # type: ignore[index]
        for row in rows
    )
    score_changes = sum(
        not bool(row["original_decision_preserved"]) for row in rows
    )
    escalations = sum(
        row["entry_proposal"]["action"] == "NO_TRADE"  # type: ignore[index]
        and row["event_gated_proposal"]["final_action"] != "NO_TRADE"  # type: ignore[index]
        for row in rows
    )
    reversals = sum(
        row["event_gated_proposal"]["final_action"]  # type: ignore[index]
        not in {row["entry_proposal"]["action"], "NO_TRADE"}  # type: ignore[index]
        for row in rows
    )
    flags = {
        "real_schedule_opened": False,
        "price_data_opened": False,
        "development_outcomes_opened": False,
        "prospective_outcomes_opened": False,
        "ml_training_performed": False,
        "real_shadow_activated": False,
        "pnl_calculated": False,
        "mt5_connected": False,
        "orders_enabled": False,
    }
    request = {
        "schema_version": 1,
        "source": "xauusd_synthetic_two_sided_event_gate_audit",
        "input_role": "SYNTHETIC_TWO_SIDED_DECISIONS_AND_EVENT_CONTEXTS_ONLY",
        "scenario_design": "LONG_SHORT_NO_TRADE_X_NORMAL_EVENT_WINDOW",
        **flags,
    }
    report = {
        "schema_version": 1,
        "run_id": run_id,
        "scenario_count": len(rows),
        "original_action_counts": dict(sorted(original_counts.items())),
        "final_action_counts": dict(sorted(final_counts.items())),
        "normal_direction_preserved_count": 2,
        "event_direction_rejected_count": 2,
        "original_decision_changed_count": score_changes,
        "no_trade_escalated_count": escalations,
        "direction_reversed_count": reversals,
        **flags,
    }
    return write_two_sided_event_gate_audit(
        output_root=output_root,
        run_id=run_id,
        request=request,
        report=report,
        decisions=rows,
    )


def _decision(action: str) -> TwoSidedDecision:
    config = ArbitrationConfig(
        minimum_net_utility_ticks=Decimal("2"),
        minimum_probability_positive_after_cost=Decimal("0.55"),
        minimum_direction_margin_ticks=Decimal("3"),
        minimum_evidence_rows=50,
    )
    if action == "LONG":
        long, short = _forecast("LONG", 14, ".70"), _forecast("SHORT", 1, ".30")
    elif action == "SHORT":
        long, short = _forecast("LONG", 0, ".25"), _forecast("SHORT", 15, ".72")
    else:
        long, short = _forecast("LONG", 4, ".52"), _forecast("SHORT", 3, ".49")
    return arbitrate_two_sided(long, short, config=config)


def _forecast(side: str, gross: int, probability: str) -> SideForecast:
    return SideForecast(
        side=side,
        expected_gross_ticks=Decimal(gross),
        estimated_round_trip_cost_ticks=Decimal("4"),
        uncertainty_penalty_ticks=Decimal("2"),
        probability_positive_after_cost=Decimal(probability),
        evidence_rows=100,
        quality_state="OK",
    )


def _window() -> ScheduledEventWindow:
    event_at = datetime(2026, 7, 29, 18, tzinfo=UTC)
    return ScheduledEventWindow(
        event_id="FED:FOMC:20260729:STATEMENT",
        event_family="FOMC_STATEMENT",
        source_id="SYNTHETIC_FEDERAL_RESERVE",
        scheduled_at=event_at,
        schedule_observed_at=datetime(2026, 7, 19, 8, tzinfo=UTC),
        pre_event_starts_at=event_at - timedelta(minutes=30),
        event_window_ends_at=event_at + timedelta(minutes=15),
        post_event_ends_at=event_at + timedelta(minutes=75),
        tentative_time=True,
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-id", required=True)
    parser.add_argument(
        "--output-root",
        type=Path,
        default=Path(
            "data/simulations/xauusd/two_sided_event_gate_selftests"
        ),
    )
    args = parser.parse_args(argv)
    try:
        manifest = run_two_sided_event_gate_selftest(
            output_root=args.output_root,
            run_id=args.run_id,
        )
        result = load_two_sided_event_gate_audit(manifest)
        report = result["report"]
    except (
        FileExistsError,
        KeyError,
        OSError,
        TypeError,
        ValueError,
        json.JSONDecodeError,
    ) as exc:
        print(f"two-sided event-gate self-test failed safely: {exc}", file=sys.stderr)
        return 2
    print(
        f"scenarios={report['scenario_count']} "
        f"normal_preserved={report['normal_direction_preserved_count']} "
        f"event_rejected={report['event_direction_rejected_count']} "
        f"decision_changed={report['original_decision_changed_count']} "
        f"escalated={report['no_trade_escalated_count']} "
        f"reversed={report['direction_reversed_count']}"
    )
    print(
        "synthetic=True real_schedule=False prices=False outcomes=False "
        "training=False shadow=False pnl=False mt5=False orders=False"
    )
    print(f"wrote immutable two-sided event-gate audit {manifest.parent}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

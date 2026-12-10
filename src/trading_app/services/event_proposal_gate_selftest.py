"""Exercise the reject-only event proposal gate using synthetic inputs."""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from datetime import UTC, datetime, timedelta

from trading_app.event_data.regimes import (
    ScheduledEventWindow,
    classify_event_regime,
)
from trading_app.risk.event_proposal_gate import (
    EntryProposal,
    EntryProposalAction,
    apply_event_entry_gate,
)

_EVENT_AT = datetime(2026, 7, 29, 18, tzinfo=UTC)


def run_event_proposal_gate_selftest() -> dict[str, object]:
    """Return fixed scenarios proving the gate can only preserve or reject."""

    window = ScheduledEventWindow(
        event_id="FED:FOMC:20260729:STATEMENT",
        event_family="FOMC_STATEMENT",
        source_id="FEDERAL_RESERVE_OFFICIAL",
        scheduled_at=_EVENT_AT,
        schedule_observed_at=datetime(2026, 7, 19, 8, tzinfo=UTC),
        pre_event_starts_at=_EVENT_AT - timedelta(minutes=30),
        event_window_ends_at=_EVENT_AT + timedelta(minutes=15),
        post_event_ends_at=_EVENT_AT + timedelta(minutes=75),
        tentative_time=True,
    )
    scenarios = (
        ("NORMAL_LONG", _EVENT_AT - timedelta(minutes=40), "LONG"),
        ("NORMAL_SHORT", _EVENT_AT - timedelta(minutes=40), "SHORT"),
        ("NORMAL_NO_TRADE", _EVENT_AT - timedelta(minutes=40), "NO_TRADE"),
        ("PRE_LONG", _EVENT_AT - timedelta(minutes=15), "LONG"),
        ("EVENT_SHORT", _EVENT_AT + timedelta(minutes=5), "SHORT"),
        ("POST_LONG", _EVENT_AT + timedelta(minutes=30), "LONG"),
        ("EVENT_NO_TRADE", _EVENT_AT + timedelta(minutes=5), "NO_TRADE"),
    )
    decisions = []
    for name, at, action in scenarios:
        context = classify_event_regime(at, (window,))
        proposal = EntryProposal(
            proposal_id=f"synthetic-{name.lower()}",
            proposal_time=at,
            action=EntryProposalAction(action),
            source="SYNTHETIC_RESEARCH_PROPOSAL",
            reason_codes=(f"SCENARIO_{name}",),
        )
        decisions.append(
            {
                "scenario": name,
                **apply_event_entry_gate(
                    proposal,
                    context=context,
                ).to_dict(),
            }
        )

    directional = [
        item
        for item in decisions
        if item["original_action"] in {"LONG", "SHORT"}
    ]
    preserved_directional = [
        item
        for item in directional
        if item["final_action"] == item["original_action"]
    ]
    rejected_directional = [
        item
        for item in directional
        if item["final_action"] == "NO_TRADE"
    ]
    no_trade_inputs = [
        item
        for item in decisions
        if item["original_action"] == "NO_TRADE"
    ]
    return {
        "schema_version": 1,
        "source": "xauusd_synthetic_event_proposal_gate_selftest",
        "scenario_count": len(decisions),
        "directional_proposal_count": len(directional),
        "directional_preserved_in_normal_count": len(preserved_directional),
        "directional_rejected_by_event_count": len(rejected_directional),
        "no_trade_input_count": len(no_trade_inputs),
        "no_trade_escalated_count": sum(
            item["final_action"] != "NO_TRADE"
            for item in no_trade_inputs
        ),
        "direction_reversal_count": sum(
            item["final_action"] in {"LONG", "SHORT"}
            and item["final_action"] != item["original_action"]
            for item in decisions
        ),
        "decisions": decisions,
        "input_role": "SYNTHETIC_PROPOSALS_AND_SCHEDULE_ONLY",
        "real_schedule_opened": False,
        "price_data_opened": False,
        "outcomes_opened": False,
        "ml_training_performed": False,
        "pnl_calculated": False,
        "mt5_connected": False,
        "orders_enabled": False,
    }


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--json",
        action="store_true",
        help="Print all synthetic decisions.",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        report = run_event_proposal_gate_selftest()
    except (KeyError, TypeError, ValueError) as error:
        print(f"event proposal gate self-test failed safely: {error}", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(report, indent=2, allow_nan=False))
        return 0
    for item in report["decisions"]:
        print(
            f"scenario={item['scenario']} "
            f"original={item['original_action']} "
            f"regime={item['event_regime']} "
            f"final={item['final_action']} "
            f"code={item['decision_code']}"
        )
    print(
        f"scenarios={report['scenario_count']} "
        f"normal_direction_preserved="
        f"{report['directional_preserved_in_normal_count']} "
        f"event_direction_rejected="
        f"{report['directional_rejected_by_event_count']} "
        f"no_trade_escalated={report['no_trade_escalated_count']} "
        f"direction_reversed={report['direction_reversal_count']}"
    )
    print(
        "synthetic=True real_schedule=False prices=False outcomes=False "
        "training=False pnl=False mt5=False orders=False"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

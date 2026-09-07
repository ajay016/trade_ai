"""Offline parser pass over retained revisions; stdout/report contain counts only."""

from collections import Counter
from datetime import datetime

from trading_app.p2.schemas import CaptureMode, MessageEventKind, MessageObservation
from trading_app.p2.signals.parser import PARSER_VERSION, parse_observation


def observation_from_row(row):
    payload = dict(row["observation"])
    for name in ("observed_at", "published_at", "edited_at"):
        payload[name] = datetime.fromisoformat(payload[name]) if payload[name] else None
    payload["kind"] = MessageEventKind(payload["kind"])
    payload["capture_mode"] = CaptureMode(payload["capture_mode"])
    return MessageObservation(**payload)


def parse_journal(journal, provider_id):
    """Caller owns WriterLock and enforces retention before this pass.

    Results live inside their source rows so existing deletion, purge and expiry
    scrub derived price fields too. No detached content-bearing export is created.
    """
    if provider_id not in journal.bindings.values():
        raise ValueError("P2_UNKNOWN_PROVIDER")
    if provider_id in journal.blocked:
        raise ValueError("P2_PROVIDER_BLOCKED")
    results = {}
    statuses, reasons, actions, modes, kinds = (Counter() for _ in range(5))
    for revision, row in journal.rows.items():
        if row["provider_id"] != provider_id:
            continue
        event = observation_from_row(row)
        parsed = parse_observation(event, provider_id, revision).to_dict()
        results[revision] = parsed
        statuses[parsed["status"]] += 1
        reasons[parsed["reason"]] += 1
        if parsed["status"] == "PARSED":
            actions[parsed["action"]] += 1
        modes[event.capture_mode.value] += 1
        kinds[event.kind.value] += 1
    changed = journal.save_signal_parses(results)
    return {"status": "P2_PARSE_OK", "parser_version": PARSER_VERSION,
            "revisions_examined": len(results), "results_written": changed,
            "parse_statuses": dict(sorted(statuses.items())),
            "reasons": dict(sorted(reasons.items())), "parsed_actions": dict(sorted(actions.items())),
            "capture_modes": dict(sorted(modes.items())), "source_kinds": dict(sorted(kinds.items())),
            "execution_eligible": False, "orders_enabled": False,
            "ml_training_performed": False, "interpretation": "SYNTAX_COVERAGE_NOT_ACCURACY_OR_PROFITABILITY"}

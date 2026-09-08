"""Receipt-time replay of provider instructions. No fills, prices, positions or orders."""

from collections import Counter, defaultdict
from datetime import datetime
from decimal import Decimal
import hashlib

from trading_app.p2.signals.parser import PARSER_VERSION
from trading_app.p2.storage.journal import encode

LIFECYCLE_VERSION = "provider-lifecycle-1.0.0"
UPDATES = {"AMEND_SL", "MOVE_SL_TO_ENTRY", "TP_CLAIM", "CLOSE", "CANCEL", "COMPOUND_UPDATE"}
TERMINAL = {"PROVIDER_CLOSE_REQUESTED", "PROVIDER_CANCELLED"}


def stamp(value):
    return datetime.fromisoformat(value) if value else None


def source_time(row):
    observation = row["observation"]
    return stamp(observation["edited_at"] or observation["published_at"])


class Unresolved(ValueError):
    pass


def operations(parsed):
    if parsed.get("operations"):
        return parsed["operations"]
    action = parsed["action"]
    value = parsed.get("stop_loss") if action == "AMEND_SL" else \
        str(parsed["claimed_tp"]) if action == "TP_CLAIM" else None
    return [(action, value)]


def build_lifecycle(journal, provider, as_of=None):
    """Replay availability from receipts, not source publication or parse completion.

    The default horizon is the last retained receipt, making a stopped-data replay
    repeatable. An explicit aware as_of can inspect a past view or explicit expiry.
    This reconstructed availability is NOT an original live decision timestamp.
    """
    if provider not in journal.bindings.values():
        raise ValueError("P2_UNKNOWN_PROVIDER")
    if provider in journal.blocked:
        raise ValueError("P2_PROVIDER_BLOCKED")
    if as_of is not None and as_of.utcoffset() is None:
        raise ValueError("P2_AS_OF_REQUIRES_TIMEZONE")
    all_rows = [r for r in journal.rows.values() if r["provider_id"] == provider]
    horizon = as_of or max((stamp(r["observation"]["observed_at"]) for r in all_rows), default=None)
    rows = [r for r in all_rows if stamp(r["observation"]["observed_at"]) <= horizon]
    by_key = defaultdict(list)
    for row in rows:
        parsed = row.get("signal_parse", {})
        if parsed.get("parser_version") != PARSER_VERSION:
            raise ValueError("P2_PARSE_REQUIRED")
        by_key[row["key"]].append(row)

    def resolve(row, seen=()):
        if row["key"] in seen or len(seen) >= 32:
            raise Unresolved("REPLY_CYCLE_OR_DEPTH_LIMIT")
        current_source = source_time(row)
        if current_source is None:
            raise Unresolved("SOURCE_TIME_UNKNOWN")
        observation, parsed = row["observation"], row["signal_parse"]
        if parsed["action"] == "NEW_SIGNAL" and parsed["status"] == "PARSED":
            return row, stamp(observation["observed_at"]), [row["revision"]]
        target = parsed.get("reply_target_key")
        if not target:
            raise Unresolved("MISSING_REPLY_TARGET")
        target_chat = observation.get("reply_to_chat_id")
        if target_chat is not None and target_chat != observation["chat_id"]:
            raise Unresolved("CROSS_CHANNEL_REPLY")
        candidates = by_key.get(target, [])
        if not candidates:
            raise Unresolved("PARENT_NOT_RETAINED")
        candidates = [p for p in candidates if source_time(p) is not None and source_time(p) <= current_source]
        if not candidates:
            raise Unresolved("PARENT_REVISION_NEWER_THAN_UPDATE_OR_UNDATED")
        receipt = stamp(observation["observed_at"])
        # Use the first time an eligible parent was actually available. A parent
        # retrieved later can resolve an orphan only at that later time, not earlier.
        available = max(receipt, min(stamp(p["observation"]["observed_at"]) for p in candidates))
        candidates = [p for p in candidates if stamp(p["observation"]["observed_at"]) <= available]
        newest = max(source_time(p) for p in candidates)
        candidates = [p for p in candidates if source_time(p) == newest]
        if len(candidates) != 1:
            raise Unresolved("AMBIGUOUS_PARENT_REVISION")
        parent = candidates[0]
        if parent["signal_parse"]["status"] != "PARSED":
            raise Unresolved("PARENT_UNPARSED")
        if parent["signal_parse"]["action"] not in UPDATES | {"NEW_SIGNAL"}:
            raise Unresolved("PARENT_NOT_SIGNAL_OR_UPDATE")
        root, parent_available, dependencies = resolve(parent, (*seen, row["key"]))
        return root, max(available, parent_available), [row["revision"], *dependencies]

    events = []
    roots = {r["key"] for r in rows if r["signal_parse"]["action"] == "NEW_SIGNAL"}
    for row in rows:
        observation, parsed = row["observation"], row["signal_parse"]
        event = {"source_revision": row["revision"], "message_key": row["key"],
                 "action": parsed["action"], "received_at": observation["observed_at"],
                 "source_at": source_time(row).isoformat() if source_time(row) else None,
                 "available_at": observation["observed_at"], "capture_mode": observation["capture_mode"],
                 "signal_key": None, "root_revision": None, "dependency_revisions": [row["revision"]],
                 "status": "IGNORED", "reason": parsed["reason"], "execution_eligible": False}
        if parsed["status"] == "PARSED":
            try:
                root, available, dependencies = resolve(row)
                event.update(signal_key=root["key"], root_revision=root["revision"],
                             available_at=available.isoformat(), dependency_revisions=dependencies,
                             status="READY", reason="EXPLICIT_REFERENCE")
            except Unresolved as error:
                event.update(status="UNRESOLVED", reason=str(error))
        elif parsed["action"] in UPDATES or parsed["status"] == "UNPARSED":
            event["status"] = "UNRESOLVED"
        if row["key"] in roots:
            event["signal_key"] = row["key"]
        events.append(event)

    row_map = {r["revision"]: r for r in rows}
    ties = Counter((e["signal_key"], e["available_at"], e["source_at"]) for e in events
                   if e["status"] == "READY" and e["action"] in UPDATES)
    signals, last_messages, update_roots = {}, {}, {}
    events.sort(key=lambda e: (stamp(e["available_at"]), stamp(e["source_at"]) or stamp(e["received_at"]),
                               e["action"] != "NEW_SIGNAL", e["source_revision"]))
    for event in events:
        row = row_map[event["source_revision"]]
        parsed, key = row["signal_parse"], event["message_key"]
        source = source_time(row)
        published = stamp(row["observation"]["published_at"])
        if source is None or (published and (source < published or source > stamp(event["received_at"]))):
            event.update(status="UNRESOLVED", reason="INVALID_OR_UNKNOWN_SOURCE_CHRONOLOGY")
            continue
        previous = last_messages.get(key)
        if previous is not None and source <= previous:
            event.update(status="UNRESOLVED", reason="STALE_OR_CONFLICTING_REVISION")
            if source == previous and event["signal_key"] in signals:
                signals[event["signal_key"]]["state"] = "NEEDS_REVIEW"
            continue
        last_messages[key] = source
        if key in update_roots:
            event.update(signal_key=update_roots[key], status="UNRESOLVED", reason="EDITED_UPDATE_REQUIRES_REVIEW")
            signals[update_roots[key]]["state"] = "NEEDS_REVIEW"
            continue
        if key in roots and parsed["status"] != "PARSED":
            if key in signals:
                signals[key]["state"] = "NEEDS_REVIEW"
            event.update(status="UNRESOLVED", reason="SIGNAL_REVISION_UNPARSED")
            continue
        if event["status"] != "READY":
            continue
        if parsed["action"] == "NEW_SIGNAL":
            existing = signals.get(key)
            if existing and existing["state"] in TERMINAL | {"NEEDS_REVIEW"}:
                event.update(status="UNRESOLVED", reason="SIGNAL_NOT_REOPENED_BY_EDIT")
                continue
            if existing and (existing["side"], existing["entry_low"], existing["entry_high"]) != \
                    (parsed["side"], parsed["entry_low"], parsed["entry_high"]):
                existing["state"] = "NEEDS_REVIEW"
                event.update(status="UNRESOLVED", reason="EDIT_CHANGED_SIGNAL_IDENTITY")
                continue
            if existing and source < stamp(existing["last_source_at"]):
                event.update(status="UNRESOLVED", reason="LATE_SOURCE_REVISION")
                continue
            signals[key] = {"signal_key": key, "current_revision": row["revision"], "state": "TRACKING",
                            "side": parsed["side"], "entry_low": parsed["entry_low"], "entry_high": parsed["entry_high"],
                            "targets": parsed["targets"], "requested_stop_loss": parsed["stop_loss"],
                            "stop_mode": "ABSOLUTE_PROVIDER_REQUEST", "claimed_targets": [],
                            "expires_at": parsed["expires_at"], "last_source_at": event["source_at"],
                            "last_available_at": event["available_at"], "execution_eligible": False}
            event.update(status="APPLIED", reason="SIGNAL_REVISION" if existing else "SIGNAL_RECORDED")
            continue
        state = signals.get(event["signal_key"])
        reason = None
        if not state:
            reason = "SIGNAL_NOT_AVAILABLE"
        elif state["state"] != "TRACKING":
            reason = "SIGNAL_TERMINAL_OR_REQUIRES_REVIEW"
        elif ties[(event["signal_key"], event["available_at"], event["source_at"])] > 1:
            reason = "AMBIGUOUS_SIMULTANEOUS_UPDATES"
        elif event["root_revision"] != state["current_revision"]:
            reason = "STALE_SIGNAL_REFERENCE"
        elif source < stamp(state["last_source_at"]):
            reason = "LATE_SOURCE_UPDATE"
        elif parsed.get("side") and parsed["side"] != state["side"]:
            reason = "UPDATE_CONTEXT_MISMATCH"
        elif parsed.get("entry_low") and not Decimal(state["entry_low"]) <= Decimal(parsed["entry_low"]) <= Decimal(state["entry_high"]):
            reason = "UPDATE_CONTEXT_MISMATCH"
        elif state["expires_at"] and stamp(event["available_at"]) >= stamp(state["expires_at"]):
            reason = "EXPLICIT_EXPIRY_REACHED"
        ops = operations(parsed)
        if not reason and any(op == "TP_CLAIM" and int(value) not in {t[0] for t in state["targets"]}
                              for op, value in ops):
            reason = "UNKNOWN_TARGET_CLAIM"
        if reason:
            event.update(status="UNRESOLVED", reason=reason)
            continue
        # Compound instructions apply atomically only after all checks. Claims
        # never cause an assumed fill or an automatic TP1-to-entry policy action.
        for op, value in ops:
            if op == "TP_CLAIM":
                state["claimed_targets"] = sorted(set(state["claimed_targets"]) | {int(value)})
            elif op == "AMEND_SL":
                state.update(requested_stop_loss=value, stop_mode="ABSOLUTE_PROVIDER_REQUEST")
            elif op == "MOVE_SL_TO_ENTRY":
                state.update(requested_stop_loss=None, stop_mode="ACTUAL_FILL_ENTRY_REQUESTED")
            elif op == "CLOSE":
                state["state"] = "PROVIDER_CLOSE_REQUESTED"
            elif op == "CANCEL":
                state["state"] = "PROVIDER_CANCELLED"
        state.update(last_source_at=event["source_at"], last_available_at=event["available_at"])
        update_roots[key] = event["signal_key"]
        event.update(status="APPLIED", reason="DEFERRED_REFERENCE_AVAILABLE" if
                     stamp(event["available_at"]) > stamp(event["received_at"]) else "PROVIDER_UPDATE_RECORDED")
    for state in signals.values():
        if state["state"] == "TRACKING" and state["expires_at"] and stamp(state["expires_at"]) <= horizon:
            state["state"] = "EXPLICITLY_EXPIRED"
    return {"schema_version": 1, "lifecycle_version": LIFECYCLE_VERSION, "parser_version": PARSER_VERSION,
            "provider_id": provider, "source_fingerprint": journal.source_fingerprint(),
            "as_of": horizon.isoformat() if horizon else None,
            "availability_basis": "SOURCE_RECEIPT_REPLAY_NOT_ORIGINAL_DECISION",
            "coverage": "RETAINED_OBSERVATIONS_ONLY_MISSED_REVISIONS_POSSIBLE",
            "signals": signals, "events": events, "execution_eligible": False}


def summarize(snapshot):
    events, signals = snapshot["events"], snapshot["signals"]
    return {"status": "P2_LIFECYCLE_OK", "lifecycle_version": LIFECYCLE_VERSION,
            "parser_version": snapshot["parser_version"], "ml_training_performed": False,
            "as_of": snapshot["as_of"], "signals": len(signals), "revisions_examined": len(events),
            "availability_basis": snapshot["availability_basis"], "coverage": snapshot["coverage"],
            "capture_modes": dict(Counter(e["capture_mode"] for e in events)),
            "event_statuses": dict(Counter(e["status"] for e in events)),
            "event_reasons": dict(Counter(e["reason"] for e in events)),
            "signal_states": dict(Counter(s["state"] for s in signals.values())),
            "applied_updates": sum(e["status"] == "APPLIED" and e["action"] in UPDATES for e in events),
            "execution_eligible": False, "orders_enabled": False,
            "interpretation": "PROVIDER_INSTRUCTIONS_AND_CLAIMS_NOT_BROKER_OUTCOMES"}


def verify_saved_lifecycle(journal):
    """Check durable source hashes, references and dependency availability; no bodies emitted."""
    def require(condition):
        if not condition:
            raise ValueError("P2_LIFECYCLE_VERIFICATION_FAILED")

    snapshot = journal.lifecycle
    try:
        require(snapshot and snapshot["source_fingerprint"] == journal.source_fingerprint())
        require(snapshot["execution_eligible"] is False)
        for revision, row in journal.rows.items():
            payload = row["observation"]
            identity = {k: v for k, v in payload.items() if k not in
                        ("observed_at", "capture_mode", "kind", "delivery_context", "adapter_version")}
            require(hashlib.sha256(encode(identity)).hexdigest() == revision)
            require(row["execution_eligible"] is False)
        for event in snapshot["events"]:
            row = journal.rows[event["source_revision"]]
            require(event["message_key"] == row["key"] and event["execution_eligible"] is False)
            require(stamp(event["received_at"]) <= stamp(event["available_at"]))
            if event["status"] == "APPLIED":
                require(event["signal_key"] in snapshot["signals"])
                for revision in event["dependency_revisions"]:
                    dependency = journal.rows[revision]
                    require(stamp(dependency["observation"]["observed_at"]) <= stamp(event["available_at"]))
                    require(source_time(dependency) <= stamp(event["source_at"]))
        for state in snapshot["signals"].values():
            require(journal.rows[state["current_revision"]]["key"] == state["signal_key"])
            require(state["execution_eligible"] is False)
    except (AssertionError, KeyError, TypeError, ValueError):
        raise ValueError("P2_LIFECYCLE_VERIFICATION_FAILED") from None
    return {"status": "P2_SAVED_LIFECYCLE_VERIFIED", "source_revisions_checked": len(journal.rows),
            "events_checked": len(snapshot["events"]), "signals_checked": len(snapshot["signals"])}

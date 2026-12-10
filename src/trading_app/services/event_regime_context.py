"""Classify XAUUSD event risk from hash-verified official schedules."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from collections import defaultdict
from collections.abc import Mapping, Sequence
from datetime import UTC, datetime
from pathlib import Path

from trading_app.data_storage.macro_releases import load_macro_release_batch
from trading_app.event_data.regimes import (
    EventImpactPolicy,
    build_scheduled_event_windows,
    classify_event_regime,
    default_xauusd_event_policies,
)
from trading_app.event_data.schemas import MacroRelease, MacroReleaseState

_ALLOWED_SOURCE_FAMILIES = {
    "BLS_OFFICIAL": {"CPI", "PPI", "EMPLOYMENT_SITUATION"},
    "FEDERAL_RESERVE_OFFICIAL": {"FOMC_STATEMENT"},
}
_SOURCE_UNITS = {
    "BLS_OFFICIAL": "SCHEDULE_ONLY",
    "FEDERAL_RESERVE_OFFICIAL": "TENTATIVE_STANDARD_1400_ET",
}
_FALSE_FLAGS = {
    "holdout_opened": False,
    "prospective_outcomes_opened": False,
    "ml_training_performed": False,
    "pnl_calculated": False,
    "orders_enabled": False,
}


class EventRegimeContextError(ValueError):
    """Raised when schedules cannot safely authorize a context result."""


def load_effective_event_schedule(
    *,
    schedule_batches: Sequence[Path],
    known_at: datetime,
) -> tuple[tuple[MacroRelease, ...], tuple[dict[str, object], ...]]:
    """Load schedule versions known by a timestamp and select latest revisions."""

    _require_aware(known_at, "known_at")
    if not schedule_batches:
        raise EventRegimeContextError("at least one schedule batch is required")
    normalized_paths = [path.resolve() for path in schedule_batches]
    if len(normalized_paths) != len(set(normalized_paths)):
        raise EventRegimeContextError("duplicate schedule batch path")

    versions: dict[str, list[MacroRelease]] = defaultdict(list)
    provenance: list[dict[str, object]] = []
    for path in schedule_batches:
        raw, releases, manifest = load_macro_release_batch(path)
        if manifest.get("real_provider_connected") is not True:
            raise EventRegimeContextError(
                "event regime requires real-provider schedule batches"
            )
        if not raw or not releases:
            raise EventRegimeContextError("event schedule batch is empty")
        receipts = tuple(
            datetime.fromisoformat(str(row["system_received_at"])).astimezone(
                UTC
            )
            for row in raw
        )
        latest_receipt = max(receipts)
        # A schedule snapshot collected later cannot be used to classify what
        # was known earlier. This blocks historical schedule leakage.
        if latest_receipt > known_at.astimezone(UTC):
            raise EventRegimeContextError(
                f"schedule batch was not known at classification time: {path}"
            )
        for release in releases:
            _validate_schedule_release(release)
            versions[release.event_id].append(release)
        provenance.append(
            {
                "path": str(path),
                "manifest_sha256": _sha256(path / "manifest.json"),
                "latest_received_at": latest_receipt.isoformat(),
                "release_rows": len(releases),
                "real_provider_connected": True,
            }
        )

    effective: list[MacroRelease] = []
    for event_id, candidates in versions.items():
        ordered = sorted(
            candidates,
            key=lambda item: (
                item.schedule_observed_at,
                item.processed_at,
                item.revision_id,
            ),
        )
        latest = ordered[-1]
        same_observation = [
            item
            for item in ordered
            if (
                item.schedule_observed_at,
                item.processed_at,
            )
            == (
                latest.schedule_observed_at,
                latest.processed_at,
            )
        ]
        if any(item.to_dict() != latest.to_dict() for item in same_observation):
            raise EventRegimeContextError(
                f"conflicting schedule rows at the same observation: {event_id}"
            )
        effective.append(latest)
    return (
        tuple(
            sorted(
                effective,
                key=lambda item: (item.scheduled_at, item.event_id),
            )
        ),
        tuple(provenance),
    )


def evaluate_event_regime(
    *,
    schedule_batches: Sequence[Path],
    at: datetime,
    policies: Mapping[str, EventImpactPolicy] | None = None,
) -> dict[str, object]:
    """Return deterministic context with no network, prices, or model access."""

    releases, provenance = load_effective_event_schedule(
        schedule_batches=schedule_batches,
        known_at=at,
    )
    selected_policies = dict(policies or default_xauusd_event_policies())
    windows = build_scheduled_event_windows(
        releases,
        policies=selected_policies,
    )
    context = classify_event_regime(at, windows)
    return {
        "schema_version": 1,
        "source": "xauusd_deterministic_event_regime_context",
        "canonical_symbol": "XAUUSD",
        "context": context.to_dict(),
        "policies": {
            name: policy.to_dict()
            for name, policy in sorted(selected_policies.items())
        },
        "schedule_batches": list(provenance),
        "effective_schedule_rows": len(releases),
        "active_schedule_rows": len(windows),
        "cancelled_schedule_rows": len(releases) - len(windows),
        "overlap_policy": (
            "EVENT_WINDOW_THEN_PRE_EVENT_LOCKOUT_THEN_"
            "POST_EVENT_STABILIZATION"
        ),
        "network_called": False,
        "price_data_opened": False,
        "direction_prediction_performed": False,
        "risk_action": (
            "BLOCK_NEW_ENTRIES"
            if context.blocks_new_entries
            else "NO_EVENT_BLOCK"
        ),
        **_FALSE_FLAGS,
    }


def _validate_schedule_release(release: MacroRelease) -> None:
    try:
        families = _ALLOWED_SOURCE_FAMILIES[release.source_id]
    except KeyError as error:
        raise EventRegimeContextError(
            f"unsupported event schedule source: {release.source_id}"
        ) from error
    if release.event_family not in families:
        raise EventRegimeContextError(
            "event family does not belong to its schedule source"
        )
    if release.state not in {
        MacroReleaseState.SCHEDULED,
        MacroReleaseState.CANCELLED,
    }:
        raise EventRegimeContextError("released values cannot act as schedules")
    if release.unit != _SOURCE_UNITS[release.source_id]:
        raise EventRegimeContextError("schedule row has an unexpected unit")
    numeric_values = (
        release.actual_first_release,
        release.consensus_as_known,
        release.previous_as_known,
        release.revised_previous,
        release.official_change_from_previous,
        release.consensus_surprise_normalized,
    )
    if any(value is not None for value in numeric_values):
        raise EventRegimeContextError(
            "schedule row contains release-time numeric information"
        )
    if release.measurement_id is not None:
        raise EventRegimeContextError(
            "measurement release cannot act as a schedule"
        )


def _parse_at(value: str) -> datetime:
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError as error:
        raise argparse.ArgumentTypeError(
            "--at must be an ISO-8601 timestamp"
        ) from error
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise argparse.ArgumentTypeError("--at must include a UTC offset")
    return parsed.astimezone(UTC)


def _require_aware(value: datetime, name: str) -> None:
    if value.tzinfo is None or value.utcoffset() is None:
        raise EventRegimeContextError(f"{name} must be timezone-aware")


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--schedule-batch",
        type=Path,
        action="append",
        required=True,
        help="Repeat once for each official schedule batch.",
    )
    parser.add_argument("--at", type=_parse_at, required=True)
    parser.add_argument(
        "--json",
        action="store_true",
        help="Print the full machine-readable context.",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        report = evaluate_event_regime(
            schedule_batches=args.schedule_batch,
            at=args.at,
        )
    except (
        EventRegimeContextError,
        FileNotFoundError,
        KeyError,
        OSError,
        ValueError,
    ) as error:
        print(f"event regime context failed safely: {error}", file=sys.stderr)
        return 1

    if args.json:
        print(json.dumps(report, indent=2, allow_nan=False))
        return 0
    context = report["context"]
    print(
        f"at_utc={context['classified_at']} regime={context['regime']} "
        f"blocks_new_entries={context['blocks_new_entries']}"
    )
    for event in context["active_events"]:
        print(
            f"active_event={event['event_id']} "
            f"family={event['event_family']} stage={event['regime']} "
            f"scheduled_utc={event['scheduled_at']} "
            f"tentative_time={event['tentative_time']}"
        )
    next_event = context["next_event"]
    if next_event is None:
        print("next_event=-")
    else:
        print(
            f"next_event={next_event['event_id']} "
            f"family={next_event['event_family']} "
            f"lockout_starts_utc={next_event['pre_event_starts_at']} "
            f"scheduled_utc={next_event['scheduled_at']}"
        )
    print(
        f"schedule_batches={len(report['schedule_batches'])} "
        f"effective_events={report['effective_schedule_rows']} "
        "network=False prices=False direction=False outcomes=False "
        "training=False pnl=False orders=False"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

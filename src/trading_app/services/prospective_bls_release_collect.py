"""List and prospectively collect one official BLS first-release snapshot."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
from collections.abc import Callable, Sequence
from datetime import UTC, datetime, timedelta
from pathlib import Path

from trading_app.data_storage.macro_releases import (
    load_macro_release_batch,
    write_macro_release_batch,
)
from trading_app.event_data.bls import BlsScheduleError
from trading_app.event_data.bls_release import (
    BLS_RELEASE_URLS,
    BlsReleaseGateway,
    BlsReleaseSummaryAdapter,
    Clock,
    Transport,
    bls_measurement_contract_sha256,
)
from trading_app.event_data.schemas import (
    MacroRelease,
    MacroReleaseState,
    RawEventMessage,
)

Sleep = Callable[[float], None]
_MAX_FIRST_RELEASE_WINDOW_SECONDS = 300.0
_FALSE_FLAGS = {
    "holdout_opened": False,
    "prospective_outcomes_opened": False,
    "ml_training_performed": False,
    "pnl_calculated": False,
    "orders_enabled": False,
}


def list_upcoming_bls_events(
    *,
    schedule_batch: Path,
    now: datetime | None = None,
    limit: int = 10,
) -> tuple[MacroRelease, ...]:
    """Return active future events from one hash-verified real BLS schedule."""

    if limit <= 0:
        raise ValueError("BLS event list limit must be positive")
    observed_now = now or datetime.now(UTC)
    _require_aware(observed_now, "current time")
    releases, _ = _load_trusted_schedule_batch(schedule_batch)
    upcoming = sorted(
        (
            item
            for item in releases
            if item.state is MacroReleaseState.SCHEDULED
            and item.scheduled_at >= observed_now
        ),
        key=lambda item: (item.scheduled_at, item.event_id),
    )
    return tuple(upcoming[:limit])


def select_bls_schedule_event(
    *,
    schedule_batch: Path,
    event_id: str,
) -> MacroRelease:
    """Select exactly one active event; fuzzy or family-only selection is unsafe."""

    releases, _ = _load_trusted_schedule_batch(schedule_batch)
    matches = [item for item in releases if item.event_id == event_id]
    if len(matches) != 1:
        raise BlsScheduleError(
            f"expected exactly one BLS schedule event for ID {event_id!r}; "
            f"found {len(matches)}"
        )
    selected = matches[0]
    if selected.state is not MacroReleaseState.SCHEDULED:
        raise BlsScheduleError("selected BLS event is not actively scheduled")
    if selected.event_family not in BLS_RELEASE_URLS:
        raise BlsScheduleError("selected BLS event family is unsupported")
    return selected


def collect_prospective_bls_release(
    *,
    schedule_batch: Path,
    event_id: str,
    collection_id: str,
    output_root: Path = Path("data/raw/events/bls_releases"),
    poll_interval_seconds: float = 5.0,
    window_seconds: float = _MAX_FIRST_RELEASE_WINDOW_SECONDS,
    timeout_seconds: float = 30.0,
    transport: Transport | None = None,
    clock: Clock | None = None,
    sleep: Sleep | None = None,
) -> Path:
    """Poll one official summary only inside its bounded first-release window."""

    _validate_polling_parameters(
        poll_interval_seconds=poll_interval_seconds,
        window_seconds=window_seconds,
        timeout_seconds=timeout_seconds,
    )
    target = output_root / collection_id
    if target.exists():
        raise FileExistsError(f"macro release batch already exists: {target}")

    schedule, schedule_manifest_sha256 = _load_selected_event(
        schedule_batch=schedule_batch,
        event_id=event_id,
    )
    trusted_clock = clock or (lambda: datetime.now(UTC))
    trusted_sleep = sleep or time.sleep
    started_at = trusted_clock()
    _require_aware(started_at, "collector clock")
    scheduled_at = schedule.scheduled_at.astimezone(UTC)
    deadline = scheduled_at + timedelta(seconds=window_seconds)

    # Never sleep until an embargo expires. An early operator invocation exits
    # without touching the release URL, preserving honest first-arrival timing.
    if started_at < scheduled_at:
        raise BlsScheduleError(
            "selected BLS event has not reached its scheduled publication time"
        )
    if started_at > deadline:
        raise BlsScheduleError(
            "selected BLS event first-release collection window has expired"
        )

    gateway = BlsReleaseGateway(
        event_family=schedule.event_family,
        transport=transport,
        clock=trusted_clock,
        timeout_seconds=timeout_seconds,
    )
    adapter = BlsReleaseSummaryAdapter(
        first_release_max_lag_seconds=window_seconds
    )
    messages: list[RawEventMessage] = []
    network_attempts = 0
    network_failures = 0
    parser_failures = 0
    last_error: str | None = None
    parsed = None

    while True:
        network_attempts += 1
        try:
            message = gateway.collect()[0]
        except BlsScheduleError as error:
            network_failures += 1
            last_error = str(error)
        else:
            messages.append(message)
            processed_at = trusted_clock()
            _require_aware(processed_at, "collector clock")
            try:
                parsed = adapter.parse_with_quality(
                    message,
                    schedule=schedule,
                    processed_at=processed_at,
                )
            except BlsScheduleError as error:
                # At the release second BLS can briefly serve the prior page or
                # a partially updated page. Such responses remain provenance
                # metadata, but no values are persisted until all four parse.
                parser_failures += 1
                last_error = str(error)
            else:
                break

        observed_now = trusted_clock()
        _require_aware(observed_now, "collector clock")
        remaining_seconds = (deadline - observed_now).total_seconds()
        if remaining_seconds <= 0:
            detail = f": {last_error}" if last_error else ""
            raise BlsScheduleError(
                "BLS first-release window ended without a complete "
                f"four-value release{detail}"
            )
        trusted_sleep(min(poll_interval_seconds, remaining_seconds))

    completed_at = trusted_clock()
    _require_aware(completed_at, "collector clock")
    assert parsed is not None
    request = {
        "schema_version": 1,
        "source": "xauusd_prospective_bls_first_release_collection",
        "collection_id": collection_id,
        "canonical_symbol": "XAUUSD",
        "schedule_batch": str(schedule_batch),
        "schedule_manifest_sha256": schedule_manifest_sha256,
        "event_id": schedule.event_id,
        "event_family": schedule.event_family,
        "scheduled_at": scheduled_at.isoformat(),
        "release_url": BLS_RELEASE_URLS[schedule.event_family],
        "measurement_contract_sha256": bls_measurement_contract_sha256(),
        "release_version_kind": "FIRST_RELEASE_SNAPSHOT",
        "collection_started_at": started_at.astimezone(UTC).isoformat(),
        "collection_completed_at": completed_at.astimezone(UTC).isoformat(),
        "poll_interval_seconds": poll_interval_seconds,
        "first_release_window_seconds": window_seconds,
        "http_timeout_seconds": timeout_seconds,
        "payload_retention": "METADATA_ONLY",
        "arrival_timestamp_owner": "LOCAL_COLLECTOR_CLOCK",
        "consensus_policy": "NULL_NO_PROVIDER",
        "paid_api_used": False,
        "credentials_used": False,
        "real_provider_connected": True,
        **_FALSE_FLAGS,
    }
    collector_quality = {
        "schedule_event": {
            "event_id": schedule.event_id,
            "event_family": schedule.event_family,
            "scheduled_at": scheduled_at.isoformat(),
            "state": schedule.state.value,
        },
        "schedule_manifest_sha256": schedule_manifest_sha256,
        "measurement_contract_sha256": bls_measurement_contract_sha256(),
        "network_attempt_count": network_attempts,
        "http_response_count": len(messages),
        "network_failure_count": network_failures,
        "parser_failure_count": parser_failures,
        "successful_attempt_number": network_attempts,
        "parser": parsed.quality_dict(),
        "all_four_contract_measurements_present": True,
        "full_payload_retained": False,
        "consensus_collected": False,
        "market_outcomes_opened": False,
    }
    return write_macro_release_batch(
        output_root=output_root,
        collection_id=collection_id,
        request=request,
        messages=messages,
        releases=parsed.releases,
        collector_quality=collector_quality,
    )


def _load_selected_event(
    *,
    schedule_batch: Path,
    event_id: str,
) -> tuple[MacroRelease, str]:
    releases, manifest_sha256 = _load_trusted_schedule_batch(schedule_batch)
    matches = [item for item in releases if item.event_id == event_id]
    if len(matches) != 1:
        raise BlsScheduleError(
            f"expected exactly one BLS schedule event for ID {event_id!r}; "
            f"found {len(matches)}"
        )
    selected = matches[0]
    if selected.state is not MacroReleaseState.SCHEDULED:
        raise BlsScheduleError("selected BLS event is not actively scheduled")
    if selected.event_family not in BLS_RELEASE_URLS:
        raise BlsScheduleError("selected BLS event family is unsupported")
    return selected, manifest_sha256


def _load_trusted_schedule_batch(
    schedule_batch: Path,
) -> tuple[list[MacroRelease], str]:
    _, releases, manifest = load_macro_release_batch(schedule_batch)
    if manifest.get("real_provider_connected") is not True:
        raise BlsScheduleError(
            "prospective collection requires a real-provider BLS schedule batch"
        )
    if not releases:
        raise BlsScheduleError("BLS schedule batch is empty")
    if any(item.source_id != "BLS_OFFICIAL" for item in releases):
        raise BlsScheduleError("schedule batch contains a non-BLS source")
    if any(item.measurement_id is not None for item in releases):
        raise BlsScheduleError("release measurements cannot act as a schedule")
    manifest_path = schedule_batch / "manifest.json"
    return releases, _sha256(manifest_path)


def _validate_polling_parameters(
    *,
    poll_interval_seconds: float,
    window_seconds: float,
    timeout_seconds: float,
) -> None:
    if not 0 < window_seconds <= _MAX_FIRST_RELEASE_WINDOW_SECONDS:
        raise ValueError("BLS first-release window must be between 0 and 300 seconds")
    if not 0 < poll_interval_seconds <= min(60.0, window_seconds):
        raise ValueError(
            "BLS poll interval must be positive, at most 60 seconds, "
            "and no longer than the collection window"
        )
    if timeout_seconds <= 0:
        raise ValueError("BLS HTTP timeout must be positive")


def _require_aware(value: datetime, name: str) -> None:
    if value.tzinfo is None or value.utcoffset() is None:
        raise BlsScheduleError(f"{name} must be timezone-aware")


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)

    list_parser = subparsers.add_parser(
        "list",
        help="List active future events without contacting a release page.",
    )
    list_parser.add_argument("--schedule-batch", type=Path, required=True)
    list_parser.add_argument("--limit", type=int, default=10)

    collect_parser = subparsers.add_parser(
        "collect",
        help="Collect one exact event only inside its first five minutes.",
    )
    collect_parser.add_argument("--schedule-batch", type=Path, required=True)
    collect_parser.add_argument("--event-id", required=True)
    collect_parser.add_argument("--collection-id", required=True)
    collect_parser.add_argument(
        "--output-root",
        type=Path,
        default=Path("data/raw/events/bls_releases"),
    )
    collect_parser.add_argument(
        "--poll-interval-seconds",
        type=float,
        default=5.0,
    )
    collect_parser.add_argument(
        "--window-seconds",
        type=float,
        default=_MAX_FIRST_RELEASE_WINDOW_SECONDS,
    )
    collect_parser.add_argument("--timeout-seconds", type=float, default=30.0)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        if args.command == "list":
            events = list_upcoming_bls_events(
                schedule_batch=args.schedule_batch,
                limit=args.limit,
            )
            if not events:
                print("no active future BLS events in this schedule batch")
                return 0
            print("scheduled_at_utc          family                  event_id")
            for event in events:
                print(
                    f"{event.scheduled_at.astimezone(UTC).isoformat():<25} "
                    f"{event.event_family:<23} {event.event_id}"
                )
            print(
                f"listed={len(events)} network_called=False "
                "outcomes=False training=False pnl=False orders=False"
            )
            return 0

        manifest_path = collect_prospective_bls_release(
            schedule_batch=args.schedule_batch,
            event_id=args.event_id,
            collection_id=args.collection_id,
            output_root=args.output_root,
            poll_interval_seconds=args.poll_interval_seconds,
            window_seconds=args.window_seconds,
            timeout_seconds=args.timeout_seconds,
        )
        report = json.loads(
            (manifest_path.parent / "quality_report.json").read_text(
                encoding="utf-8"
            )
        )
    except (
        BlsScheduleError,
        FileExistsError,
        KeyError,
        OSError,
        ValueError,
    ) as error:
        print(
            f"prospective BLS release collection failed safely: {error}",
            file=sys.stderr,
        )
        return 1

    quality = report["collector_quality"]
    parser_quality = quality["parser"]
    print(
        f"event_id={quality['schedule_event']['event_id']} "
        f"family={parser_quality['event_family']} "
        f"period={parser_quality['period']} "
        f"attempts={quality['network_attempt_count']} "
        f"parser_retries={quality['parser_failure_count']}"
    )
    print(
        f"values={parser_quality['parsed_measurement_count']} "
        f"complete={parser_quality['all_contract_measurements_present']} "
        f"arrival_lag_seconds="
        f"{parser_quality['publication_to_receive_lag_seconds']}"
    )
    print(
        "real_provider=True payload_stored=False consensus=False "
        "outcomes=False holdout=False training=False pnl=False orders=False"
    )
    print(f"wrote prospective BLS release batch {manifest_path.parent}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

"""Prepare, inspect, and collect one prospective official FOMC statement."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path

from trading_app.data_storage.macro_releases import (
    load_macro_release_batch,
    write_macro_release_batch,
)
from trading_app.event_data.fomc import (
    Clock,
    FOMC_MONETARY_POLICY_RSS_URL,
    FOMC_SOURCE_ID,
    FomcEventError,
    FomcMonetaryPolicyRssGateway,
    FomcStatementRssAdapter,
    Transport,
)
from trading_app.event_data.schemas import (
    MacroRelease,
    MacroReleaseState,
    RawEventMessage,
)

Sleep = Callable[[float], None]
_MAX_PRE_WINDOW_SECONDS = 900.0
_MAX_POST_WINDOW_SECONDS = 1_800.0
_FALSE_FLAGS = {
    "holdout_opened": False,
    "prospective_outcomes_opened": False,
    "ml_training_performed": False,
    "pnl_calculated": False,
    "orders_enabled": False,
}


@dataclass(frozen=True, slots=True)
class FomcProspectiveWindow:
    """Hash-bound collection window for one exact scheduled statement."""

    event: MacroRelease
    opens_at: datetime
    closes_at: datetime
    schedule_manifest_sha256: str
    baseline_manifest_sha256: str
    baseline_latest_received_at: datetime

    def state_at(self, value: datetime) -> str:
        """Return the operational state without contacting the provider."""

        _require_aware(value, "status clock")
        observed = value.astimezone(UTC)
        if observed < self.opens_at:
            return "WAITING"
        if observed <= self.closes_at:
            return "OPEN"
        return "EXPIRED"


def prepare_fomc_statement_window(
    *,
    schedule_batch: Path,
    baseline_feed_batch: Path,
    event_id: str,
    pre_window_seconds: float = 300.0,
    post_window_seconds: float = 900.0,
) -> FomcProspectiveWindow:
    """Verify the schedule/baseline and freeze one bounded polling window."""

    _validate_window_parameters(
        pre_window_seconds=pre_window_seconds,
        post_window_seconds=post_window_seconds,
        poll_interval_seconds=5.0,
        timeout_seconds=30.0,
    )
    schedule_raw, schedule_releases, schedule_manifest = (
        load_macro_release_batch(schedule_batch)
    )
    baseline_raw, baseline_releases, baseline_manifest = (
        load_macro_release_batch(baseline_feed_batch)
    )
    _require_real_batch(schedule_manifest, "FOMC schedule")
    _require_real_batch(baseline_manifest, "FOMC statement baseline")
    if not schedule_raw or not baseline_raw:
        raise FomcEventError("FOMC schedule and baseline must contain raw metadata")

    matches = [item for item in schedule_releases if item.event_id == event_id]
    if len(matches) != 1:
        raise FomcEventError(
            f"expected exactly one scheduled FOMC event for {event_id!r}; "
            f"found {len(matches)}"
        )
    event = matches[0]
    if event.source_id != FOMC_SOURCE_ID:
        raise FomcEventError("selected event is not from the Federal Reserve")
    if event.event_family != "FOMC_STATEMENT":
        raise FomcEventError("selected event is not an FOMC statement")
    if event.state is not MacroReleaseState.SCHEDULED:
        raise FomcEventError("selected FOMC event is not actively scheduled")
    if event.unit != "TENTATIVE_STANDARD_1400_ET":
        raise FomcEventError(
            "selected FOMC event lacks the explicit tentative-time marker"
        )

    # The pre-event snapshot proves that the target was absent before polling.
    # That protects the local arrival time from being misrepresented as a first
    # observation when the item had already appeared in an earlier feed batch.
    if any(item.event_id == event_id for item in baseline_releases):
        raise FomcEventError(
            "target FOMC statement already exists in the baseline feed"
        )
    if not baseline_releases:
        raise FomcEventError("FOMC statement baseline contains no statements")
    if any(
        item.source_id != FOMC_SOURCE_ID
        or item.event_family != "FOMC_STATEMENT"
        or item.state is not MacroReleaseState.RELEASED
        or item.unit != "STATEMENT_METADATA_ONLY"
        for item in baseline_releases
    ):
        raise FomcEventError("FOMC statement baseline contains unsafe rows")

    anchor = event.scheduled_at.astimezone(UTC)
    opens_at = anchor - timedelta(seconds=pre_window_seconds)
    closes_at = anchor + timedelta(seconds=post_window_seconds)
    baseline_received = max(
        datetime.fromisoformat(str(item["system_received_at"])).astimezone(UTC)
        for item in baseline_raw
    )
    if baseline_received >= opens_at:
        raise FomcEventError(
            "FOMC baseline must be captured before the polling window opens"
        )

    return FomcProspectiveWindow(
        event=event,
        opens_at=opens_at,
        closes_at=closes_at,
        schedule_manifest_sha256=_sha256(schedule_batch / "manifest.json"),
        baseline_manifest_sha256=_sha256(
            baseline_feed_batch / "manifest.json"
        ),
        baseline_latest_received_at=baseline_received,
    )


def fomc_statement_status(
    *,
    schedule_batch: Path,
    baseline_feed_batch: Path,
    event_id: str,
    now: datetime | None = None,
    pre_window_seconds: float = 300.0,
    post_window_seconds: float = 900.0,
) -> dict[str, object]:
    """Return a network-free readiness view for one prospective statement."""

    window = prepare_fomc_statement_window(
        schedule_batch=schedule_batch,
        baseline_feed_batch=baseline_feed_batch,
        event_id=event_id,
        pre_window_seconds=pre_window_seconds,
        post_window_seconds=post_window_seconds,
    )
    observed = now or datetime.now(UTC)
    _require_aware(observed, "status clock")
    return {
        "event_id": window.event.event_id,
        "event_family": window.event.event_family,
        "tentative_anchor_at": window.event.scheduled_at.astimezone(UTC).isoformat(),
        "opens_at": window.opens_at.isoformat(),
        "closes_at": window.closes_at.isoformat(),
        "state": window.state_at(observed),
        "time_policy": (
            "TENTATIVE_STANDARD_1400_US_EASTERN_NOT_CONFIRMED_BY_CALENDAR"
        ),
        "baseline_target_absent": True,
        "baseline_latest_received_at": (
            window.baseline_latest_received_at.isoformat()
        ),
        "schedule_manifest_sha256": window.schedule_manifest_sha256,
        "baseline_manifest_sha256": window.baseline_manifest_sha256,
        "network_called": False,
        "statement_text_extracted": False,
        "direction_or_sentiment_inferred": False,
        **_FALSE_FLAGS,
    }


def collect_prospective_fomc_statement(
    *,
    schedule_batch: Path,
    baseline_feed_batch: Path,
    event_id: str,
    collection_id: str,
    output_root: Path = Path("data/raw/events/fomc_prospective_statements"),
    pre_window_seconds: float = 300.0,
    post_window_seconds: float = 900.0,
    poll_interval_seconds: float = 5.0,
    timeout_seconds: float = 30.0,
    transport: Transport | None = None,
    clock: Clock | None = None,
    sleep: Sleep | None = None,
) -> Path:
    """Poll official RSS only inside the exact event's bounded window."""

    _validate_window_parameters(
        pre_window_seconds=pre_window_seconds,
        post_window_seconds=post_window_seconds,
        poll_interval_seconds=poll_interval_seconds,
        timeout_seconds=timeout_seconds,
    )
    target = output_root / collection_id
    if target.exists():
        raise FileExistsError(f"macro release batch already exists: {target}")
    window = prepare_fomc_statement_window(
        schedule_batch=schedule_batch,
        baseline_feed_batch=baseline_feed_batch,
        event_id=event_id,
        pre_window_seconds=pre_window_seconds,
        post_window_seconds=post_window_seconds,
    )
    trusted_clock = clock or (lambda: datetime.now(UTC))
    trusted_sleep = sleep or time.sleep
    started_at = trusted_clock()
    _require_aware(started_at, "collector clock")
    started_at = started_at.astimezone(UTC)

    # Do not wait hours or days in a hidden process and do not touch the RSS
    # endpoint outside the frozen window. The operator must start this command
    # during the short, visible collection period.
    if started_at < window.opens_at:
        raise FomcEventError("FOMC statement polling window has not opened")
    if started_at > window.closes_at:
        raise FomcEventError("FOMC statement polling window has expired")

    adapter = FomcStatementRssAdapter()
    messages: list[RawEventMessage] = []
    network_attempts = 0
    network_failures = 0
    parser_failures = 0
    target_missing_count = 0
    last_error: str | None = None
    selected: MacroRelease | None = None
    selected_quality: dict[str, object] | None = None

    while selected is None:
        before_attempt = trusted_clock()
        _require_aware(before_attempt, "collector clock")
        before_attempt = before_attempt.astimezone(UTC)
        remaining_seconds = (window.closes_at - before_attempt).total_seconds()
        if remaining_seconds <= 0:
            break

        network_attempts += 1
        gateway = FomcMonetaryPolicyRssGateway(
            transport=transport,
            clock=trusted_clock,
            # A request starts inside the window and may not reserve more time
            # than remains in it. A late response is still rejected below.
            timeout_seconds=min(timeout_seconds, remaining_seconds),
        )
        try:
            message = gateway.collect()[0]
        except FomcEventError as error:
            network_failures += 1
            last_error = str(error)
        else:
            messages.append(message)
            processed_at = trusted_clock()
            _require_aware(processed_at, "collector clock")
            try:
                parsed = adapter.parse_with_quality(
                    message,
                    processed_at=processed_at,
                )
            except FomcEventError as error:
                parser_failures += 1
                last_error = str(error)
            else:
                matches = [
                    item
                    for item in parsed.releases
                    if item.event_id == window.event.event_id
                ]
                if not matches:
                    target_missing_count += 1
                    last_error = "exact FOMC statement is not present in RSS"
                elif len(matches) != 1:
                    raise FomcEventError(
                        "official RSS returned duplicate target statements"
                    )
                else:
                    candidate = matches[0]
                    published_at = candidate.source_published_at
                    received_at = candidate.system_received_at.astimezone(UTC)
                    if published_at is None:
                        raise FomcEventError(
                            "target FOMC statement lacks publication time"
                        )
                    if not window.opens_at <= published_at <= window.closes_at:
                        parser_failures += 1
                        last_error = (
                            "target FOMC publication is outside the bounded window"
                        )
                    elif received_at > window.closes_at:
                        last_error = (
                            "target FOMC response arrived after the window closed"
                        )
                    else:
                        selected = candidate
                        selected_quality = parsed.quality_dict()
                        break

        observed_now = trusted_clock()
        _require_aware(observed_now, "collector clock")
        remaining_seconds = (
            window.closes_at - observed_now.astimezone(UTC)
        ).total_seconds()
        if remaining_seconds <= 0:
            break
        trusted_sleep(min(poll_interval_seconds, remaining_seconds))

    if selected is None:
        detail = f": {last_error}" if last_error else ""
        raise FomcEventError(
            "FOMC polling window ended without the exact official statement"
            f"{detail}"
        )

    completed_at = trusted_clock()
    _require_aware(completed_at, "collector clock")
    completed_at = completed_at.astimezone(UTC)
    assert selected_quality is not None
    assert selected.source_published_at is not None
    publication_lag = (
        selected.system_received_at.astimezone(UTC)
        - selected.source_published_at.astimezone(UTC)
    ).total_seconds()
    request = {
        "schema_version": 1,
        "source": "xauusd_prospective_fomc_statement_collection",
        "collection_id": collection_id,
        "canonical_symbol": "XAUUSD",
        "schedule_batch": str(schedule_batch),
        "schedule_manifest_sha256": window.schedule_manifest_sha256,
        "baseline_feed_batch": str(baseline_feed_batch),
        "baseline_manifest_sha256": window.baseline_manifest_sha256,
        "event_id": window.event.event_id,
        "event_family": "FOMC_STATEMENT",
        "source_url": FOMC_MONETARY_POLICY_RSS_URL,
        "tentative_anchor_at": (
            window.event.scheduled_at.astimezone(UTC).isoformat()
        ),
        "opens_at": window.opens_at.isoformat(),
        "closes_at": window.closes_at.isoformat(),
        "time_policy": (
            "TENTATIVE_STANDARD_1400_US_EASTERN_NOT_CONFIRMED_BY_CALENDAR"
        ),
        "arrival_claim": (
            "LOCAL_FIRST_OBSERVATION_WITHIN_BOUNDED_WINDOW_"
            "NOT_PROVIDER_FIRST_APPEARANCE_GUARANTEE"
        ),
        "collection_started_at": started_at.isoformat(),
        "collection_completed_at": completed_at.isoformat(),
        "poll_interval_seconds": poll_interval_seconds,
        "http_timeout_seconds": timeout_seconds,
        "payload_retention": "METADATA_ONLY",
        "arrival_timestamp_owner": "LOCAL_COLLECTOR_CLOCK",
        "paid_api_used": False,
        "credentials_used": False,
        "real_provider_connected": True,
        "statement_text_extracted": False,
        "direction_or_sentiment_inferred": False,
        **_FALSE_FLAGS,
    }
    collector_quality = {
        "schedule_event": {
            "event_id": window.event.event_id,
            "event_family": window.event.event_family,
            "state": window.event.state.value,
            "tentative_anchor_at": (
                window.event.scheduled_at.astimezone(UTC).isoformat()
            ),
        },
        "window": {
            "opens_at": window.opens_at.isoformat(),
            "closes_at": window.closes_at.isoformat(),
            "pre_window_seconds": pre_window_seconds,
            "post_window_seconds": post_window_seconds,
        },
        "schedule_manifest_sha256": window.schedule_manifest_sha256,
        "baseline_manifest_sha256": window.baseline_manifest_sha256,
        "baseline_target_absent": True,
        "baseline_latest_received_at": (
            window.baseline_latest_received_at.isoformat()
        ),
        "network_attempt_count": network_attempts,
        "http_response_count": len(messages),
        "network_failure_count": network_failures,
        "parser_failure_count": parser_failures,
        "target_missing_count": target_missing_count,
        "successful_attempt_number": network_attempts,
        "target_source_published_at": selected.source_published_at.isoformat(),
        "target_system_received_at": (
            selected.system_received_at.astimezone(UTC).isoformat()
        ),
        "publication_to_local_arrival_seconds": publication_lag,
        "rss_parser": selected_quality,
        "statement_text_extracted": False,
        "direction_or_sentiment_inferred": False,
        "market_outcomes_opened": False,
    }
    return write_macro_release_batch(
        output_root=output_root,
        collection_id=collection_id,
        request=request,
        messages=messages,
        releases=(selected,),
        collector_quality=collector_quality,
    )


def _require_real_batch(manifest: dict[str, object], name: str) -> None:
    if manifest.get("real_provider_connected") is not True:
        raise FomcEventError(f"{name} must be a real-provider batch")


def _validate_window_parameters(
    *,
    pre_window_seconds: float,
    post_window_seconds: float,
    poll_interval_seconds: float,
    timeout_seconds: float,
) -> None:
    if not 0 < pre_window_seconds <= _MAX_PRE_WINDOW_SECONDS:
        raise ValueError("FOMC pre-window must be between 0 and 900 seconds")
    if not 0 < post_window_seconds <= _MAX_POST_WINDOW_SECONDS:
        raise ValueError("FOMC post-window must be between 0 and 1800 seconds")
    if not 0 < poll_interval_seconds <= 60.0:
        raise ValueError("FOMC poll interval must be between 0 and 60 seconds")
    if timeout_seconds <= 0:
        raise ValueError("FOMC HTTP timeout must be positive")


def _require_aware(value: datetime, name: str) -> None:
    if value.tzinfo is None or value.utcoffset() is None:
        raise FomcEventError(f"{name} must be timezone-aware")


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _add_common_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--schedule-batch", type=Path, required=True)
    parser.add_argument("--baseline-feed-batch", type=Path, required=True)
    parser.add_argument("--event-id", required=True)
    parser.add_argument("--pre-window-seconds", type=float, default=300.0)
    parser.add_argument("--post-window-seconds", type=float, default=900.0)


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)
    status_parser = subparsers.add_parser(
        "status",
        help="Verify readiness and show the window without network access.",
    )
    _add_common_arguments(status_parser)
    collect_parser = subparsers.add_parser(
        "collect",
        help="Poll official RSS only inside the exact bounded window.",
    )
    _add_common_arguments(collect_parser)
    collect_parser.add_argument("--collection-id", required=True)
    collect_parser.add_argument(
        "--output-root",
        type=Path,
        default=Path("data/raw/events/fomc_prospective_statements"),
    )
    collect_parser.add_argument(
        "--poll-interval-seconds",
        type=float,
        default=5.0,
    )
    collect_parser.add_argument("--timeout-seconds", type=float, default=30.0)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        if args.command == "status":
            status = fomc_statement_status(
                schedule_batch=args.schedule_batch,
                baseline_feed_batch=args.baseline_feed_batch,
                event_id=args.event_id,
                pre_window_seconds=args.pre_window_seconds,
                post_window_seconds=args.post_window_seconds,
            )
            print(
                f"event_id={status['event_id']} state={status['state']} "
                f"tentative_anchor_utc={status['tentative_anchor_at']}"
            )
            print(
                f"opens_utc={status['opens_at']} "
                f"closes_utc={status['closes_at']}"
            )
            print(
                "baseline_target_absent=True network_called=False "
                "statement_text=False direction=False sentiment=False"
            )
            print(
                "outcomes=False holdout=False training=False pnl=False "
                "orders=False"
            )
            return 0

        manifest_path = collect_prospective_fomc_statement(
            schedule_batch=args.schedule_batch,
            baseline_feed_batch=args.baseline_feed_batch,
            event_id=args.event_id,
            collection_id=args.collection_id,
            output_root=args.output_root,
            pre_window_seconds=args.pre_window_seconds,
            post_window_seconds=args.post_window_seconds,
            poll_interval_seconds=args.poll_interval_seconds,
            timeout_seconds=args.timeout_seconds,
        )
        report = json.loads(
            (manifest_path.parent / "quality_report.json").read_text(
                encoding="utf-8"
            )
        )
    except (
        FileExistsError,
        FomcEventError,
        KeyError,
        OSError,
        ValueError,
    ) as error:
        print(
            f"prospective FOMC statement collection failed safely: {error}",
            file=sys.stderr,
        )
        return 1

    quality = report["collector_quality"]
    print(
        f"event_id={quality['schedule_event']['event_id']} "
        f"attempts={quality['network_attempt_count']} "
        f"missing_retries={quality['target_missing_count']} "
        f"parser_retries={quality['parser_failure_count']}"
    )
    print(
        f"provider_published={quality['target_source_published_at']} "
        f"local_arrival={quality['target_system_received_at']} "
        f"lag_seconds={quality['publication_to_local_arrival_seconds']}"
    )
    print(
        "real_provider=True payload_stored=False statement_text=False "
        "direction=False sentiment=False outcomes=False training=False "
        "pnl=False orders=False"
    )
    print(f"wrote prospective FOMC statement batch {manifest_path.parent}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

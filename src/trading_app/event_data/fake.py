"""Fake event gateway and adapter for chronology-safe local tests."""

from __future__ import annotations

import json
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from trading_app.event_data.schemas import (
    MacroRelease,
    MacroReleaseState,
    PayloadRetention,
    RawEventMessage,
)


@dataclass(frozen=True, slots=True)
class FakeProviderPayload:
    """One fake provider response before the gateway stamps its arrival."""

    source_message_id: str
    source_url: str
    values: Mapping[str, Any]


class FakeEventGateway:
    """Read-only gateway that applies its clock before returning payloads."""

    def __init__(
        self,
        *,
        payloads: Sequence[FakeProviderPayload],
        clock: Callable[[], datetime],
        retention: PayloadRetention = PayloadRetention.FULL_PAYLOAD_ALLOWED,
    ) -> None:
        self._payloads = tuple(payloads)
        self._clock = clock
        self._retention = retention

    def collect(self) -> tuple[RawEventMessage, ...]:
        messages = []
        for payload in self._payloads:
            # Arrival is trusted only from the collector clock; a provider
            # payload cannot choose or overwrite system_received_at.
            received_at = self._clock()
            encoded = json.dumps(
                dict(payload.values),
                sort_keys=True,
                separators=(",", ":"),
                allow_nan=False,
            ).encode("utf-8")
            messages.append(
                RawEventMessage(
                    provider="SYNTHETIC_OFFICIAL_PROVIDER",
                    source_id="FAKE_OFFICIAL",
                    source_message_id=payload.source_message_id,
                    source_url=payload.source_url,
                    content_type="application/json",
                    payload=encoded,
                    system_received_at=received_at,
                    retention=self._retention,
                )
            )
        return tuple(messages)


class FakeMacroReleaseAdapter:
    """Normalize fake JSON while enforcing the production time contract."""

    def parse(
        self,
        message: RawEventMessage,
        *,
        processed_at: datetime,
    ) -> MacroRelease:
        values = json.loads(message.payload.decode("utf-8"))

        def optional_time(name: str) -> datetime | None:
            value = values.get(name)
            return datetime.fromisoformat(str(value)) if value is not None else None

        def optional_float(name: str) -> float | None:
            value = values.get(name)
            return float(value) if value is not None else None

        # The envelope supplies source identity, payload hash, and receive time.
        # Payload fields with those names are intentionally ignored.
        return MacroRelease(
            event_id=str(values["event_id"]),
            provider=message.provider,
            source_id=message.source_id,
            source_message_id=message.source_message_id,
            event_name=str(values["event_name"]),
            event_family=str(values["event_family"]),
            country=str(values["country"]),
            unit=str(values["unit"]),
            period=str(values["period"]),
            state=MacroReleaseState(str(values["state"])),
            scheduled_at=datetime.fromisoformat(str(values["scheduled_at"])),
            schedule_observed_at=message.system_received_at,
            source_published_at=optional_time("source_published_at"),
            system_received_at=message.system_received_at,
            processed_at=processed_at,
            actual_first_release=optional_float("actual_first_release"),
            consensus_as_known=optional_float("consensus_as_known"),
            consensus_provider=(
                str(values["consensus_provider"])
                if values.get("consensus_provider") is not None
                else None
            ),
            consensus_observed_at=optional_time("consensus_observed_at"),
            previous_as_known=optional_float("previous_as_known"),
            revised_previous=optional_float("revised_previous"),
            official_change_from_previous=optional_float(
                "official_change_from_previous"
            ),
            consensus_surprise_normalized=optional_float(
                "consensus_surprise_normalized"
            ),
            source_url=message.source_url,
            source_payload_sha256=message.payload_sha256,
            revision_id=str(values["revision_id"]),
        )

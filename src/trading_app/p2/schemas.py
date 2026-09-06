"""Transport-neutral observations; messages are evidence, not trade instructions."""

from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum


class CaptureMode(StrEnum):
    LIVE = "LIVE_CAPTURE"
    BACKFILL = "HISTORICAL_BACKFILL"


class MessageEventKind(StrEnum):
    NEW = "NEW"
    EDIT = "EDIT"
    DELETE = "DELETE"
    REDACT = "REDACT"


@dataclass(frozen=True, slots=True)
class MessageObservation:
    """One received observation, including edits or deletion tombstones.

    observed_at is the actual local receipt time, including for a backfill.
    It must never be backdated to published_at. Delete notices may lack the
    original publication time. Adapter-native IDs require a transport namespace
    because different Telegram clients can represent message IDs differently.
    """

    transport: str
    chat_id: int
    message_id: int
    kind: MessageEventKind
    capture_mode: CaptureMode
    observed_at: datetime
    published_at: datetime | None = None
    edited_at: datetime | None = None
    reply_to_message_id: int | None = None
    text: str | None = field(default=None, repr=False)
    caption: str | None = field(default=None, repr=False)
    delivery_context: str = "TIMELINESS_UNVERIFIED"
    media_kind: str | None = None
    adapter_version: str = "scaffold-1"
    reply_to_chat_id: int | None = None
    grouped_id: int | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.transport, str) or not self.transport.strip():
            raise ValueError("transport must be a nonempty namespace")
        for name in ("chat_id", "message_id", "reply_to_message_id"):
            value = getattr(self, name)
            if name == "reply_to_message_id" and value is None:
                continue
            if type(value) is not int or value == 0 or (name != "chat_id" and value < 0):
                raise ValueError(f"invalid {name}")
        if not isinstance(self.kind, MessageEventKind):
            raise ValueError("kind must be a MessageEventKind")
        if not isinstance(self.capture_mode, CaptureMode):
            raise ValueError("capture_mode must be a CaptureMode")
        for name in ("observed_at", "published_at", "edited_at"):
            value = getattr(self, name)
            if value is None and name != "observed_at":
                continue
            if not isinstance(value, datetime) or value.utcoffset() is None:
                raise ValueError(f"{name} must be timezone-aware")
        for name in ("text", "caption"):
            value = getattr(self, name)
            if value is not None and not isinstance(value, str):
                raise ValueError(f"{name} must be text or None")
        if self.delivery_context not in ("TIMELINESS_UNVERIFIED", "HISTORY_RETRIEVAL"):
            raise ValueError("invalid delivery_context")
        for name in ("media_kind", "adapter_version"):
            if getattr(self, name) is not None and not isinstance(getattr(self, name), str):
                raise ValueError(f"invalid {name}")
        for name in ("reply_to_chat_id", "grouped_id"):
            value = getattr(self, name)
            if value is not None and (type(value) is not int or value == 0):
                raise ValueError(f"invalid {name}")

    @property
    def message_key(self) -> tuple[str, int, int]:
        """Message identity, not a revision/event deduplication key.

        NEW/EDIT/DELETE for one message share this identity. A future journal
        must preserve each revision rather than dropping edits as duplicates.
        """
        return self.transport, self.chat_id, self.message_id

"""Run the offline P2 scaffold example without loading .env or external clients."""

import json
from datetime import UTC, datetime

from trading_app.p2.collection import read_allowed_batch
from trading_app.p2.schemas import CaptureMode, MessageEventKind, MessageObservation
from trading_app.p2.telegram_gateway.fake import FakeTelegramSource


def run_selftest() -> dict[str, object]:
    """Exercise allowlisting and revision preservation using synthetic messages."""
    now = datetime(2026, 9, 6, 12, tzinfo=UTC)
    events = tuple(
        MessageObservation(
            transport="synthetic", chat_id=chat, message_id=1, kind=kind,
            capture_mode=CaptureMode.LIVE, observed_at=now,
        )
        for chat, kind in (
            (-1001, MessageEventKind.NEW),
            (-1002, MessageEventKind.NEW),
            (-1001, MessageEventKind.EDIT),
            (-1001, MessageEventKind.DELETE),
        )
    )
    source = FakeTelegramSource(events)
    accepted = read_allowed_batch(source, allowed_chat_ids=frozenset({-1001}))
    expected = (MessageEventKind.NEW, MessageEventKind.EDIT, MessageEventKind.DELETE)
    if tuple(event.kind for event in accepted) != expected or source.poll():
        raise RuntimeError("P2 scaffold selftest failed")
    return {
        "status": "P2_SCAFFOLD_OK", "synthetic_events": len(events),
        "allowed_events": len(accepted), "filtered_events": len(events) - len(accepted),
        "telegram_connected": False, "mt5_connected": False,
        "orders_enabled": False, "ml_training_performed": False,
    }


def main() -> int:
    print(json.dumps(run_selftest(), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

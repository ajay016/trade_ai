"""Offline collection boundary; durable recording is the next implementation."""

from trading_app.p2.schemas import MessageObservation
from trading_app.p2.telegram_gateway.interface import TelegramObservationSource


def read_allowed_batch(
    source: TelegramObservationSource, *, allowed_chat_ids: frozenset[int]
) -> tuple[MessageObservation, ...]:
    """Filter before application persistence, without reordering or deduplicating.

    Telegram clients may internally cache other chats. This application filter
    is not a promise that the underlying client's session database is allowlisted.
    """
    if not allowed_chat_ids or any(type(item) is not int or item == 0 for item in allowed_chat_ids):
        raise ValueError("allowed_chat_ids must contain explicit nonzero integer chat IDs")
    return tuple(event for event in source.poll() if event.chat_id in allowed_chat_ids)

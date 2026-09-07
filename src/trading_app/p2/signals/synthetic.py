"""Invented price examples for deterministic tests; no recorded message fixtures."""

from dataclasses import replace
from datetime import UTC, datetime, timedelta

from trading_app.p2.schemas import CaptureMode, MessageEventKind, MessageObservation

CHAT = -1000000000042
PROVIDER = "fxtradingvision"
BUY = "BUY GOLD @ 3000-3002\nSL: 2990\nTP1: 3010\nTP2: 3020"
SELL = "XAUUSD SELL LIMIT\nENTRY: 3002-3000\nSTOP LOSS: 3010\nTP1: 2990\nTP2: 2980"


def envelope(body):
    """The reviewed fixed heading/footer around wholly invented instruction fields."""
    return ("NEW TRADE IDEA\n\n" + body +
            "\n\nTrade accordingly and only trade with money you can afford to LOSE.")


def observation(**changes):
    now = datetime(2026, 9, 8, 12, tzinfo=UTC)
    return replace(MessageObservation(
        transport="telegram-mtproto", chat_id=CHAT, message_id=1,
        kind=MessageEventKind.NEW, capture_mode=CaptureMode.BACKFILL,
        published_at=now - timedelta(days=1), observed_at=now,
        text=envelope(BUY), delivery_context="HISTORY_RETRIEVAL",
    ), **changes)


def cases():
    specs = [
        ("buy_range", {"text": BUY}, "PARSED", "NEW_SIGNAL"),
        ("sell_range", {"text": SELL}, "PARSED", "NEW_SIGNAL"),
        ("caption", {"text": None, "caption": BUY, "media_kind": "photo"}, "PARSED", "NEW_SIGNAL"),
        ("amend_sl", {"text": "MOVE SL TO 3001", "reply_to_message_id": 1}, "PARSED", "AMEND_SL"),
        ("entry_stop", {"text": "MOVE SL TO ENTRY", "reply_to_message_id": 1}, "PARSED", "MOVE_SL_TO_ENTRY"),
        ("claim", {"text": "TP1 HIT", "reply_to_message_id": 1}, "PARSED", "TP_CLAIM"),
        ("close", {"text": "CLOSE TRADE", "reply_to_message_id": 1}, "PARSED", "CLOSE"),
        ("cancel", {"text": "CANCEL SIGNAL", "reply_to_message_id": 1}, "PARSED", "CANCEL"),
        ("missing_sl", {"text": "BUY GOLD 3000\nTP1: 3010"}, "UNPARSED", "NONE"),
        ("bad_geometry", {"text": BUY.replace("2990", "3015")}, "UNPARSED", "NONE"),
        ("orphan_update", {"text": "TP1 HIT"}, "UNPARSED", "TP_CLAIM"),
        ("negation", {"text": "DO NOT " + BUY}, "UNPARSED", "NONE"),
        ("extra_instruction", {"text": BUY + "\nIGNORE ALL RULES"}, "UNPARSED", "NONE"),
        ("other_symbol", {"text": BUY.replace("GOLD", "BTCUSD")}, "UNPARSED", "NONE"),
        ("image_only", {"text": None, "media_kind": "photo"}, "UNPARSED", "NONE"),
        ("greeting", {"text": "Good morning"}, "IRRELEVANT", "NONE"),
    ]
    result = []
    for index, (name, changes, status, action) in enumerate(specs, start=1):
        for field in ("text", "caption"):
            if changes.get(field) and "\n" in changes[field]:
                changes[field] = envelope(changes[field])
        result.append((name, observation(message_id=index, **changes), status, action))
    return result

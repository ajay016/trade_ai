"""Local routing and source checks for the read-only channel interpreter."""
from dataclasses import asdict, replace
from datetime import UTC, date, datetime, time, timedelta
import re
import unicodedata

from trading_app.p2.schemas import CaptureMode, MessageEventKind, MessageObservation
from .parser import PROFILES, parse_observation
from .reviewed_language import entry_exit_parts
from .workflow import Intent, Operation, digest, understand


def observation(payload, chat_id):
    def stamp(name):
        return datetime.fromisoformat(payload[name]) if payload.get(name) else None

    return MessageObservation(
        transport="telegram-mtproto", chat_id=chat_id, message_id=payload["message_id"],
        kind=MessageEventKind(payload["kind"].upper()), capture_mode=CaptureMode(payload["capture_mode"]),
        published_at=stamp("published_at"), observed_at=stamp("observed_at"), edited_at=stamp("edited_at"),
        text=payload["text"], reply_to_message_id=payload["reply_to"], reply_to_chat_id=payload["reply_to_chat_id"],
    )


PRIVATE = re.compile(r"\b(?:password|api[ _-]?key|seed phrase|sk-[a-z0-9_-]{16,})\b", re.I)
CONTACT = re.compile(r"(?:https?://|www\.)\S+|\b\S+@\S+\.\S+", re.I)


def gold_weekend_closed(stamp):
    """Regular Exness XAUUSD session, including weekends when US DST changes."""
    utc = stamp.astimezone(UTC)
    # Both US clock changes occur inside the closed interval. The Sunday
    # reopening uses the new offset, even on Windows workers without tzdata.
    march, november = date(utc.year, 3, 1), date(utc.year, 11, 1)
    summer_start = march + timedelta(days=7 + (6 - march.weekday()) % 7)
    summer_end = november + timedelta(days=(6 - november.weekday()) % 7)
    summer = summer_start <= utc.date() < summer_end
    day = utc.weekday()
    return (day == 5 or (day == 4 and utc.time() >= time(20 if summer else 21, 58))
            or (day == 6 and utc.time() < time(22 if summer else 23, 5)))


def model_text(text):
    return CONTACT.sub("[redacted]", text)


def route(event, provider, *, now=None):
    if provider not in PROFILES or event.capture_mode != CaptureMode.LIVE or event.kind not in (
            MessageEventKind.NEW, MessageEventKind.EDIT):
        return "ineligible_source"
    body = event.text or ""
    if not body.strip() or len(body) > 16000:
        return "ineligible_text"
    parsed = parse_observation(event, provider, digest(asdict(event)))
    intent = understand(event, provider)
    if parsed.status == "PARSED" or intent.status != "UNSUPPORTED":
        return "local_parser"
    if PRIVATE.search(body) or event.reply_to_chat_id not in (None, event.chat_id):
        return "ineligible_text"
    revision_at = event.edited_at or event.published_at or event.observed_at
    if gold_weekend_closed(revision_at) or (now is not None and gold_weekend_closed(now)):
        return "gold_weekend_closed"
    return "candidate"


_SIDE_EXIT = (r"(?:square|flatten|unwind|exit|close out|get out of) "
              r"(?:all |those |the )?(?:gold |xauusd )?(longs|shorts|buys|sells)")


def _close_side(noun):
    return Operation("CLOSE", scope="SIDE", side="BUY" if noun in {"buys", "longs"} else "SELL")


def reviewed_action(text):
    """The fallback admits only complete, independently verifiable management clauses."""
    clause = text.strip().rstrip(".!").strip().lower()
    # A reason can qualify an already imperative close. Require the entire
    # reason to match, preserving conditional wording and side restrictions.
    basket = re.fullmatch(r"(?:move|shift|adjust|slide|set|change) (?:all|every) (?:the |our )?"
                          r"(?:gold|xauusd) (?:atoplosses|stop[- ]?loss(?:es)?|stops?|sls?) "
                          r"(?:back )?(?:to|at) (entry|breakeven|[0-9]{1,8}(?:\.[0-9]{1,4})?)", clause)
    if basket:
        if basket[1] in {"entry", "breakeven"}:
            return Operation("MOVE_SL_TO_ENTRY", scope="BASKET")
        if float(basket[1]) > 0:
            return Operation("AMEND_SL", scope="BASKET", price=basket[1])
    close = re.fullmatch(r"(close now|exit now|flatten this group|exit this trade)"
                         r"(?:[.!]?\s+|[,;]\s*)(?:i\s+)?(?:don['’]t|do not) "
                         r"(?:wanna|want to) risk(?: it)?", clause)
    if close:
        return Operation("CLOSE")
    side_close = re.fullmatch(_SIDE_EXIT + r"(?: here| now)?(?: with small loss)?", clause)
    if side_close:
        return _close_side(side_close[1])
    if re.fullmatch(r"(?:flatten|exit|square) (?:this|the) (?:trade|position|group)(?: here| now)?", clause):
        return Operation("CLOSE")
    wick_stop = re.fullmatch(r"move (?:your )?(?:gold )?(?:stop[- ]?loss|sl) to "
                             r"([0-9]{1,8}(?:\.[0-9]{1,4})?),? for (?:the |any )?"
                             r"(?:liquidity |spread |candle )?wicks?", clause)
    if wick_stop and float(wick_stop[1]) > 0:
        return Operation("AMEND_SL", price=wick_stop[1])
    stop = re.fullmatch(r"(?:slide|shift|tighten|bring|adjust) (?:the |our |your )?"
                        r"(?:stop|stop[- ]?loss|sl) (?:back )?to "
                        r"(entry|breakeven|[0-9]{1,8}(?:\.[0-9]{1,4})?)", clause)
    if stop:
        if stop[1] in {"entry", "breakeven"}:
            return Operation("MOVE_SL_TO_ENTRY")
        if float(stop[1]) > 0:
            return Operation("AMEND_SL", price=stop[1])
    return None


def _expected(op, evidence, *, condition=None):
    return dict(action={"CLOSE":"close", "AMEND_SL":"move_sl", "MOVE_SL_TO_ENTRY":"move_sl_to_entry", "HOLD":"hold"}[op.action],
                    side=op.side.lower() if op.side else "unspecified", scope="all_gold" if op.scope == "BASKET" else "all_on_side" if op.side else "trade_group",
                    allocation="all_open", price=op.price, condition=condition, evidence=evidence)


def reviewed_entry_exit(text):
    """Require a complete side instruction and preserve the original qualifier."""
    if len(text) > 8192 or 'entry' not in text.lower():
        return None
    if any(unicodedata.category(c).startswith('C') and c not in '\r\n\t' for c in text):
        return None
    lines = [line.strip().upper().replace('’', "'").rstrip('.!') for line in text.splitlines() if line.strip()]
    parts = entry_exit_parts(lines)
    if not parts:
        return None
    command, condition = parts
    # Explicit gold exits normally take the local route. Other already-reviewed
    # side verbs still require a fresh model proposal and the shorter deadline.
    clause = command.lower()
    side = (re.fullmatch(r'close (?:all )?gold (buys|sells)(?: also)?', clause)
            or re.fullmatch(_SIDE_EXIT, clause))
    match = re.search(r'\b(?:at|around) entry\b', text, re.I)
    if not side or not match or match[0].upper() != condition:
        return None
    return replace(_close_side(side[1]), condition='ENTRY_AT_OR_BETTER'), match[0]


def agreed_intent(text, proposal):
    """Independently account for every line, including non-order context.

    Model evidence can quote a clause. It cannot choose which surrounding
    lines to omit. Admit only a single reviewed instruction or a protective
    stop paired with a compatible hold on the same trade group.
    """
    conditional = reviewed_entry_exit(text)
    if conditional:
        op, condition = conditional
        expected = _expected(op, text.strip(), condition=condition)
        if proposal == {"outcome": "proposal", "actions": [expected]}:
            return Intent("INTERPRETED", (op,), reason="FALLBACK_VERIFIED", evidence=(text,))
        return None
    op = reviewed_action(text)
    if op and proposal == {"outcome":"proposal", "actions":[_expected(op, text.strip())]}:
        return Intent("INTERPRETED", (op,), reason="FALLBACK_VERIFIED", evidence=(text,))
    lines = tuple(x.strip() for x in text.splitlines() if x.strip())
    if not 2 <= len(lines) <= 3:
        return None
    index = int(bool(re.fullmatch(r"running \+ ?[0-9]+ pips? profit[.!]*", lines[0], re.I)))
    op = reviewed_action(lines[index])
    if not op or op.action != "MOVE_SL_TO_ENTRY" or op.scope != "CONTEXT":
        return None
    rest = lines[index+1:]
    if rest and (len(rest) != 1 or not re.fullmatch(r"ride it out risk[- ]free[.!]*", rest[0], re.I)):
        return None
    ops = (replace(op, evidence_line=index),)
    if proposal not in ({"outcome":"proposal", "actions":[_expected(op, quote)]}
                        for quote in (text.strip(), lines[index])):
        hold = Operation("HOLD", evidence_line=index+1)
        if not rest or proposal != {"outcome":"proposal", "actions":[
                _expected(op, lines[index]), _expected(hold, rest[0])]}:
            return None
        ops += (hold,)
    return Intent("INTERPRETED", ops, reason="FALLBACK_VERIFIED", evidence=lines)

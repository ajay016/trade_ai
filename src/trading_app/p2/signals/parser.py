"""Strict explicit-field grammar. Never execute text or guess missing instructions.

The provider envelope is explicitly reviewed; tests use invented price examples.
PARSED means syntactically understood, not timely, linked, broker-valid or tradable.
"""

import re
import unicodedata
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from decimal import Decimal

from trading_app.p2.schemas import MessageEventKind, MessageObservation
from trading_app.p2.signals.updates import provider_update

PARSER_VERSION = "gold-explicit-1.4.6"
PROFILES = {"fxtradingvision": "gold-explicit-v1",
            "fxtradingvision_vip": "gold-explicit-vip-v1"}
SIGNAL_HEADING = "NEW TRADE IDEA"
SIGNAL_FOOTER = "TRADE ACCORDINGLY AND ONLY TRADE WITH MONEY YOU CAN AFFORD TO LOSE."
SIGNAL_FOOTERS = {SIGNAL_FOOTER, SIGNAL_FOOTER[:-1]}
NUMBER = r"[0-9]{1,8}(?:\.[0-9]{1,4})?"
RANGE = rf"({NUMBER})(?:\s*-\s*({NUMBER}))?"
SYMBOL = r"#?(?:GOLD|XAUUSD|XAU/USD)\b"
DECORATIONS = "📈📉🚀✅🔴🟢🟡💰💵🎯👉📌⚠️🔥✳️⭐💎📊🔔 "


@dataclass(frozen=True)
class ParseResult:
    source_revision: str
    source_key: str
    provider_id: str
    status: str
    reason: str
    action: str = "NONE"
    symbol: str | None = None
    side: str | None = None
    entry_kind: str | None = None
    entry_low: str | None = None
    entry_high: str | None = None
    stop_loss: str | None = None
    targets: tuple[tuple[int, str], ...] = ()
    expires_at: str | None = None
    expired_at_receipt: bool | None = None
    claimed_tp: int | None = None
    operations: tuple[tuple[str, str | None], ...] = ()
    reply_target_key: str | None = None
    link_status: str = "NOT_APPLICABLE"
    parser_version: str = PARSER_VERSION
    provider_size_instruction: str | None = None
    execution_eligible: bool = False

    def to_dict(self):
        # JSON-native arrays make replays compare equal without duplicate writes.
        result = asdict(self)
        result["targets"] = [list(target) for target in self.targets]
        result["operations"] = [list(operation) for operation in self.operations]
        return result


def _price(value):
    number = Decimal(value)
    if number <= 0:
        raise ValueError("NONPOSITIVE_PRICE")
    return number


def parse_observation(event: MessageObservation, provider_id: str, source_revision: str):
    """Parse one whole revision; replies are references, never inferred mutations."""
    if not re.fullmatch(r"[a-f0-9]{64}", source_revision):
        raise ValueError("P2_PARSE_SOURCE_REVISION_INVALID")
    key = f"{event.transport}:{event.chat_id}:{event.message_id}"
    reply = None
    if event.reply_to_message_id is not None:
        chat = event.reply_to_chat_id if event.reply_to_chat_id is not None else event.chat_id
        reply = f"{event.transport}:{chat}:{event.reply_to_message_id}"

    def result(status, reason, **fields):
        return ParseResult(source_revision, key, provider_id, status, reason,
                           reply_target_key=reply, **fields)

    if provider_id not in PROFILES:
        return result("UNPARSED", "UNSUPPORTED_PROVIDER")
    if event.kind in (MessageEventKind.DELETE, MessageEventKind.REDACT):
        return result("UNPARSED", "SOURCE_REMOVED")
    if event.text and event.caption:
        return result("UNPARSED", "MULTIPLE_TEXT_SOURCES")
    text = event.text or event.caption or ""
    if len(text) > 8192:
        return result("UNPARSED", "TEXT_LIMIT")
    if not text.strip():
        return result("UNPARSED" if event.media_kind else "IRRELEVANT",
                      "UNSUPPORTED_MEDIA" if event.media_kind else "EMPTY_TEXT")
    from trading_app.p2.signals.compound import parts
    compound=parts(event,provider_id)
    if compound:
        from dataclasses import replace
        parsed=parse_observation(compound[1],provider_id,source_revision)
        if parsed.status=='PARSED' and parsed.action=='NEW_SIGNAL':
            return replace(parsed,reason='EXPLICIT_CLOSE_THEN_ENTRY')
    # Normalize typography only. Negations, explanatory prose and extra numbers
    # remain visible to full-line matching and therefore cannot become orders.
    text = unicodedata.normalize("NFKC", text).upper().replace("–", "-").replace("—", "-")
    if any(unicodedata.category(c).startswith("C") and c not in "\n\r\t" for c in text):
        return result("UNPARSED", "UNSUPPORTED_CONTROL_CHARACTER")
    lines = [re.sub(r"[ \t]+", " ", line.strip(DECORATIONS + "\r\t"))
             for line in text.splitlines()]
    lines = [line for line in lines if line]
    from trading_app.p2.signals.reviewed_language import size_note
    lines = [size_note(line) for line in lines]
    if len(lines) > 32:
        return result("UNPARSED", "LINE_LIMIT")
    if not lines:
        return result("IRRELEVANT", "EMPTY_TEXT")

    # A replacement is an instruction about existing pending orders, never a
    # free-standing new entry. Preserve that distinction through execution.
    replacement = re.fullmatch(r"CHANGE (BUY|SELL) LIMIT TO THIS[.:]?", lines[0])
    if replacement:
        from dataclasses import replace
        body = replace(event, text="\n".join(lines[1:]), caption=None)
        parsed = parse_observation(body, provider_id, source_revision)
        if (parsed.status != 'PARSED' or parsed.action != 'NEW_SIGNAL'
                or parsed.entry_kind != 'LIMIT' or parsed.side != replacement[1]):
            return result('UNPARSED', 'INVALID_PENDING_REPLACEMENT_CONTRACT')
        return replace(parsed, action='REPLACE_PENDING', reason='EXPLICIT_PENDING_REPLACEMENT')

    limit_cancel = re.fullmatch(r'CLOSE (BUY|SELL) LIMIT[.!]?', '\n'.join(lines))
    if limit_cancel:
        return result('PARSED', 'EXPLICIT_LIMIT_CANCEL', action='CANCEL', side=limit_cancel[1],
                      entry_kind='LIMIT', link_status='REFERENCE_ONLY_UNRESOLVED' if reply else 'UNIQUE_PENDING_REQUIRED')
    fields = provider_update(lines, NUMBER)
    if fields is not None:
        reason = fields.pop("reason_override", None)
        if fields.get("stop_loss") is not None and Decimal(fields["stop_loss"]) <= 0:
            reason = "NONPOSITIVE_PRICE"
        if reason or reply is None:
            return result("UNPARSED", reason or "MISSING_REPLY_TARGET", **fields)
        return result("PARSED", "EXPLICIT_UPDATE_REFERENCE_ONLY",
                      link_status="REFERENCE_ONLY_UNRESOLVED", **fields)

    # Updates require an explicit native reply. There is no 'most recent signal'
    # fallback: that could attach a late update to the wrong trade or provider.
    if len(lines) == 1:
        line = lines[0]
        fields = None
        if re.fullmatch(r"(?:MOVE|SET) (?:SL|STOP LOSS) (?:TO )?(?:ENTRY|BE|BREAKEVEN)", line):
            fields = {"action": "MOVE_SL_TO_ENTRY"}
        elif match := re.fullmatch(rf"(?:MOVE|SET|UPDATE) (?:SL|STOP LOSS)(?: TO|:)? ({NUMBER})", line):
            if Decimal(match[1]) <= 0:
                return result("UNPARSED", "NONPOSITIVE_PRICE")
            fields = {"action": "AMEND_SL", "stop_loss": str(Decimal(match[1]))}
        elif match := re.fullmatch(r"(?:TP|TARGET) ?([1-6]) (?:HIT|REACHED)", line):
            fields = {"action": "TP_CLAIM", "claimed_tp": int(match[1])}
        elif re.fullmatch(r"CLOSE(?: (?:TRADE|POSITION))?", line):
            fields = {"action": "CLOSE"}
        elif re.fullmatch(r"CANCEL(?: (?:SIGNAL|TRADE|ORDER))?", line):
            fields = {"action": "CANCEL"}
        if fields is not None:
            if reply is None:
                return result("UNPARSED", "MISSING_REPLY_TARGET", action=fields["action"])
            return result("PARSED", "EXPLICIT_UPDATE_REFERENCE_ONLY",
                          link_status="REFERENCE_ONLY_UNRESOLVED", **fields)

    # Match the complete reviewed provider envelope. Never search for a trade
    # line inside arbitrary commentary or discard unknown prefixes/suffixes.
    if lines[0] != SIGNAL_HEADING:
        cue = re.search(r"\b(?:BUY|SELL|GOLD|XAUUSD|SL|TP\d*|TARGET|STOP|CLOSE|CANCEL|ENTRY)\b", text)
        return result("UNPARSED" if cue else "IRRELEVANT",
                      "MISSING_SIGNAL_ENVELOPE" if cue else "NO_SUPPORTED_INSTRUCTION")
    size_instruction = None
    # Recorded instruction; only the account's explicit opt-in can change lots.
    # Do not discard arbitrary trailing text or accept a second sizing directive.
    vip = PROFILES[provider_id] == "gold-explicit-vip-v1"
    size_suffixes = {"DOUBLE LOTSIZE", "DOUBLE LOT", "USE DOUBLE LOTSIZE"} if vip else {"DOUBLE LOTSIZE"}
    size_suffixes |= {"TRIPLE LOTSIZE", "TRIPLE LOT", "TRIPLE LOTS"}
    # Disclaimer punctuation is cosmetic; unknown clauses still fail closed.
    if len(lines) >= 2 and lines[-2] in SIGNAL_FOOTERS and lines[-1] in size_suffixes:
        size_instruction = ("TRIPLE" if lines[-1].startswith('TRIPLE') else "DOUBLE") + "_LOTSIZE_OWNER_SIZE_UNCHANGED"
        lines = lines[:-1]
    if len(lines) < 3 or lines[-1] not in SIGNAL_FOOTERS:
        return result("UNPARSED", "UNRECOGNIZED_SIGNAL_FOOTER")
    lines = lines[1:-1]

    # Headers support both 'BUY GOLD' and 'GOLD BUY', with optional LIMIT/STOP.
    patterns = [rf"(BUY|SELL)(?: (LIMIT|STOP))? ({SYMBOL})(.*)",
                rf"({SYMBOL}) (BUY|SELL)(?: (LIMIT|STOP))?(.*)"]
    header = re.fullmatch(patterns[0], lines[0])
    if header:
        side, order_kind, _, remainder = header.groups()
    elif header := re.fullmatch(patterns[1], lines[0]):
        _, side, order_kind, remainder = header.groups()
    else:
        cue = re.search(r"\b(?:BUY|SELL|GOLD|XAUUSD|SL|TP\d*|TARGET|STOP|CLOSE|CANCEL|ENTRY)\b", text)
        return result("UNPARSED" if cue else "IRRELEVANT",
                      "UNSUPPORTED_FORMAT" if cue else "NO_SUPPORTED_INSTRUCTION")

    entry = None
    remainder = re.sub(r"^\s*(?:NOW\b)?\s*[@:]?\s*", "", remainder)
    if remainder:
        entry = re.fullmatch(RANGE, remainder)
        if entry is None:
            return result("UNPARSED", "UNSUPPORTED_HEADER")
    stop, targets, expiry = None, {}, None
    implicit_first_target = False
    try:
        for line in lines[1:]:
            if match := re.fullmatch(rf"(?:ENTRY|ENTRY ZONE|ENTRY RANGE)\s*[:@]?\s*{RANGE}", line):
                if entry is not None:
                    return result("UNPARSED", "DUPLICATE_ENTRY")
                entry = match
            elif match := re.fullmatch(rf"(?:SL|STOP LOSS|STOPLOSS)\s*[:@]?\s*({NUMBER})", line):
                if stop is not None:
                    return result("UNPARSED", "DUPLICATE_SL")
                stop = _price(match[1])
            elif vip and (match := re.fullmatch(rf"TP\s+({NUMBER})", line)):
                # Reviewed VIP envelope uses an unnumbered first TP followed by
                # explicit TP 2. Never number arbitrary repeated targets by order.
                if targets:
                    return result("UNPARSED", "AMBIGUOUS_UNNUMBERED_TP")
                targets[1] = _price(match[1])
                implicit_first_target = True
            elif match := re.fullmatch(rf"(?:TP|TARGET|TAKE PROFIT)\s*([1-6])(?:\s*[:@-]\s*|\s+)({NUMBER})", line):
                index = int(match[1])
                if index in targets:
                    return result("UNPARSED", "DUPLICATE_TARGET")
                targets[index] = _price(match[2])
            elif match := re.fullmatch(r"(?:EXPIRY|EXPIRES)\s*:?\s*(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(?::\d{2})?(?:Z|[+-]\d{2}:\d{2}))", line):
                if expiry is not None:
                    return result("UNPARSED", "DUPLICATE_EXPIRY")
                expiry = datetime.fromisoformat(match[1]).astimezone(UTC)
            else:
                return result("UNPARSED", "UNSUPPORTED_LINE")
        if entry is None or stop is None or not targets:
            return result("UNPARSED", "MISSING_ENTRY_SL_OR_TP")
        if implicit_first_target and 2 not in targets:
            return result("UNPARSED", "UNNUMBERED_TP_REQUIRES_TP2")
        low, high = sorted((_price(entry[1]), _price(entry[2] or entry[1])))
        if sorted(targets) != list(range(1, len(targets) + 1)):
            return result("UNPARSED", "NONCONTIGUOUS_TARGETS")
        ordered = [targets[i] for i in sorted(targets)]
        if side == "BUY":
            geometry_ok = stop < low <= high < ordered[0] and all(a < b for a, b in zip(ordered, ordered[1:]))
        else:
            geometry_ok = stop > high >= low > ordered[0] and all(a > b for a, b in zip(ordered, ordered[1:]))
        if not geometry_ok:
            return result("UNPARSED", "INVALID_PRICE_GEOMETRY")
        if expiry and event.published_at and expiry <= event.published_at:
            return result("UNPARSED", "EXPIRY_NOT_AFTER_PUBLICATION")
    except ValueError:
        return result("UNPARSED", "INVALID_PRICE_OR_DATE")
    return result("PARSED", "EXPLICIT_SIGNAL_SNAPSHOT", action="NEW_SIGNAL", symbol="XAUUSD",
                  side=side, entry_kind=order_kind or "PROVIDER_PRICE",
                  provider_size_instruction=size_instruction,
                  entry_low=str(low), entry_high=str(high), stop_loss=str(stop),
                  targets=tuple((i, str(targets[i])) for i in sorted(targets)),
                  expires_at=expiry.isoformat() if expiry else None,
                  expired_at_receipt=(expiry <= event.observed_at) if expiry else None)

"""Management interpretation and position linking; no broker execution capability."""
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
import hashlib
import json
import re
import unicodedata

from trading_app.p2.schemas import CaptureMode, MessageEventKind
from trading_app.p2.signals.parser import DECORATIONS, NUMBER, PROFILES

VERSION = 'management-review-1.1'


def conflicting_management_revision(journal, row, *, verified_stop_history=()):
    """Ignore edit metadata only; changed content or trade linkage still blocks."""
    fields = ('published_at', 'text', 'caption', 'reply_to_message_id',
              'reply_to_chat_id', 'media_kind', 'grouped_id')
    original = row['observation']
    if any(rev not in journal.rows or journal.rows[rev]['key'] != row['key']
           for rev in verified_stop_history):
        return True
    # Telegram can deliver NEW and EDIT together with byte-identical content.
    # Delivery eligibility is checked separately; never merge altered wording,
    # changed reply targets, or removal tombstones.
    return any(r['provider_id'] != row['provider_id'] or
               r['observation']['kind'] not in ('NEW', 'EDIT') or
               any(r['observation'].get(k) != original.get(k) for k in fields)
               for r in journal.rows.values()
               if r['key'] == row['key'] and r['revision'] != row['revision']
               and r['revision'] not in verified_stop_history)


def management_event_id(event):
    key = ':'.join(map(str, event.message_key))
    identity = [key, event.kind, str(event.edited_at), event.text, event.caption]
    return hashlib.sha256(json.dumps(identity, ensure_ascii=True).encode()).hexdigest()


def interpret(event, provider):
    """Full-message grammar: unknown clauses invalidate the whole proposal."""
    key = ':'.join(map(str, event.message_key))
    result = dict(version=VERSION, source_key=key,
                  event_id=management_event_id(event),
                  provider_id=provider, status='UNKNOWN', reason='UNSUPPORTED_WORDING',
                  operations=[], claims=[], execution_eligible=False)
    def reject(reason):
        return result | dict(reason=reason, operations=[], claims=[])
    if provider not in PROFILES:
        return reject('UNSUPPORTED_PROVIDER')
    if event.kind in (MessageEventKind.DELETE, MessageEventKind.REDACT):
        return reject('SOURCE_REMOVED')
    if event.text and event.caption:
        return reject('MULTIPLE_TEXT_SOURCES')
    body = event.text or event.caption or ''
    if len(body) > 8192:
        return reject('TEXT_LIMIT')
    text = unicodedata.normalize('NFKC', body).upper()
    if any(unicodedata.category(c).startswith('C') and c not in '\n\r\t' for c in text):
        return reject('CONTROL_CHARACTER')
    lines = [re.sub(r'[ \t]+', ' ', x.strip(DECORATIONS+'\r\t.')) for x in text.splitlines()]
    lines = [x for x in lines if x]
    if not lines or len(lines) > 32:
        return reject('EMPTY_OR_LINE_LIMIT')
    ops = []; claims = []
    for line in lines:
        # Profit boasts are evidence about the provider's claim, never our fills.
        profit = re.fullmatch(rf'([+-]) ?({NUMBER}) (?:PIPS?|POPS)(?: PROFIT(?: SECURED)?)?', line)
        if profit:
            claims.append(dict(kind='PROFIT_CLAIM', value=profit[1]+profit[2])); continue
        claim = re.fullmatch(r'TP ?([123])(?: & ?([123]))?(?: IS| ARE)?(?: BOTH)? HIT(?: ALSO| ASWELL)?', line)
        if claim:
            claims.extend(dict(kind='TP_CLAIM', allocation=int(x)) for x in claim.groups() if x); continue
        # Accept explicit command conjunctions, never arbitrary sentence fragments.
        for clause in re.split(r'\s+(?:AND THEN|THEN|AND)\s+|;\s*', line):
            if re.fullmatch(r'CLOSE [+-] ?'+NUMBER+r' PIPS?(?: PROFIT)?', clause):
                ops.append(dict(action='CLOSE', allocation='OPEN')); continue
            if clause=='CLOSE AROUND ENTRY':return reject('ENTRY_PROXIMITY_UNSPECIFIED')
            close = re.fullmatch(r'CLOSE (?:(?:THE )?(TP ?[123]|RUNNER|REMAINING (?:TRADE|POSITION)|TRADE|POSITION|THIS TRADE)(?: HERE| NOW)?|HERE|NOW)(?: \+ ?'+NUMBER+r' PIPS? PROFIT)?', clause)
            if close:
                scope = close[1] or 'TRADE'
                scope = scope[-1] if scope.startswith('TP') else '2' if scope in ('RUNNER','REMAINING TRADE','REMAINING POSITION') else 'OPEN'
                ops.append(dict(action='CLOSE', allocation=scope)); continue
            if clause in ('MOVE SL TO ENTRY', 'MOVE SL BACK TO ENTRY', 'MOVE SL TO BREAKEVEN', 'MOVE STOP LOSS TO ENTRY'):
                ops.append(dict(action='MOVE_SL_TO_ENTRY', allocation='OPEN')); continue
            amend = re.fullmatch(r'(?:MOVE|SET|CHANGE) (SL|STOP LOSS|TP ?[123]) (?:TO|@) ('+NUMBER+r')', clause)
            if amend:
                if Decimal(amend[2]) <= 0:
                    return reject('NONPOSITIVE_PRICE')
                target = amend[1].replace(' ', '')
                ops.append(dict(action='AMEND_TP' if target.startswith('TP') else 'AMEND_SL',
                                allocation=target[-1] if target.startswith('TP') else 'OPEN', price=amend[2])); continue
            if clause in ('HOLD', 'KEEP HOLDING', 'KEEP HOLDING IT'):
                ops.append(dict(action='HOLD', allocation='OPEN')); continue
            return reject('UNSUPPORTED_WORDING_OR_SCOPE')
    # An actual close command creates a sequencing dependency. A provider's TP1
    # claim does not: a separate explicit stop command protects our still-open
    # allocations even when our fill/TP differs from the provider's.
    first = any(o == dict(action='CLOSE', allocation='1') for o in ops)
    for op in ops:
        if op['action']=='MOVE_SL_TO_ENTRY' and first:
            op['allocation']='2';op['requires_confirmed_tp1_close']=True
    if any(o['action']=='HOLD' for o in ops) and len(ops)>1:
        return reject('CONFLICTING_INSTRUCTIONS')
    if len({json.dumps(o,sort_keys=True) for o in ops}) != len(ops):
        return reject('DUPLICATE_CLAUSE')
    closing = [o['allocation'] for o in ops if o['action']=='CLOSE']
    if 'OPEN' in closing and len(ops)>1:
        return reject('CONFLICTING_INSTRUCTIONS')
    if any(o['action'] in ('AMEND_SL','AMEND_TP','MOVE_SL_TO_ENTRY') and
           (o['allocation'] in closing or o['allocation']=='OPEN' and closing) for o in ops):
        return reject('CONFLICTING_INSTRUCTIONS')
    for action in ('AMEND_SL','AMEND_TP'):
        targets = [o['allocation'] for o in ops if o['action']==action]
        if len(targets)!=len(set(targets)):
            return reject('CONFLICTING_INSTRUCTIONS')
    return result | dict(status='INTERPRETED' if ops else 'CLAIM_ONLY', reason='FULL_MESSAGE_MATCH',
                         operations=ops, claims=claims)


@dataclass(frozen=True)
class TradeContext:
    """Caller-supplied broker-confirmed state; historical messages cannot supply it."""
    source_key: str
    provider_id: str
    account_key: str
    chat_id: int
    symbol: str
    signal_at: datetime
    opened_at: datetime
    snapshot_at: datetime
    open_allocations: tuple[int, ...]


def link(event, provider, contexts, account_key, *, as_of, max_age_seconds, max_snapshot_age_seconds):
    """Select exactly one eligible context; a reply never falls back to newest."""
    intent = interpret(event, provider)
    result = dict(intent=intent, status='UNRESOLVED', reason=intent['reason'],
                  source_key=None, operations=[], execution_eligible=False)
    def blocked(reason):
        return result | dict(reason=reason)
    if intent['status']!='INTERPRETED':return result
    if event.capture_mode!=CaptureMode.LIVE:return blocked('HISTORICAL_REVIEW_ONLY')
    if event.kind!=MessageEventKind.NEW or event.edited_at:return blocked('REVISION_REVIEW_REQUIRED')
    if max_age_seconds<=0 or max_snapshot_age_seconds<=0:raise ValueError('P2_MANAGEMENT_INVALID_AGE_LIMIT')
    if event.published_at is None:return blocked('SOURCE_TIME_UNKNOWN')
    if any(not 0<=(as_of-t).total_seconds()<=max_age_seconds for t in (event.published_at,event.observed_at)):
        return blocked('STALE_OR_FUTURE_MESSAGE')
    reply_chat=event.reply_to_chat_id if event.reply_to_chat_id is not None else event.chat_id
    if event.reply_to_message_id and reply_chat!=event.chat_id:return blocked('CROSS_CHANNEL_REPLY')
    reply=f'{event.transport}:{reply_chat}:{event.reply_to_message_id}' if event.reply_to_message_id else None
    candidates=[]
    for context in contexts:
        if (context.provider_id!=provider or context.account_key!=account_key or
                context.chat_id!=event.chat_id or context.symbol!='XAUUSD' or
                not context.open_allocations):continue
        if any(x not in (1,2,3) for x in context.open_allocations) or len(set(context.open_allocations))!=len(context.open_allocations):
            return blocked('INVALID_ALLOCATION_CONTEXT')
        if (not context.signal_at<=event.published_at or not context.opened_at<=event.observed_at or
                not context.opened_at<=context.snapshot_at<=as_of):continue
        if not 0<=(as_of-context.snapshot_at).total_seconds()<=max_snapshot_age_seconds:continue
        if reply and context.source_key!=reply:continue
        candidates.append(context)
    if len(candidates)!=1:
        return blocked('AMBIGUOUS_ACTIVE_TRADES' if len(candidates)>1 else 'NO_VALIDATED_TRADE_CONTEXT')
    target=candidates[0];resolved=[]
    for op in intent['operations']:
        allocations=target.open_allocations if op['allocation']=='OPEN' else (int(op['allocation']),)
        if any(a not in target.open_allocations for a in allocations):return blocked('ALLOCATION_NOT_OPEN')
        for allocation in allocations:resolved.append(op | dict(allocation=allocation))
    return result | dict(status='LINKED_FOR_REVIEW', reason='EXACT_REPLY' if reply else 'UNIQUE_VALIDATED_CONTEXT',
                         source_key=target.source_key, operations=resolved)

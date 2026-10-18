"""Auditable SL correction proposals, never executable replacement messages."""
from dataclasses import asdict, replace
import hashlib
import json
import re

from trading_app.p2.signals.parser import NUMBER, parse_observation


def propose_stop_correction(original, correction, provider, price):
    """Require the exact original reply and reparse its entire corrected envelope.

    Original chronology/identity survives. A proposal must still pass entry age,
    duplicate, account, quote, risk and margin checks before any future execution.
    """
    def digest(value):return hashlib.sha256(json.dumps(value,sort_keys=True,default=str).encode()).hexdigest()
    result=dict(status='CORRECTION_BLOCKED',reason='REFERENCE_OR_CHRONOLOGY',execution_eligible=False,
                original_revision=digest(asdict(original)),correction_revision=digest(asdict(correction)),
                source_key=':'.join(map(str,original.message_key)),original_published_at=str(original.published_at),
                correction_published_at=str(correction.published_at),available_at=str(max(original.observed_at,correction.observed_at)))
    if (correction.chat_id!=original.chat_id or correction.reply_to_chat_id not in (None,original.chat_id)
            or correction.reply_to_message_id!=original.message_id or not original.published_at or not correction.published_at
            or not original.published_at<correction.published_at<=correction.observed_at
            or original.observed_at>correction.observed_at and not (
                str(original.capture_mode)=='HISTORICAL_BACKFILL' and str(correction.capture_mode)=='HISTORICAL_BACKFILL')
            or original.edited_at and original.edited_at>correction.published_at):return result
    before=parse_observation(original,provider,result['original_revision'])
    if before.reason!='INVALID_PRICE_GEOMETRY':return result|dict(reason='ORIGINAL_NOT_REJECTED_GEOMETRY')
    body=original.text or original.caption or ''
    # Only the explicit SL field can change. Unknown text, TP typos and geometry
    # errors in the remaining contract still fail the ordinary complete parser.
    replaced,count=re.subn(r'(?im)^(\s*(?:SL|STOP LOSS|STOPLOSS)\s*[:@]?\s*)'+NUMBER+r'\s*$',
                          lambda m:m[1]+price,body)
    if count!=1:return result|dict(reason='SL_FIELD_NOT_UNIQUE')
    revised=replace(original,text=replaced if original.text is not None else None,
                    caption=replaced if original.caption is not None else None,observed_at=correction.observed_at)
    parsed=parse_observation(revised,provider,digest([result['original_revision'],result['correction_revision'],price]))
    if parsed.status!='PARSED' or parsed.action!='NEW_SIGNAL':return result|dict(reason='CORRECTION_'+parsed.reason)
    return result|dict(status='CORRECTED_CONTRACT_REVIEW_ONLY',reason='EXACT_REPLY_FULL_REPARSE',
                       changed_field='stop_loss',corrected_contract=parsed.to_dict())

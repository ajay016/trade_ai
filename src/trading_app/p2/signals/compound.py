"""Reviewed close prefix plus a complete standard entry envelope, never free prose."""
from dataclasses import replace
import re


def parts(event, provider):
    text=event.text or event.caption or ''
    match=re.search(r'(?im)^\s*NEW TRADE IDEA\s*$',text)
    if not match or not text[:match.start()].strip(): return None
    prefix=text[:match.start()].strip()
    # Trailing 'then' is a sequencing connector, not a discretionary condition.
    prefix=re.sub(r'(?i)\s+(?:AND THEN|THEN)\s*[:.]?$', '', prefix)
    from trading_app.p2.signals.workflow import understand
    intent=understand(replace(event,text=prefix,caption=None),provider)
    if (intent.status!='INTERPRETED' or not any(o.action=='CLOSE' for o in intent.operations)
            or any(o.action not in ('CLOSE','PRECURSOR') or o.condition not in (None,'MISSING_COMPLETE_CONTRACT')
                   for o in intent.operations)):
        return None
    return intent,replace(event,text=text[match.start():].strip(),caption=None)

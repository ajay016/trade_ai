"""Verify broker evidence for closed trades from a separate, explicitly reviewed demo test."""
import json
from pathlib import Path
from .controller import seal,unseal
from trading_app.p2.shadow.inputs import fingerprint
from trading_app.p2.storage.journal import atomic_json,WriterLock


def register(source_folder,target_folder,target_secret):
    from uuid import UUID
    source_folder,target_folder=Path(source_folder),Path(target_folder)
    for p in (source_folder,target_folder):
        if p.resolve()!=p.absolute():raise ValueError('ACCOUNT_PROOF_PATH_REDIRECTED')
    src=json.loads((source_folder/'binding.json').read_text())
    dst=json.loads((target_folder/'binding.json').read_text())
    if (str(UUID(src['account_id']))!=source_folder.name or str(UUID(dst['account_id']))!=target_folder.name
            or src['account_id']==dst['account_id'] or src['identity_fingerprint']!=dst['identity_fingerprint']):
        raise ValueError('ACCOUNT_PROOF_IDENTITY_MISMATCH')
    source=json.loads((source_folder/'native.json').read_text())
    target=json.loads((target_folder/'native.json').read_text())
    if source['scope']!='product_demo:'+source_folder.name or target['scope']!='product_demo:'+target_folder.name:
        raise ValueError('ACCOUNT_PROOF_SCOPE_INVALID')
    binding=fingerprint([target['binding'],target['epoch']])
    path=target_folder/'native.external-test.json'
    with WriterLock(path.with_suffix('.lock')):
        data=unseal(path,target_secret) if path.exists() else {'binding':binding,'deals':{}}
        if data['binding']!=binding:raise ValueError('ACCOUNT_PROOF_SCOPE_CHANGED')
        for attempt in source['attempts'].values():
            evidence=attempt['evidence']
            # A mixed pending/market acceptance run also contains verified
            # unfilled cancellations. They have no cashflow deals to register;
            # unknown/filled/partial pending outcomes must still block import.
            from .pending import terminal_confirmed
            from trading_app.p2.shadow.inputs import number
            request=attempt['request']
            if (request.get('entry_kind')=='LIMIT' and attempt['status'] in ('CANCELED','EXPIRED')
                    and evidence.get('status')==attempt['status'] and terminal_confirmed(request,evidence)
                    and not attempt.get('position_id') and not attempt.get('deal_ticket')
                    and not evidence.get('deal_tickets') and not evidence.get('position_id')
                    and number(evidence.get('net_realized_usd','NaN'))==0):
                continue
            if (attempt['status']!='CLOSED' or not evidence.get('history_verified')
                    or not attempt['position_id'] or attempt['position_id']!=evidence['position_id']
                    or not attempt.get('order_ticket') or len(evidence.get('deal_tickets',[]))<2):
                raise ValueError('ACCOUNT_TEST_CLOSURE_UNCONFIRMED')
            for ticket in evidence['deal_tickets']:
                item={'source_account':source_folder.name,'position':attempt['position_id'],
                      'symbol':attempt['request']['symbol'],'entry_order':attempt['order_ticket']}
                if data['deals'].setdefault(str(ticket),item)!=item:
                    raise ValueError('ACCOUNT_TEST_DEAL_CHANGED')
        atomic_json(path,seal(data,target_secret))
    return len(data['deals'])


def checked_deals(broker):
    path=broker.path.with_suffix('.external-test.json')
    if not path.exists():return {}
    data=unseal(path,broker.secret)
    if data['binding']!=broker.account_key():raise ValueError('ACCOUNT_PROOF_SCOPE_CHANGED')
    return data['deals']

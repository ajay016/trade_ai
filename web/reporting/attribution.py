"""Owner-local provenance verification; no MT5, controller or order imports."""
import hashlib
import hmac
import json
from decimal import Decimal, InvalidOperation

from django.core.exceptions import ValidationError
from django.db import transaction

from .broker_import import validate, fingerprint
from .models import Deal, DealAttribution
from .execution_proof import verified_history
from .deal_clock import record_captured_deal


def engine_binding(ledger):
    # Match the execution ledger's canonical digest without importing the broker
    # package into the web process or constructing an execution adapter.
    raw=(json.dumps([ledger['binding'],ledger['epoch']],ensure_ascii=True,sort_keys=True,separators=(',',':'))+'\n').encode()
    return hashlib.sha256(raw).hexdigest()


def read_stable(path, limit=20*1024*1024):
    before=path.stat()
    if before.st_size>limit:
        raise ValidationError('Evidence exceeds bound')
    raw=path.read_bytes()
    after=path.stat()
    if (before.st_size,before.st_mtime_ns)!=(after.st_size,after.st_mtime_ns):
        raise ValidationError('Evidence changed during read; retry later')
    return raw


@transaction.atomic
def attribute_capture(account, owner, capture, ledger, secret, *, engine=None):
    if not owner.is_superuser or not owner.is_active or account.owner_id!=owner.pk or account.environment!='demo':
        raise ValidationError('Legacy attribution is restricted to the owner demo account')
    _,_,_,_,_,_,payloads=validate(capture)
    identity=capture['account']
    if identity['environment']!='demo' or not account.identity_fingerprint or not hmac.compare_digest(
            fingerprint(account.broker,identity['server'],identity['login']),account.identity_fingerprint):
        raise ValidationError('Capture belongs to another account')
    if len(secret)<32:
        raise ValidationError('Invalid local identity key')
    # Reproduce only the legacy identity binding. Never instantiate its broker:
    # construction could create ledgers or interact with controller state.
    binding=hmac.new(secret,str([identity['login'],identity['server']]).encode(),hashlib.sha256).hexdigest()
    if ledger.get('version')!=1 or ledger.get('scope')!='owner_demo' or not hmac.compare_digest(str(ledger.get('binding','')),binding):
        raise ValidationError('Ledger belongs to another account')
    return attribute_verified_ledger(account,capture,ledger,payloads,engine=engine)


@transaction.atomic
def attribute_product_capture(account,actor,capture,ledger,workspace_binding,identity_secret, *, engine=None, test_proof=None):
    """Product-account provenance, independent of subscription or live trading."""
    if not actor.is_active or not actor.is_superuser or account.environment not in ('demo','live'):
        raise ValidationError('Active owner and supported account required')
    _,_,_,_,_,_,payloads=validate(capture)
    identity=capture['account']
    if (identity['environment']!=account.environment or not account.identity_fingerprint
        or account.server!=identity['server'] or not hmac.compare_digest(
            fingerprint(account.broker,identity['server'],identity['login']),account.identity_fingerprint)):
        raise ValidationError('Capture belongs to another account')
    if len(identity_secret)<32:raise ValidationError('Invalid product identity key')
    if (workspace_binding.get('version')!=1 or workspace_binding.get('account_id')!=str(account.pk)
        or workspace_binding.get('identity_fingerprint')!=account.identity_fingerprint
        or not isinstance(workspace_binding.get('settings_digest'),str)
        or len(workspace_binding['settings_digest'])!=64):
        raise ValidationError('Workspace belongs to another account')
    # Mirror the account adapter's UUID-derived key without constructing a broker
    # or adopting legacy owner-demo attempts. Identical tickets at another broker
    # are not evidence for this account.
    secret=hmac.new(identity_secret,str(account.pk).encode(),hashlib.sha256).digest()
    binding=hmac.new(secret,str([identity['login'],identity['server']]).encode(),hashlib.sha256).hexdigest()
    if (ledger.get('version')!=1 or ledger.get('scope')!='product_demo:'+str(account.pk)
        or ledger.get('settings_digest')!=workspace_binding['settings_digest']
        or not hmac.compare_digest(str(ledger.get('binding','')),binding)):
        raise ValidationError('Product ledger binding mismatch')
    result=attribute_verified_ledger(account,capture,ledger,payloads,engine=engine)
    if test_proof is not None:
        result['verified_test_rows']=attribute_test_deals(account,capture,ledger,test_proof,secret)
    return result


def attribute_test_deals(account,capture,ledger,proof,secret):
    from uuid import UUID
    from .models import DealTestEvidence
    try:
        value=proof['value']
        raw=json.dumps(value,sort_keys=True,separators=(',',':')).encode()
        signature=hmac.new(secret,raw,hashlib.sha256).hexdigest()
        if (account.environment!='demo' or not hmac.compare_digest(signature,proof['signature'])
            or value['binding']!=engine_binding(ledger) or not isinstance(value['deals'],dict)
            or len(value['deals'])>100000):
            raise ValueError
        digest=hashlib.sha256(raw).hexdigest();count=0
        for row in capture['deals']:
            item=value['deals'].get(str(row['ticket']))
            if item is None:continue
            source=UUID(item['source_account'])
            if (str(source)==str(account.pk) or item['position']!=row['position_id']
                or item['symbol']!=row['symbol'] or row['entry'] not in (0,1)):
                raise ValueError
            deal=Deal.objects.get(account=account,source_id='mt5:'+str(row['ticket']),kind='trade')
            if DealAttribution.objects.filter(deal=deal).exists():raise ValueError
            previous=DealTestEvidence.objects.filter(deal=deal).first()
            if previous and (previous.source_account!=source or previous.position_id!=item['position']):raise ValueError
            if not previous:
                DealTestEvidence.objects.create(deal=deal,source_account=source,position_id=item['position'],proof_digest=digest)
            count+=1
        return count
    except (KeyError,TypeError,ValueError,AttributeError,Deal.DoesNotExist):
        raise ValidationError('Test evidence signature or account/deal identity mismatch') from None


def attribute_verified_ledger(account,capture,ledger,payloads,*,engine=None):
    """Caller holds a transaction and has validated account/ledger provenance."""
    if engine is not None:
        if (engine.get('version')!=1 or engine.get('settings_digest')!=ledger.get('settings_digest')
            or not ledger.get('epoch') or engine.get('account_key')!=engine_binding(ledger)
            or not isinstance(engine.get('signals'),dict)):
            raise ValidationError('Engine belongs to another account or ledger epoch')
    attempts=ledger.get('attempts')
    if not isinstance(attempts,dict) or len(attempts)>100000:
        raise ValidationError('Invalid execution ledger')
    from trading.models import TradingAccount
    TradingAccount.objects.select_for_update().get(pk=account.pk)
    if any(not isinstance(k,str) or not isinstance(v,dict) or
           not isinstance(v.get('request',{}),dict) or not isinstance(v.get('evidence') or {},dict)
           for k,v in attempts.items()):
        raise ValidationError('Invalid execution attempt')
    digest=hashlib.sha256(json.dumps(ledger,sort_keys=True,separators=(',',':')).encode()).hexdigest()
    tickets={}
    for attempt in attempts.values():
        evidence=attempt.get('evidence') or {}
        if attempt.get('status') not in ('FILLED','CLOSED') or not verified_history(attempt,allow_legacy_status=True):
            continue
        req=attempt.get('request') or {}
        position=evidence.get('position_id')
        ids=evidence.get('deal_tickets')
        signal=req.get('signal_key')
        if type(position) is not int or position<=0 or type(req.get('allocation')) is not int or req.get('allocation') not in (1,2,3) or not isinstance(ids,list) or \
                not isinstance(signal,str) or not 1<=len(signal)<=160 or any(ord(c)<32 for c in signal):
            raise ValidationError('Invalid verified execution evidence')
        for ticket in ids:
            if type(ticket) is not int or ticket<=0 or ticket in tickets:
                raise ValidationError('Duplicate or conflicting ledger deal ownership')
            tickets[ticket]=(position,req,evidence)
    # Verify existing stored amounts before adding provenance. record_deal checks
    # the complete normalized digest; any mismatch rolls back the entire batch.
    new=0;unknown=0
    raw_rows={r['ticket']:r for r in capture['deals']}
    for payload in payloads:
        source=payload['source_id']
        row=raw_rows[int(source.split(':')[1])]
        if payload['kind']!='trade':continue
        existing=Deal.objects.filter(account=account,source_id=source).first()
        if existing is None:
            raise ValidationError('Import broker evidence before attribution')
        capture_digest=hashlib.sha256(json.dumps(capture,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()
        _,created=record_captured_deal(account,payload,row,capture.get('source_clock','utc'),capture_digest)
        assert not created
        match=tickets.get(row['ticket'])
        if match is None:
            unknown+=1;continue
        position,req,evidence=match
        try:
            requested_volume=Decimal(str(req.get('volume','0')))
            if not requested_volume.is_finite() or requested_volume<=0:
                raise ValueError
        except (InvalidOperation,ValueError):
            raise ValidationError('Invalid execution volume') from None
        expected_side=0 if req.get('side')=='BUY' else 1 if req.get('side')=='SELL' else -1
        expected_side=expected_side if row['entry']==0 else 1-expected_side
        if row['position_id']!=position or row['symbol']!=req.get('symbol') or row['entry'] not in (0,1) or \
                row['type']!=expected_side or Decimal(str(row['volume']))>requested_volume:
            raise ValidationError('Broker deal conflicts with execution ownership')
        values=dict(signal_key=req['signal_key'],allocation=req['allocation'],position_id=position)
        attributed=DealAttribution.objects.filter(deal=existing).first()
        from .models import DealTestEvidence
        if DealTestEvidence.objects.filter(deal=existing).exists():
            raise ValidationError('Channel attribution conflicts with verified test provenance')
        if attributed:
            if any(getattr(attributed,k)!=v for k,v in values.items()):
                raise ValidationError('Existing attribution conflicts with execution evidence')
        else:
            DealAttribution.objects.create(deal=existing,ledger_digest=digest,**values);new+=1
    from .outcomes import project_verified_ledger
    outcomes=project_verified_ledger(account,capture,ledger,digest,engine=engine)
    return {'status':'ATTRIBUTION_VERIFIED','new_bot_links':new,'unmatched_trade_rows':unknown,'outcomes':outcomes,
            'manual_inference':False,'orders_sent':0}

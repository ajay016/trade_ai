"""Trusted local import: strict account binding, atomic history and snapshot writes."""
from datetime import datetime, timedelta, timezone as utc
from decimal import Decimal, InvalidOperation
import hashlib
import hmac
import json
import re
from uuid import UUID
from django.conf import settings
from django.core.exceptions import ValidationError, ImproperlyConfigured
from django.db import transaction
from django.utils import timezone
from trading.models import TradingAccount
from .models import BrokerSnapshot, Deal
from .mt5_source import ACCOUNT_FIELDS, POSITION_FIELDS, DEAL_FIELDS
from .history_clock import utc_stamp, CLOCKS
from .deal_clock import captured_history, verify_captured_deal
from .services import deal_evidence, lock_report_target, serialize_report


def exact(data, keys):
    if not isinstance(data, dict) or set(data) != set(keys):
        raise ValidationError('Unexpected or missing report fields')


def moment(value):
    try:
        stamp = datetime.fromisoformat(value)
        if timezone.is_naive(stamp):
            raise ValueError
        return stamp.astimezone(utc.utc)
    except (ValueError, TypeError):
        raise ValidationError('Report timestamps must include timezone') from None


def amount(value):
    try:
        result = Decimal(str(value))
        if not result.is_finite() or abs(result) >= Decimal('1e12'):
            raise ValueError
        # MT5 exposes binary doubles: e.g. a three-digit price can arrive with
        # representation noise. Normalize floats to this report's 8dp storage
        # contract; explicit decimal strings must already satisfy that contract.
        rounded = result.quantize(Decimal('.00000001'))
        if isinstance(value,float):
            result = rounded
        elif result != rounded:
            raise ValueError
        return result.normalize() if result else Decimal(0)
    except (InvalidOperation, ValueError):
        raise ValidationError('Invalid report amount') from None


def number(value, minimum=0):
    if type(value) is not int or not minimum <= value < 2**63:
        raise ValidationError('Invalid broker identifier')
    return value


def text(value, maximum):
    if not isinstance(value, str) or not value.strip() or len(value) > maximum or any(ord(c) < 32 for c in value):
        raise ValidationError('Invalid broker text')
    return value


def fingerprint(broker, server, login):
    key = settings.ACCOUNT_FINGERPRINT_KEY
    if len(key) < 32 or key.startswith('replace-'):
        raise ImproperlyConfigured('Account fingerprint key is not configured')
    raw = json.dumps([broker.strip().casefold(), server.strip().casefold(), str(login)])
    return hmac.new(key.encode(), raw.encode(), hashlib.sha256).hexdigest()


def validate(data):
    exact(data, ['schema','collection_id','observed_at','window_start','window_end','account','positions','deals'] + (['source_clock'] if data.get('schema') == 2 else []))
    if type(data['schema']) is not int or data['schema'] not in (1, 2):
        raise ValidationError('Unsupported report schema')
    clock=data.get('source_clock','utc')
    if clock not in CLOCKS:
        raise ValidationError('Unsupported report clock')
    try:
        source = str(UUID(data['collection_id']))
    except (ValueError, TypeError, AttributeError):
        raise ValidationError('Invalid collection identifier') from None
    at, start, end = (moment(data[k]) for k in ('observed_at','window_start','window_end'))
    if not timedelta(0) < end-start <= timedelta(days=31) or end > at or at > timezone.now()+timedelta(seconds=30):
        raise ValidationError('Invalid report chronology')
    account = data['account']
    exact(account, [*ACCOUNT_FIELDS, 'environment'])
    number(account['login'], 1);text(account['server'],120)
    if account['environment'] not in ('demo','live') or not isinstance(account['currency'],str) or not re.fullmatch('[A-Z]{3}',account['currency']):
        raise ValidationError('Invalid account environment or currency')
    balances = {k: amount(account[k]) for k in ('balance','equity','profit','margin','margin_free','credit')}
    if balances['margin'] < 0:
        raise ValidationError('Invalid margin')
    if not isinstance(data['positions'],list) or len(data['positions']) > 1000 or not isinstance(data['deals'],list) or len(data['deals']) > 10000:
        raise ValidationError('Report exceeds collection limit')
    positions, tickets = [], set()
    for row in data['positions']:
        exact(row, POSITION_FIELDS)
        ticket = number(row['ticket'],1)
        if ticket in tickets or type(row['type']) is not int or row['type'] not in (0,1):
            raise ValidationError('Duplicate or invalid position')
        tickets.add(ticket);number(row['identifier'],1);number(row['time_msc']);text(row['symbol'],32)
        values = {k:format(amount(row[k]),'f') for k in ('volume','price_open','price_current','sl','tp','profit','swap')}
        if Decimal(values['volume']) <= 0 or any(Decimal(values[k]) < 0 for k in ('price_open','price_current','sl','tp')):
            raise ValidationError('Invalid position levels')
        positions.append({'ticket':str(ticket),'symbol':row['symbol'],'side':'BUY' if row['type']==0 else 'SELL',**values})
    deals, tickets = [], set()
    for row in data['deals']:
        exact(row, DEAL_FIELDS)
        ticket = number(row['ticket'],1)
        if ticket in tickets:
            raise ValidationError('Duplicate deal inside capture')
        tickets.add(ticket)
        try:
            stamp = utc_stamp(number(row['time_msc']), clock)
        except (OverflowError,ValueError,OSError):
            raise ValidationError('Invalid broker timestamp') from None
        if not start <= stamp < end:
            raise ValidationError('Deal outside captured interval')
        number(row['position_id']);number(row['type']);number(row['entry'])
        values = {k:amount(row[k]) for k in ('volume','price','profit','commission','swap','fee')}
        if values['price'] < 0:
            raise ValidationError('Invalid broker deal price')
        payload = {'source_id':f'mt5:{ticket}','occurred_at':stamp,'currency':account['currency'],'origin':'unknown'}
        if row['type'] in (0,1):
            text(row['symbol'],32)
            if row['entry'] not in (0,1,2,3):
                raise ValidationError('Unsupported deal entry type')
            payload.update(kind='trade',symbol=row['symbol'],side='BUY' if row['type']==0 else 'SELL',
                           entry={0:'in',1:'out',2:'inout',3:'out'}[row['entry']],
                           **{k:values[k] for k in ('volume','profit','commission','swap','fee')})
        elif row['type'] in (2,3,5,6):
            if row['symbol'] or any(values[k] for k in ('volume','commission','swap','fee')):
                raise ValidationError('Unexpected cashflow fields')
            # DEAL_TYPE_CORRECTION is a balance adjustment, not trading P&L or
            # evidence of a deposit. Preserve even zero-value correction rows.
            payload.update(kind='adjust' if row['type']==5 else 'cashflow',cashflow=values['profit'])
        else:
            # Never silently discard fees/corrections or mislabel them as deposits.
            raise ValidationError('Unsupported broker accounting type; import not applied')
        deals.append(payload)
    return source, at, start, end, balances, positions, deals


@transaction.atomic
def import_capture(account, data):
    source, at, start, end, balances, positions, deals = validate(data)
    serialize_report(account)
    raw = data['account']
    expected = fingerprint(account.broker,raw['server'],raw['login'])
    if account.environment != raw['environment'] or account.server.strip().casefold() != raw['server'].strip().casefold() or not account.identity_fingerprint or not hmac.compare_digest(account.identity_fingerprint,expected):
        raise ValidationError('Broker report does not match the registered account')
    digest = hashlib.sha256(json.dumps(data,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()
    previous = BrokerSnapshot.objects.filter(account=account,source_id=source).first()
    if previous:
        if previous.digest != digest:
            raise ValidationError('Capture identifier reused with changed data')
        lock_report_target(account)
        return previous, 0, False
    pending = []
    raw_rows={r['ticket']:r for r in data['deals']}
    history = captured_history(account, deals)
    for payload in deals:
        existing = history.get(payload['source_id'])
        if existing is not None:
            verify_captured_deal(account,payload,raw_rows[int(payload['source_id'].split(':')[1])],
                                 data.get('source_clock','utc'),digest,existing=existing)
            continue
        values, evidence_digest = deal_evidence(payload)
        row = Deal(account=account, digest=evidence_digest, **values)
        # Validate fields before taking the runtime lock. validate() already
        # rejected duplicate tickets. Recheck the FK once for the entire batch.
        # The UUID is generated locally. PostgreSQL enforces its uniqueness
        # on INSERT without a separate SELECT per generated primary key.
        row.full_clean(exclude=['account', 'id'])
        pending.append(row)
    lock_report_target(account)
    if pending:
        # Append only. A conflicting source must roll back the entire capture.
        Deal.objects.bulk_create(pending, batch_size=250)
    snapshot = BrokerSnapshot(account=account,source_id=source,digest=digest,occurred_at=at,
        window_start=start,window_end=end,source_clock=data.get('source_clock','utc'),currency=raw['currency'],balance=balances['balance'],equity=balances['equity'],
        floating_profit=balances['profit'],margin=balances['margin'],free_margin=balances['margin_free'],credit=balances['credit'],
        positions=positions,deal_count=len(deals),
        trading_net=sum((sum((d.get(k,Decimal(0)) for k in ('profit','commission','swap','fee')),Decimal(0)) for d in deals),Decimal(0)),
        cashflow=sum((d.get('cashflow',Decimal(0)) for d in deals),Decimal(0)))
    snapshot.save()
    return snapshot, len(pending), True


@transaction.atomic
def owner_report_account(owner, broker, data):
    """Explicit operator-only registration for the owner's read-only reporting.

    Does not grant subscription slots, verify customer ownership or enable orders.
    """
    validate(data)
    type(owner).objects.select_for_update().get(pk=owner.pk)
    if not owner.is_active or not owner.is_superuser:
        raise ValidationError('Only an active product owner can register an owner report account')
    text(broker,80)
    raw = data['account'];key = fingerprint(broker,raw['server'],raw['login'])
    existing = TradingAccount.objects.filter(identity_fingerprint=key).first()
    if existing:
        if existing.owner_id != owner.pk:
            raise ValidationError('Account is already assigned to another user')
        return existing
    login = str(raw['login'])
    return TradingAccount.objects.create(owner=owner,label=broker+' reporting',broker=broker,server=raw['server'],
        masked_login='***'+(login[-4:] if len(login)>4 else ''),environment=raw['environment'],identity_fingerprint=key)

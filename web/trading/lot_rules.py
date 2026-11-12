"""Per-account edits overlay the recommended floors. Missing floors use their default."""
from decimal import Decimal, InvalidOperation
import json

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import transaction
from .models import TradingAccount


def defaults():
    file = settings.BASE_DIR.parent/'src/trading_app/p2/demo/equity_tiers.json'
    return {Decimal(floor): Decimal(lot) for floor, lot in json.loads(file.read_text())}


def rows(account):
    recommended = defaults()
    overrides = {Decimal(floor):Decimal(lot) for floor,lot in account.lot_overrides}
    return [{'floor':format(floor,'f'), 'lot':format(lot,'f'),
             'recommended':format(recommended[floor],'f') if floor in recommended else ''}
            for floor,lot in sorted((recommended | overrides).items())]


def save(actor, account_id, floors, lots, revision, confirmed, *, reset=False, channel_lot_increases=None):
    from .account_lock import account_change
    with account_change(account_id):
        return _save(actor,account_id,floors,lots,revision,confirmed,reset,channel_lot_increases)


@transaction.atomic
def _save(actor, account_id, floors, lots, revision, confirmed, reset, channel_lot_increases):
    account = TradingAccount.visible_to(actor).select_for_update().get(pk=account_id)
    if str(account.lot_revision)!=str(revision):
        raise ValidationError('These rules changed in another session. Reload before editing.')
    if len(floors)!=len(lots) or len(floors)>100:
        raise ValidationError('Supply up to 100 paired equity floors and lot sizes.')
    from operations.models import AccountRuntimeControl, AccountLease, AccountProcess
    from django.utils import timezone
    if (AccountRuntimeControl.objects.filter(account=account).exclude(desired='stopped').exists()
            or AccountLease.objects.filter(account=account,expires_at__gt=timezone.now()).exists()
            or AccountProcess.objects.filter(account=account,state__in=('RUNNING','STARTING','UNKNOWN','ORPHANED','STOPPING')).exists()):
        raise ValidationError('Disable account automation and wait for its worker to exit before changing lot rules.')
    recommended=defaults()
    overrides={}
    seen=set()
    for floor,lot in ([] if reset else zip(floors,lots)):
        try:
            if len(floor)>18 or len(lot)>12:
                raise ValueError
            f,l=Decimal(floor),Decimal(lot)
            if not f.is_finite() or not l.is_finite() or f<0 or l<=0 or f.as_tuple().exponent < -2 or l.as_tuple().exponent < -2 or f.adjusted()>12 or l.adjusted()>5 or f in seen:
                raise ValueError
        except (InvalidOperation,ValueError):
            raise ValidationError('Use unique, non-negative equity floors and positive lot sizes, with up to two decimal places.') from None
        seen.add(f)
        if recommended.get(f)!=l:
            overrides[f]=l
    saved=[[format(f,'f'),format(l,'f')] for f,l in sorted(overrides.items())]
    enabled = False if reset else (account.channel_lot_increases if channel_lot_increases is None else channel_lot_increases)
    if type(enabled) is not bool:
        raise ValidationError('Choose whether channel lot increases are enabled.')
    if account.lot_overrides!=saved or account.channel_lot_increases!=enabled:
        if not confirmed:
            raise ValidationError('Confirm the change to this account’s lot rules.')
        account.lot_overrides=saved
        account.channel_lot_increases=enabled
        account.lot_revision+=1
        account.save(update_fields=['lot_overrides','lot_revision','channel_lot_increases'])
    return account

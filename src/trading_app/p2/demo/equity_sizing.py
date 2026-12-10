"""Versioned owner equity tiers. No credentials, broker connection or orders."""
from decimal import Decimal

from trading_app.p2.shadow.inputs import number

POLICY = 'EQUITY_TIERS_V1'
PROVIDER_RISK = 'PROVIDER_SL_V1'
from trading_app.p2.demo.stop_distance import POLICY as DISTANCE_RISK
from trading_app.p2.demo.equity_stop import POLICY as EQUITY_STOP
PRICE_POLICIES = (PROVIDER_RISK, DISTANCE_RISK, EQUITY_STOP)
from pathlib import Path
import json

TIERS = tuple(map(tuple,json.loads(Path(__file__).with_name('equity_tiers.json').read_text())))


def effective_tiers(overrides):
    values = {Decimal(key): Decimal(lot) for key,lot in TIERS}
    for key, lot in overrides:
        values[number(key)] = number(lot, positive=True)
    return sorted(values.items())


def allocation_lots(equity, overrides=()):
    equity = number(equity, positive=True)
    return next(Decimal(lot) for threshold, lot in reversed(effective_tiers(overrides))
                if equity >= Decimal(threshold))


def freeze(equity, overrides=(), *, channel=None):
    """One equity snapshot sizes BOTH allocations; never resize after leg one."""
    value = number(equity, positive=True)
    lot = allocation_lots(value, overrides)
    extra = {}
    if channel is not None:
        from .channel_sizing import decision
        multiplier, reason = decision(channel['requested'], value, channel['evidence'])
        extra['channel_size'] = dict(channel, multiplier=multiplier, reason=reason, base_lots=str(lot))
        lot *= multiplier
    return dict(policy=POLICY, equity_usd=str(value), lots_per_allocation=str(lot),
                total_lots=str(lot * 2), **extra)


def freeze_entry(snapshot, request=1):
    from .account_funds import require_entry_equity
    require_entry_equity(snapshot)
    channel = None
    if snapshot.get('channel_lot_increases') is True and request in (2, 3):
        channel = dict(requested=request, evidence=snapshot.get('channel_loss_evidence', {}),
                       account_key=snapshot['account_key'])
    return freeze(snapshot['equity_usd'], snapshot.get('lot_overrides', ()), channel=channel)


def validate(binding, overrides=(), *, channel_enabled=False, account_key=None):
    channel = binding.get('channel_size') if isinstance(binding, dict) else None
    if channel is not None:
        if channel_enabled is not True or channel.get('account_key') != account_key:
            raise ValueError('P2_CHANNEL_SIZE_NOT_APPROVED')
        channel = {k:channel[k] for k in ('requested','evidence','account_key')}
    if not isinstance(binding, dict) or binding != freeze(binding.get('equity_usd'), overrides, channel=channel):
        raise ValueError('P2_EQUITY_SIZING_BINDING_INVALID')
    return number(binding['lots_per_allocation'], positive=True)


def lots(settings, snapshot, binding=None):
    if settings.lots_per_allocation == POLICY:
        overrides = snapshot.get('lot_overrides', ())
        return validate(binding, overrides, channel_enabled=snapshot.get('channel_lot_increases',False),
                        account_key=snapshot.get('account_key')) if binding is not None else allocation_lots(snapshot['equity_usd'], overrides)
    if binding is not None:
        raise ValueError('P2_EQUITY_SIZING_NOT_APPROVED')
    return number(settings.lots_per_allocation, positive=True)


def request_lots(settings, snapshot, request):
    if settings.lots_per_allocation == POLICY and 'equity_sizing' not in request:
        raise ValueError('P2_EQUITY_SIZING_BINDING_REQUIRED')
    base = lots(settings, snapshot, request.get('equity_sizing'))
    layout = request.get('group_layout')
    if not layout:
        return base
    from .group_sizing import volumes
    amounts = volumes(base, len(layout['provider_prices']), layout['volume_min'], layout['volume_step'])
    if request['allocation'] not in amounts:
        raise ValueError('P2_DEMO_VOLUME_INVALID')
    return amounts[request['allocation']]


def exceeds_cap(settings, risk):
    """The owner removed the fixed USD cap, not margin/ownership/broker checks."""
    return (settings.max_combined_risk_usd not in PRICE_POLICIES
            and number(risk) > number(settings.max_combined_risk_usd, positive=True))


def risk_limit(settings):
    return None if settings.max_combined_risk_usd in PRICE_POLICIES else settings.max_combined_risk_usd

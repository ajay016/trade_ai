"""Versioned owner equity tiers. No credentials, broker connection or orders."""
from decimal import Decimal

from trading_app.p2.shadow.inputs import number

POLICY = 'EQUITY_TIERS_V1'
PROVIDER_RISK = 'PROVIDER_SL_V1'
from trading_app.p2.demo.stop_distance import POLICY as DISTANCE_RISK
from trading_app.p2.demo.equity_stop import POLICY as EQUITY_STOP
PRICE_POLICIES = (PROVIDER_RISK, DISTANCE_RISK, EQUITY_STOP)
TIERS = (
    ('0', '0.01'), ('100', '0.02'), ('600', '0.03'), ('800', '0.04'),
    ('1000', '0.05'), ('1500', '0.06'), ('2000', '0.08'),
    ('3000', '0.10'), ('5000', '0.12'), ('6000', '0.15'),
    ('8000', '0.18'), ('10000', '0.25'),
)


def allocation_lots(equity):
    equity = number(equity, positive=True)
    return next(Decimal(lot) for threshold, lot in reversed(TIERS)
                if equity >= Decimal(threshold))


def freeze(equity):
    """One equity snapshot sizes BOTH allocations; never resize after leg one."""
    value = number(equity, positive=True)
    lot = allocation_lots(value)
    return dict(policy=POLICY, equity_usd=str(value), lots_per_allocation=str(lot),
                total_lots=str(lot * 2))


def validate(binding):
    if not isinstance(binding, dict) or binding != freeze(binding.get('equity_usd')):
        raise ValueError('P2_EQUITY_SIZING_BINDING_INVALID')
    return number(binding['lots_per_allocation'], positive=True)


def lots(settings, snapshot, binding=None):
    if settings.lots_per_allocation == POLICY:
        return validate(binding) if binding is not None else allocation_lots(snapshot['equity_usd'])
    if binding is not None:
        raise ValueError('P2_EQUITY_SIZING_NOT_APPROVED')
    return number(settings.lots_per_allocation, positive=True)


def request_lots(settings, snapshot, request):
    if settings.lots_per_allocation == POLICY and 'equity_sizing' not in request:
        raise ValueError('P2_EQUITY_SIZING_BINDING_REQUIRED')
    return lots(settings, snapshot, request.get('equity_sizing'))


def exceeds_cap(settings, risk):
    """The owner removed the fixed USD cap, not margin/ownership/broker checks."""
    return (settings.max_combined_risk_usd not in PRICE_POLICIES
            and number(risk) > number(settings.max_combined_risk_usd, positive=True))


def risk_limit(settings):
    return None if settings.max_combined_risk_usd in PRICE_POLICIES else settings.max_combined_risk_usd

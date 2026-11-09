"""Internal ingestion boundary only. No worker, network or order side effects."""
import hashlib
import json
from datetime import datetime, timedelta
from decimal import Decimal, InvalidOperation
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone
from trading.models import TradingAccount
from .models import Deal, Observation


def _record(model, account, values, allowed):
    if not isinstance(values, dict) or set(values) - allowed:
        raise ValidationError("Unexpected evidence fields; raw logs and credentials are not accepted")
    values = dict(values)
    when = values.get("occurred_at")
    if not isinstance(when, datetime) or timezone.is_naive(when) or when > timezone.now() + timedelta(seconds=30):
        raise ValidationError("Evidence requires an aware timestamp no later than the clock tolerance")
    if not isinstance(values.get("source_id"), str) or not values["source_id"].strip():
        raise ValidationError("A stable source identifier is required")
    # Normalized values make retries insensitive to Decimal/string serialization.
    digest = hashlib.sha256(json.dumps(values, sort_keys=True, default=str).encode()).hexdigest()
    with transaction.atomic():
        TradingAccount.objects.select_for_update().get(pk=account.pk)
        existing = model.objects.filter(account=account, source_id=values["source_id"]).first()
        if existing:
            if existing.digest != digest:
                raise ValidationError("Source identifier was reused with changed evidence")
            return existing, False
        obj = model(account=account, digest=digest, **values)
        obj.save()
        return obj, True


def record_deal(account, values):
    allowed = {"source_id", "occurred_at", "kind", "origin", "currency", "symbol", "side", "entry",
               "volume", "profit", "commission", "swap", "fee", "cashflow"}
    if not isinstance(values, dict):
        raise ValidationError("Evidence must be an object")
    data = dict(values)
    try:
        for name in ("volume", "profit", "commission", "swap", "fee", "cashflow"):
            data[name] = Decimal(str(data.get(name, 0)))
            if not data[name].is_finite():
                raise ValueError
            data[name] = data[name].normalize() if data[name] else Decimal(0)
    except (InvalidOperation, ValueError):
        raise ValidationError("Amounts must be finite decimals")
    if data["volume"] < 0:
        raise ValidationError("Volume cannot be negative")
    if data.get("kind") == "trade":
        if not data.get("symbol") or data.get("side") not in ("BUY", "SELL") or data.get("entry") not in ("in", "out", "inout") or data["volume"] <= 0 or data["cashflow"]:
            raise ValidationError("Trade evidence needs symbol, side, entry type and positive volume, without cash flow")
    elif data.get("kind") in ("cashflow", "adjust"):
        if any(data[n] for n in ("volume", "profit", "commission", "swap", "fee")) or any(data.get(n) for n in ("symbol", "side", "entry")):
            raise ValidationError("Cash flow must not be reported as trading performance")
    return _record(Deal, account, data, allowed)


def record_observation(account, values):
    allowed = {"source_id", "occurred_at", "status", "code", "operation", "retryable", "attempt", "broker_retcode", "correlation_id"}
    return _record(Observation, account, values, allowed)

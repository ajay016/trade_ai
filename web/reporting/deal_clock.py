"""Append-only clock correction for broker rows imported before UTC normalization."""
from datetime import datetime, timezone
from django.core.exceptions import ValidationError
from django.db.models.functions import Coalesce
from .models import Deal, DealClockCorrection
from .services import record_deal


def effective_deals():
    return Deal.objects.annotate(report_at=Coalesce('clock_correction__occurred_at','occurred_at'))


def report_at(deal):
    return getattr(deal, 'report_at', deal.occurred_at)


def record_captured_deal(account, payload, raw, clock, capture_digest):
    existing = Deal.objects.filter(account=account, source_id=payload['source_id']).first()
    if existing and existing.occurred_at != payload['occurred_at'] and clock != 'utc':
        legacy = dict(payload, occurred_at=datetime.fromtimestamp(raw['time_msc']/1000, timezone.utc))
        # Validate every original amount/identity through its existing digest.
        # Only the supported raw-server-to-UTC interpretation may differ.
        if existing.occurred_at != legacy['occurred_at']:
            raise ValidationError('Broker clock evidence conflicts with stored history')
        record_deal(account, legacy)
        correction = DealClockCorrection.objects.filter(deal=existing).first()
        if correction:
            if correction.occurred_at != payload['occurred_at'] or correction.source_clock != clock:
                raise ValidationError('Conflicting broker clock correction')
        else:
            DealClockCorrection.objects.create(deal=existing, occurred_at=payload['occurred_at'],
                source_clock=clock, capture_digest=capture_digest)
        return existing, False
    return record_deal(account, payload)

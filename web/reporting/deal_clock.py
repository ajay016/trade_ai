"""Append-only clock correction for broker rows imported before UTC normalization."""
from datetime import datetime, timezone
from django.core.exceptions import ValidationError
from django.db.models.functions import Coalesce
from .models import Deal, DealClockCorrection
from .services import deal_evidence, lock_report_target


def effective_deals():
    return Deal.objects.annotate(report_at=Coalesce('clock_correction__occurred_at','occurred_at'))


def report_at(deal):
    return getattr(deal, 'report_at', deal.occurred_at)


def captured_history(account, payloads, *, with_links=False):
    """Load the overlapping portion of a validated capture under the caller's account lock."""
    keys = [row['source_id'] for row in payloads]
    rows = Deal.objects.filter(account=account).select_related('clock_correction').order_by()
    if with_links:
        rows = rows.select_related('attribution', 'test_evidence')
    return {deal.source_id: deal for i in range(0, len(keys), 1000)
            for deal in rows.filter(source_id__in=keys[i:i+1000])}


def verify_captured_deal(account, payload, raw, clock, capture_digest, *, existing):
    if existing.account_id != account.pk or existing.source_id != payload['source_id']:
        raise ValidationError('Broker capture belongs to another account or deal')
    legacy = None
    if existing.occurred_at != payload['occurred_at'] and clock != 'utc':
        legacy = dict(payload, occurred_at=datetime.fromtimestamp(raw['time_msc']/1000, timezone.utc))
        # Validate every original amount/identity through its existing digest.
        # Only the supported raw-server-to-UTC interpretation may differ.
        if existing.occurred_at != legacy['occurred_at']:
            raise ValidationError('Broker clock evidence conflicts with stored history')
    if deal_evidence(legacy or payload)[1] != existing.digest:
        raise ValidationError('Source identifier was reused with changed evidence')
    if legacy:
        correction = getattr(existing, 'clock_correction', None)
        if correction:
            if correction.occurred_at != payload['occurred_at'] or correction.source_clock != clock:
                raise ValidationError('Conflicting broker clock correction')
        else:
            lock_report_target(account)
            DealClockCorrection.objects.create(deal=existing, occurred_at=payload['occurred_at'],
                source_clock=clock, capture_digest=capture_digest)

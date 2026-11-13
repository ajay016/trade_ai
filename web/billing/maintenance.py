"""Bounded product invoice maintenance; no payment, messaging or broker adapter."""
from datetime import timedelta
from django.db import transaction
from django.db.models import Exists, OuterRef
from django.utils import timezone
from .models import Subscription, Invoice
from .services import issue_invoice


def renewals(*, at=None, limit=100, ahead_hours=24):
    now = at or timezone.now()
    if timezone.is_naive(now) or type(limit) is not int or not 1 <= limit <= 1000 or type(ahead_hours) is not int or not 0 <= ahead_hours <= 168:
        raise ValueError("Use an aware timestamp, limit 1..1000 and ahead-hours 0..168")
    cutoff = now + timedelta(hours=ahead_hours)
    unpaid = Invoice.objects.filter(subscription_id=OuterRef("pk"),paid_at__isnull=True,review_required=False)
    candidates = list(Subscription.objects.filter(owner__is_active=True,paid_through__lte=cutoff,cancelled_at__isnull=True,package__billing_type='monthly')
        .annotate(has_unpaid=Exists(unpaid)).filter(has_unpaid=False)
        .order_by("paid_through","pk").values_list("pk",flat=True)[:limit])
    issued=skipped=0
    for sub_id in candidates:
        with transaction.atomic():
            # Competing jobs skip a leased row; recheck after locking because a
            # payment may have advanced the period since the candidate query.
            sub=Subscription.objects.select_for_update(skip_locked=True).filter(pk=sub_id).first()
            if sub is None or not sub.owner.is_active or not sub.paid_through or sub.paid_through>cutoff or sub.invoices.filter(paid_at__isnull=True,review_required=False).exists():
                skipped+=1
                continue
            issue_invoice(sub.pk,at=now)
            issued+=1
    return {"status":"BILLING_MAINTENANCE_COMPLETE","checked_at":now.isoformat(),
            "selected":len(candidates),"issued":issued,"skipped":skipped,
            "limit":limit,"ahead_hours":ahead_hours,"payments_sent":0,"orders_sent":0}

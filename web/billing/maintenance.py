"""Bounded product invoice maintenance; no payment, messaging or broker adapter."""
from datetime import timedelta
from django.db import transaction
from django.db.models import Exists, OuterRef
from django.utils import timezone
from .models import Subscription, Invoice
from .services import issue_invoice


RENEWAL_AHEAD_HOURS = Subscription.RENEWAL_NOTICE_DAYS * 24


def renewals(*, at=None, limit=100, ahead_hours=RENEWAL_AHEAD_HOURS):
    now = at or timezone.now()
    if timezone.is_naive(now) or type(limit) is not int or not 1 <= limit <= 1000 or type(ahead_hours) is not int or not 0 <= ahead_hours <= RENEWAL_AHEAD_HOURS:
        raise ValueError(f"Use an aware timestamp, limit 1..1000 and ahead-hours 0..{RENEWAL_AHEAD_HOURS}")
    cutoff = now + timedelta(hours=ahead_hours)
    unpaid = Invoice.objects.filter(subscription_id=OuterRef("pk"),paid_at__isnull=True).exclude(review_required=True, review_reason__in=Invoice.WITHDRAWN_REASONS)
    def eligible(subscriptions):
        return subscriptions.filter(
            owner__is_active=True, payment_hold=False, paid_through__lte=cutoff,
            cancelled_at__isnull=True, package__billing_type='monthly',
        ).filter(~Exists(unpaid))

    candidates = list(eligible(Subscription.objects).order_by('paid_through','pk').values_list('pk', flat=True)[:limit])
    issued=skipped=0
    for sub_id in candidates:
        with transaction.atomic():
            # Competing jobs skip a leased row; recheck after locking because a
            # payment may have advanced the period since the candidate query.
            locked = Subscription.objects.select_for_update(skip_locked=True, of=('self',))
            sub = eligible(locked).filter(pk=sub_id).first()
            if sub is None:
                skipped+=1
                continue
            issue_invoice(sub.pk,at=now)
            issued+=1
    return {"status":"BILLING_MAINTENANCE_COMPLETE","checked_at":now.isoformat(),
            "selected":len(candidates),"issued":issued,"skipped":skipped,
            "limit":limit,"ahead_hours":ahead_hours,"payments_sent":0,"orders_sent":0}

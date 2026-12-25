"""Owner adjustments to one unpaid trial, independent of global trial policy."""
from datetime import datetime, timedelta, timezone as utc

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from operations.capacity import lock_pool
from operations.models import TrialNotification
from operations.trial_release import refresh_trial
from .background import capacity_changed, request_work
from .models import BillingAudit, Subscription
from .services import root_required, subscription_revision

ACTIONS = {"extend": "trial_extended", "shorten": "trial_shortened", "end": "trial_ended"}


def editable(sub, now):
    return bool(sub and sub.trial_start and sub.trial_end and sub.trial_start <= now
                and not (sub.owner.ever_paid_at or sub.paid_through or sub.profit_started_at
                         or sub.cancelled_at or sub.payment_hold))


def controls(sub, now, revision=None):
    if editable(sub, now):
        return {"id": str(sub.pk), "start": sub.trial_start.isoformat(), "end": sub.trial_end.isoformat(),
                "active": sub.trial_end > now, "revision": revision or subscription_revision(sub)}


def save_change(actor, sub, action, deadline, reason, now):
    """Caller holds the subscription lock. The notice and audit commit together."""
    if not isinstance(reason, str) or not 1 <= len(reason.strip()) <= 300:
        raise ValidationError("Enter an internal reason of up to 300 characters.")
    before = sub.trial_end
    sub.trial_end = deadline
    sub.save(update_fields=["trial_end"])
    audit = BillingAudit.objects.create(
        actor=actor, subscription=sub, action=ACTIONS[action], reason=reason.strip(),
        before={"trial_end": before.isoformat()},
        after={"trial_end": deadline.isoformat(), "trial_start": sub.trial_start.isoformat(),
               "package": sub.package.name},
    )
    TrialNotification.objects.create(change=audit, kind="change", destination=sub.owner.email, retry_at=now)
    request_work("capacity_mail")
    return audit


def parse_deadline(value):
    try:
        result = datetime.strptime(value, "%Y-%m-%dT%H:%M").replace(tzinfo=utc.utc)
        if result.strftime("%Y-%m-%dT%H:%M") == value:
            return result
    except (ValueError, TypeError):
        pass
    raise ValidationError("Choose a valid date and time in UTC.")


@transaction.atomic
def adjust(actor, subscription_id, *, action, expected_revision, reason, end_at=None, confirmed=False):
    root_required(actor)
    # The expiry worker takes the fleet lock first. Check time and revision only
    # after acquiring both locks so a racing payment or second click cannot win.
    lock_pool()
    sub = Subscription.objects.select_for_update(of=("self", "owner")).select_related(
        "owner", "package").get(pk=subscription_id)
    now = timezone.now()
    if subscription_revision(sub) != expected_revision:
        raise ValidationError("The trial changed. Refresh and review the current deadline.", code="stale")
    if not editable(sub, now):
        raise ValidationError("This subscription has no adjustable free trial.")
    if (not sub.owner.is_active or not sub.owner.email
            or (settings.REQUIRE_VERIFIED_EMAIL and not sub.owner.email_verified_at)):
        raise ValidationError("The customer needs an active account with a verified email address.")
    active = sub.trial_end > now
    if action == "end":
        if not active or confirmed is not True or end_at is not None:
            raise ValidationError("Confirm that you want to end this active trial now.")
        deadline = now
    elif action in ("extend", "shorten"):
        deadline = parse_deadline(end_at)
        current = sub.trial_end.replace(second=0, microsecond=0)
        if deadline <= now or deadline == current:
            raise ValidationError("Choose a different future time, or use End trial now.")
        if (action == "extend") != (deadline > current):
            raise ValidationError("The selected date does not match the requested change.")
        if deadline > max(sub.trial_end, now) + timedelta(days=366):
            raise ValidationError("Extend by up to 366 days at a time.")
    else:
        raise ValidationError("Choose a trial action.")
    audit = save_change(actor, sub, action, deadline, reason, now)
    if action == "end" or not active:
        refresh_trial(sub.owner_id, now)
        capacity_changed()
    return sub, audit

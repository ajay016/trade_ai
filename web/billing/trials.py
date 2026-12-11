"""Customer trial requests, owner decisions and atomic fleet reservations."""
from datetime import timedelta
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import OperationalError, transaction
from django.db.models import Case, CharField, F, Value, When
from django.utils import timezone

from operations.capacity import accepting_hosts, booking_plan, eligible_hosts, lock_pool, reconcile
from operations.models import CapacitySettings, TrialNotification, TrialRequest, WindowsSeat
from .models import BillingAudit, BillingPolicy, PackageVersion, Subscription
from .services import root_required

WAIT_MESSAGE = ('We’ve received your free trial request. Reviews usually take 1–2 days. '
                'We’ll email you when your trial is approved and you can add your MT5 account.')
FILTERS = {'pending':'Pending', 'active':'Active', 'expired':'Expired', 'subscribed':'Package subscribed', 'declined':'Declined'}


def requests(at=None):
    return TrialRequest.objects.select_related('owner', 'package', 'host', 'decided_by').annotate(status=Case(
        When(owner__ever_paid_at__isnull=False, then=Value('subscribed')),
        When(state__in=('approved','legacy'), owner__subscription__trial_end__gt=at or timezone.now(),
             owner__subscription__cancelled_at=None, then=Value('active')),
        When(state__in=('approved','legacy'), then=Value('expired')), default=F('state'), output_field=CharField()))


def pending():
    return TrialRequest.objects.filter(state='pending', owner__ever_paid_at=None)


def queue_alerts(item, now):
    config = CapacitySettings.objects.filter(pk=1).first() or CapacitySettings()
    addresses = get_user_model().objects.filter(is_superuser=True, is_active=True).values_list('email', flat=True)
    destinations = {('owner_email', email.strip().lower()) for email in [*addresses, *config.extra_emails.split()] if email.strip()}
    if config.telegram_enabled:
        destinations.add(('telegram', 'configured chat'))
    TrialNotification.objects.bulk_create([TrialNotification(request=item, kind=kind, destination=dest, retry_at=now)
                                          for kind, dest in sorted(destinations)], ignore_conflicts=True)
    from .background import request_work
    request_work("capacity_mail")


def validate(owner, package, sub, policy):
    from .commercial import trial_available
    if (not owner.is_active or owner.is_superuser or not owner.email or
            (settings.REQUIRE_VERIFIED_EMAIL and owner.email_verified_at is None) or
            not package.active or not trial_available(owner, sub, policy)):
        raise ValidationError('A new trial is unavailable for this customer or package.')


@transaction.atomic
def request_trial(owner, package_id, at=None, *, requested_slots=None):
    owner = get_user_model().objects.select_for_update().get(pk=owner.pk)
    item = TrialRequest.objects.filter(owner=owner).first()
    if item and item.state == 'pending' and not owner.ever_paid_at:
        return item
    if item:
        raise ValidationError('A free trial has already been requested.')
    package = PackageVersion.objects.filter(pk=package_id, active=True).first()
    if package is None:
        raise ValidationError('Choose a current package.')
    policy, _ = BillingPolicy.objects.get_or_create(pk=1)
    sub = Subscription.objects.filter(owner=owner).first()
    validate(owner, package, sub, policy)
    slots = policy.trial_account_limit if requested_slots is None else requested_slots
    if type(slots) is not int or not 1 <= slots <= policy.trial_account_limit:
        raise ValidationError('Choose an allowance within the trial policy.')
    item = TrialRequest.objects.create(owner=owner, package=sub.package if sub else package, slots=slots)
    queue_alerts(item, at or timezone.now())
    return item


def available_hosts(slots, at=None):
    now = at or timezone.now()
    hosts = list(eligible_hosts().order_by('pk'))
    plan = booking_plan(hosts, now)
    return sorted(((h, plan.free[h.pk]) for h in hosts if plan.free.get(h.pk, 0) >= slots),
                  key=lambda pair: (-pair[1], pair[0].pk))


@transaction.atomic
def decide(actor, pk, action, host_id=None, *, days=None, at=None):
    root_required(actor)
    if action not in ('approve', 'decline'):
        raise ValidationError('Choose approve or decline.')
    now = at or timezone.now()
    owner_id = TrialRequest.objects.values_list('owner_id', flat=True).get(pk=pk)
    lock_pool()
    owner = get_user_model().objects.select_for_update().get(pk=owner_id)
    # A payment adapter may already hold the subscription and need its owner.
    # Release the admission lock promptly and let that payment finish.
    try:
        sub = Subscription.objects.select_for_update(nowait=True).filter(owner_id=owner_id).first()
    except OperationalError as exc:
        if getattr(exc.__cause__, 'sqlstate', None) != '55P03':
            raise
        raise ValidationError('Another billing change is being saved. Retry this review in a moment.') from exc
    item = TrialRequest.objects.select_for_update(of=('self',)).select_related('package').get(pk=pk)
    if owner.ever_paid_at:
        raise ValidationError('This customer already subscribed to a paid package.')
    desired = 'approved' if action == 'approve' else 'declined'
    if item.state == desired:
        return item
    if item.state != 'pending':
        raise ValidationError('This request has already been decided.')
    if action == 'approve':
        policy, _ = BillingPolicy.objects.get_or_create(pk=1)
        validate(owner, item.package, sub, policy)
        if not 1 <= item.slots <= policy.trial_account_limit:
            raise ValidationError('The requested allowance exceeds the current trial policy. The request is still pending.')
        duration = policy.trial_days if days is None else days
        if type(duration) is not int or not 1 <= duration <= 366:
            raise ValidationError('Invalid trial duration.')
        # First satisfy existing paid demand under the same admission lock.
        state = reconcile(now)
        free = state[0] if state else {}
        hosts = [h for h in accepting_hosts(now) if free.get(h.pk, 0) >= item.slots
                 and (host_id is None or str(h.pk) == str(host_id))]
        if not hosts:
            raise ValidationError('No eligible server has enough free slots. This trial request is still pending.')
        host = min(hosts, key=lambda h: (-free[h.pk], h.pk))
        sub = sub or Subscription(owner=owner, package=item.package, slots=item.slots)
        sub.approved_trial_slots = item.slots
        sub.trial_start, sub.trial_end = now, now + timedelta(days=duration)
        sub.save()
        item.host, item.host_label = host, host.display_name or host.name
        WindowsSeat.objects.bulk_create([WindowsSeat(owner=owner, host=host) for _ in range(item.slots)])
        BillingAudit.objects.create(actor=actor, subscription=sub, action='trial_granted',
                                    after={'host':str(host.pk),'slots':item.slots,'trial_end':sub.trial_end.isoformat()})
        TrialNotification.objects.get_or_create(request=item, kind='approved', destination=owner.email,
                                                defaults={'retry_at':now})
        from .background import request_work
        request_work("capacity_mail")
    item.state, item.decided_by, item.decided_at = desired, actor, now
    item.save()
    return item

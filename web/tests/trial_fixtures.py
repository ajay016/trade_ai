from datetime import timedelta
from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import transaction
from billing.services import root_required
from django.contrib.auth import get_user_model
from django.utils import timezone
from billing.trials import decide, request_trial
from billing.models import BillingAudit, BillingPolicy, Subscription
from operations.models import BrokerTerminalTemplate, WorkerHost


def trial_host(actor=None, at=None, capacity=10):
    if actor is None:
        actor = get_user_model().objects.filter(is_superuser=True).first()
    if actor is None:
        actor = get_user_model().objects.create_superuser('trial-fixture-owner', 'trial-owner@example.test')
    host, _ = WorkerHost.objects.update_or_create(name=settings.LOCAL_MT5_NODE, defaults={
        'mode':'mt5_readonly', 'capacity':capacity, 'heartbeat_at':at or timezone.now(), 'enabled':True})
    BrokerTerminalTemplate.objects.get_or_create(host=host, broker='*', defaults={'actor':actor,'size':100})
    return actor, host


def active_trial(owner, package, at=None):
    actor, _ = trial_host(at=at)
    if not owner.email:
        owner.email = f'{owner.username}@example.test'
        owner.save(update_fields=['email'])
    if not owner.email_verified_at:
        owner.email_verified_at = at or timezone.now()
        owner.save(update_fields=['email_verified_at'])
    item = request_trial(owner, package.pk, at=at)
    decide(actor, item.pk, 'approve', at=at)
    return Subscription.objects.get(owner=owner)


@transaction.atomic
def legacy_trial(actor, owner, package, slots=1, days=None, at=None):
    """Create a pre-approval subscription for legacy lifecycle and isolated MT5 fixtures."""
    root_required(actor)
    now = at or timezone.now()
    owner = get_user_model().objects.select_for_update().get(pk=owner.pk)
    package = type(package).objects.select_for_update().get(pk=package.pk)
    policy, _ = BillingPolicy.objects.get_or_create(pk=1)
    duration = policy.trial_days if days is None else days
    if owner.ever_paid_at or not policy.trial_enabled or type(duration) is not int or duration <= 0 or not package.active:
        raise ValidationError("Trial is not eligible")
    package.cost(slots)
    if slots > policy.trial_account_limit:
        raise ValidationError(f'The trial account limit is {policy.trial_account_limit}.')
    if Subscription.objects.filter(owner=owner).exists():
        raise ValidationError("Subscription already exists; extend its trial instead")
    sub = Subscription.objects.create(owner=owner, package=package, slots=slots,
                                      trial_start=now, trial_end=now+timedelta(days=duration))
    BillingAudit.objects.create(actor=actor,subscription=sub,action="trial_granted",reason="Root granted trial",
                                after={"trial_end":sub.trial_end.isoformat(),"days":duration,"package":str(package.pk)})
    return sub

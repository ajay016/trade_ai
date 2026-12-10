"""Fence expired trial accounts centrally and reclaim confirmed private terminals."""
from uuid import uuid4

from django.db import transaction
from django.db.models import F, Q
from django.utils import timezone

from billing.customer_access import trading_access
from billing.models import Subscription
from .models import (AccountLease, AccountRuntimeControl, AccountWorker, ParkedTerminal,
                     TerminalPreparation, TrialTerminalRelease, WindowsSeat)


def expired(sub, now):
    return (sub and sub.trial_end and sub.trial_end <= now and not sub.paid_through
            and not sub.profit_started_at and not sub.owner.is_superuser
            and trading_access(sub.owner, sub, now)['state'] == 'expired')


@transaction.atomic
def refresh_trial(owner_id, now):
    from .capacity import lock_pool
    lock_pool()
    sub = Subscription.objects.select_for_update(of=('self',)).select_related('owner', 'package').filter(owner_id=owner_id).first()
    jobs = TrialTerminalRelease.objects.filter(account__owner_id=owner_id)
    if not expired(sub, now):
        if sub and trading_access(sub.owner, sub, now)['state'] in ('paid', 'grace', 'trial', 'complimentary'):
            jobs = jobs.filter(Q(claimed_at=None) | Q(confirmed_at__isnull=False))
            AccountWorker.objects.filter(pk__in=jobs.filter(restore_observer=True).values('pk'),
                                         code='TRIAL_ACCESS_ENDED').update(enabled=True, code='WAITING_FOR_CHECK')
            jobs.delete()
        return
    workers = AccountWorker.objects.select_for_update().filter(account__owner_id=owner_id)
    for worker in workers:
        job, created = jobs.get_or_create(account_id=worker.pk, defaults={
            'deadline': sub.trial_end, 'restore_observer': worker.enabled})
        if not created and job.deadline != sub.trial_end:
            job.deadline, job.revision = sub.trial_end, uuid4()
            job.claimed_at = job.confirmed_at = None
            job.save(update_fields=['deadline', 'revision', 'claimed_at', 'confirmed_at'])
        if worker.enabled or worker.code != 'TRIAL_ACCESS_ENDED':
            AccountWorker.objects.filter(pk=worker.pk).update(enabled=False, code='TRIAL_ACCESS_ENDED',
                                                               generation=F('generation') + 1)
        control, _ = AccountRuntimeControl.objects.get_or_create(account_id=worker.pk)
        if control.desired != 'stopped' or control.close_command_id:
            AccountRuntimeControl.objects.filter(pk=worker.pk).update(desired='stopped', close_command=None,
                                                                      revision=F('revision') + 1, updated_at=now)
    AccountLease.objects.filter(account__owner_id=owner_id, expires_at__gt=now).update(expires_at=now)
    WindowsSeat.objects.filter(owner_id=owner_id).delete()


def sweep(now):
    from django.db.models import Exists, OuterRef
    # Revisit a released account only if access, its worker or its deadline changed.
    unfenced = AccountWorker.objects.filter(account__owner_id=OuterRef('owner_id')).filter(
        Q(account__trialterminalrelease__isnull=True) | Q(enabled=True) |
        ~Q(account__trialterminalrelease__deadline=OuterRef('trial_end')))
    due = Subscription.objects.filter(trial_end__lte=now, paid_through=None, profit_started_at=None,
                                      owner__is_superuser=False).filter(Exists(unfenced))
    from billing.models import CustomerAccessGrant
    grants = CustomerAccessGrant.objects.filter(kind='free', ended_at=None).values('email')
    restore = Subscription.objects.filter(owner__tradingaccount__trialterminalrelease__isnull=False).filter(
        Q(trial_end__gt=now) | Q(trial_end=None) | Q(paid_through__gt=now) | Q(profit_started_at__isnull=False) |
        Q(owner__email__in=grants))
    for owner_id in set(due.values_list('owner_id', flat=True)) | set(restore.values_list('owner_id', flat=True)):
        refresh_trial(owner_id, now)


def require_available_for_setup(account_id):
    from django.core.exceptions import ValidationError
    job = TrialTerminalRelease.objects.select_for_update().filter(pk=account_id).first()
    if job and job.claimed_at and not job.confirmed_at:
        raise ValidationError('Your previous terminal is finishing shutdown. Setup can resume after confirmation.')


def remote_jobs(host):
    return TrialTerminalRelease.objects.filter(confirmed_at=None, account__terminalpreparation__slot__host=host,
        account__terminalpreparation__slot__parked__isnull=True).exclude(
        account__terminalpreparation__code='EXISTING_OBSERVER_PREPARED').order_by('deadline', 'pk')


def claim_remote(host, account_id, revision, now):
    from worker_gateway.security import Rejected
    job = remote_jobs(host).select_for_update(of=('self',)).filter(pk=account_id, revision=revision).first()
    if not job:
        raise Rejected('STALE_RELEASE', 409)
    if job.claimed_at is None:
        sub = Subscription.objects.select_related('owner', 'package').filter(owner_id=job.account.owner_id).first()
        if not expired(sub, now) or sub.trial_end != job.deadline:
            raise Rejected('STALE_RELEASE', 409)
        job.claimed_at = now
        job.save(update_fields=['claimed_at'])
    return {'status': 'RELEASE_AUTHORIZED'}


def confirm_remote(host, account_id, revision, now):
    from worker_gateway.security import Rejected
    job = remote_jobs(host).select_for_update(of=('self',)).filter(pk=account_id, revision=revision).first()
    if not job:
        raise Rejected('STALE_RELEASE', 409)
    if not job.claimed_at:
        raise Rejected('STALE_RELEASE', 409)
    prep = TerminalPreparation.objects.select_related('slot').get(pk=account_id)
    # The authenticated assigned host confirms that it stopped the private executable.
    ParkedTerminal.objects.create(slot=prep.slot, was_enabled=prep.slot.enabled)
    prep.slot.enabled = False
    prep.slot.save(update_fields=['enabled'])
    job.confirmed_at = now
    job.save(update_fields=['confirmed_at'])
    from .capacity import reconcile
    transaction.on_commit(reconcile, robust=True)
    return {'status': 'RELEASED'}

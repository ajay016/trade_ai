"""Fence expired trial accounts centrally and reclaim confirmed private terminals."""
from uuid import uuid4
from datetime import timedelta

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
    jobs = TrialTerminalRelease.objects.filter(account__owner_id=owner_id, reason='trial')
    if not expired(sub, now):
        if sub and trading_access(sub.owner, sub, now)['state'] in ('paid', 'grace', 'trial', 'complimentary'):
            jobs = jobs.filter(Q(claimed_at=None) | Q(confirmed_at__isnull=False))
            AccountWorker.objects.filter(pk__in=jobs.filter(restore_observer=True).values('pk'),
                                         code='TRIAL_ACCESS_ENDED').update(enabled=True, code='WAITING_FOR_CHECK')
            jobs.delete()
        return
    # An expired trial supersedes a previous paid reduction. A shutdown already
    # claimed by a worker keeps its revision until the physical receipt arrives.
    older = TrialTerminalRelease.objects.filter(account__owner_id=owner_id,reason='downgrade')
    older.filter(claimed_at=None).delete()
    older.filter(confirmed_at__isnull=False).delete()
    workers = AccountWorker.objects.select_for_update(of=('self',)).filter(account__owner_id=owner_id, account__team_included=False)
    for worker in workers:
        job, created = TrialTerminalRelease.objects.get_or_create(account_id=worker.pk, defaults={
            'deadline': sub.trial_end, 'restore_observer': worker.enabled})
        if not created and job.reason == 'trial' and job.deadline != sub.trial_end and (not job.claimed_at or job.confirmed_at):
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
    AccountLease.objects.filter(account__owner_id=owner_id, account__team_included=False, expires_at__gt=now).update(expires_at=now)
    WindowsSeat.objects.filter(owner_id=owner_id).exclude(account__team_included=True).delete()


def sweep(now):
    from django.db.models import Exists, OuterRef
    # Revisit a released account only if access, its worker or its deadline changed.
    unfenced = AccountWorker.objects.filter(account__owner_id=OuterRef('owner_id'), account__team_included=False).filter(
        Q(account__trialterminalrelease__isnull=True) | Q(enabled=True) |
        ~Q(account__trialterminalrelease__deadline=OuterRef('trial_end')))
    due = Subscription.objects.filter(trial_end__lte=now, paid_through=None, profit_started_at=None,
                                      owner__is_superuser=False).filter(Exists(unfenced))
    from billing.models import CustomerAccessGrant
    grants = CustomerAccessGrant.objects.filter(kind='free', ended_at=None).values('email')
    restore = Subscription.objects.filter(owner__tradingaccount__trialterminalrelease__reason='trial').filter(
        Q(trial_end__gt=now) | Q(trial_end=None) | Q(paid_through__gt=now) | Q(profit_started_at__isnull=False) |
        Q(owner__email__in=grants))
    for owner_id in set(due.values_list('owner_id', flat=True)) | set(restore.values_list('owner_id', flat=True)):
        refresh_trial(owner_id, now)


def require_available_for_setup(account_id):
    from django.core.exceptions import ValidationError
    job = TrialTerminalRelease.objects.select_for_update().filter(pk=account_id).first()
    from billing.models import PackageAccountChoice
    if PackageAccountChoice.objects.filter(pk=account_id,hosting_retained=False).exists():
        raise ValidationError('This account is outside your current hosting allowance.')
    if job and job.claimed_at and not job.confirmed_at:
        raise ValidationError('Your previous terminal is finishing shutdown. Setup can resume after confirmation.')


def remote_jobs(host, reason='trial', *, imported=False):
    kind = Q(account__terminalpreparation__code='EXISTING_OBSERVER_PREPARED')
    return TrialTerminalRelease.objects.filter(kind if imported else ~kind, reason=reason, confirmed_at=None,
        account__terminalpreparation__slot__host=host, account__terminalpreparation__slot__parked__isnull=True
        ).order_by('deadline', 'pk')


def fresh_flat(worker, now):
    return (worker and worker.code == 'READ_ONLY_READY' and worker.last_success_at
            and now - timedelta(seconds=90) <= worker.last_success_at <= now
            and isinstance(worker.snapshot, dict)
            and all(type(worker.snapshot.get(k)) is int and worker.snapshot[k] == 0
                    for k in ('positions','pending')))


def without_management(now):
    # A private preparation that never logged in or ran a worker has no
    # existing TradeHum position management to preserve. Exclude checks in flight.
    return (Q(account__brokerenrollment__verified_at=None,account__accountworker__last_success_at=None,
              account__accountprocess__isnull=True, account__accountexecutionapproval__isnull=True)
            & (Q(account__accountruntimecontrol__isnull=True) | Q(account__accountruntimecontrol__desired='stopped'))
            & (Q(account__brokerenrollment__lease_until=None) | Q(account__brokerenrollment__lease_until__lte=now))
            & (Q(account__accountworker__lease_until=None) | Q(account__accountworker__lease_until__lte=now))
            & (Q(account__accountlease__expires_at=None) | Q(account__accountlease__expires_at__lte=now)))


def fence_downgrade(job, now):
    from billing.models import PackageAccountChoice
    if not PackageAccountChoice.objects.filter(pk=job.pk,hosting_retained=False).exists():
        return False
    worker = AccountWorker.objects.select_for_update().filter(pk=job.pk).first()
    if worker is None:
        return False
    if not fresh_flat(worker, now) and not TrialTerminalRelease.objects.filter(pk=job.pk).filter(without_management(now)).exists():
        return False
    job.restore_observer = worker.enabled
    worker.enabled, worker.code = False, 'PACKAGE_ALLOWANCE_REDUCED'
    worker.generation += 1
    worker.save(update_fields=['enabled','code','generation'])
    control, _ = AccountRuntimeControl.objects.get_or_create(pk=job.pk)
    control.desired, control.close_command, control.revision = 'stopped', None, control.revision + 1
    control.save(update_fields=['desired','close_command','revision'])
    AccountLease.objects.filter(pk=job.pk,expires_at__gt=now).update(expires_at=now)
    job.claimed_at = now
    job.save(update_fields=['claimed_at','restore_observer'])
    return True


def claim_remote(host, account_id, revision, now, reason='trial', *, imported=False):
    from worker_gateway.security import Rejected
    # Serialize with extension, settlement and retained-account selection.
    sub = Subscription.objects.select_for_update(of=('self',)).select_related('owner','package').filter(
        owner__tradingaccount__pk=account_id).first()
    job = remote_jobs(host, reason, imported=imported).select_for_update(of=('self',)).filter(pk=account_id, revision=revision).first()
    if not job:
        raise Rejected('STALE_RELEASE', 409)
    if job.claimed_at is None and reason == 'downgrade':
        if not fence_downgrade(job, now):
            raise Rejected('WAITING_FOR_FLAT_ACCOUNT',409)
    if job.claimed_at is None:
        if not expired(sub, now) or sub.trial_end != job.deadline:
            raise Rejected('STALE_RELEASE', 409)
        job.claimed_at = now
        job.save(update_fields=['claimed_at'])
    return {'status': 'RELEASE_AUTHORIZED'}


def confirm_remote(host, account_id, revision, now, reason='trial', *, imported=False):
    from worker_gateway.security import Rejected
    kind = Q(account__terminalpreparation__code='EXISTING_OBSERVER_PREPARED')
    job = TrialTerminalRelease.objects.select_for_update(of=('self',)).filter(kind if imported else ~kind,
        pk=account_id, revision=revision, reason=reason, account__terminalpreparation__slot__host=host).first()
    if job and job.confirmed_at:
        return {'status':'RELEASED'}
    from .models import PreparationEvent
    receipt = dict(preparation_id=account_id, code='TERMINAL_RELEASE_CONFIRMED',
                   detail=f'{reason} {host.pk} {revision}')
    if not job:
        # A renewed entitlement can remove the job before a lost response is retried.
        if PreparationEvent.objects.filter(**receipt).exists():
            return {'status':'RELEASED'}
        raise Rejected('STALE_RELEASE', 409)
    if not job.claimed_at:
        raise Rejected('STALE_RELEASE', 409)
    prep = TerminalPreparation.objects.select_related('slot').get(pk=account_id)
    PreparationEvent.objects.create(**receipt, actor_id=prep.actor_id, source='system')
    # The authenticated assigned host confirms that it stopped the private executable.
    ParkedTerminal.objects.create(slot=prep.slot, was_enabled=prep.slot.enabled)
    prep.slot.enabled = False
    prep.slot.save(update_fields=['enabled'])
    job.confirmed_at = now
    job.save(update_fields=['confirmed_at'])
    if reason == 'downgrade':
        from billing.models import PackageAccountChoice
        from billing.downgrade import restore_covered
        if PackageAccountChoice.objects.filter(pk=account_id, hosting_retained=True).exists():
            restore_covered([account_id])
    from billing.background import capacity_changed
    capacity_changed()
    return {'status': 'RELEASED'}

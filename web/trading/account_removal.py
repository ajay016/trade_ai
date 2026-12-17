"""Remove only records belonging to the confirmed account, in one transaction."""
from datetime import timedelta
from functools import partial
import logging
from concurrent.futures import ThreadPoolExecutor
from django.core.exceptions import ValidationError
from django.db import connections, transaction
from django.db.models import F
from django.utils import timezone
from operations import models as op
from operations.manifest_cleanup import retry_manifest_cleanup, schedule_manifest_cleanup
from reporting import models as reports
from worker_gateway import models as gw
from .models import TradingAccount


def discard_registration(actor, account_id):
    """Release a newly created conflicting registration; retain the profile-level debt link."""
    from .account_lock import account_change

    with account_change(account_id), transaction.atomic():
        account = TradingAccount.objects.select_for_update().get(pk=account_id, owner=actor, partner_status='conflict')
        if op.AccountConfiguration.objects.filter(account=account).exists() or op.AccountRuntimeControl.objects.filter(account=account).exists():
            raise ValidationError('Account registration blocked. Recover your original profile or contact support.')
        return _remove(actor, account.pk, account.label)


def discard_rejected_login(actor, account_id, request_id, code):
    """Release the submitting user's new reservation after a definitive login rejection."""
    from .account_lock import account_change

    with account_change(account_id), transaction.atomic():
        account = TradingAccount.objects.select_for_update().filter(
            pk=account_id, owner=actor, creation_request_id=request_id, identity_fingerprint__isnull=True,
            partner_status__in=('', 'pending')).first()
        if not account:
            return False
        if code not in ('BROKER_LOGIN_REJECTED', 'NOT_REAL', 'NOT_DEMO'):
            return False
        if op.BrokerEnrollment.objects.select_for_update().filter(account=account).exclude(
                code=code, verified_at__isnull=True).exists():
            return False
        if (op.AccountConfiguration.objects.filter(account=account).exists()
                or op.AccountRuntimeControl.objects.filter(account=account).exists()
                or op.EnrollmentEvent.objects.filter(enrollment_id=account_id,
                    code__in=('DEMO_LOGIN_VERIFIED', 'LIVE_LOGIN_VERIFIED')).exists()):
            return False
        _remove(actor, account_id, account.label)
        return True


def remove(actor,account_id,confirmed):
    from .account_lock import account_change
    with account_change(account_id):
        return _remove(actor,account_id,confirmed)


@transaction.atomic
def confirm_removal(actor, account, label, *, schedule=True):
    """Fence the account and persist the request. Never wait for MT5 or file removal."""
    if (actor.is_active and account.label == label and
            op.AccountDeletion.objects.filter(pk=account.pk, account__in=TradingAccount.visible_to(actor),
                                              account__label=label).exists()):
        return True
    account = TradingAccount.visible_to(actor).select_for_update().get(pk=account.pk)
    if not actor.is_active or label != account.label:
        raise ValidationError('Enter the exact account name shown above.')
    now = timezone.now()
    _, created = op.AccountDeletion.objects.get_or_create(account=account, defaults={'retry_at': now})
    if not created:
        return True

    # Revoke new work before acknowledgement, including stale dispatches and recovery.
    op.AccountWorker.objects.filter(account=account).update(
        enabled=False, code='DELETION_PENDING', token=None, lease_until=None, generation=F('generation') + 1)
    op.AccountRuntimeControl.objects.filter(account=account).update(
        desired='stopped', close_command=None, revision=F('revision') + 1, updated_at=now)
    op.AccountLease.objects.filter(account=account).update(expires_at=now)
    from operations.account_credentials import scoped_keys
    scoped_keys(account.pk).update(active=False)
    for model in (op.AccountExecutionApproval, op.SignalRoute, op.LiveSignalRoute):
        model.objects.filter(account=account).update(enabled=False)
    op.PendingAccountSetup.objects.filter(account=account).delete()
    op.BrokerEnrollment.objects.filter(account=account).update(
        enabled=False, code='DELETION_PENDING', token=None, lease_until=None, protected_secret=b'')
    op.AccountConfiguration.objects.filter(account=account).update(check_token=None, check_until=None)
    op.TerminalTransfer.objects.filter(account=account, finished_at=None).update(
        phase='cancelled', finished_at=now, sealed_source_login=b'')
    op.WindowsSeat.objects.filter(account=account).delete()
    if schedule:
        transaction.on_commit(partial(wake_deletion, account.pk), robust=True)
    return True


# The local Windows installation can run without a Celery broker. Its host sweep
# also drains the database queue after a process exit or an interrupted request.
_local_deletions = ThreadPoolExecutor(max_workers=1, thread_name_prefix='account-removal')


def wake_deletion(account_id):
    from billing.background import request_work
    if not request_work('capacity'):
        _local_deletions.submit(_local_pass, account_id)


def _local_pass(account_id):
    try:
        process_deletions(account_id=account_id)
    finally:
        connections.close_all()


def process_deletions(*, account_id=None, limit=10):
    from .account_lock import account_change
    retry_manifest_cleanup(account_id=account_id, limit=limit)
    due = op.AccountDeletion.objects.filter(retry_at__lte=timezone.now())
    if account_id is not None:
        due = due.filter(pk=account_id)
    for key in list(due.order_by('retry_at', 'pk').values_list('pk', flat=True)[:limit]):
        try:
            with account_change(key, deleting=True), transaction.atomic():
                account = TradingAccount.objects.select_for_update().filter(pk=key).first()
                if account and op.AccountDeletion.objects.filter(pk=key).exists():
                    _erase_records(account)
        except Exception:
            # Retry a single failed account without rolling back other users' cleanups.
            logging.getLogger(__name__).exception('Account removal deferred for %s', key)
            op.AccountDeletion.objects.filter(pk=key).update(
                retrying=True, retry_at=timezone.now() + timedelta(seconds=10))


@transaction.atomic
def _remove(actor,account_id,confirmed):
    account=TradingAccount.visible_to(actor).select_for_update().get(pk=account_id)
    if not actor.is_active or confirmed!=account.label:
        raise ValidationError('Type the account label to confirm deletion.')
    now=timezone.now()
    # An observer can claim this row independently of the lifecycle advisory lock.
    worker = op.AccountWorker.objects.select_for_update().filter(account=account).first()
    runtime=op.AccountRuntimeControl.objects.filter(account=account)
    if (runtime.exclude(desired='stopped').exists() or op.AccountLease.objects.filter(account=account,expires_at__gt=now).exists()
            or op.AccountProcess.objects.filter(account=account,state__in=('STARTING','STOPPING','UNKNOWN','ORPHANED','RUNNING','RECOVERING')).exists()
            or op.AccountConfiguration.objects.filter(account=account,check_until__gt=now).exists()
            or op.BrokerEnrollment.objects.filter(account=account,lease_until__gt=now).exists()
            or (worker and worker.lease_until and worker.lease_until > now)):
        raise ValidationError('Disable automation and wait for this account’s checks and workers to finish.')
    if (op.ExecutionCommand.objects.filter(account=account,state__in=('dispatching','uncertain')).exists()
            or op.CloseAllGrant.objects.filter(command__account=account,command__state='queued').exists()):
        raise ValidationError('Reconcile the outstanding broker command before deletion.')
    if op.TerminalTransfer.objects.filter(account=account,finished_at=None).exists():
        raise ValidationError('Complete or roll back this account transfer before deletion.')
    return _erase_records(account)


def _erase_records(account):
    """Purge the locked registration and durably queue its private files in the same transaction."""
    now = timezone.now()
    private = set()
    slots = set(op.AccountWorker.objects.filter(account=account, slot__isnull=False).values_list('slot_id', flat=True))
    prep = op.TerminalPreparation.objects.select_for_update().filter(account=account).first()
    if prep:
        slots.add(prep.slot_id)
        if prep.code != 'EXISTING_OBSERVER_PREPARED':
            private.add(prep.slot_id)
    # Past transfers can leave parked source terminals, and interrupted transfers
    # can leave a destination copy. Each host must confirm its own cleanup.
    moves = op.TerminalTransfer.objects.select_for_update().filter(account=account)
    for source, destination in moves.values_list('source_slot_id', 'destination_slot_id'):
        private.update(key for key in (source, destination) if key)
    # Adopted installations are external, but TradeHum still owns the worker
    # configuration and workspace. Internal registration rollbacks have no runtime.
    runtime_only = (slots - private) if op.AccountDeletion.objects.filter(pk=account.pk).exists() else set()
    jobs = []
    for slot in op.TerminalSlot.objects.select_for_update().filter(pk__in=slots | private).order_by('pk'):
        if (op.AccountWorker.objects.filter(slot=slot).exclude(account=account).exists()
                or op.TerminalPreparation.objects.filter(slot=slot).exclude(account=account).exists()):
            raise ValidationError('Another account is using this terminal.')
        if slot.pk in private or slot.pk in runtime_only:
            slot.enabled = False
            slot.save(update_fields=['enabled'])
            jobs.append(op.TerminalCleanup.objects.create(account_id=account.pk, owner_id=account.owner_id,
                label=account.label, slot=slot, retry_at=now, runtime_only=slot.pk in runtime_only))
    op.WindowsSeat.objects.filter(account=account).delete()
    for model,lookup in [
        (op.OrderIntentEvent,'intent__account'),(op.AccountOrderIntent,'account'),(op.InterpretationResult,'delivery__account'),
        (op.InterpretationAttempt,'interpretation__account'),(op.AccountInterpretation,'account'),(op.SignalDelivery,'account'),
        (op.SignalRouteChange,'route__account'),(op.SignalRoute,'account'),(op.LiveSignalRouteChange,'route__account'),
        (op.LiveSignalRoute,'account'),(op.LiveSignalDelivery,'account'),(op.NativeGrantEvent,'account'),
        (op.AccountLease,'account'),(op.AccountRuntimeControl,'account'),(op.RuntimeControlEvent,'account'),
        (op.CloseAllGrant,'command__account'),(op.CommandTransition,'command__account'),(op.ExecutionCommand,'account'),
        (op.ConfigurationEvent,'configuration__account'),(op.AccountConfiguration,'account'),(op.AccountExecutionApproval,'account'),
        (op.AccountRecoveryEvent,'account'),(op.AccountProcess,'account'),(op.EnrollmentEvent,'enrollment__account'),
        (op.BrokerEnrollment,'account'),(op.PreparationEvent,'preparation__account'),(op.TerminalPreparation,'account'),
        (op.WorkerEvent,'worker__account'),(op.WorkerControlRequest,'worker__account'),(op.AccountWorker,'account'),
        (reports.AllocationOutcome,'account'),(reports.SignalOutcome,'account'),
        (reports.DealTestEvidence,'deal__account'),(reports.DealAttribution,'deal__account'),(reports.Deal,'account'),(reports.Observation,'account'),
        (reports.BrokerSnapshot,'account'),(reports.CollectionProgress,'account')]:
        model.objects.filter(**{lookup:account}).delete()
    for worker in gw.Worker.objects.filter(accounts=account):
        if worker.accounts.exclude(pk=account.pk).exists() or worker.streams.exists():
            worker.accounts.remove(account)
        else:
            gw.Nonce.objects.filter(credential__worker=worker).delete()
            gw.SecurityEvent.objects.filter(credential__worker=worker).delete()
            gw.Credential.objects.filter(worker=worker).delete()
            worker.delete()
    op.CloseAllPlan.objects.filter(batch__scope=str(account.pk),batch__commands__isnull=True).delete()
    op.CommandBatch.objects.filter(scope=str(account.pk),commands__isnull=True).delete()
    op.TerminalSlot.objects.filter(pk__in=slots - private - runtime_only, assignment__isnull=True).delete()
    # One central export set per account, even with zero or multiple terminals.
    # Remote Windows confirmations cannot remove files from this filesystem.
    cleanup = op.AccountManifestCleanup.objects.create(
        account_id=account.pk, owner_id=account.owner_id, label=account.label, retry_at=now)
    account.delete()
    from operations.terminal_cleanup import attempt_local_cleanup
    for job in jobs:
        # The durable cleanup record must commit before touching any private files.
        transaction.on_commit(partial(attempt_local_cleanup, job.slot.host, job.account_id), robust=True)
    schedule_manifest_cleanup(cleanup.pk)
    return jobs[0] if jobs else None

"""Remove only records belonging to the confirmed account, in one transaction."""
from datetime import timedelta
from functools import partial
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone
from operations import models as op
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


def confirm_removal(actor, account, label):
    """The panel and the owner CLI both refresh the approved account's broker evidence."""
    from operations.account_configuration import reconcile
    from operations.automation import preset_for
    from operations.deletion_check import check_and_remove
    from .account_lock import account_change

    with account_change(account.pk):
        account = TradingAccount.visible_to(actor).get(pk=account.pk)
        if not actor.is_active or label != account.label:
            raise ValidationError('Type the account label to confirm deletion.')
        cfg = op.AccountConfiguration.objects.filter(account=account, state='APPROVED').first()
        if cfg and op.TerminalPreparation.objects.filter(pk=account.pk).exclude(code='EXISTING_OBSERVER_PREPARED').exists():
            cleanup = check_and_remove(actor, account, cfg, label)
        else:
            if cfg:
                checked = reconcile(preset_for(account).actor, account.pk, cfg.pk)
                if checked.recovery_result.get('status') != 'ACCOUNT_RECONCILED_START_SEPARATELY':
                    raise ValidationError('The broker check failed. Review the account connection before deleting.')
            cleanup = _remove(actor, account.pk, label)
    return bool(cleanup and op.TerminalCleanup.objects.filter(pk=cleanup.pk).exists())


@transaction.atomic
def _remove(actor,account_id,confirmed,*,verified_config=None):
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
    cfg=op.AccountConfiguration.objects.filter(account=account,state='APPROVED').first()
    if cfg and cfg.pk != verified_config:
        from django.utils.dateparse import parse_datetime
        result=cfg.recovery_result
        checked=parse_datetime(result.get('checked_at','')) if result.get('checked_at') else None
        if (not checked or now-checked>timedelta(minutes=1) or result.get('status')!='ACCOUNT_RECONCILED_START_SEPARATELY'
                or result.get('open_position_count')!=0 or result.get('pending_order_count')!=0):
            raise ValidationError('A fresh, flat broker recovery is required before deleting this account.')
    if op.TerminalTransfer.objects.filter(account=account,finished_at=None).exists():
        raise ValidationError('Complete or roll back this account transfer before deletion.')
    return _erase_records(account)


def _erase_records(account):
    """Purge the locked registration and durably queue its private files in the same transaction."""
    now = timezone.now()
    slot_ids=set(op.AccountWorker.objects.filter(account=account,slot__isnull=False).values_list('slot_id',flat=True))
    prep = op.TerminalPreparation.objects.select_for_update().filter(account=account).first()
    cleanup = None
    if prep:
        slot_ids.add(prep.slot_id)
        if prep.code != 'EXISTING_OBSERVER_PREPARED':
            slot = op.TerminalSlot.objects.select_for_update().get(pk=prep.slot_id)
            if op.AccountWorker.objects.filter(slot=slot).exclude(account=account).exists():
                raise ValidationError('Another account is using this terminal. Contact support before deleting it.')
            slot.enabled = False
            slot.save(update_fields=['enabled'])
            cleanup = op.TerminalCleanup.objects.create(account_id=account.pk, owner_id=account.owner_id,
                label=account.label, slot=slot, retry_at=now)
            slot_ids.remove(slot.pk)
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
    op.TerminalSlot.objects.filter(pk__in=slot_ids,assignment__isnull=True).delete()
    account.delete()
    if cleanup:
        from operations.terminal_cleanup import attempt_local_cleanup
        # A web process can exit at any point. The host must already have a
        # committed job before Windows is allowed to close or remove anything.
        transaction.on_commit(partial(attempt_local_cleanup, slot.host, cleanup.pk), robust=True)
    return cleanup

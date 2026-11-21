"""Remove only records belonging to the confirmed account, in one transaction."""
from datetime import timedelta
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone
from operations import models as op
from reporting import models as reports
from worker_gateway import models as gw
from billing.models import BillingAudit
from .models import TradingAccount


def discard_registration(actor, account_id):
    """Release a newly created conflicting registration; retain the profile-level debt link."""
    from pathlib import Path
    import logging
    import shutil
    import subprocess
    from django.conf import settings
    from operations.provisioning import account_path, safe_path
    from reporting.mt5_source import running_terminal, CaptureError
    from .account_lock import account_change

    terminal = None
    with account_change(account_id), transaction.atomic():
        account = TradingAccount.objects.select_for_update().get(pk=account_id, owner=actor, partner_status='conflict')
        if op.AccountConfiguration.objects.filter(account=account).exists() or op.AccountRuntimeControl.objects.filter(account=account).exists():
            raise ValidationError('Account registration blocked. Recover your original profile or contact support.')
        prep = op.TerminalPreparation.objects.select_related('slot').filter(account=account).first()
        if prep and prep.code == 'PREPARED_AWAITING_VERIFIED_LOGIN':
            expected = safe_path(Path(settings.PROVISIONING_ROOT) / 'a' / account.pk.hex / 'terminal64.exe')
            if expected == account_path(prep.slot.host_id, account.pk) == Path(prep.slot.terminal_path):
                terminal = expected
        _remove(actor, account.pk, account.label)
    if terminal and terminal.is_file():
        try:
            if running_terminal(terminal):
                from operations.provisioning_files import close_terminal_window
                close_terminal_window(terminal)
            shutil.rmtree(safe_path(terminal.parent))
        except (OSError, ValueError, CaptureError, subprocess.SubprocessError):
            logging.getLogger(__name__).warning('Terminal cleanup requires review for rejected registration %s', account_id)


def remove(actor,account_id,confirmed):
    from .account_lock import account_change
    with account_change(account_id):
        return _remove(actor,account_id,confirmed)


@transaction.atomic
def _remove(actor,account_id,confirmed):
    account=TradingAccount.visible_to(actor).select_for_update().get(pk=account_id)
    if not actor.is_active or confirmed!=account.label:
        raise ValidationError('Type the account label to confirm deletion.')
    now=timezone.now()
    runtime=op.AccountRuntimeControl.objects.filter(account=account)
    if (runtime.exclude(desired='stopped').exists() or op.AccountLease.objects.filter(account=account,expires_at__gt=now).exists()
            or op.AccountProcess.objects.filter(account=account,state__in=('STARTING','STOPPING','UNKNOWN','ORPHANED','RUNNING','RECOVERING')).exists()
            or op.AccountConfiguration.objects.filter(account=account,check_until__gt=now).exists()
            or op.BrokerEnrollment.objects.filter(account=account,lease_until__gt=now).exists()
            or op.AccountWorker.objects.filter(account=account,lease_until__gt=now).exists()):
        raise ValidationError('Disable automation and wait for this account’s checks and workers to finish.')
    if op.ExecutionCommand.objects.filter(account=account,state__in=('dispatching','uncertain')).exists():
        raise ValidationError('Reconcile the outstanding broker command before deletion.')
    cfg=op.AccountConfiguration.objects.filter(account=account,state='APPROVED').first()
    if cfg:
        from django.utils.dateparse import parse_datetime
        result=cfg.recovery_result
        checked=parse_datetime(result.get('checked_at','')) if result.get('checked_at') else None
        if (not checked or now-checked>timedelta(minutes=1) or result.get('status')!='ACCOUNT_RECONCILED_START_SEPARATELY'
                or result.get('open_position_count')!=0 or result.get('pending_order_count')!=0):
            raise ValidationError('A fresh, flat broker recovery is required before deleting this account.')
    slot_ids=set(op.AccountWorker.objects.filter(account=account,slot__isnull=False).values_list('slot_id',flat=True))
    slot_ids.update(op.TerminalPreparation.objects.filter(account=account).values_list('slot_id',flat=True))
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
    BillingAudit.objects.filter(after__account=str(account.pk)).delete()
    op.CloseAllPlan.objects.filter(batch__scope=str(account.pk),batch__commands__isnull=True).delete()
    op.CommandBatch.objects.filter(scope=str(account.pk),commands__isnull=True).delete()
    op.TerminalSlot.objects.filter(pk__in=slot_ids,assignment__isnull=True).delete()
    account.delete()

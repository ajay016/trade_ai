"""Suspend an account-owned MT5 copy without discarding credentials or broker history."""
import hashlib
import logging
import os
import subprocess
from contextlib import contextmanager

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import connection, transaction
from django.utils import timezone

from trading.account_lock import account_change
from trading.models import TradingAccount
from .models import (AccountConfiguration, AccountLease, AccountProcess, AccountRuntimeControl,
                     AccountWorker, BrokerEnrollment, ParkedTerminal, TerminalPreparation, TerminalSlot, WorkerHost)
from .provisioning import FULL_HOST, account_path, safe_path
from .terminal_cleanup import stop_terminal


@transaction.atomic
def reclaim(account_id):
    from .deletion_check import require_not_deleting
    require_not_deleting(account_id)
    from .trial_release import require_available_for_setup
    require_available_for_setup(account_id)
    prep = TerminalPreparation.objects.filter(pk=account_id, slot__parked__isnull=False).values('slot_id','slot__host_id').first()
    if not prep:
        return False
    host = WorkerHost.objects.select_for_update().get(pk=prep['slot__host_id'])
    slot = TerminalSlot.objects.select_for_update().get(pk=prep['slot_id'])
    parked = ParkedTerminal.objects.filter(pk=slot.pk).first()
    if not parked:
        return False
    if not host.enabled:
        raise ValidationError(FULL_HOST)
    from .capacity import consume
    consume(host, TradingAccount.objects.get(pk=account_id))
    slot.enabled = parked.was_enabled
    slot.save(update_fields=['enabled'])
    parked.delete()
    return True


@contextmanager
def verification_slot(account_id):
    """Borrow a released slot for an explicit broker check without enabling automation."""
    with account_change(account_id):
        borrowed = reclaim(account_id)
        try:
            yield
        finally:
            if borrowed:
                release_after_stop(account_id)


def park(host, account_id):
    if os.name != 'nt' or host.name != settings.LOCAL_MT5_NODE or not host.enabled:
        return False
    with account_change(account_id), transaction.atomic():
        from .models import TrialTerminalRelease
        from .trial_release import expired
        from billing.models import Subscription
        # Billing and renewal lock the subscription before changing its cleanup records.
        subscription = Subscription.objects.select_for_update(of=('self',)).select_related('owner','package').filter(
            owner__tradingaccount__pk=account_id).first()
        release = TrialTerminalRelease.objects.select_for_update().filter(pk=account_id, confirmed_at=None).first()
        if release and release.reason == "trial":
            sub = subscription
            if not expired(sub, timezone.now()) or sub.trial_end != release.deadline:
                return False
        TradingAccount.objects.select_for_update().get(pk=account_id)
        if release and release.reason == 'downgrade' and not release.claimed_at:
            from .trial_release import fence_downgrade
            if not fence_downgrade(release, timezone.now()):
                return False
        from .models import TerminalTransfer
        if TerminalTransfer.objects.filter(account_id=account_id,finished_at=None).exists() and not release:
            return False
        if not AccountRuntimeControl.objects.filter(pk=account_id,desired='stopped').exists():
            return False
        prep = TerminalPreparation.objects.filter(pk=account_id,slot__host=host,slot__parked__isnull=True).first()
        if not prep:
            return False
        worker = AccountWorker.objects.select_for_update().get(pk=account_id)
        now = timezone.now()
        if (worker.lease_until and worker.lease_until > now
                or BrokerEnrollment.objects.filter(pk=account_id,lease_until__gt=now).exists()
                or AccountConfiguration.objects.filter(account_id=account_id,check_until__gt=now).exists()
                or AccountLease.objects.filter(pk=account_id,expires_at__gt=now).exists()
                or AccountProcess.objects.filter(pk=account_id).exclude(state__in=['EXITED','BLOCKED','WAITING','RECOVER_WAIT']).exists()):
            return False
        # The reporting collector can hold MT5 IPC independently of the worker lease.
        key = int.from_bytes(hashlib.sha256(('fleet-reports:'+str(host.pk)).encode()).digest()[:8], 'big', signed=True)
        with connection.cursor() as cursor:
            cursor.execute('SELECT pg_try_advisory_xact_lock(%s)', [key])
            if not cursor.fetchone()[0]:
                return False
        slot = TerminalSlot.objects.select_for_update().get(pk=prep.slot_id)
        path = safe_path(slot.terminal_path)
        imported = prep.code == 'EXISTING_OBSERVER_PREPARED'
        if imported and not release:
            return False
        if worker.slot_id not in (None,slot.pk) or (not imported and path != account_path(host.pk,account_id)):
            raise ValidationError('Private terminal folder ownership could not be confirmed.')
        if AccountWorker.objects.filter(slot=slot).exclude(pk=account_id).exists():
            raise ValidationError('Another account uses this terminal.')
        if imported:
            from .terminal_process import imported_terminal_absent
            if not imported_terminal_absent(path):
                return False
        else:
            stop_terminal(path)
        ParkedTerminal.objects.create(slot=slot,was_enabled=slot.enabled)
        # Convert the physical slot into a booking on the same machine when a paid
        # allowance covers it. The host lock prevents a competing installation here.
        from billing.models import Subscription
        from billing.services import entitlement
        from .models import WindowsSeat
        sub = Subscription.objects.select_related('package').filter(owner_id=prep.account.owner_id).first()
        if (not release or release.reason != 'downgrade') and sub and entitlement(sub)['state'] in ('paid', 'grace'):
            WindowsSeat.objects.get_or_create(account_id=account_id, defaults={'host': host, 'owner_id': sub.owner_id})
        if release:
            TrialTerminalRelease.objects.filter(pk=account_id, revision=release.revision).update(confirmed_at=now)
            if release.reason == 'downgrade':
                from billing.models import PackageAccountChoice
                from billing.downgrade import restore_covered
                if PackageAccountChoice.objects.filter(pk=account_id,hosting_retained=True).exists():
                    restore_covered([account_id])
            from billing.background import capacity_changed
            capacity_changed()
        slot.enabled=False
        slot.save(update_fields=['enabled'])
        return True


def release_stopped(host):
    from django.db.models import Q
    rows = TerminalPreparation.objects.filter(slot__host=host,slot__parked__isnull=True,
                                              account__accountdeletion__isnull=True).filter(
        Q(account__accountruntimecontrol__desired='stopped') | Q(account__trialterminalrelease__reason='downgrade',
        account__trialterminalrelease__confirmed_at__isnull=True)).filter(~Q(code='EXISTING_OBSERVER_PREPARED') | Q(
        account__trialterminalrelease__isnull=False, account__trialterminalrelease__confirmed_at__isnull=True))
    for account_id in rows.values_list('account_id',flat=True):
        try:
            park(host,account_id)
        except (ValidationError,OSError,ValueError,subprocess.SubprocessError,TradingAccount.DoesNotExist):
            logging.getLogger(__name__).warning('Terminal slot release deferred for account %s',account_id)


def release_after_stop(account_id):
    host=WorkerHost.objects.filter(slots__terminalpreparation__account_id=account_id).first()
    if host:
        park(host,account_id)

"""Finish a committed account deletion on the Windows host that owns its slot."""
from datetime import timedelta
from pathlib import Path
import os
import subprocess

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from .models import TerminalCleanup, TerminalSlot
from .provisioning import safe_path
from .terminal_process import stop_terminal, remove_private_files


def terminal_for(job):
    slot = job.slot
    if slot.enabled or hasattr(slot, 'assignment') or hasattr(slot, 'terminalpreparation'):
        raise ValidationError('Terminal ownership needs review')
    if job.runtime_only:
        return None
    root = safe_path(settings.PROVISIONING_ROOT)
    if not root.is_dir():
        raise OSError('Provisioning storage unavailable')
    terminal = safe_path(slot.terminal_path)
    allowed = (root / 'a' / job.account_id.hex / 'terminal64.exe',
               root / 'accounts' / str(slot.host_id) / str(job.account_id) / 'terminal64.exe')
    if terminal not in allowed:
        raise ValidationError('Terminal ownership needs review')
    for other in TerminalSlot.objects.filter(host_id=slot.host_id).exclude(pk=slot.pk).values_list('terminal_path', flat=True):
        if Path(other).is_relative_to(terminal.parent):
            raise ValidationError('Another slot uses this folder')
    return terminal


@transaction.atomic
def clean_one(host, account_id):
    # The account and startup records are already gone. Hold the job/slot lock
    # across this bounded operation. After a crash a missing folder is success.
    job = (TerminalCleanup.objects.select_for_update(skip_locked=True, of=('self', 'slot'))
           .select_related('slot').filter(account_id=account_id, slot__host=host).first())
    if job is None or host.name != settings.LOCAL_MT5_NODE or not host.enabled:
        return
    try:
        terminal = terminal_for(job)
        if terminal is not None:
            stop_terminal(terminal)
        from .account_configuration import runtime_root
        remove_private_files(runtime_root(), account_id, terminal)
    except (ValidationError, ValueError, OSError, subprocess.SubprocessError) as exc:
        job.issue = 'ownership' if isinstance(exc, (ValidationError, ValueError)) else 'files'
        job.retry_at = timezone.now() + timedelta(seconds=60 if job.issue == 'ownership' else 10)
        job.save(update_fields=['issue', 'retry_at'])
        return
    slot = job.slot
    job.delete()
    slot.delete()
    from billing.background import capacity_changed
    capacity_changed()


def refresh_private_installation(host, account_id, data, now):
    """Use the signed cleanup handshake without releasing or reassigning a slot."""
    from pathlib import PureWindowsPath
    from uuid import uuid4
    from worker_gateway.security import Rejected
    from .models import AccountWorker, BrokerEnrollment, EnrollmentEvent, TerminalPreparation
    from .enrollment import REFRESH_PENDING, refresh_allowed
    worker = AccountWorker.objects.select_for_update().filter(pk=account_id).first()
    row = BrokerEnrollment.objects.select_for_update().filter(pk=account_id, host=host, code=REFRESH_PENDING).first()
    prep = TerminalPreparation.objects.select_for_update().select_related('slot').filter(pk=account_id).first()
    claiming = data['action'] == 'claim_cleanup'
    fields = {'account','action','slot'} if claiming else {'account','action','slot','claim'}
    if (not worker or not row or not prep or set(data) != fields or data['slot'] != str(prep.slot_id)
            or worker.token or not refresh_allowed(row, worker, prep)
            or TerminalCleanup.objects.filter(account_id=account_id).exists()):
        raise Rejected('INVALID_TERMINAL_CLEANUP', 409)
    if claiming:
        if row.lease_until and row.lease_until > now:
            raise Rejected('CLEANUP_BUSY', 409)
        folder = PureWindowsPath(prep.slot.terminal_path).parent
        others = TerminalSlot.objects.filter(host=host).exclude(pk=prep.slot_id)
        if any(PureWindowsPath(path).is_relative_to(folder) for path in others.values_list('terminal_path', flat=True)):
            raise Rejected('INVALID_TERMINAL_CLEANUP', 409)
        row.token, row.lease_until = uuid4(), now + timedelta(seconds=60)
        row.save(update_fields=['token','lease_until','updated_at'])
        return {'status':'CLEANUP_AUTHORIZED','claim':str(row.token),'runtime_only':False}
    if (not row.token or data['claim'] != str(row.token) or not row.lease_until or row.lease_until <= now
            or data['action'] not in ('cleanup_failed','confirm_cleanup')):
        raise Rejected('STALE_CLEANUP', 409)
    row.token = None
    if data['action'] == 'cleanup_failed':
        row.lease_until = now + timedelta(seconds=10)
        row.save(update_fields=['token','lease_until','updated_at'])
        return {'status':'RETRY'}
    row.lease_until = None
    row.code = 'REMOTE_VERIFICATION_PENDING'
    row.save(update_fields=['token','lease_until','code','updated_at'])
    EnrollmentEvent.objects.create(enrollment=row,code=row.code)
    return {'status':'REMOVED'}


def remote_cleanup(host, account_id, data, now):
    from pathlib import PureWindowsPath
    from uuid import uuid4
    from worker_gateway.security import Rejected
    from .provisioning import account_path
    from billing.background import capacity_changed
    job = TerminalCleanup.objects.select_for_update().select_related('slot').filter(
        account_id=account_id, slot__host=host, slot__enabled=False).first()
    claiming = data['action'] == 'claim_cleanup'
    fields = {'account','action','slot'} if claiming else {'account','action','slot','claim'}
    if (not job or set(data) != fields or data['slot'] != str(job.slot_id)
            or hasattr(job.slot, 'assignment') or hasattr(job.slot, 'terminalpreparation')
            or (not job.runtime_only and PureWindowsPath(job.slot.terminal_path) != account_path(host.pk, account_id))):
        raise Rejected('INVALID_TERMINAL_CLEANUP', 409)
    if claiming:
        if job.retry_at > now:
            raise Rejected('CLEANUP_BUSY', 409)
        folder = PureWindowsPath(job.slot.terminal_path).parent
        if not job.runtime_only and any(PureWindowsPath(p).is_relative_to(folder) for p in TerminalSlot.objects.filter(
                host=host).exclude(pk=job.slot_id).values_list('terminal_path',flat=True)):
            job.issue = 'ownership'
            job.retry_at = now + timedelta(minutes=1)
            job.save(update_fields=['issue','retry_at'])
            return {'status':'OWNERSHIP_CONFLICT'}
        job.issue = 'cleaning:' + uuid4().hex[:23]
        job.retry_at = now + timedelta(seconds=60)
        job.save(update_fields=['issue','retry_at'])
        return {'status':'CLEANUP_AUTHORIZED','claim':job.issue, 'runtime_only':job.runtime_only}
    if (not job.issue.startswith('cleaning:') or data['claim'] != job.issue or job.retry_at <= now
            or data['action'] not in ('cleanup_failed','confirm_cleanup')):
        raise Rejected('STALE_CLEANUP', 409)
    if data['action'] == 'cleanup_failed':
        job.issue = 'files'
        job.retry_at = now + timedelta(seconds=10)
        job.save(update_fields=['issue','retry_at'])
        return {'status':'RETRY'}
    slot = job.slot
    job.delete()
    slot.delete()
    capacity_changed()
    return {'status':'REMOVED'}


def attempt_local_cleanup(host, account_id):
    if os.name == 'nt' and host.name == settings.LOCAL_MT5_NODE and host.enabled:
        clean_one(host, account_id)


def process_cleanup(host):
    if host.name != settings.LOCAL_MT5_NODE or not host.enabled:
        return
    from trading.account_removal import process_deletions
    process_deletions(limit=4)
    due = TerminalCleanup.objects.filter(slot__host=host, retry_at__lte=timezone.now()).order_by('retry_at')
    for account_id in list(due.values_list('account_id', flat=True)[:4]):
        clean_one(host, account_id)

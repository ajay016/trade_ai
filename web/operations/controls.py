"""Shared owner UI/CLI operations. Observation is not trading execution."""
from datetime import timedelta
import uuid
from pathlib import PureWindowsPath
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone
from .models import AccountWorker, WorkerControlRequest, WorkerEvent
from .services import _root
from .deletion_check import require_not_deleting

ACTIONS = ('start', 'stop', 'resume', 'restart', 'recheck')


def relocate_observer(actor, account_id, terminal_path, *, probe_runner=None, source='cli'):
    """Verify the same registered identity before replacing a terminal installation path."""
    _root(actor)
    require_not_deleting(account_id)
    if source not in ('web', 'cli'):
        raise ValidationError('Invalid operation source')
    from .fleet_runtime import run_probe
    from .models import TerminalSlot, WorkerHost
    if not isinstance(terminal_path, str) or not 1 <= len(terminal_path) <= 500:
        raise ValidationError('A bounded terminal executable path is required')
    worker = AccountWorker.objects.select_related('account', 'slot').get(pk=account_id)
    path = PureWindowsPath(terminal_path)
    if not path.is_absolute() or path.name.casefold() != 'terminal64.exe' or '..' in path.parts or str(path).startswith('\\\\'):
        raise ValidationError('Use a local absolute terminal64.exe path')
    if worker.mode != 'mt5_readonly' or worker.account.environment not in ('demo','live') or not worker.slot_id:
        raise ValidationError('An assigned read-only account worker is required')
    original_slot, original_path = worker.slot_id, worker.slot.terminal_path
    job = dict(mode='mt5_readonly', terminal_path=str(path), broker=worker.account.broker,
               server=worker.account.server, fingerprint=worker.account.identity_fingerprint, environment=worker.account.environment)
    result = (probe_runner or run_probe)(job)
    if not isinstance(result, dict) or result.get('status') != 'READ_ONLY_READY' or type(result.get('orders_sent')) is not int or result['orders_sent'] != 0:
        raise ValidationError('Replacement terminal did not confirm the registered account; binding unchanged')
    # Network/IPC verification happens outside DB locks. Recheck assignment and
    # lease under locks before saving; a probe is not authority to swap accounts.
    with transaction.atomic():
        _root(get_user_model().objects.select_for_update().get(pk=actor.pk))
        WorkerHost.objects.select_for_update().get(pk=worker.slot.host_id)
        saved = AccountWorker.objects.select_for_update().select_related('account__owner').get(pk=account_id)
        require_not_deleting(account_id)
        if saved.slot_id != original_slot or saved.account.identity_fingerprint != job['fingerprint'] or not saved.account.owner.is_active or (saved.account.broker, saved.account.server) != (job['broker'],job['server']):
            raise ValidationError('Account assignment changed; verify again')
        slot = TerminalSlot.objects.select_for_update().get(pk=original_slot)
        if slot.terminal_path != original_path or saved.lease_until and saved.lease_until > timezone.now():
            raise ValidationError('A check or binding change is in progress; retry when it finishes')
        if slot.fingerprint != job['fingerprint'] or saved.account.environment != job['environment']:
            raise ValidationError('Slot identity changed; binding unchanged')
        normalized = str(path).casefold()
        if TerminalSlot.objects.filter(host=slot.host, terminal_path=normalized).exclude(pk=slot.pk).exists():
            raise ValidationError('This terminal is already assigned to another slot')
        if normalized != slot.terminal_path:
            slot.terminal_path = normalized
            slot.save(update_fields=['terminal_path'])
            saved.next_attempt_at = None
            saved.token = None
            saved.lease_until = None
            saved.code = 'TERMINAL_REBOUND_CHECK_REQUIRED'
            saved.state = 'assigned'
            saved.save()
            WorkerEvent.objects.create(worker=saved, code=saved.code, generation=saved.generation)
            WorkerControlRequest.objects.create(actor=actor, worker=saved, request_id=uuid.uuid4(),
                action='relocate', reason='Verified replacement MT5 installation', source=source, result_code='TERMINAL_REBOUND_CHECK_REQUIRED')
    return {'status':'TERMINAL_BOUND_IDENTITY_VERIFIED', 'orders_sent':0, 'trading_changed':False}


def account_status(actor, account_id):
    _root(actor)
    worker = AccountWorker.objects.select_related('account__owner', 'slot__host').get(pk=account_id)
    now = timezone.now()
    host = worker.slot.host if worker.slot_id else None
    host_online = bool(host and host.enabled and host.heartbeat_at and
                       timedelta(0) <= now-host.heartbeat_at <= timedelta(seconds=90))
    reading = bool(worker.lease_until and worker.lease_until > now)
    fresh = bool(worker.last_success_at and timedelta(0) <= now-worker.last_success_at <= timedelta(seconds=90))
    # A successful historical snapshot is never promoted to current connectivity
    # after stopping the observer or losing the node heartbeat.
    connected = bool(worker.enabled and worker.slot_id and worker.slot.enabled and
                     host_online and fresh and worker.code == 'READ_ONLY_READY')
    return {
        'account':str(worker.pk), 'label':worker.account.label, 'customer':worker.account.owner.username,
        'broker':worker.account.broker, 'environment':worker.account.environment,
        'enabled':worker.enabled, 'state':worker.state, 'code':worker.code,
        'host':host.name if host else None, 'host_online':host_online,
        'connection_confirmed':connected, 'read_in_progress':reading,
        'last_success_at':worker.last_success_at, 'next_attempt_at':worker.next_attempt_at,
        'failures':worker.failures, 'snapshot':{'positions':worker.snapshot.get('positions'),
                                            'pending':worker.snapshot.get('pending')},
        'trading_enabled':False, 'execution_connected':False,
        'events':list(worker.events.order_by('-id').values('code','generation','recorded_at')[:50]),
        'requests':list(worker.control_requests.select_related('actor').order_by('-created_at').values(
            'id','request_id','actor__username','action','source','reason','result_code','created_at')[:50]),
    }


@transaction.atomic
def control_observer(actor, account_id, action, request_id, reason, *, source):
    _root(actor)
    if action not in ACTIONS or source not in ('web', 'cli'):
        raise ValidationError('Unsupported observer operation')
    if not isinstance(reason, str) or not 1 <= len(reason.strip()) <= 300:
        raise ValidationError('Provide a reason of 1–300 characters')
    try:
        request_id = uuid.UUID(str(request_id))
    except (ValueError, TypeError, AttributeError):
        raise ValidationError('A UUID request identifier is required') from None
    # Serialize request ids across accounts for this operator, not just this
    # worker: reusing a key with a different target must never act twice.
    locked_actor = get_user_model().objects.select_for_update().get(pk=actor.pk)
    _root(locked_actor)
    old = WorkerControlRequest.objects.filter(actor=actor, request_id=request_id).first()
    if old:
        if (str(old.worker_id), old.action, old.reason) != (str(account_id), action, reason.strip()):
            raise ValidationError('Request identifier already used with different details')
        return old, False
    worker = AccountWorker.objects.select_for_update().select_related('account__owner').get(pk=account_id)
    require_not_deleting(account_id)
    now = timezone.now()
    reading = bool(worker.lease_until and worker.lease_until > now)
    if action == 'stop':
        worker.enabled = False
        code = 'OBSERVER_STOPPED_READ_FINISHING' if reading else 'OBSERVER_STOPPED'
        # Do not kill an MT5 terminal or a bounded read. Its result can still be
        # saved, but finish() cannot overwrite this separate scheduling switch.
    else:
        if reading:
            raise ValidationError('A bounded read is in progress; wait before requesting another check')
        if not worker.account.owner.is_active or worker.account.environment not in ('demo','live'):
            raise ValidationError('An active customer and demo account are required')
        if action == 'recheck' and not worker.enabled:
            raise ValidationError('Observer is stopped; choose Start or Resume first')
        worker.enabled = True
        worker.state = 'assigned' if worker.slot_id else 'waiting_capacity'
        worker.next_attempt_at = None
        worker.token = None
        worker.lease_until = None
        worker.code = 'RECHECK_REQUESTED'
        code = 'OBSERVER_CHECK_QUEUED' if worker.slot_id else 'OBSERVER_WAITING_CAPACITY'
    worker.save()
    WorkerEvent.objects.create(worker=worker, code=code, generation=worker.generation)
    receipt = WorkerControlRequest.objects.create(actor=actor, worker=worker, request_id=request_id,
        action=action, reason=reason.strip(), source=source, result_code=code)
    return receipt, True

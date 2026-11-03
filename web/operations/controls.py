"""Shared owner UI/CLI operations. Observation is not trading execution."""
from datetime import timedelta
import uuid
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone
from .models import AccountWorker, WorkerControlRequest, WorkerEvent
from .services import _root

ACTIONS = ('start', 'stop', 'resume', 'restart', 'recheck')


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
        if not worker.account.owner.is_active or worker.account.environment != 'demo':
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

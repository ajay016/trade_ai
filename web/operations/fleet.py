"""Account placement and fenced read-only recovery. No order/controller imports."""
from datetime import timedelta
from pathlib import PureWindowsPath
import re
import uuid
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone
from trading.models import TradingAccount
from .models import WorkerHost, TerminalSlot, AccountWorker, WorkerEvent, TerminalPreparation

MODES = {'simulation', 'mt5_readonly'}
RETRY = {'WAITING_FOR_MT5', 'TERMINAL_CHECK_FAILED', 'MT5_DISCONNECTED',
         'MT5_CONNECTION_FAILED', 'MT5_READ_FAILED', 'WORKER_TIMEOUT', 'WORKER_CRASH'}
BLOCK = {'IDENTITY_MISMATCH', 'ACCOUNT_CHANGED', 'NOT_DEMO', 'ACCOUNT_MODE_MISMATCH', 'INVALID_RESULT','TERMINAL_PATH_MISMATCH'}


def clock(at=None):
    at = at or timezone.now()
    if timezone.is_naive(at):
        raise ValidationError('Aware timestamp required')
    return at


@transaction.atomic
def register_host(name, mode, capacity, concurrency):
    if not re.fullmatch(r'[a-z0-9-]{1,50}', name) or mode not in MODES:
        raise ValidationError('Invalid host name or mode')
    if not 1 <= concurrency <= min(capacity, 16) or not 1 <= capacity <= 300:
        raise ValidationError('Capacity 1–300; concurrency 1–16 and at most capacity')
    host, created = WorkerHost.objects.get_or_create(name=name, defaults=dict(mode=mode, capacity=capacity, concurrency=concurrency))
    if not created and (host.mode, host.capacity, host.concurrency) != (mode, capacity, concurrency):
        raise ValidationError('Host already registered with different settings')
    return host


@transaction.atomic
def register_slot(host, name, path, broker, server, fingerprint=''):
    host = WorkerHost.objects.select_for_update().get(pk=host.pk)
    if not re.fullmatch(r'[a-z0-9-]{1,50}', name):
        raise ValidationError('Invalid slot name')
    p = PureWindowsPath(path)
    if not p.is_absolute() or p.name.casefold() != 'terminal64.exe' or '..' in p.parts or str(p).startswith('\\\\'):
        raise ValidationError('Use a local absolute terminal64.exe path')
    path = str(p).casefold()
    if host.mode == 'mt5_readonly' and not re.fullmatch(r'[0-9a-f]{64}', fingerprint):
        raise ValidationError('A preconfigured terminal requires its registered account fingerprint')
    if not broker.strip() or not server.strip() or len(broker) > 80 or len(server) > 120:
        raise ValidationError('Broker and server required')
    values = dict(terminal_path=path, broker=broker.strip().casefold(), server=server.strip().casefold(), fingerprint=fingerprint)
    old = host.slots.filter(name=name).first()
    if old:
        if any(getattr(old, key) != value for key, value in values.items()):
            raise ValidationError('Slot already registered with different settings')
        return old
    from .capacity import occupied
    if occupied(host) >= host.capacity or host.slots.filter(terminal_path=path).exists():
        raise ValidationError('Host capacity exhausted or terminal already registered')
    return TerminalSlot.objects.create(host=host, name=name, **values)


@transaction.atomic
def enqueue(account, mode='mt5_readonly'):
    account = TradingAccount.objects.select_for_update().select_related('owner').get(pk=account.pk)
    if mode not in MODES or (account.environment=='live' and mode!='mt5_readonly') or account.environment not in ('demo','live') or not account.owner.is_active or not account.enrollment_fingerprint:
        raise ValidationError('An active owner and identified demo account are required')
    worker, created = AccountWorker.objects.get_or_create(account=account, defaults={'mode': mode})
    if worker.mode != mode:
        raise ValidationError('Cannot change an existing worker mode')
    return worker, created


@transaction.atomic
def place(host_id, *, at=None):
    now = clock(at)
    host = WorkerHost.objects.select_for_update().get(pk=host_id)
    if not host.enabled or not host.heartbeat_at or not timedelta(0) <= now-host.heartbeat_at <= timedelta(seconds=90):
        return 0
    # Host lock serializes slot reservations; skip_locked lets several hosts drain
    # the same durable queue without assigning one account twice.
    free = list(host.slots.filter(enabled=True, assignment__isnull=True).order_by('name'))
    placed = 0
    for slot in free:
        candidates = AccountWorker.objects.select_for_update(skip_locked=True, of=('self',)).filter(
            slot__isnull=True, enabled=True, mode=host.mode, account__environment__in=('demo','live') if host.mode=='mt5_readonly' else ('demo',), account__owner__is_active=True,
            account__broker__iexact=slot.broker, account__server__iexact=slot.server)
        if host.mode == 'mt5_readonly':
            candidates = candidates.filter(account__identity_fingerprint=slot.fingerprint)
        worker = candidates.order_by('created_at', 'account_id').first()
        if worker:
            worker.slot, worker.state, worker.code = slot, 'assigned', 'ASSIGNED_READ_ONLY'
            worker.save()
            WorkerEvent.objects.create(worker=worker, code=worker.code, generation=worker.generation)
            placed += 1
    return placed


@transaction.atomic
def claim(account_id, host_id, *, at=None):
    now = clock(at)
    worker = AccountWorker.objects.select_for_update().get(pk=account_id)
    from .host_transfer import outstanding
    if not worker.enabled or not worker.slot_id or outstanding(account_id).exists():
        return None
    slot = TerminalSlot.objects.select_related('host').get(pk=worker.slot_id)
    if slot.host_id != host_id or not slot.enabled or not slot.host.enabled or worker.state == 'blocked':
        return None
    if worker.lease_until and worker.lease_until > now or worker.next_attempt_at and worker.next_attempt_at > now:
        return None
    if not worker.account.owner.is_active or worker.account.environment not in ('demo','live'):
        worker.state, worker.code = 'blocked', 'ACCOUNT_DISABLED'
        worker.save()
        return None
    # Recovery always performs a new read-only identity/snapshot check. A token
    # prevents a late process result from overwriting a successor's observation.
    worker.generation += 1
    worker.token = uuid.uuid4()
    worker.lease_until = now+timedelta(seconds=60)
    refresh = worker.code == 'READ_ONLY_READY' and worker.state == 'observing'
    worker.state, worker.code = 'checking', 'READ_ONLY_REFRESH' if refresh else 'READ_ONLY_CHECK'
    worker.save()
    WorkerEvent.objects.create(worker=worker, code=worker.code, generation=worker.generation)
    return dict(account=str(worker.pk), token=str(worker.token), generation=worker.generation,
                mode=worker.mode, terminal_path=slot.terminal_path, broker=worker.account.broker,
                portable=TerminalPreparation.objects.filter(account_id=worker.pk,slot=slot).exclude(code='EXISTING_OBSERVER_PREPARED').exists(),
                server=worker.account.server, fingerprint=worker.account.identity_fingerprint, environment=worker.account.environment)


@transaction.atomic
def finish(job, result, *, at=None):
    now = clock(at)
    worker = AccountWorker.objects.select_for_update().get(pk=job['account'])
    if str(worker.token) != job['token'] or worker.generation != job['generation'] or not worker.lease_until or worker.lease_until <= now:
        return False
    valid = isinstance(result, dict) and result.get('orders_sent') == 0 and type(result.get('orders_sent')) is int
    code = result.get('status') if valid else 'INVALID_RESULT'
    snapshot = {}
    if code == 'READ_ONLY_READY':
        snapshot = result.get('snapshot')
        if not isinstance(snapshot, dict) or set(snapshot) != {'positions', 'pending'} or any(type(v) is not int or v < 0 for v in snapshot.values()):
            code, snapshot = 'INVALID_RESULT', {}
    elif code not in RETRY | BLOCK:
        code = 'INVALID_RESULT'
    worker.lease_until = None
    worker.code = code
    if code == 'READ_ONLY_READY':
        worker.state, worker.failures, worker.snapshot = 'observing', 0, snapshot
        worker.last_success_at = now
        worker.next_attempt_at = now+timedelta(seconds=30)
    elif code in RETRY:
        worker.failures += 1
        # Finite backoff caps restart pressure; transient errors do not globally
        # latch other accounts or delete proof about prior observations.
        worker.state = 'retry_wait'
        delay = min(300, 5*2**min(worker.failures-1, 6))
        if worker.mode == 'mt5_readonly' and code in {
                'MT5_CONNECTION_FAILED', 'MT5_DISCONNECTED', 'MT5_READ_FAILED', 'WORKER_TIMEOUT'}:
            from .models import AccountRuntimeControl
            if AccountRuntimeControl.objects.filter(pk=worker.pk, desired='running').exists():
                # An active session has only 30s to get a fresh observation.
                # Check promptly, then pace prolonged outages. Keep failed
                # evidence invalid and never retry an identity mismatch.
                delay = 2 if worker.failures <= 6 else (5 if worker.failures <= 18 else 30)
        worker.next_attempt_at = now+timedelta(seconds=delay)
    else:
        worker.state, worker.next_attempt_at = 'blocked', None
    worker.save()
    WorkerEvent.objects.create(worker=worker, code=code, generation=worker.generation)
    return True


def status_rows(*, owner=None, offset=0, limit=100, query=None):
    if query is None:
        query = AccountWorker.objects.select_related('account', 'slot__host').order_by('created_at', 'account_id')
    if owner is not None:
        query = query.filter(account__owner=owner)
    now = timezone.now()
    rows = []
    for w in query[offset:offset+limit]:
        host = w.slot.host if w.slot_id else None
        healthy = bool(host and host.enabled and host.heartbeat_at and timedelta(0) <= now-host.heartbeat_at <= timedelta(seconds=90))
        rows.append(dict(account=str(w.pk), label=w.account.label, state=w.state, code=w.code,
                         enabled=w.enabled,
                         host=host.name if host else None, host_online=healthy, failures=w.failures,
                         generation=w.generation, last_success_at=w.last_success_at.isoformat() if w.last_success_at else None,
                         next_attempt_at=w.next_attempt_at.isoformat() if w.next_attempt_at else None,
                         mode=w.mode, snapshot=w.snapshot, trading_enabled=False))
    return {'workers':rows, 'total':query.count(), 'offset':offset, 'limit':limit, 'trading_enabled':False}


@transaction.atomic
def request_recheck(account_id, *, allow_inflight=False):
    """Operator requests fresh observation; no evidence, ledger or halt is erased."""
    worker = AccountWorker.objects.select_for_update().get(pk=account_id)
    if not worker.enabled:
        raise ValidationError('Observer is stopped; use the owner resume operation')
    if worker.lease_until and worker.lease_until > timezone.now():
        if allow_inflight:
            return worker
        raise ValidationError('A read is in progress; wait for its bounded lease')
    worker.state = 'assigned' if worker.slot_id else 'waiting_capacity'
    worker.code = 'RECHECK_REQUESTED'
    worker.next_attempt_at = None
    worker.save()
    WorkerEvent.objects.create(worker=worker, code=worker.code, generation=worker.generation)
    return worker

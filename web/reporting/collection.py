"""Bounded reporting tick, independent of trading lifecycle and ML collectors."""
from datetime import timedelta
import hashlib
from io import StringIO
import json
from pathlib import Path

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.management import call_command, CommandError
from django.db import connection, transaction
from django.utils import timezone

from .controller_import import import_workspace
from .models import CollectionProgress


WAIT_CODES = {'WAITING_FOR_MT5', 'TERMINAL_PATH_MISSING', 'MT5_DISCONNECTED', 'MT5_READ_FAILED',
              'MT5_CONNECTION_FAILED', 'TERMINAL_CHECK_FAILED', 'CAPTURE_UNAVAILABLE'}


def collect_tick(account, owner, terminal_path, *, interval=60, now=None):
    if not owner.is_active or not owner.is_superuser or account.owner_id != owner.pk:
        raise ValidationError('Automatic collection requires the active owner and their registered account')
    return _collect(account,owner,terminal_path,interval=interval,now=now,legacy=True)


def collect_worker_tick(account, actor, *, interval=60, now=None):
    """Root-operated reporting for an explicitly bound account worker only."""
    from operations.models import AccountWorker
    from operations.services import _root
    _root(actor)
    worker=AccountWorker.objects.select_related('slot__host','account__owner').get(pk=account.pk)
    if (not worker.enabled or worker.mode!='mt5_readonly' or not worker.slot_id or
        not worker.slot.enabled or not worker.slot.host.enabled or worker.slot.host.mode!='mt5_readonly' or not worker.account.owner.is_active or
        account.environment not in ('demo','live') or not account.identity_fingerprint or worker.slot.fingerprint!=account.identity_fingerprint):
        raise ValidationError('Verified active account worker binding required for collection')
    from worker_gateway.models import HostConnection
    if HostConnection.objects.filter(host=worker.slot.host).exists():
        from operations.host_transfer import outstanding
        if outstanding(account.pk).exists():
            return {'status':'ACCOUNT_TRANSFER_IN_PROGRESS','orders_sent':0}
        if not 30 <= interval <= 3600:
            raise ValidationError('Interval must be 30–3600 seconds')
        # The paired worker, not the web server, owns this Windows path.
        with transaction.atomic():
            progress, _ = CollectionProgress.objects.select_for_update().get_or_create(account=account)
            now = now or timezone.now()
            if progress.next_due_at and progress.next_due_at > now:
                return {'status':'NOT_DUE', 'orders_sent':0}
            progress.status = 'REMOTE_REQUESTED'
            progress.attempted_at = now
            progress.next_due_at = now + timedelta(seconds=interval)
            progress.save()
        return {'status':'REMOTE_REQUESTED', 'orders_sent':0}
    # Owner-demo attribution is specific to the root workspace. Never attach its
    # controller logs or native-ledger evidence to another customer's account.
    return _collect(account,actor,worker.slot.terminal_path,interval=interval,now=now,legacy=False)


def _collect(account, owner, terminal_path, *, interval=60, now=None, legacy=True):
    if not account.identity_fingerprint:
        raise ValidationError('Bind the reporting account before scheduling')
    if not 30 <= interval <= 3600:
        raise ValidationError('Interval must be 30–3600 seconds')
    terminal = Path(terminal_path).resolve()
    if terminal.name.lower() != 'terminal64.exe':
        raise ValidationError('Use a terminal64.exe path')
    # Session locks survive intermediate commits but are released on connection
    # death. Lock both account and terminal: different scheduling arguments must
    # not race a checkpoint or concurrently attach this collector to one terminal.
    keys = sorted({int.from_bytes(hashlib.sha256(v.encode()).digest()[:8], 'big', signed=True)
                   for v in ('product-report-account:'+str(account.pk),
                             'product-report-terminal:'+str(terminal).casefold())})
    acquired = []
    try:
        with connection.cursor() as cursor:
            for key in keys:
                cursor.execute('SELECT pg_try_advisory_lock(%s)', [key])
                if not cursor.fetchone()[0]:
                    return {'status':'COLLECTOR_BUSY', 'orders_sent':0}
                acquired.append(key)
        from operations.host_transfer import outstanding
        if outstanding(account.pk).exists():
            return {'status':'ACCOUNT_TRANSFER_IN_PROGRESS','orders_sent':0}
        return _locked_tick(account, owner, terminal, interval, now or timezone.now(), legacy=legacy)
    finally:
        with connection.cursor() as cursor:
            for key in reversed(acquired):
                cursor.execute('SELECT pg_advisory_unlock(%s)', [key])


def _locked_tick(account, owner, terminal, interval, now, *, legacy=True):
    progress, _ = CollectionProgress.objects.get_or_create(account=account)
    if progress.next_due_at and progress.next_due_at > now:
        return {'status':'NOT_DUE', 'orders_sent':0}
    progress.attempted_at = now
    progress.status = 'COLLECTING'
    progress.save()
    # Import saved diagnostics even while MT5 is absent. Bad/changing logs do not
    # prevent broker accounting; failure is visible separately, never swallowed.
    progress.controller_status = 'ACCOUNT_CONTROLLER_NOT_CONNECTED'
    if legacy:
        try:
            import_workspace(owner, settings.BASE_DIR.parent/'data/p2')
            progress.controller_status = 'IMPORTED'
        except (ValidationError, OSError, ValueError):
            progress.controller_status = 'SOURCE_RETRY_REQUIRED'
    # Start with seven days, then collect bounded catch-up pages with one day of
    # overlap. Persist only verified imported coverage; restart repeats safely.
    start = (progress.covered_until-timedelta(days=1) if progress.covered_until
             else now-timedelta(days=7))
    if progress.covered_from:
        start = max(start, progress.covered_from)
    end = min(now, start+timedelta(days=7))
    output = StringIO()
    try:
        # Uninstallation/moved installations are operational waits, not a reason
        # to lose visible collector status or guess a different account's path.
        if not terminal.is_file():
            raise CommandError('TERMINAL_PATH_MISSING')
        if end <= start or (progress.covered_until and now <= progress.covered_until):
            raise CommandError('CLOCK_NOT_ADVANCING')
        call_command('product_report_collect', account=str(account.pk), terminal_path=str(terminal),
                     start=start.isoformat(), end=end.isoformat(), stdout=output)
        result = json.loads(output.getvalue())
        if result.get('status') not in ('REPORT_IMPORTED','REPORT_ALREADY_IMPORTED') or \
                result.get('history_start') != start.isoformat() or result.get('history_end') != end.isoformat():
            raise ValueError('Unverified collector result')
        progress.covered_from = progress.covered_from or start
        progress.covered_until = end
        progress.succeeded_at = now
        progress.failure_count = 0
        progress.status = 'CAUGHT_UP' if end == now else 'CATCHING_UP'
    except (CommandError, ValueError, TypeError) as exc:
        # Keep private exception/source content out of scheduler logs. Detailed
        # read-only diagnosis remains available via the manual collector command.
        error = str(exc).split(';',1)[0]
        progress.status = error if error in WAIT_CODES else 'COLLECTION_FAILED'
        progress.failure_count += 1
    progress.next_due_at = now+timedelta(seconds=interval)
    progress.save()
    attribution = 'NOT_ATTEMPTED'
    if progress.status in ('CAUGHT_UP','CATCHING_UP') and (not legacy or account.environment=='demo') and result.get('report_file'):
        # A separately bound provenance read cannot invalidate imported broker
        # accounting. Changed/unavailable ledger evidence stays unknown for retry.
        try:
            call_command('product_report_attribute', account=str(account.pk),owner=owner.username,
                         file=result['report_file'],product_account=not legacy,stdout=StringIO())
            attribution='VERIFIED'
        except CommandError:
            attribution='SOURCE_RETRY_REQUIRED'
    return {'status':progress.status, 'controller_status':progress.controller_status,
            'attribution_status':attribution,
            'failure_count':progress.failure_count,
            'covered_until':progress.covered_until.isoformat() if progress.covered_until else None,
            'orders_sent':0, 'controller_changed':False}

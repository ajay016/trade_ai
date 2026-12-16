"""Account-bound read-only accounting over the enrolled Windows channel."""
from datetime import timedelta
import hmac

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils.crypto import salted_hmac
from operations.enrollment import login_verified
from operations.models import AccountConfiguration
from worker_gateway.security import Rejected
from .broker_import import import_capture, moment
from .history_clock import CLOCKS
from .models import CollectionProgress

INTERVAL = timedelta(seconds=60)
# The agent asks for a login before each ~30 s observation. A login consumes
# that turn. Allow a small lead only when a periodic recheck competes for it.
RECHECK_LEAD = timedelta(seconds=15)
MAX_RECHECK_DEFERRAL = timedelta(seconds=90)
ERRORS = {'MT5_DISCONNECTED', 'WAITING_FOR_MT5', 'MT5_READ_FAILED', 'MT5_CONNECTION_FAILED',
          'CAPTURE_UNAVAILABLE', 'CAPTURE_TOO_LARGE_USE_SHORTER_WINDOW', 'ACCOUNT_HISTORY_CLOCK_AMBIGUOUS'}


def eligible(row):
    account = row.account
    worker = account.accountworker
    slot = worker.slot
    return (login_verified(account, row) and worker.mode == 'mt5_readonly' and row.host.mode == 'mt5_readonly'
            and slot and slot.enabled and slot.host_id == row.host_id and account.identity_fingerprint
            and slot.fingerprint == account.identity_fingerprint
            and account.terminalpreparation.code != 'EXISTING_OBSERVER_PREPARED')


def request_for(row, worker_id, progress):
    # Reconstruct the exact authorized interval on receipt. An old token cannot
    # authorize an import after a re-pair, credential change or cursor advance.
    manifest = AccountConfiguration.objects.filter(account_id=row.pk, state='APPROVED').order_by(
        '-created_at').values_list('manifest', flat=True).first() or {}
    clock = manifest.get('source_clock', 'utc')
    if clock not in CLOCKS:
        raise ValidationError('Unsupported report clock')
    # Leave a small clock-skew allowance between the Linux and Windows machines.
    cutoff = progress.attempted_at - timedelta(seconds=10)
    start = (max(progress.covered_from or progress.covered_until, progress.covered_until - timedelta(days=1))
             if progress.covered_until else cutoff - timedelta(days=7))
    end = min(cutoff, start + timedelta(days=7))
    cursor = progress.covered_until or start
    if end <= cursor:
        raise ValidationError('Collection clock has not advanced')
    binding = '|'.join(map(str, (row.host_id, worker_id, row.pk, row.version, row.account.accountworker.slot_id,
                                progress.attempted_at, start, end, cursor, clock)))
    return dict(start=start.isoformat(), end=end.isoformat(), cursor=cursor.isoformat(), clock=clock,
                token=salted_hmac('tradehum.remote-report.v1', binding, algorithm='sha256').hexdigest())


def _recheck_window(row, progress, now):
    return (row.next_attempt_at is not None and row.next_attempt_at <= now
            and progress.status in ('CAUGHT_UP', 'CATCHING_UP')
            and progress.next_due_at is not None and progress.next_due_at <= now + RECHECK_LEAD)


def report_before_recheck(row, now):
    """Give a verified account's due report the next observation, without starving login."""
    progress = CollectionProgress.objects.select_for_update().filter(account_id=row.pk).first()
    if not progress:
        return False
    if progress.status == 'REMOTE_COLLECTING' and progress.next_due_at and progress.next_due_at > now:
        # Issuing a login token would invalidate the outstanding report.
        return True
    if not row.next_attempt_at or now - row.next_attempt_at >= MAX_RECHECK_DEFERRAL:
        return False
    return progress.status == 'REMOTE_REQUESTED' or _recheck_window(row, progress, now)


def offer(row, worker_id, now):
    if not eligible(row):
        return {}
    progress, _ = CollectionProgress.objects.select_for_update().get_or_create(account_id=row.pk)
    if (progress.next_due_at and progress.next_due_at > now
            and progress.status != 'REMOTE_REQUESTED' and not _recheck_window(row, progress, now)):
        return {}
    if progress.status == 'REMOTE_COLLECTING':
        progress.failure_count += 1
    progress.attempted_at = now
    progress.next_due_at = now + INTERVAL
    progress.controller_status = 'ACCOUNT_CONTROLLER_NOT_CONNECTED'
    try:
        job = request_for(row, worker_id, progress)
    except ValidationError:
        progress.status = 'COLLECTION_FAILED'
        progress.failure_count += 1
        progress.save()
        return {}
    progress.status = 'REMOTE_COLLECTING'
    progress.save()
    return {'report': job}


def receive(row, worker_id, data, now):
    if set(data) != {'action','account','token','capture'} or not eligible(row):
        raise Rejected('REPORT_NOT_AUTHORIZED', 409)
    progress = CollectionProgress.objects.select_for_update().filter(account_id=row.pk).first()
    if (not progress or progress.status != 'REMOTE_COLLECTING' or not progress.next_due_at
            or progress.next_due_at <= now or not isinstance(data['token'], str) or not data['token'].isascii()):
        raise Rejected('STALE_REPORT', 409)
    try:
        job = request_for(row, worker_id, progress)
    except ValidationError:
        raise Rejected('STALE_REPORT', 409) from None
    if not hmac.compare_digest(job['token'], data['token']):
        raise Rejected('STALE_REPORT', 409)
    data = data['capture']
    try:
        if not isinstance(data, dict) or data.get('source_clock', 'utc') != job['clock']:
            raise ValidationError('Invalid capture')
        start, end = moment(data['window_start']), moment(data['window_end'])
        cursor = moment(job['cursor'])
        # A busy terminal can shorten a page to fit the gateway body limit.
        # Gaps, future captures and empty advances are never accepted.
        if not (moment(job['start']) <= start <= cursor < end <= moment(job['end'])
                and progress.attempted_at - timedelta(seconds=15) <= moment(data['observed_at']) <= now + timedelta(seconds=30)):
            raise ValidationError('Invalid coverage')
        with transaction.atomic():
            import_capture(row.account, data)
    except (ValidationError, TypeError, KeyError, ValueError, OverflowError):
        progress.status = data if isinstance(data, str) and data in ERRORS else 'COLLECTION_FAILED'
        progress.failure_count += 1
        progress.save()
        return {'status':'REPORT_FAILED'}
    progress.covered_from = progress.covered_from or start
    progress.covered_until = end
    progress.succeeded_at = now
    progress.failure_count = 0
    progress.status = 'CAUGHT_UP' if end == progress.attempted_at - timedelta(seconds=10) else 'CATCHING_UP'
    progress.save()
    return {'status':'REPORT_IMPORTED'}

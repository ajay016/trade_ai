"""Account-scoped demo enrollment and fenced, non-trading connection checks."""
import base64
from datetime import timedelta
import hashlib
import hmac
import json
import os
from pathlib import Path
import subprocess
import uuid
from django.conf import settings
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError, connection, transaction
from django.db.models import Case, Value, When
from django.utils import timezone
from django.views.decorators.debug import sensitive_variables
from trading.models import TradingAccount
from .account_mode import verified_code as expected_login_code
from .mt5_directory import DIRECTORY_ERRORS
from .models import (AccountWorker, TerminalPreparation, BrokerEnrollment, EnrollmentEvent,
                     TerminalSlot, WorkerEvent)
from .provisioning import account_path, safe_path
from .services import _root
from .windows_secrets import seal, unseal, SecretUnavailable

READY_PREPARATIONS = ('PREPARED_AWAITING_VERIFIED_LOGIN', 'EXISTING_OBSERVER_PREPARED')
REFRESH_PENDING = 'INITIAL_CONNECTION_REFRESH'
PAUSED = 'VERIFICATION_PAUSED'
PERMANENT = {'IDENTITY_MISMATCH','NOT_REAL','NOT_DEMO','ACCOUNT_CHANGED','PORTABLE_PATH_MISMATCH',
             'BROKER_LOGIN_REJECTED','IDENTITY_ALREADY_VERIFIED','INVALID_RESULT','WINDOWS_SECRET_UNAVAILABLE',
             'TERMINAL_BUILD_CHANGED','UNTRUSTED_TERMINAL_SIGNATURE','REDIRECTED_TERMINAL_PATH',
             'INVALID_TERMINAL_FILE','INVALID_CONFIG_PATH','PORTABLE_INTERACTIVE_AUTH_REQUIRED',
             'PORTABLE_LOGIN_TARGET_MISMATCH','PORTABLE_PASSWORD_STORAGE_ENABLED','PORTABLE_ENCRYPTED_CONFIG_REQUIRED'}
TRANSIENT = {'MT5_CONNECTION_FAILED','MT5_SESSION_LOGIN_REQUIRED','MT5_DISCONNECTED','MT5_READ_FAILED',
             'ENROLLMENT_CHECK_FAILED','ENROLLMENT_TIMEOUT','BROKER_LOGIN_FAILED',*DIRECTORY_ERRORS,'PORTABLE_DIALOG_UNAVAILABLE','PORTABLE_START_EXITED','PORTABLE_START_NOT_CONFIRMED'}


def execution_busy(account_id):
    from .models import AccountLease, AccountRuntimeControl
    return (AccountLease.objects.filter(account_id=account_id,expires_at__gt=timezone.now()).exists() or
            AccountRuntimeControl.objects.filter(account_id=account_id).exclude(desired='stopped').exists())


def account_access(actor, account_id):
    if not actor.is_active:
        raise PermissionDenied('Account access denied')
    account = TradingAccount.objects.select_related('owner').get(pk=account_id)
    if not actor.is_superuser and account.owner_id != actor.pk:
        raise PermissionDenied('Account access denied')
    return account


def with_connection_status(accounts):
    """One read for the account cards and their verification state, excluding credentials."""
    return accounts.select_related('owner','brokerenrollment__host__hostconnection').defer(
        'brokerenrollment__protected_secret','brokerenrollment__host__hostconnection__invitation_digest')


def _host_unavailable(host, now):
    remote = getattr(host, 'hostconnection', None)
    return not host.enabled or bool(remote and (not remote.worker_id or not host.heartbeat_at or
                                               host.heartbeat_at < now-timedelta(seconds=90)))


def login_verified(account, row):
    return bool(row and row.enabled and row.verified_at and not row.token and
                row.code == expected_login_code(account))


def connection_status(account):
    row = getattr(account, 'brokerenrollment', None)
    if row is None:
        return None, False
    verified = login_verified(account, row)
    if not verified and row.code in ('LIVE_LOGIN_VERIFIED', 'DEMO_LOGIN_VERIFIED'):
        return 'LOGIN_UNVERIFIED', False
    return row.code, verified


def verification_hold(account, row, now):
    """Shared activation gate for a saved login. A pending check is never proof."""
    if not row:
        return None
    if row.code == PAUSED:
        return ('MT5 verification paused', 'Resume verification, replace the saved password or delete this account.')
    if not row.enabled:
        return ('MT5 verification paused', 'Review the saved connection before activating trading.')
    if login_verified(account, row):
        return None
    if row.code == 'BROKER_LOGIN_REJECTED':
        return ('MT5 login rejected', 'Check the MT5 login, trading password and broker server, then update the saved connection.')
    if row.code in PERMANENT:
        return ('MT5 verification blocked', 'Review the connection details and resolve the issue before activating trading.')
    if row.lease_until and row.lease_until > now:
        return ('Verifying MT5 login', 'Verification is in progress. Trading can be activated after the login is verified.')
    remote = getattr(row.host, 'hostconnection', None)
    # A first local check can run synchronously inside activation. A remote
    # host can only return a queued request, never a synchronous login proof.
    if not remote and not settings.LOCAL_COMPOSE_CONTAINER and row.code == 'CREDENTIALS_ENROLLED' and not row.token:
        return None
    if _host_unavailable(row.host, now):
        return ('Waiting for a connection', 'Verification is paused until the verification service reconnects.')
    if row.code in TRANSIENT:
        if row.code == 'PORTABLE_START_EXITED':
            title = 'MT5 closed during startup'
            issue = 'The connection closed before we could verify your login.'
        elif row.code in DIRECTORY_ERRORS:
            title = 'Broker server lookup failed'
            issue = f'MT5 could not look up {account.server}.'
        else:
            title = 'MT5 verification incomplete'
            issue = 'The last login check did not complete.'
        if row.next_attempt_at and row.next_attempt_at > now:
            retry = f'Next automatic attempt from {row.next_attempt_at:%H:%M:%S UTC}.'
        else:
            retry = 'Waiting for the next automatic check.'
        return title, f'{issue} {retry}'
    return ('MT5 verification pending', 'Your login is waiting to be checked. Trading can be activated after verification.')


def require_verified_enrollment(account):
    if settings.LOCAL_COMPOSE:
        from .models import PendingAccountSetup
        if PendingAccountSetup.objects.filter(pk=account.pk, state='waiting').exists():
            raise ValidationError('Wait for the saved MT5 connection details to be verified.')
    row = BrokerEnrollment.objects.select_related('host__hostconnection').defer('protected_secret').filter(pk=account.pk).first()
    hold = verification_hold(account, row, timezone.now())
    if hold:
        raise ValidationError(f'{hold[0]}. {hold[1]}')


@sensitive_variables()
def validate_credentials(account, login, password):
    if not isinstance(login,str) or not login.isascii() or not login.isdigit() or not 1 <= len(login) <= 20:
        raise ValidationError('Enter the numeric MT5 login registered for this account')
    if not isinstance(password,str) or not 1 <= len(password) <= 256 or any(ord(c)<32 for c in password):
        raise ValidationError('Enter a valid MT5 password')
    if len(settings.ACCOUNT_FINGERPRINT_KEY) < 32:
        raise ValidationError('Account identity service is unavailable')
    canonical = json.dumps([account.broker.strip().casefold(), account.server.strip().casefold(), str(int(login))])
    fingerprint = hmac.new(settings.ACCOUNT_FINGERPRINT_KEY.encode(), canonical.encode(), hashlib.sha256).hexdigest()
    if not account.enrollment_fingerprint or not hmac.compare_digest(fingerprint, account.enrollment_fingerprint):
        raise ValidationError('MT5 login does not match the registered account')


@transaction.atomic
def set_retry_paused(actor, account_id, *, paused):
    """Fence a remote first-login probe without disabling or releasing its slot."""
    from worker_gateway.models import HostConnection
    from .deletion_check import require_not_deleting
    from .host_transfer import outstanding
    account_access(actor, account_id)
    worker = AccountWorker.objects.select_for_update().get(pk=account_id)
    row = BrokerEnrollment.objects.select_for_update().get(pk=account_id)
    require_not_deleting(account_id)
    checking = {'DEMO_LOGIN_CHECKING', 'LIVE_LOGIN_CHECKING', 'REMOTE_VERIFICATION_PENDING', 'CREDENTIALS_ENROLLED'}
    if (not worker.enabled or worker.mode != 'mt5_readonly' or worker.slot_id or row.verified_at
            or worker.token != row.token or execution_busy(account_id) or outstanding(account_id).exists()
            or not HostConnection.objects.filter(host_id=row.host_id).exists()
            or row.events.filter(code__in=('LIVE_LOGIN_VERIFIED','DEMO_LOGIN_VERIFIED')).exists()
            or (paused and (not row.enabled or row.code not in TRANSIENT | checking))
            or (not paused and (row.enabled or row.code != PAUSED))):
        raise ValidationError('Verification status changed. Review the latest connection status.')
    # A worker may already have the old job. Its reply must never undo a pause.
    worker.token = worker.lease_until = None
    worker.save(update_fields=['token','lease_until'])
    row.enabled = not paused
    row.code = PAUSED if paused else 'REMOTE_VERIFICATION_PENDING'
    row.token = row.lease_until = None
    row.next_attempt_at = None if paused else timezone.now()
    row.save(update_fields=['enabled','code','token','lease_until','next_attempt_at','updated_at'])
    EnrollmentEvent.objects.create(enrollment=row, actor=actor, code=row.code)
    return {'status': row.code, 'reason': 'Verification will resume automatically.' if not paused else
            'Automatic checks paused.', 'orders_sent': 0}


@sensitive_variables()
@transaction.atomic
def enroll(actor, account_id, login, password):
    from .deletion_check import require_not_deleting
    account = account_access(actor, account_id)
    if account.environment not in ('demo','live') or not account.owner.is_active:
        raise ValidationError('An active customer MT5 account is required')
    validate_credentials(account, login, password)
    from .trial_release import require_available_for_setup
    require_available_for_setup(account_id)
    worker = AccountWorker.objects.select_for_update().get(pk=account.pk)
    require_not_deleting(account_id)
    if execution_busy(account.pk):raise ValidationError('Disable automation before changing your MT5 connection.')
    prep = TerminalPreparation.objects.select_related('slot').get(pk=account.pk)
    if prep.code not in READY_PREPARATIONS or worker.mode != 'mt5_readonly':
        raise ValidationError('Please wait for account setup to finish.')
    if worker.slot_id not in (None, prep.slot_id):
        raise ValidationError('Your MT5 connection needs review. Please contact support.')
    previous = BrokerEnrollment.objects.select_for_update().filter(pk=account.pk).first()
    if previous and previous.code == REFRESH_PENDING:
        raise ValidationError('We’re preparing a fresh MT5 connection. Please wait for verification.')
    if previous and previous.lease_until and previous.lease_until > timezone.now():
        raise ValidationError('A connection check is running; retry after it finishes')
    version = uuid.uuid4()
    try:
        from worker_gateway.models import HostConnection
        protect = seal
        remote = HostConnection.objects.filter(host_id=prep.slot.host_id).exists()
        if remote:
            from .remote_hosts import seal_remote
            protect = seal_remote
        protected = protect({'login':str(int(login)), 'password':password}, account.pk, prep.slot.host_id, version)
    except SecretUnavailable:
        raise ValidationError('We couldn’t save your MT5 login securely. Please contact support.') from None
    refresh = (remote and previous and previous.code == 'BROKER_LOGIN_REJECTED'
               and refresh_allowed(previous, worker, prep))
    row, _ = BrokerEnrollment.objects.update_or_create(account=account, defaults={
        'host_id':prep.slot.host_id,'version':version,'protected_secret':protected,'enabled':True,
        'code':'CREDENTIALS_ENROLLED','token':None,'lease_until':None,'next_attempt_at':None,
        'verified_at':None,'capabilities':{},'failures':0})
    EnrollmentEvent.objects.create(enrollment=row, actor=actor, code='CREDENTIALS_ENROLLED')
    if refresh:
        queue_refresh(row)
    return {'status':row.code, 'account':str(account.pk), 'orders_sent':0}


def refresh_allowed(row, worker, prep):
    """Never rebuild an imported, assigned, previously verified or trading terminal."""
    from pathlib import PureWindowsPath
    from .models import AccountRuntimeControl
    slot = prep.slot
    return (row.enabled and worker.enabled and worker.mode == 'mt5_readonly'
            and prep.code == 'PREPARED_AWAITING_VERIFIED_LOGIN'
            and not row.verified_at and not worker.account.identity_fingerprint
            and not worker.slot_id and not slot.enabled and not hasattr(slot, 'assignment')
            and not hasattr(slot, 'parked') and slot.host_id == row.host_id
            and slot.fingerprint == worker.account.enrollment_fingerprint
            and PureWindowsPath(slot.terminal_path) == account_path(row.host_id, row.pk)
            and not row.events.filter(code__in=('LIVE_LOGIN_VERIFIED', 'DEMO_LOGIN_VERIFIED')).exists()
            and not AccountRuntimeControl.objects.filter(account_id=row.pk).exists()
            and not execution_busy(row.pk))


def queue_refresh(row):
    # The private installation can be replaced. Its slot, customer, partner
    # proof and sealed enrollment stay bound until the owning agent confirms.
    row.code = REFRESH_PENDING
    row.save(update_fields=['code', 'updated_at'])
    EnrollmentEvent.objects.create(enrollment=row, code=row.code)


def status(actor, account_id):
    account = account_access(actor, account_id)
    # Show whether a protected record exists without fetching the ciphertext for display.
    row = BrokerEnrollment.objects.defer('protected_secret').annotate(
        has_secret=Case(When(protected_secret=b'', then=Value(False)), default=Value(True)),
    ).filter(pk=account.pk).first()
    return enrollment_details(account, row, bool(row and row.has_secret))


def enrollment_details(account, row, credentials_saved):
    """Build the connection panel from the same enrollment used for its access notice."""
    code = row.code if row else 'CREDENTIALS_REQUIRED'
    if code in ('LIVE_LOGIN_VERIFIED', 'DEMO_LOGIN_VERIFIED') and not login_verified(account, row):
        code = 'LOGIN_UNVERIFIED'
    return {'account':str(account.pk), 'code':code,
            'capabilities':row.capabilities if row else {},
            'credentials_saved':credentials_saved,
            'verified_at':row.verified_at if row else None, 'failures':row.failures if row else 0,
            'next_attempt_at':row.next_attempt_at if row else None,
            'checking':bool(row and row.lease_until and row.lease_until > timezone.now()),
            'events':list(row.events.order_by('-recorded_at').values('code','recorded_at')[:30]) if row else [],
            'trading_enabled':False}


@transaction.atomic
def _claim_with_reason(actor, account_id, *, activation=False, remote=False):
    _root(actor)
    worker = AccountWorker.objects.select_for_update().select_related('account__owner').get(pk=account_id)
    row = BrokerEnrollment.objects.select_for_update().select_related('host').get(pk=account_id)
    if row.code == REFRESH_PENDING:
        return None, 'We’re preparing a fresh MT5 connection.'
    now = timezone.now()
    from billing.models import PackageAccountChoice
    if not row.verified_at and PackageAccountChoice.objects.filter(pk=account_id,hosting_retained=False).exists():
        return None, 'This account is outside the new package allowance.'
    from .host_transfer import outstanding
    if outstanding(account_id).exists() or execution_busy(account_id):
        return None, 'Trading is active. Disable automation before checking this login again.'
    if (not worker.enabled or not row.enabled or not row.host.enabled or not worker.account.owner.is_active or
        worker.account.environment not in ('demo','live') or worker.mode != 'mt5_readonly'):
        return None, 'Connection verification is unavailable. Please contact support.'
    if row.lease_until and row.lease_until > now or worker.lease_until and worker.lease_until > now:
        return None, 'Another account check is in progress. Please wait for it to finish.'
    # An explicit activation can recheck a previously verified but restricted login
    # immediately after the broker unlocks it. Failed login retry delays still apply.
    retry_permission = activation and row.code in ('LIVE_LOGIN_VERIFIED','DEMO_LOGIN_VERIFIED') and row.capabilities.get('broker_trading_allowed') is False
    if row.next_attempt_at and row.next_attempt_at > now and not retry_permission:
        return None, f'The next verification is available after {row.next_attempt_at:%H:%M:%S} UTC on {row.next_attempt_at:%d %b %Y}.'
    if row.code in PERMANENT:
        return None, 'Resolve the connection issue shown for this account before retrying.'
    prep = TerminalPreparation.objects.select_related('slot','template').get(pk=account_id)
    if hasattr(prep.slot,'parked'):
        return None, 'Automation is off. Activate trading to reconnect this account.'
    from worker_gateway.models import HostConnection
    if remote != HostConnection.objects.filter(host_id=row.host_id).exists():
        return None, 'Your login will be verified automatically.'
    existing=prep.code=='EXISTING_OBSERVER_PREPARED'
    if remote:
        # sync() locks this host before dispatching the request. Keep the count
        # and the new lease in that transaction, including for older agents.
        in_progress = BrokerEnrollment.objects.filter(
            host_id=row.host_id, token__isnull=False, lease_until__gt=now)
        free_checks = row.host.concurrency - in_progress.count()
        if free_checks <= 0:
            return None, 'Your login is queued for verification.'
        if not existing and login_verified(worker.account, row):
            from reporting.remote import report_before_recheck
            from .deletion_check import pending as pending_deletions
            from .remote_hosts import assigned
            if report_before_recheck(row, now):
                return None, 'Your login will be verified automatically.'
            # A failed recheck suspends reporting until a successful retry.
            # Protect its next polling turn, including the short initial backoff.
            # An absent observer must not hold up the host indefinitely.
            retries = assigned(row.host).filter(
                code__in=TRANSIENT, verified_at__isnull=False, token__isnull=True,
                next_attempt_at__range=(now - timedelta(seconds=45), now + timedelta(seconds=15)),
            ).exclude(pk__in=pending_deletions().values('account_id'))
            if retries.count() >= free_checks:
                return None, 'Your login is queued for verification.'
    target = prep.slot.terminal_path if remote else safe_path(prep.slot.terminal_path if existing else account_path(row.host_id, account_id))
    if (str(target).casefold() != prep.slot.terminal_path or prep.slot.host_id != row.host_id or
        worker.slot_id not in (None, prep.slot_id) or prep.slot.fingerprint != worker.account.enrollment_fingerprint):
        raise ValidationError('Managed terminal identity or location changed')
    # The remote agent allows 115 seconds for the probe, plus file verification
    # and the signed round trip. Expiring at 90s discarded legitimate failures
    # and immediately repeated the same check without recording a backoff.
    seconds = 150 if remote else (135 if prep.template.broker=='*' else 90)
    row.token, row.lease_until = uuid.uuid4(), now+timedelta(seconds=seconds)
    row.code = 'LIVE_LOGIN_CHECKING' if worker.account.environment == 'live' else 'DEMO_LOGIN_CHECKING'
    row.save()
    # Block observer claims during the login check, including recovery after an
    # expired login lease. This never clears an execution/legacy-controller lease.
    worker.lease_until = row.lease_until
    worker.token = row.token
    worker.save(update_fields=['lease_until','token'])
    EnrollmentEvent.objects.create(enrollment=row,actor=actor,code=row.code)
    # Only an unused, account-specific reservation may retry its first login.
    # Rotation clears verified_at, so consult the durable verification events too.
    initial_login = (not existing and worker.slot_id is None and not prep.slot.enabled
        and not row.verified_at and not EnrollmentEvent.objects.filter(enrollment=row,
            code__in=('LIVE_LOGIN_VERIFIED', 'DEMO_LOGIN_VERIFIED')).exists())
    update = {}
    if not existing and row.verified_at and worker.slot_id == prep.slot_id:
        if remote and prep.slot.enabled and prep.slot.fingerprint == worker.account.identity_fingerprint:
            # Only this verified, dedicated installation may restore the same
            # login after a cold stop. Never apply this to user-owned terminals.
            update['restore_verified_login'] = True
        from .terminal_activation import accepts_vendor_update
        from .provisioning import template_path
        if accepts_vendor_update(account_id):
            update.update({'accept_vendor_update': True} if remote else {'update_reference': str(template_path(prep.template))})
    return dict(account=str(account_id), host=str(row.host_id), version=str(row.version), token=str(row.token),
                initial_login=initial_login,
                terminal_path=str(target), existing_observer=existing, discover_server=not existing and prep.template.broker=='*', sha256=prep.template.sha256, broker=worker.account.broker,
                server=worker.account.server, environment=worker.account.environment, fingerprint=worker.account.enrollment_fingerprint,
                protected_secret=base64.b64encode(bytes(row.protected_secret)).decode(), **update), None


def claim(actor, account_id):
    job, _ = _claim_with_reason(actor, account_id)
    return job


def run_connection(job):
    env = {k:v for k,v in os.environ.items() if k.upper() in
           {'SYSTEMROOT','WINDIR','PATH','TEMP','TMP','USERPROFILE','APPDATA','LOCALAPPDATA','PROGRAMDATA'}}
    env['PYTHONUTF8'] = '1'
    payload = dict(job, key=settings.ACCOUNT_FINGERPRINT_KEY)
    try:
        process = subprocess.run([str(settings.BASE_DIR.parent/'venv/Scripts/python.exe'),
                                  str(Path(__file__).with_name('enrollment_probe.py'))],
            input=json.dumps(payload), text=True, capture_output=True,
            timeout=110 if job.get('discover_server') else 65, env=env,
            creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        if process.returncode:
            return {'status':'ENROLLMENT_CHECK_FAILED','orders_sent':0}
        return json.loads(process.stdout)
    except subprocess.TimeoutExpired:
        return {'status':'ENROLLMENT_TIMEOUT','orders_sent':0}
    except (OSError, ValueError):
        return {'status':'ENROLLMENT_CHECK_FAILED','orders_sent':0}


def alias_conflict(account, enrollment):
    """Serialize binding on the MT5 server, independently of the user-entered broker label."""
    normalized=account.server.strip().casefold()
    lock=int.from_bytes(hashlib.sha256(('verified-mt5-server:'+normalized).encode()).digest()[:8],'big',signed=True)
    with connection.cursor() as cursor:
        cursor.execute('SELECT pg_advisory_xact_lock(%s)',[lock])
    others=TradingAccount.objects.filter(server__iexact=account.server,identity_fingerprint__isnull=False).exclude(
        broker__iexact=account.broker).exclude(pk=account.pk).values_list('broker','identity_fingerprint')
    peers=list(others)
    if not peers:return False
    from .remote_hosts import PREFIX, open_remote
    if bytes(enrollment.protected_secret).startswith(PREFIX):
        credentials=open_remote(enrollment)
    else:
        credentials=unseal(bytes(enrollment.protected_secret),account.pk,enrollment.host_id,enrollment.version)
    login=str(int(credentials['login']))
    for broker,identity in peers:
        canonical=json.dumps([broker.strip().casefold(),normalized,login]).encode()
        expected=hmac.new(settings.ACCOUNT_FINGERPRINT_KEY.encode(),canonical,hashlib.sha256).hexdigest()
        if hmac.compare_digest(expected,identity):return True
    return False


@transaction.atomic
def finish(job, result):
    worker = AccountWorker.objects.select_for_update().get(pk=job['account'])
    row = BrokerEnrollment.objects.select_for_update().get(pk=job['account'])
    now = timezone.now()
    if (str(row.token) != job['token'] or str(row.version) != job['version'] or not row.enabled or
        not row.lease_until or row.lease_until <= now or str(worker.token) != job['token']):
        return False
    from billing.models import PackageAccountChoice
    if not row.verified_at and PackageAccountChoice.objects.filter(pk=row.pk,hosting_retained=False).exists():
        return False
    code = result.get('status') if isinstance(result,dict) and type(result.get('orders_sent')) is int and result['orders_sent']==0 else 'INVALID_RESULT'
    verified_code='LIVE_LOGIN_VERIFIED' if job.get('environment','demo')=='live' else 'DEMO_LOGIN_VERIFIED'
    if code not in PERMANENT | TRANSIENT | {verified_code}:
        code = 'INVALID_RESULT'
    snapshot = result.get('snapshot') if isinstance(result,dict) else None
    if code == verified_code and (not isinstance(snapshot,dict) or set(snapshot)!={'positions','pending'} or
                                       any(type(v) is not int or not 0<=v<=10000 for v in snapshot.values())):
        code = 'INVALID_RESULT'
    if code == verified_code:
        prep = TerminalPreparation.objects.select_related('slot').get(pk=row.pk)
        if (worker.slot_id not in (None,prep.slot_id) or not worker.account.owner.is_active or not row.host.enabled or
            worker.account.environment != job.get('environment','demo') or worker.account.enrollment_fingerprint != job['fingerprint'] or
            (worker.account.broker, worker.account.server) != (job['broker'],job['server']) or
            prep.slot.terminal_path != job['terminal_path'].casefold() or prep.slot.host_id != row.host_id):
            code = 'INVALID_RESULT'
        else:
            try:
                if alias_conflict(worker.account,row):code='IDENTITY_ALREADY_VERIFIED'
            except SecretUnavailable:
                code='WINDOWS_SECRET_UNAVAILABLE'
        if code==verified_code and not worker.account.identity_fingerprint:
            # The first successful broker check owns the globally unique binding.
            # Losing a concurrent claim must leave this worker's slot disabled.
            try:
                with transaction.atomic():
                    from trading.identity_claims import verify as verify_identity_claim
                    verify_identity_claim(worker.account)
                    TradingAccount.objects.filter(pk=row.pk,identity_fingerprint__isnull=True).update(
                        identity_fingerprint=job['fingerprint'],pending_fingerprint=None)
            except (IntegrityError, ValidationError):
                code='IDENTITY_ALREADY_VERIFIED'
        if code==verified_code:
            slot = TerminalSlot.objects.select_for_update().get(pk=prep.slot_id)
            slot.enabled = worker.account.environment in ('demo','live'); slot.save(update_fields=['enabled'])
            worker.slot = slot
            worker.state, worker.code, worker.failures = 'observing','READ_ONLY_READY',0
            worker.snapshot, worker.last_success_at = snapshot, now
            worker.next_attempt_at = now+timedelta(seconds=30)
            row.capabilities=result.get('capabilities',{})
            row.verified_at, row.failures, row.next_attempt_at = now,0,now+timedelta(minutes=5)
            WorkerEvent.objects.create(worker=worker,code=worker.code,generation=worker.generation)
    if code != verified_code:
        row.failures += 1
        row.next_attempt_at = now+timedelta(seconds=min(300,5*2**min(row.failures,6))) if code in TRANSIENT else None
    row.code, row.token, row.lease_until = code, None, None
    worker.token, worker.lease_until = None,None
    row.save(); worker.save()
    EnrollmentEvent.objects.create(enrollment=row,code=code)
    # A failed broker lookup can leave a partial MT5 profile behind. Rebuild
    # once before the already scheduled retry. Never auto-retry an auth denial.
    if code in DIRECTORY_ERRORS and not row.events.filter(code=REFRESH_PENDING).exists():
        from worker_gateway.models import HostConnection
        if HostConnection.objects.filter(host_id=row.host_id).exists():
            prep = TerminalPreparation.objects.select_related('slot').get(pk=row.pk)
            if refresh_allowed(row, worker, prep):
                queue_refresh(row)
    return True


@transaction.atomic
def _request_native_check(actor, account_id):
    """Queue a read-only login check without claiming the terminal on Linux."""
    from .deletion_check import require_not_deleting
    from .models import PendingAccountSetup
    _root(actor)
    require_not_deleting(account_id)
    row = BrokerEnrollment.objects.select_for_update(of=('self',)).select_related('host').defer(
        'protected_secret').get(pk=account_id)
    now = timezone.now()
    if (row.host.name != settings.LOCAL_MT5_NODE or hasattr(row.host, 'hostconnection')
            or not row.enabled or not row.host.enabled or row.code in PERMANENT
            or execution_busy(account_id) or PendingAccountSetup.objects.filter(pk=account_id, state='waiting').exists()):
        return {'status':'NOT_DUE_OR_BLOCKED', 'reason':'Review the account and connection status first.', 'orders_sent':0}
    if row.lease_until and row.lease_until > now:
        return {'status':'REMOTE_VERIFICATION_PENDING', 'reason':'MT5 login verification is in progress.', 'orders_sent':0}
    if row.next_attempt_at and row.next_attempt_at > now:
        return {'status':'NOT_DUE_OR_BLOCKED', 'reason':f'Try again after {row.next_attempt_at:%H:%M:%S UTC}.', 'orders_sent':0}
    if row.code != 'REMOTE_VERIFICATION_PENDING':
        row.code, row.next_attempt_at = 'REMOTE_VERIFICATION_PENDING', now
        row.save(update_fields=['code', 'next_attempt_at'])
        EnrollmentEvent.objects.create(enrollment=row, actor=actor, code=row.code)
    return {'status':row.code, 'reason':'Your MT5 login is queued for verification.', 'orders_sent':0}


def connect_once(actor, account_id, *, runner=None, activation=False):
    from worker_gateway.models import HostConnection
    if HostConnection.objects.filter(host__brokerenrollment__account_id=account_id).exists():
        _root(actor)
        row=BrokerEnrollment.objects.select_related('host__hostconnection').defer('protected_secret').get(pk=account_id)
        if not row.enabled or row.code in PERMANENT:
            return {'status':'NOT_DUE_OR_BLOCKED','reason':'Review the saved credentials and connection status.','orders_sent':0}
        if execution_busy(account_id):
            return {'status':'NOT_DUE_OR_BLOCKED','reason':'Trading is active. Disable automation before checking this login again.','orders_sent':0}
        now = timezone.now()
        if row.lease_until and row.lease_until > now:
            return {'status':'REMOTE_VERIFICATION_PENDING','reason':'MT5 login verification is already in progress.','orders_sent':0}
        if _host_unavailable(row.host, now):
            return {'status':'REMOTE_VERIFICATION_PENDING','reason':'Waiting for the verification service to reconnect.','orders_sent':0}
        if row.code in TRANSIENT and row.next_attempt_at and row.next_attempt_at > now:
            return {'status':'REMOTE_VERIFICATION_PENDING',
                    'reason':f'The next automatic check is scheduled from {row.next_attempt_at:%H:%M:%S UTC}.','orders_sent':0}
        if row.verified_at and not row.token:
            BrokerEnrollment.objects.filter(pk=account_id,version=row.version,token__isnull=True,
                code=row.code,enabled=True).update(next_attempt_at=now)
        return {'status':'REMOTE_VERIFICATION_PENDING','reason':'MT5 login verification is queued. Trading remains off.','orders_sent':0}
    if settings.LOCAL_COMPOSE_CONTAINER:
        return _request_native_check(actor, account_id)
    job, reason = _claim_with_reason(actor, account_id, activation=activation)
    if job is None:
        return {'status':'NOT_DUE_OR_BLOCKED','reason':reason,'orders_sent':0}
    try:
        result = (runner or run_connection)(job)
    except Exception:
        result = {'status':'ENROLLMENT_CHECK_FAILED','orders_sent':0}
    accepted = finish(job,result)
    code = BrokerEnrollment.objects.get(pk=account_id).code
    outcome = {'status':code, 'accepted':accepted, 'orders_sent':0}
    if accepted and code == 'LIVE_LOGIN_VERIFIED':
        from trading.partner_verification import check
        outcome['partner_status'] = check(account_id)
    return outcome

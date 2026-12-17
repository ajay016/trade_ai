from django.conf import settings
from django.db import connection, DatabaseError
from django.db.migrations.executor import MigrationExecutor
from django.utils import timezone
from accounts.models import User, RootAuthenticator


def check_partner_report(actor):
    from uuid import UUID
    from .services import _root
    from trading.exness_report import read_page, ReportUnavailable
    _root(actor)
    try:
        page = read_page(0, 5, limit=1)
        rows = page.get('data') if isinstance(page, dict) else None
        totals = page.get('totals') if isinstance(page, dict) else None
        count = totals.get('count') if isinstance(totals, dict) else None
        if type(count) is not int or count < 0 or not isinstance(rows, list) or len(rows) != min(1, count):
            raise ReportUnavailable('response')
        if rows:
            row = rows[0]
            if not isinstance(row, dict):
                raise ReportUnavailable('response')
            login = str(row.get('client_account', ''))
            if not login.isascii() or not login.isdigit() or not row.get('platform'):
                raise ReportUnavailable('response')
            try:
                UUID(str(row.get('client_uid')))
            except ValueError:
                raise ReportUnavailable('response') from None
        detail = ('Exness accepted the signed request and returned the account mapping fields.' if rows else
                  'Exness accepted the signed request. Your partner report currently has no accounts.')
        return {'ok': True, 'detail': detail}
    except ReportUnavailable as error:
        guidance = {
            'configuration': 'Check the Exness API hostname and both Partnership keys in the Django environment.',
            'signing_key': 'Check the hex signing key configured for the Partnership API key.',
            'authentication': 'Exness rejected authentication. Check the key pair, allowed source IP and server clock.',
            'access': 'Exness denied access. Check the report permission and the API host listed in your partner dashboard.',
            'rate_limit': 'Exness is rate limiting report requests. Wait before checking again.',
            'network': 'Exness could not be reached securely. Check DNS, HTTPS access and connectivity from this host.',
            'provider': 'The Exness report endpoint returned an unsuccessful response. Check the configured host and retry later.',
        }
        return {'ok': False, 'detail': guidance.get(str(error), 'Exness returned an unreadable client-account report. Retry later.')}


def trading_report(actor):
    """Point-in-time evidence, without orders, publisher setup or credential output."""
    from collections import Counter
    from itertools import batched
    from django.core.exceptions import ValidationError
    from reporting.models import CollectionProgress
    from trading.models import TradingAccount
    from .account_activity import activities, publisher_snapshot
    from .worker_diagnostics import CHECK_FAILURES
    from .management.commands.product_signal_collector import readiness
    from .services import _root
    _root(actor)
    if settings.LOCAL_COMPOSE_CONTAINER:
        # Docker shares the Windows publisher status file, not the host's Telegram secrets.
        collector = 'managed_on_local_windows_host'
    else:
        try:
            collector, _ = readiness()
        except (ValidationError, OSError):
            collector = 'configuration_rejected'
    snapshot = publisher_snapshot()
    _, publisher_fresh, streams = snapshot
    accounts = TradingAccount.objects.select_related('owner').order_by('pk')
    states = Counter()
    issues = Counter()
    requested = listening = total = 0
    for batch in batched(accounts.iterator(chunk_size=100),100):
        rows = activities(batch, include_access=False, publisher_status=snapshot)
        for account in batch:
            row = rows[str(account.pk)]
            total += 1
            states[row['state']] += 1
            requested += int(row['requested_state'] == 'running')
            listening += int(row['execution_connected'])
            if row['requested_state'] == 'running' and not row['execution_connected'] and row['worker_reason'] in CHECK_FAILURES:
                issues[row['worker_reason']] += 1
    now = timezone.now()
    overdue = CollectionProgress.objects.filter(next_due_at__lt=CollectionProgress.overdue_before(now)).count()
    return dict(checked_at=now.isoformat(),gateway_enabled=settings.WORKER_GATEWAY_ENABLED,
                broker_reports_overdue=overdue,
                native_grants_enabled=settings.NATIVE_GRANTS_ENABLED,signals_enabled=settings.LIVE_SIGNALS_ENABLED,
                fallback_mode=settings.SIGNAL_FALLBACK_MODE,collector_prerequisites=collector,
                publisher_heartbeat_fresh=publisher_fresh,collecting_streams=len(streams),worker_issues=dict(issues),
                accounts=total,requested_running=requested,listening=listening,states=dict(states),
                payment_provider=settings.CRYPTO_PROVIDER,nowpayments_environment=settings.NOWPAYMENTS_ENVIRONMENT,
                scope='Connectivity only. Entry permission is evaluated separately for each signal.')


def readiness_report():
    checks = []
    root_mfa_ready = False
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
        executor = MigrationExecutor(connection)
        pending = len(executor.migration_plan(executor.loader.graph.leaf_nodes()))
        checks.append({"name":"PostgreSQL and schema", "status":"pass" if pending == 0 else "blocked", "detail":f"{pending} pending migrations"})
        roots=User.objects.filter(is_superuser=True,is_active=True)
        root_mfa_ready=settings.REQUIRE_ROOT_MFA and roots.exists() and RootAuthenticator.objects.filter(user__in=roots,confirmed=True).count()==roots.count()
    except DatabaseError:
        checks.append({"name":"PostgreSQL and schema", "status":"blocked", "detail":"Database unavailable; connection details omitted"})
    checks.extend([
        {"name":"Deployment mode", "status":"blocked" if settings.DEBUG else "configured", "detail":"Development mode; no release approval" if settings.DEBUG else "Production settings still require deployment acceptance"},
        {"name":"Root MFA", "status":"configured" if root_mfa_ready else "blocked", "detail":"Encrypted TOTP and replay/throttle guards implemented; all active owners must enroll and verify"},
        {"name":"Verified customer identity", "status":"configured" if settings.IDENTITY_EMAIL_ENABLED and settings.REQUIRE_VERIFIED_EMAIL else "blocked", "detail":"Verification and password-recovery flows implemented; real email service and delivery acceptance required"},
        {"name":"Payment provider", "status":"blocked", "detail":(
            "NOWPayments is configured for sandbox payments. Live payments have not been tested."
            if settings.CRYPTO_PROVIDER == 'nowpayments' and settings.NOWPAYMENTS_ENABLED
            and settings.NOWPAYMENTS_ENVIRONMENT == 'sandbox' else "Payment acceptance requires separate verification.")},
        {"name":"Execution workers", "status":"configured" if settings.NATIVE_GRANTS_ENABLED and settings.LIVE_SIGNALS_ENABLED else "blocked", "detail":"Shared Demo/Real account adapter implemented. Configuration is not broker readiness; inspect each account heartbeat, lease and signal route. Production acceptance remains separate."},
        {"name":"Production recovery and alerts", "status":"blocked", "detail":"Local logical restore drill only; encrypted off-site backups, retention, secrets recovery and alerts pending"},
        {"name":"Native apps", "status":"deferred", "detail":"Native Android is separate from web-product acceptance; no Capacitor requirement."},
        {"name":"Operational trading acceptance", "status":"blocked", "detail":"Existing demo evidence is separate and has not been certified by these product tests"},
    ])
    return {"checked_at":timezone.now().isoformat(), "release_ready":False, "execution_connected":None, "execution_scope":"per_account", "checks":checks}

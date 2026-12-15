"""Exercise one paid activation against real MT5 login evidence with execution disabled."""
import os
import sys
from contextlib import contextmanager, ExitStack
from getpass import getpass
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4


@contextmanager
def test_terminals(area):
    from operations.provisioning_files import close_terminal_window
    from operations.terminal_profile import remove_private_profile

    def cleanup_profile(installation):
        # Never touch roaming data if the temporary installation is still open.
        try:
            installation.lstat()
        except FileNotFoundError:
            remove_private_profile(installation)

    with ExitStack() as profiles, TemporaryDirectory(prefix='paid-host-qa-', dir=area) as folder:
        root = Path(folder).resolve()
        try:
            yield root
        finally:
            # Disconnecting the Python API leaves the portable desktop app open.
            for path in root.glob('a/*/terminal64.exe'):
                if path.resolve() == path and path.is_relative_to(root):
                    # Run after TemporaryDirectory, including on a failed check.
                    profiles.callback(cleanup_profile, path.parent)
                    try:
                        close_terminal_window(path)
                    except ValueError:
                        # Registration may have failed before MT5 launched. Directory
                        # cleanup still raises if a running terminal holds any file.
                        pass


def main():
    root = Path(__file__).resolve().parents[2]
    sys.path.insert(0, str(root / 'web'))
    os.environ.update(
        DJANGO_SETTINGS_MODULE='config.settings', WEB_DB_HOST='127.0.0.1', WEB_DB_PORT='55438',
        WEB_DB_USER='platform_bootstrap', WEB_DB_NAME='test_product_templates',
        WEB_DB_PASSWORD=(root / 'data/product_platform/bootstrap-password').read_text().strip(),
        WEB_WORKER_GATEWAY_ENABLED='0', WEB_NATIVE_GRANTS_ENABLED='0', WEB_LIVE_SIGNALS_ENABLED='0',
        WEB_NOWPAYMENTS_ENABLED='0', WEB_IDENTITY_EMAIL_ENABLED='0', WEB_BILLING_EMAIL_ENABLED='0',
        WEB_REQUIRE_VERIFIED_EMAIL='0', WEB_REQUIRE_ROOT_MFA='0', WEB_ALLOWED_HOSTS='localhost',
    )
    import django
    django.setup()
    from django.conf import settings
    from django.contrib.auth import get_user_model
    from django.core.management import call_command
    from django.db import connection, transaction
    from django.test import Client, override_settings
    from django.utils import timezone
    from billing.commercial import choose_plan, record_payment, request_paid_access
    from billing.models import PackageAccountChoice, PackageVersion, Subscription
    from billing.trials import decide
    from operations.fleet import register_host
    from operations.models import AccountExecutionApproval, AccountRuntimeControl, BrokerEnrollment, BrokerTerminalTemplate
    from operations.provisioning import import_template
    from trading.models import Broker, TradingAccount

    with connection.cursor() as cursor:
        cursor.execute('SELECT current_database(), inet_server_port()')
        if cursor.fetchone() != ('test_product_templates', 55438):
            raise RuntimeError('Disposable product database required.')
    if any((settings.WORKER_GATEWAY_ENABLED, settings.NATIVE_GRANTS_ENABLED, settings.LIVE_SIGNALS_ENABLED,
            BrokerTerminalTemplate.objects.exists(), TradingAccount.objects.exists())):
        raise RuntimeError('This check requires empty test accounts and disabled execution services.')
    if not sys.stdin.isatty():
        raise RuntimeError('Use a private interactive terminal for MT5 credentials.')
    server, login, password = getpass('MT5 server, login and password (separate with spaces, input hidden): ').split(maxsplit=2)
    host_name = 'paid-qa-' + uuid4().hex[:12]
    area = settings.MT5_INSTALL_ROOT
    with test_terminals(area) as folder, override_settings(
        PROVISIONING_ROOT=Path(folder), LOCAL_MT5_NODE=host_name
    ), transaction.atomic():
        users = get_user_model().objects
        owner = users.create_superuser(host_name, f'{host_name}@example.test')
        customer = users.create_user(host_name + '-customer', f'{host_name}-customer@example.test', email_verified_at=timezone.now())
        host = register_host(host_name, 'mt5_readonly', 1, 1)
        host.heartbeat_at = timezone.now()
        host.save(update_fields=['heartbeat_at'])
        import_template(owner, host.pk, '*', area / 'MT5 Base' / 'terminal64.exe')
        broker, _ = Broker.objects.get_or_create(name='Exness')
        plan = PackageVersion.objects.create(name=host_name, mode='fixed', price=110, bundle_size=1)
        item = choose_plan(customer, plan.pk, trial=True)
        decide(owner, item.pk, 'approve', host.pk)
        sub = Subscription.objects.get(owner=customer)
        panel = Client(HTTP_HOST='localhost')
        panel.force_login(customer)
        response = panel.post('/accounts/new/', dict(label='Acceptance account', environment='live',
            broker_id=broker.pk, server=server, login=login, password=password, request_id=uuid4()),
            secure=True, HTTP_X_REQUESTED_WITH='XMLHttpRequest')
        if response.status_code != 200 or not response.json().get('verified'):
            raise RuntimeError(f'Panel registration did not verify the account (HTTP {response.status_code}).')
        account = TradingAccount.objects.get(owner=customer, environment='live', partner_status='verified')
        invoice = request_paid_access(customer, sub.pk)
        record_payment(owner, invoice.pk, amount=invoice.amount, currency=invoice.currency,
                       paid_at=timezone.now(), method='bank', reference=host_name)
        choice = PackageAccountChoice.objects.get(account=account, selected=True)
        if choice.retry_at is None:
            raise RuntimeError('Settlement did not schedule the account.')
        initial = BrokerEnrollment.objects.get(account=account)
        call_command('product_managed_host', '--host', str(host.pk), '--owner-id', str(owner.pk), '--scheduled')
        choice.refresh_from_db()
        proof = BrokerEnrollment.objects.get(account=account)
        allowed = proof.capabilities.get('broker_trading_allowed')
        if type(allowed) is not bool or choice.retry_at is None or choice.retry_at <= timezone.now():
            raise RuntimeError('Missing broker permission evidence or activation retry.')
        if initial.capabilities.get('broker_trading_allowed') is False and (
                proof.code != 'LIVE_LOGIN_VERIFIED' or not proof.verified_at or proof.verified_at <= initial.verified_at):
            raise RuntimeError('The scheduled activation did not obtain a fresh restricted-account verification.')
        if AccountExecutionApproval.objects.exists() or AccountRuntimeControl.objects.filter(desired='running').exists():
            raise RuntimeError('Unexpected execution approval or running intent in read-only acceptance.')
        cards = panel.get('/accounts/', secure=True)
        label = 'Automatic activation pending' if allowed else 'Broker trading permission required'
        if cards.status_code != 200 or label.encode() not in cards.content:
            raise RuntimeError('Customer card did not explain the observed state.')
        print(f'MT5 login and partner verified. Broker trading allowed: {allowed}. '
              f'Payment queued a start. Card: {label}. Retry scheduled. No execution approval.')
        transaction.set_rollback(True)


if __name__ == '__main__':
    main()

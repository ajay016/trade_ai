from concurrent.futures import ThreadPoolExecutor
from threading import Barrier, Event
from datetime import timedelta
from decimal import Decimal
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import close_old_connections
from django.test import TransactionTestCase, override_settings
from django.utils import timezone

from billing.account_choices import process_due, release, select_for_activation
from billing.commercial import choose_plan, record_payment
from billing.models import PackageAccountChoice, PackageVersion
from billing.services import settle_verified_invoice
from operations.account_access_status import access_status
from operations.entry_access import subscription_access
from operations.models import BrokerEnrollment, WorkerHost
from trading.models import TradingAccount


class PackageChoiceTests(TransactionTestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user('slots', 'slots@example.test')
        self.accounts = [TradingAccount.objects.create(owner=self.user, broker='Exness', environment='live', partner_status='verified',
                         server='Exness-Real', label=f'Account {n}', masked_login='***0') for n in range(4)]
        self.host = WorkerHost.objects.create(name='test-node')
        for account in self.accounts:
            BrokerEnrollment.objects.create(account=account, host=self.host, protected_secret=b'test')

    def settle(self, size):
        package = PackageVersion.objects.create(name='Tier', mode='fixed', bundle_size=size, price=100)
        sub = choose_plan(self.user, package.pk)
        invoice = sub.invoices.get()
        settle_verified_invoice(invoice.pk, 'local-receipt', invoice.amount, invoice.currency, timezone.now())
        return invoice

    def test_full_manual_receipt_dispatches_two_customer_accounts_once_on_their_hosts(self):
        operator = get_user_model().objects.create_superuser('cashier', 'cashier@example.test')
        customer = get_user_model().objects.create_user('pair', 'pair@example.test')
        second_host = WorkerHost.objects.create(name='second-node')
        accounts = []
        for host in (self.host, second_host):
            account = TradingAccount.objects.create(owner=customer, label=host.name, broker='Exness',
                server='Exness-Real', environment='live', partner_status='verified')
            BrokerEnrollment.objects.create(account=account, host=host, protected_secret=b'test')
            accounts.append(account)
        package = PackageVersion.objects.create(name='Two accounts', mode='fixed', bundle_size=2, price=150)
        invoice = choose_plan(customer, package.pk).invoices.get()
        selected = PackageAccountChoice.objects.filter(selected=True)
        with patch('operations.automation._set_automation') as activate:
            record_payment(operator, invoice.pk, amount=Decimal('50.00'), currency=invoice.currency,
                           paid_at=timezone.now(), method='other', reference='partial-pair')
            self.assertFalse(selected.exists())
            self.assertEqual(process_due(self.host), 0)
            activate.assert_not_called()
            final = dict(amount=Decimal('100.00'), currency=invoice.currency, paid_at=timezone.now(),
                         method='other', reference='final-pair')
            receipt = record_payment(operator, invoice.pk, **final)
            self.assertSetEqual(set(selected.values_list('account_id', flat=True)), {a.pk for a in accounts})
            self.assertEqual(process_due(self.host), 1)
            self.assertEqual(record_payment(operator, invoice.pk, **final).pk, receipt.pk)
            self.assertEqual(process_due(self.host), 0)
            self.assertEqual(process_due(second_host), 1)
            self.assertEqual(process_due(second_host), 0)
            self.assertEqual([c.args for c in activate.call_args_list], [(customer, a.pk, True) for a in accounts])
            self.assertTrue(all(c.kwargs['reason']=='Automatic activation after package payment'
                                for c in activate.call_args_list))
            self.assertFalse(selected.filter(retry_at__isnull=False).exists())
        invoice.refresh_from_db()
        self.assertIsNotNone(invoice.paid_at)
        self.assertEqual(invoice.manual_payments.count(), 2)

    def test_four_fit_queue_retry_host_scope_and_duplicate_receipt(self):
        invoice = self.settle(4)
        wrong_host = WorkerHost.objects.create(name='other-node')
        self.assertEqual(PackageAccountChoice.objects.filter(selected=True).count(), 4)
        with patch('operations.automation._set_automation') as activate:
            process_due(wrong_host)
            activate.assert_not_called()
            activate.side_effect = [ValidationError('not ready'), None, None, None]
            process_due(self.host)
            self.assertEqual(activate.call_count, 4)
            retry = PackageAccountChoice.objects.get(retry_at__isnull=False)
            activate.side_effect = None
            process_due(self.host, now=retry.retry_at)
            self.assertEqual(activate.call_count, 5)
            release(self.accounts[0].pk)
            settle_verified_invoice(invoice.pk, 'local-receipt', invoice.amount, invoice.currency, timezone.now())
            process_due(self.host)
            self.assertEqual(activate.call_count, 5)
        self.assertEqual(PackageAccountChoice.objects.filter(selected=True).count(), 3)

    def test_broker_restriction_explains_reserved_slot_and_rechecks_current_permission(self):
        self.settle(4)
        account = self.accounts[0]
        enrollment = BrokerEnrollment.objects.get(account=account)
        enrollment.capabilities = {'broker_trading_allowed': False}
        enrollment.save(update_fields=['capabilities'])
        notice = access_status(account)
        self.assertEqual(notice['title'], 'Broker trading permission required')
        self.assertTrue(notice['blocked'])
        self.assertTrue(notice['pending_activation'])
        self.assertIn(str(account.pk), notice['action_url'])
        from operations.account_activity import activities
        card = activities([account])[str(account.pk)]
        self.assertEqual(card['worker_state'], 'Disabled')
        self.assertEqual(card['state'], notice['title'])
        self.assertFalse(card['execution_connected'])
        self.assertTrue(PackageAccountChoice.objects.filter(pk=account.pk, selected=True, retry_at__isnull=False).exists())
        enrollment.capabilities['broker_trading_allowed'] = True
        enrollment.save(update_fields=['capabilities'])
        pending = access_status(account)
        self.assertEqual(pending['title'], 'Automatic activation pending')
        self.assertIn('before activating your account', pending['message'])
        for item in (pending, notice):
            self.assertNotRegex(item['message'], r'(?i)\b(worker|host|windows|machine|gateway|terminal|slot)\b')

    def test_failed_manual_selection_keeps_detected_permission_visible(self):
        self.settle(4)
        account = self.accounts[0]
        release(account.pk)
        BrokerEnrollment.objects.filter(account=account).update(capabilities={
            'broker_trading_allowed':False, 'trade_allowed':False, 'trade_expert':True})
        notice = access_status(account)
        self.assertFalse(notice['can_select'])
        self.assertTrue(notice['blocked'])
        self.assertEqual(notice['title'], 'Account trading is disabled in MT5')
        self.assertIn('Expert Advisor permission is on',notice['message'])
        self.assertNotIn('Activate trading',notice['message'])
        BrokerEnrollment.objects.filter(account=account).update(capabilities={
            'broker_trading_allowed':True, 'trade_allowed':True, 'trade_expert':True})
        self.assertTrue(access_status(account)['can_select'])

    def test_switch_from_four_to_two_preserves_accounts_and_supersedes_pending_starts(self):
        from .transitions import request_change
        first = self.settle(4)
        sub = first.subscription
        sub.paid_through = timezone.now() - timedelta(minutes=1)
        sub.save(update_fields=['paid_through'])
        smaller = PackageVersion.objects.create(name='Smaller', mode='fixed', bundle_size=2, price=150)
        change = request_change(self.user, sub.pk, smaller.pk, 2)
        self.assertEqual(change.state, 'payment')
        invoice = change.invoice
        settle_verified_invoice(invoice.pk, 'smaller-receipt', invoice.amount, invoice.currency, timezone.now())
        sub.refresh_from_db()
        self.assertEqual(sub.slots, 2)
        self.assertEqual(self.user.tradingaccount_set.count(), 4)
        self.assertFalse(PackageAccountChoice.objects.filter(selected=True).exists())
        with patch('operations.automation._set_automation') as activate:
            process_due(self.host)
            activate.assert_not_called()

    def test_existing_paused_worker_requests_reconciliation_only_once(self):
        from uuid import uuid4
        from operations.models import AccountProcess, AccountRuntimeControl
        account = self.accounts[0]
        AccountRuntimeControl.objects.create(account=account, desired='running')
        AccountProcess.objects.create(account=account, host=self.host, supervisor=uuid4(),
                                      revision=1, state='BLOCKED', code='TEST_BLOCKED')
        self.settle(4)
        with patch('operations.automation._set_automation'), patch('operations.automation._resume_locked') as resume:
            process_due(self.host)
            process_due(self.host)
            resume.assert_called_once()
            self.assertEqual(resume.call_args.args[1], account.pk)

    def test_existing_host_watchdog_drains_queue_while_all_workers_are_stopped(self):
        from io import StringIO
        from django.core.management import call_command
        from django.test import override_settings
        owner = get_user_model().objects.create_superuser('node-operator', 'operator@example.test')
        self.settle(4)
        out = StringIO()
        with override_settings(LOCAL_MT5_NODE=self.host.name), patch('operations.automation._set_automation') as activate:
            call_command('product_managed_host', '--host', str(self.host.pk), '--owner-id', str(owner.pk),
                         '--check', stdout=out)
        self.assertEqual(activate.call_count, 4)
        self.assertIn('activation requests processed: 4', out.getvalue())
        self.assertFalse(PackageAccountChoice.objects.filter(retry_at__isnull=False).exists())

    def test_windows_scheduled_entry_starts_first_paid_worker(self):
        from django.core.management import call_command
        from operations.models import AccountRuntimeControl, AccountWorker, TerminalSlot

        owner = get_user_model().objects.create_superuser('operator', 'operator@example.test')
        account = self.accounts[0]
        slot = TerminalSlot.objects.create(host=self.host, name='first', terminal_path='first')
        AccountWorker.objects.create(account=account, slot=slot)
        self.settle(4)

        def start(actor, account_id, enable, **kwargs):
            AccountRuntimeControl.objects.get_or_create(account_id=account_id, defaults={'desired':'running'})

        with override_settings(LOCAL_MT5_NODE=self.host.name), patch('operations.automation._set_automation', side_effect=start), patch(
                'operations.management.commands.product_managed_host.serve') as serve:
            call_command('product_managed_host', '--host', str(self.host.pk), '--owner-id', str(owner.pk), '--scheduled')
            serve.assert_called_once_with(self.host.pk, owner)
        self.assertFalse(PackageAccountChoice.objects.filter(retry_at__isnull=False).exists())

    def test_watchdog_reports_deferred_activation_on_idle_host(self):
        from io import StringIO
        from django.core.management import call_command
        owner = get_user_model().objects.create_superuser('operator', 'operator@example.test')
        self.settle(4)
        out = StringIO()
        with override_settings(LOCAL_MT5_NODE=self.host.name), patch('operations.automation._set_automation',
                side_effect=ValidationError('Restricted')):
            call_command('product_managed_host', '--host', str(self.host.pk), '--owner-id', str(owner.pk),
                         '--check', stdout=out)
        self.assertEqual(out.getvalue().strip(), 'Package activations awaiting another check: 4.')

    def test_running_host_processes_settled_accounts_independently(self):
        from operations.managed_host import paid_activation_checks
        self.settle(4)
        started, finish = Event(), Event()

        def slow_check(*args, **kwargs):
            started.set()
            self.assertTrue(finish.wait(5))

        with override_settings(LOCAL_MT5_NODE=self.host.name), patch('operations.automation._set_automation', side_effect=slow_check) as activate:
            with paid_activation_checks(self.host):
                # The supervision thread can still run while MT5 verification waits.
                try:
                    self.assertTrue(started.wait(5))
                finally:
                    finish.set()
            self.assertEqual(activate.call_count, 4)
        self.assertFalse(PackageAccountChoice.objects.filter(retry_at__isnull=False).exists())

    def test_two_slots_four_retained_competing_for_last_slot(self):
        self.settle(2)
        self.assertEqual(TradingAccount.objects.filter(owner=self.user).count(), 4)
        self.assertFalse(PackageAccountChoice.objects.filter(selected=True).exists())
        self.assertTrue(access_status(self.accounts[0])['can_select'])
        select_for_activation(self.accounts[0])
        barrier = Barrier(2)
        def reserve(account):
            close_old_connections()
            try:
                barrier.wait(timeout=10)
                select_for_activation(account)
                return True
            except ValidationError:
                return False
            finally:
                close_old_connections()
        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertEqual(sorted(pool.map(reserve, self.accounts[1:3])), [False, True])
        last = self.accounts[-1]
        self.assertTrue(access_status(last)['card_locked'])
        self.assertFalse(subscription_access(last)['eligible'])
        release(self.accounts[0].pk)
        self.assertTrue(access_status(last)['can_select'])
        select_for_activation(last)
        self.assertTrue(subscription_access(last)['eligible'])

    def test_disable_cancels_a_pending_start_and_demo_never_consumes_paid_slot(self):
        self.accounts[0].environment = 'demo'
        self.accounts[0].save(update_fields=['environment'])
        self.settle(4)
        release(self.accounts[1].pk)
        with patch('operations.automation._set_automation') as activate:
            process_due(self.host)
        self.assertEqual(activate.call_count, 2)
        self.assertEqual(subscription_access(self.accounts[0])['code'], 'PAID_REAL_ACCOUNT_REQUIRED')

from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import close_old_connections
from django.test import TransactionTestCase
from django.utils import timezone

from billing.account_choices import process_due, release, select_for_activation
from billing.commercial import choose_plan
from billing.models import PackageAccountChoice, PackageVersion
from billing.services import settle_verified_invoice
from operations.account_access_status import access_status
from operations.entry_access import subscription_access
from operations.models import BrokerEnrollment, WorkerHost
from trading.models import TradingAccount


class PackageChoiceTests(TransactionTestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user('slots', 'slots@example.test')
        self.accounts = [TradingAccount.objects.create(owner=self.user, broker='Exness', environment='live',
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

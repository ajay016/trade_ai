from io import StringIO
import json
from django.contrib.auth import get_user_model
from django.core.management import call_command,CommandError
from django.db import connection
from django.test import TestCase,override_settings
from django.test.utils import CaptureQueriesContext
from django.utils import timezone
from trading.models import TradingAccount
from .models import WorkerHost,BrokerEnrollment,AccountRuntimeControl,PlatformControl


@override_settings(REQUIRE_ROOT_MFA=False,REQUIRE_VERIFIED_EMAIL=False,
                   NATIVE_GRANTS_ENABLED=False,LIVE_SIGNALS_ENABLED=False)
class SetupStatusTests(TestCase):
    def setUp(self):
        self.root=get_user_model().objects.create_superuser('setup-owner','owner@example.test')
        self.customer=get_user_model().objects.create_user('setup-customer','customer@example.test')
        self.account=TradingAccount.objects.create(owner=self.customer,label='Setup demo',broker='Fixture',server='Demo',masked_login='***')
        self.host=WorkerHost.objects.create(name='setup',mode='mt5_readonly',capacity=3,concurrency=1)

    def test_owner_page_and_cli_use_same_records_without_writes_or_secret_output(self):
        BrokerEnrollment.objects.create(account=self.account,host=self.host,code='DEMO_LOGIN_VERIFIED',
            verified_at=timezone.now(),protected_secret=b'never-render-this')
        self.client.force_login(self.root)
        response=self.client.get('/controllers/setup/')
        self.assertContains(response,'1 / 7 steps recorded')
        self.assertContains(response,'Workspace')
        self.assertNotContains(response,'never-render-this')
        out=StringIO();call_command('product_setup_status',owner=self.root.username,stdout=out)
        result=json.loads(out.getvalue())
        self.assertEqual(result['rows'][0]['recorded'],1)
        self.assertFalse(result['readiness_verified'])
        self.assertFalse(result['native_enabled']);self.assertTrue(result['entries_blocked'])
        self.assertEqual(result['orders_sent'],0)
        self.assertFalse(AccountRuntimeControl.objects.exists())
        self.assertFalse(PlatformControl.objects.exists())
        self.assertNotIn('never-render-this',out.getvalue())

    def test_customer_and_anonymous_denied(self):
        self.assertEqual(self.client.get('/controllers/setup/').status_code,302)
        self.client.force_login(self.customer)
        self.assertEqual(self.client.get('/controllers/setup/').status_code,403)
        with self.assertRaises(CommandError):call_command('product_setup_status',owner=self.customer.username,stdout=StringIO())

    def test_inventory_is_paged_and_query_count_does_not_grow_with_accounts(self):
        TradingAccount.objects.bulk_create([TradingAccount(owner=self.customer,label=f'Account {i:03}',broker='Fixture',server='Demo',masked_login='***') for i in range(150)])
        self.client.force_login(self.root)
        with CaptureQueriesContext(connection) as queries:
            response=self.client.get('/controllers/setup/',{'page':15})
        self.assertEqual(response.status_code,200)
        self.assertContains(response,'151</strong> records')
        self.assertLess(len(queries),10)
        self.assertNotContains(response,'Account 001')
        self.assertContains(response,'Account 149')
        self.assertEqual(self.client.get('/controllers/setup/',{'sort':'password'}).status_code,400)
        filtered=self.client.get('/controllers/setup/',{'search':'Setup demo'})
        self.assertEqual(filtered.context['paging']['count'],1)
        self.assertContains(filtered,'<strong>Setup demo</strong>',html=True)
        self.assertNotContains(filtered,'Account 149')

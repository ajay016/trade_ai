from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.test.utils import CaptureQueriesContext
from django.db import connection
from trading.models import TradingAccount


@override_settings(REQUIRE_ROOT_MFA=False,REQUIRE_VERIFIED_EMAIL=False)
class FleetStatePagesTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        User=get_user_model()
        cls.root=User.objects.create_superuser('root','root@example.test')
        cls.customer=User.objects.create_user('customer','customer@example.test')
        cls.accounts=TradingAccount.objects.bulk_create([TradingAccount(owner=cls.customer,label=f'Account {i:03}',broker='Fixture',server='Demo',masked_login='***') for i in range(301)])
        cls.private=TradingAccount.objects.create(owner=cls.root,label='Owner private',broker='Fixture',server='Demo',masked_login='***')

    def test_301_states_last_page_search_and_customer_isolation(self):
        self.client.force_login(self.customer)
        with CaptureQueriesContext(connection) as queries:
            result=self.client.get('/api/v1/observations/',{'states_page':31,'page':1}).json()
        self.assertLess(len(queries),12)
        self.assertEqual(result['states_paging']['count'],301)
        self.assertEqual(len(result['states']),1)
        self.assertEqual(result['states'][0]['label'],'Account 300')
        self.assertNotIn(str(self.private.pk),str(result))
        self.assertContains(self.client.get('/notifications/',{'states_page':31}),'Account 300')
        result=self.client.get('/api/v1/observations/',{'states_search':'Account 299'}).json()
        self.assertEqual(result['states_paging']['count'],1)
        self.assertIn('states_search',result['states_paging']['links'][0]['url'])
        self.assertEqual(self.client.get('/api/v1/observations/',{'states_page_size':999}).status_code,400)

    def test_admin_fleet_options_include_last_customer_account_and_deny_customer(self):
        self.client.force_login(self.root)
        result=self.client.get('/workspace/options/demo-fleet-accounts/',{'page':13,'q':'Account'}).json()
        self.assertEqual(len(result['results']),1);self.assertFalse(result['more'])
        self.assertIn('Account 300',result['results'][0]['text'])
        self.assertIn('customer@example.test',result['results'][0]['text'])
        self.client.force_login(self.customer)
        self.assertEqual(self.client.get('/workspace/options/demo-fleet-accounts/').status_code,403)

"""Large lists are filtered and sliced in SQL, after tenant scoping."""
from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.utils import timezone
from trading.models import TradingAccount
from reporting.models import Deal
from .tables import page_window


@override_settings(REQUIRE_ROOT_MFA=False, REQUIRE_VERIFIED_EMAIL=False)
class TableTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.owner=get_user_model().objects.create_user('table-owner','table@example.test')
        cls.other=get_user_model().objects.create_user('outsider','other@example.test')
        cls.root=get_user_model().objects.create_superuser('table-root','root@example.test')
        cls.account=TradingAccount.objects.create(owner=cls.owner,label='Visible',broker='Fixture',server='Demo',masked_login='***1')
        cls.hidden=TradingAccount.objects.create(owner=cls.other,label='Private',broker='Fixture',server='Demo',masked_login='***2')
        now=timezone.now()
        Deal.objects.bulk_create([Deal(account=cls.account,source_id=f'row-{i}',digest='a'*64,occurred_at=now,
            kind='trade',origin='bot',currency='USD',symbol=f'S{i:04}',side='BUY',profit=1) for i in range(2550)])
        Deal.objects.bulk_create([Deal(account=cls.hidden,source_id='private',digest='b'*64,occurred_at=now,
            kind='trade',origin='bot',currency='USD',symbol='PRIVATE',side='SELL',profit=999)])

    def setUp(self):self.client.force_login(self.owner)

    def test_requested_number_window(self):
        self.assertEqual(page_window(11,102),[1,2,3,None,10,11,12,None,100,101,102])
        self.assertEqual(page_window(1,1),[1])
        self.assertEqual(page_window(5,7),[1,2,3,4,5,6,7])

    def test_2550_rows_stable_sort_and_paging(self):
        first=self.client.get('/api/v1/reports/',{'page':11,'sort':'symbol'}).json()
        self.assertEqual(first['paging']['total'],102)
        self.assertEqual(len(first['rows']),25)
        self.assertEqual(first['rows'][0]['symbol'],'S0250')
        self.assertEqual(first['totals'][0]['trading_net'],'2550.00000000')
        second=self.client.get('/api/v1/reports/',{'page':12,'sort':'symbol'}).json()
        self.assertFalse({r['id'] for r in first['rows']} & {r['id'] for r in second['rows']})

    def test_filter_before_count_and_preserved_links(self):
        result=self.client.get('/api/v1/reports/',{'page':2,'search':'S01','sort':'symbol'}).json()
        self.assertEqual(result['count'],100)
        self.assertIn('search=S01',result['paging']['next'])
        self.assertEqual(result['rows'][0]['symbol'],'S0125')

    def test_invalid_query_and_cross_tenant_multiselect(self):
        for query in ({'page':0},{'page':1,'sort':'password'},{'page_size':100000}):
            self.assertEqual(self.client.get('/api/v1/reports/',query).status_code,400)
        self.assertEqual(self.client.get('/api/v1/reports/',{'account':[self.account.pk,self.hidden.pk]}).status_code,404)
        self.assertEqual(self.client.get('/workspace/options/accounts/',{'q':'Private'}).json()['results'],[])
        self.assertEqual(self.client.get('/workspace/options/customers/').status_code,403)

    def test_searchable_options_are_bounded_and_owner_only(self):
        self.client.force_login(self.root)
        TradingAccount.objects.bulk_create([TradingAccount(owner=self.owner,label=f'Extra {i:03}',broker='Fixture',server='Demo',masked_login='***') for i in range(60)])
        result=self.client.get('/workspace/options/accounts/',{'q':'Extra'}).json()
        self.assertEqual(len(result['results']),25);self.assertTrue(result['more'])
        last=self.client.get('/workspace/options/accounts/',{'q':'Extra','page':3}).json()
        self.assertEqual(len(last['results']),10);self.assertFalse(last['more'])
        self.assertEqual(self.client.get('/workspace/options/customers/').status_code,200)

    def test_html_tables_and_page_bounds(self):
        for path in ('/accounts/','/trades/','/notifications/'):
            response=self.client.get(path)
            self.assertEqual(response.status_code,200)
            self.assertContains(response,'Table pagination')
        self.client.force_login(self.root)
        self.assertContains(self.client.get('/users/'),'Customer directory')
        result=self.client.get('/api/v1/reports/',{'page':999999}).json()
        self.assertEqual(result['paging']['number'],103)

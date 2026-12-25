from datetime import datetime, timedelta, timezone
from django.test import TestCase, override_settings
from django.utils import timezone as clock

from accounts.models import Country, User
from marketing.models import Campaign, Placement, Signup
from operations.models import TrialRequest
from trading.models import TradingAccount
from .models import AccessInterval, Invoice, PackageChange, PackageVersion, Subscription


@override_settings(REQUIRE_ROOT_MFA=False, REQUIRE_VERIFIED_EMAIL=False)
class CustomerDirectoryTests(TestCase):
    def setUp(self):
        self.root = User.objects.create_superuser('root', 'root@example.test')
        self.client.force_login(self.root)
        self.now = clock.now()
        self.past = self.now - timedelta(days=1)
        self.future = self.now + timedelta(days=1)
        self.plan = PackageVersion.objects.create(name='Solo', mode='per_account', price=20)

    def customer(self, key, **fields):
        return User.objects.create_user(key, key+'@example.test', **fields)

    def sub(self, key, **fields):
        return Subscription.objects.create(owner=self.customer(key), package=self.plan, **fields)

    def invoice(self, sub, **fields):
        return Invoice.objects.create(subscription=sub, period_start=self.past, period_end=self.future,
            due_at=self.past, access_end=self.future, maximum_access_end=self.future,
            amount=20, currency='USD', billed_package=self.plan, **fields)

    def listing(self, **params):
        response = self.client.get('/api/v1/root/customers/', {'page':1, **params})
        self.assertEqual(response.status_code, 200, response.content[:200])
        return response.json()

    def names(self, **params):
        return [row['username'] for row in self.listing(**params)['customers']]

    def test_order_dates_full_names_and_retained_paging(self):
        midnight = datetime(2026, 2, 1, tzinfo=timezone.utc)
        self.customer('adam', first_name='Zoe', last_name='Brown', date_joined=midnight)
        self.customer('zach', first_name='alex', last_name='Reed', date_joined=midnight-timedelta(seconds=1))
        self.assertEqual(self.names(), ['adam', 'zach'])
        self.assertEqual(self.names(sort='joined'), ['zach', 'adam'])
        self.assertEqual(self.names(sort='name'), ['zach', 'adam'])
        self.assertEqual(self.names(sort='-name'), ['adam', 'zach'])
        self.assertEqual(self.names(search='ZOE br'), ['adam'])
        self.assertEqual(self.names(joined_to='2026-01-31'), ['zach'])
        for i in range(12):
            self.customer(f'member{i:02}', date_joined=midnight+timedelta(minutes=i+1))
        params = dict(joined_from='2026-02-01', joined_to='2026-02-01', search='member', subscription='none')
        first = self.listing(**params)
        self.assertEqual(first['paging']['count'], 12)
        self.assertEqual(first['customers'][0]['username'], 'member11')
        page = self.client.get('/users/'+first['paging']['next'])
        self.assertContains(page, 'data-label="#">11</td>')
        self.assertContains(page, 'member01@example.test')
        self.assertNotContains(page, 'member11@example.test')
        self.assertIn('subscription=none', first['headers']['name']['url'])
        self.assertContains(self.client.get('/users/?search=zzz'), 'No matching customers')

    def test_billing_states_do_not_mix_first_purchase_expiry_and_none(self):
        self.customer('new')
        self.sub('paid', paid_through=self.future, cancelled_at=self.past)
        self.sub('expired', paid_through=self.past)
        self.sub('blocked', paid_through=self.future, payment_hold=True)
        self.invoice(self.sub('unpaid'))
        grace = self.invoice(self.sub('grace', paid_through=self.past))
        AccessInterval.objects.create(invoice=grace, start=self.past, end=self.future)
        self.sub('trial', trial_start=self.past, trial_end=self.future, approved_trial_slots=1)
        self.assertEqual(self.names(subscription='none'), ['new'])
        self.assertEqual(self.names(subscription='paid'), ['paid'])
        self.assertEqual(self.names(subscription='trial'), ['trial'])
        self.assertEqual(self.names(subscription='grace'), ['grace'])
        self.assertEqual(self.names(subscription='awaiting'), ['unpaid'])
        self.assertCountEqual(self.names(subscription='expired'), ['expired','blocked'])
        self.assertEqual(self.names(subscription='none', package='Solo'), [])
        self.assertEqual(self.names(subscription='paid', package='Solo'), ['paid'])

    def test_package_change_and_profit_share(self):
        replacement = PackageVersion.objects.create(name='Duo', mode='per_account', price=35)
        unstarted = self.sub('switch', cancelled_at=self.past)
        bill = self.invoice(unstarted, kind='package_change')
        Invoice.objects.filter(pk=bill.pk).update(billed_package=replacement)
        PackageChange.objects.create(invoice=bill, target=replacement, slots=1,
            subscription=unstarted, requested_at=self.past, state='payment')
        self.assertEqual(self.names(subscription='awaiting', package='Duo'), ['switch'])
        self.assertEqual(self.names(package='Solo'), [])
        share = PackageVersion.objects.create(name='Share', billing_type='profit_share', mode='per_account', price=5)
        Subscription.objects.create(owner=self.customer('active'), package=share, profit_started_at=self.past)
        Subscription.objects.create(owner=self.customer('ended'), package=share, profit_started_at=self.past,
                                    cancelled_at=self.now)
        self.assertEqual(self.names(subscription='paid'), ['active'])
        self.assertEqual(self.names(subscription='expired'), ['ended'])

    def test_trial_history_and_no_request(self):
        for state in ('pending', 'declined'):
            TrialRequest.objects.create(owner=self.customer(state), state=state, package=self.plan, slots=1)
        self.sub('old', trial_start=self.past-timedelta(days=1), trial_end=self.past)
        self.sub('current', trial_start=self.past, trial_end=self.future, approved_trial_slots=1)
        self.customer('none')
        converted = self.customer('converted', ever_paid_at=self.past)
        TrialRequest.objects.create(owner=converted, state='approved', package=self.plan, slots=1)
        for state, name in (('active','current'), ('pending','pending'), ('expired','old'),
                            ('declined','declined'), ('subscribed','converted'), ('none','none')):
            self.assertEqual(self.names(trial=state), [name])
        self.assertEqual(self.names(trial='pending', subscription='none'), ['pending'])
        self.assertContains(self.client.get('/users/?trial=pending'), 'Trial pending approval')

    def test_combined_attribution_verification_and_accounts(self):
        self.customer('missing')
        user = self.customer('fromad', email_verified_at=self.past)
        campaign = Campaign.objects.create(name='campaign', source='facebook', medium='paid_social')
        Signup.objects.create(user=user, placement=Placement.objects.create(campaign=campaign, content='post'),
                              day=self.past.date())
        for i in range(2):
            TradingAccount.objects.create(owner=user, label=f'Test{i}', broker='Fixture')
        rows = self.listing(source='facebook', verification='verified', accounts='yes')['customers']
        self.assertEqual([(row['username'],row['account_count']) for row in rows], [('fromad',2)])
        self.assertEqual(self.names(source='direct', verification='unverified', accounts='no'), ['missing'])
        self.assertEqual(self.names(sort='-accounts'), ['fromad','missing'])
        self.assertEqual(self.names(source='instagram'), [])

    def test_select_search_preserves_old_names_and_owner_boundary(self):
        path = '/workspace/options/directory-packages/'
        PackageVersion.objects.create(name='Solo', mode='per_account', price=10, version=2, active=False)
        for i in range(27):
            PackageVersion.objects.create(name=f'Old {i:02}', mode='per_account', price=10, active=False)
        self.assertEqual(len(self.client.get(path, {'q':'solo'}).json()['results']), 1)
        self.assertTrue(self.client.get(path, {'q':'Old'}).json()['more'])
        self.assertEqual(len(self.client.get(path, {'q':'Old','page':2}).json()['results']), 2)
        self.client.force_login(self.customer('regular'))
        for url in (path, '/workspace/options/directory-countries/', '/users/?source=facebook',
                    '/api/v1/root/customers/?subscription=paid'):
            self.assertEqual(self.client.get(url).status_code, 403)

    def test_country_by_code_and_name(self):
        country, _ = Country.objects.get_or_create(code='ZA', defaults={'name':'South Africa'})
        self.customer('member', country=country)
        self.customer('unknown')
        path = '/workspace/options/directory-countries/'
        for term in ('za', 'South Afr'):
            results = self.client.get(path, {'q':term}).json()['results']
            self.assertIn({'id':'ZA', 'text':country.name}, results)
        self.assertEqual(self.names(country='ZA'), ['member'])
        self.assertContains(self.client.get('/users/?country=ZA'), country.name)

    def test_settled_switch_and_overlapping_grace_history(self):
        sub = self.sub('switch', cancelled_at=self.past, paid_through=self.past)
        bill = self.invoice(sub, kind='package_change', paid_at=self.past, service_end=self.future)
        PackageChange.objects.create(invoice=bill, target=self.plan, slots=1,
            subscription=sub, requested_at=self.past, state='scheduled')
        lapsed = self.invoice(self.sub('lapsed', paid_through=self.past))
        AccessInterval.objects.create(invoice=lapsed, start=self.past, end=self.now)
        AccessInterval.objects.create(invoice=lapsed, start=self.future, end=self.future+timedelta(hours=1))
        self.assertEqual(self.names(subscription='paid'), ['switch'])
        self.assertEqual(self.names(subscription='grace'), [])
        self.assertEqual(self.names(subscription='expired'), ['lapsed'])

    def test_reject_bad_filters(self):
        for params in ({'sort':'--joined'}, {'trial':'anything'}, {'joined_from':'1'}, {'source':'bad'},
                       {'joined_from':'2026-02-01','joined_to':'2026-01-31'}, {'package':'a'*81}):
            self.assertEqual(self.client.get('/users/', params).status_code, 400)

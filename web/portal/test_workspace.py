import uuid
from unittest.mock import patch
from datetime import timedelta
from django.test import TestCase, Client, override_settings
from django.contrib.auth import get_user_model
from django.utils import timezone
from billing.models import PackageVersion, Subscription, PaymentClaim
from tests.trial_fixtures import legacy_trial as grant_trial
from billing.payments import invoice_customer, create_route, quote_invoice
from trading.models import TradingAccount


@override_settings(REQUIRE_ROOT_MFA=False, REQUIRE_VERIFIED_EMAIL=False, PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"])
class WorkspaceTests(TestCase):
    def setUp(self):
        U=get_user_model()
        self.root=U.objects.create_superuser('owner','owner@example.test','fixture-password')
        self.a=U.objects.create_user('alice',email='alice@example.test',password='fixture-password')
        self.b=U.objects.create_user('bob',email='bob@example.test',password='fixture-password')
        self.package=PackageVersion.objects.create(name='Access',mode='per_account',price='25',currency='USDT')
        Subscription.objects.create(owner=self.a,package=self.package,slots=2,paid_through=timezone.now()+timedelta(days=7))
        self.account=TradingAccount.objects.create(owner=self.a,label='Alice account',broker='Fixture')
        self.other=TradingAccount.objects.create(owner=self.b,label='Bob secret account',broker='Fixture')

    def test_original_demo_actions_require_a_local_owner_and_a_valid_action_ticket(self):
        from unittest.mock import patch
        path='/controllers/demo-session/'
        with patch('portal.legacy_console.gateway') as gateway:
            self.client.force_login(self.a)
            self.assertEqual(self.client.post(path,{'action':'start'}).status_code,403)
            self.client.force_login(self.root)
            self.assertEqual(self.client.post(path,{'action':'start'},REMOTE_ADDR='192.0.2.1').status_code,403)
            self.assertContains(self.client.post(path,{'action':'start','ticket':'forged'},HTTP_HOST='localhost'),'Result unavailable')
            gateway.assert_not_called()

    def test_every_customer_page_uses_templates_and_has_no_foreign_account(self):
        self.client.force_login(self.a)
        for page in ['overview','accounts','trades','subscription','notifications','profile','help','more']:
            r=self.client.get('/'+page+'/')
            self.assertEqual(r.status_code,200,page)
            self.assertTemplateUsed(r,'portal/workspace.html')
            self.assertNotContains(r,'Bob secret account')
            self.assertIn('no-store',r.headers['Cache-Control'])
        self.assertEqual(self.client.get(f'/accounts/{self.other.pk}/').status_code,404)
        self.assertEqual(self.client.get(f'/trades/?account={self.other.pk}').status_code,404)

    def test_every_owner_page_renders(self):
        self.client.force_login(self.root)
        for page in ['overview','accounts','trades','subscription','users','packages','incidents','controllers','help','more','profile']:
            self.assertEqual(self.client.get('/'+page+'/').status_code,200,page)

    def test_customer_cannot_render_owner_or_post_package(self):
        self.client.force_login(self.a)
        for page in ['users','packages','incidents','controllers']:
            self.assertEqual(self.client.get('/'+page+'/').status_code,403)
        self.client.post('/actions/package/',{'name':'Forged','version':1,'mode':'per_account','price':'1','currency':'USDT','bundle_size':1})
        self.assertFalse(PackageVersion.objects.filter(name='Forged').exists())

    def test_mfa_stale_session_cannot_use_forms(self):
        self.client.force_login(self.root)
        with override_settings(REQUIRE_ROOT_MFA=True):
            self.assertRedirects(self.client.get('/packages/'),'/login/')
            self.assertRedirects(self.client.post('/actions/package/',{}),'/login/')

    def test_anonymous_redirect_and_csrf(self):
        self.assertRedirects(self.client.get('/overview/'),'/login/')
        c=Client(enforce_csrf_checks=True);c.force_login(self.a)
        self.assertEqual(c.post('/actions/account/',{}).status_code,403)
        self.client.force_login(self.a)
        self.assertEqual(self.client.get('/actions/account/').status_code,405)
        self.assertEqual(self.client.post('/actions/not-real/',{}).status_code,404)

    def test_account_submission_retries_do_not_duplicate(self):
        from trading.models import Broker
        # Customers may register only the Exness broker, a real account on a paid package,
        # and an exact typed Exness server, so the retry check uses an input that can save.
        broker,_=Broker.objects.get_or_create(name='Exness')
        self.client.force_login(self.a)
        body=dict(label='New account',broker_id=str(broker.pk),server='Exness-MT5Real8',login='123456',environment='live',request_id=str(uuid.uuid4()))
        with patch('trading.exness_report.lookup_fingerprint', return_value=uuid.uuid4()) as report:
            for _ in range(2):
                self.client.post('/actions/account/',body)
        report.assert_called_once()
        self.assertEqual(TradingAccount.objects.filter(label='New account').count(),1)
        self.assertContains(self.client.get('/accounts/'),'New account')

    def test_payment_claim_does_not_grant_access_and_repeat_approval_once(self):
        invoice=invoice_customer(self.root,self.b.public_id,self.package.pk,1)
        route=create_route(self.root,dict(label='Fixture',method='wallet',network='BEP20',destination='0x'+'1'*40,qr_payload='',receiving_verified=True))
        quote=quote_invoice(self.root,invoice.pk,route.pk,'25',timezone.now()+timedelta(hours=1))
        self.client.force_login(self.b)
        self.client.post('/actions/claim/',{'quote':quote.pk,'reference':'fixture-ref'})
        self.b.refresh_from_db();self.assertIsNone(self.b.ever_paid_at)
        claim=PaymentClaim.objects.get(quote=quote)
        self.client.force_login(self.root)
        body=dict(target=claim.pk,approve='true',reason='Verified fixture',verified_reference='fixture-ref',received_amount_usdt='25',received_at=timezone.now().replace(tzinfo=None).isoformat(),credited_confirmed='on')
        self.client.post('/actions/review/',body)
        end=Subscription.objects.get(owner=self.b).paid_through
        self.client.post('/actions/review/',body)
        self.assertEqual(Subscription.objects.get(owner=self.b).paid_through,end)
        self.assertIsNotNone(end)
        claim.refresh_from_db();self.assertEqual(claim.status,'approved')

    def test_bad_uuid_and_bad_numbers_do_not_crash(self):
        self.client.force_login(self.root)
        for action,data in [('extend',{'target':'invalid','days':'two'}),('trial',{'slots':'no'}),('quote',{'expires_at':'nonsense'})]:
            self.assertEqual(self.client.post('/actions/'+action+'/',data).status_code,302)

    def test_html_in_user_values_is_escaped(self):
        self.account.label='<script>alert(1)</script>';self.account.save()
        self.client.force_login(self.a)
        r=self.client.get('/accounts/')
        self.assertNotContains(r,'<script>alert(1)</script>')
        self.assertContains(r,'&lt;script&gt;')

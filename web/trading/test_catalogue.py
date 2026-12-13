from tests.partner_fixtures import eligible_partner_report
import uuid
from unittest.mock import patch
from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied, ValidationError
from django.test import TestCase, override_settings
from portal.forms import account_form, decode
from .models import Broker, BrokerEvent, TradingAccount
from .catalogue import save_broker


@override_settings(DEBUG=True, REQUIRE_ROOT_MFA=False, REQUIRE_VERIFIED_EMAIL=False,
                   ACCOUNT_FINGERPRINT_KEY='catalogue-test-fingerprint-key-12345678')
@eligible_partner_report
class CatalogueTests(TestCase):
    def setUp(self):
        self.root=get_user_model().objects.create_superuser('catalogue-root','root@example.test')
        self.user=get_user_model().objects.create_user('catalogue-user','customer@example.test')
        self.broker=save_broker(self.root,'Exness')
        self.client.force_login(self.root)

    def data(self, **changes):
        result=dict(broker_id=str(self.broker.pk), label='New account', server='Exness-UserChosen',
                    login='123456', password='test-only-password', environment='demo', request_id=str(uuid.uuid4()))
        result.update(changes)
        return result

    def test_case_insensitive_broker_update_and_permissions(self):
        row=save_broker(self.root,'EXNESS',False)
        self.assertEqual(row.pk,self.broker.pk)
        self.assertEqual(row.name,'Exness')
        self.assertEqual(Broker.objects.count(),1)
        self.assertEqual(BrokerEvent.objects.count(),2)
        with self.assertRaises(PermissionDenied):save_broker(self.user,'New')
        with self.assertRaises(ValidationError):save_broker(self.root,'')

    def test_customer_can_read_brokers_but_not_mutate_catalogue(self):
        self.client.force_login(self.user)
        self.assertEqual(self.client.get('/workspace/options/brokers/').json()['results'],
                         [{'id':str(self.broker.pk),'text':'Exness'}])
        for method in (self.client.get,self.client.post):
            self.assertEqual(method('/controllers/brokers/',{'broker':'Forged'}).status_code,403)
        self.assertFalse(Broker.objects.filter(name='Forged').exists())

    def test_admin_saves_name_without_server_and_receives_json(self):
        result=self.client.post('/controllers/brokers/',{'broker':'New Broker','active':'on'},HTTP_X_REQUESTED_WITH='XMLHttpRequest')
        self.assertEqual(result.status_code,200)
        self.assertIn('saved',result.json()['message'])
        self.assertTrue(Broker.objects.filter(name='New Broker').exists())

    def test_entered_server_preserved_broker_tampering_ignored(self):
        _,_,payload,_=decode('account',self.data(broker='Forged',server='Exact-Server-12',environment='live'))
        self.assertEqual(payload['broker'],'Exness')
        self.assertEqual(payload['server'],'Exact-Server-12')
        self.assertEqual(payload['environment'],'live')
        self.assertNotIn('password',payload)
        with self.assertRaises(ValidationError):decode('account',self.data(broker_id=str(uuid.uuid4())))
        save_broker(self.root,'Exness',False)
        with self.assertRaises(ValidationError):decode('account',self.data())

    @patch('operations.account_onboarding.connect_registered')
    def test_typed_server_mismatch_rejects_registration_before_reserving_a_slot(self, connect):
        for server, mode, actual in [('Exness-MT5Real7', 'demo', 'Real'),
                                     ('exness-mt5trial14', 'live', 'Demo'),
                                     ('Exness-MT5Demo', 'live', 'Demo')]:
            with self.subTest(server=server):
                data = self.data(server=server, environment=mode)
                response = self.client.post('/accounts/new/', data, secure=True,
                                            HTTP_X_REQUESTED_WITH='XMLHttpRequest')
                self.assertEqual(response.status_code, 400)
                self.assertIn(f'Choose {actual}', response.json()['error'])
                api = {k:v for k,v in data.items() if k not in ('broker_id','password')}
                response = self.client.post('/api/v1/accounts/', {**api,'broker':'Exness'},
                                            content_type='application/json')
                self.assertEqual(response.status_code, 400)
                self.assertIn(f'Choose {actual}', response.json()['detail'])
        self.assertFalse(TradingAccount.objects.exists())
        connect.assert_not_called()

    def test_correct_failed_registration_keeps_credentials_and_rejects_cross_profile_or_verified_edits(self):
        from operations.account_onboarding import correct_unverified_type
        from operations.models import BrokerEnrollment, WorkerHost, AccountRuntimeControl
        a = TradingAccount.objects.create(owner=self.root, broker='Exness', environment='demo',
                                         server='Exness-MT5Real7', masked_login='***456', label='Wrong type')
        host = WorkerHost.objects.create(name='correction-host')
        row = BrokerEnrollment.objects.create(account=a,host=host,protected_secret=b'fixture',
                                             code='BROKER_LOGIN_REJECTED',failures=1)
        with self.assertRaises(PermissionDenied):
            correct_unverified_type(self.user,a.pk,'live')
        result = correct_unverified_type(self.root,a.pk,'live')
        row.refresh_from_db()
        self.assertEqual((result.pk,result.environment),(a.pk,'live'))
        self.assertEqual((row.code,row.failures,bytes(row.protected_secret)),('CREDENTIALS_ENROLLED',0,b'fixture'))
        self.assertFalse(AccountRuntimeControl.objects.filter(account=a).exists())
        a.identity_fingerprint = 'a'*64
        a.environment = 'demo'
        a.save()
        with self.assertRaises(ValidationError):
            correct_unverified_type(self.root,a.pk,'live')

    @patch('operations.account_onboarding.connect_registered')
    def test_definitive_rejections_release_draft_worker_and_identity_reservation(self, connect):
        from operations.models import AccountWorker
        from trading.models import AccountIdentityClaim
        for code in ('BROKER_LOGIN_REJECTED', 'NOT_REAL', 'NOT_DEMO'):
            with self.subTest(code=code):
                connect.return_value={'status':code}
                response=self.client.post('/accounts/new/', self.data(), secure=True,
                                          HTTP_X_REQUESTED_WITH='XMLHttpRequest')
                self.assertEqual(response.status_code, 400)
                self.assertIn('No account was added',response.json()['error'])
                self.assertFalse(TradingAccount.objects.exists())
                self.assertFalse(AccountWorker.objects.exists())
                self.assertFalse(AccountIdentityClaim.objects.exists())

    def test_empty_catalogue_never_falls_back_to_customer_broker_creation(self):
        Broker.objects.update(active=False)
        response=self.client.get('/accounts/new/')
        self.assertContains(response,'No brokers are available')
        self.assertNotContains(response,'name="broker"')
        self.assertNotContains(response,'server_entry')
        self.assertFalse(account_form()['has_brokers'])

    def test_disallowed_broker_and_disguised_server_fail_before_registration(self):
        blocked = save_broker(self.root, 'IC Markets')
        self.assertNotIn(blocked, account_form()['brokers'])
        for broker, server in [('IC Markets', 'ICMarketsSC-Demo'), ('Exness', 'ICMarketsSC-Demo')]:
            data = self.data(server=server)
            del data['broker_id'], data['password']
            response = self.client.post('/api/v1/accounts/', dict(data, broker=broker), content_type='application/json')
            self.assertEqual(response.status_code, 400)
        self.assertFalse(TradingAccount.objects.exists())

    def test_raw_api_cannot_register_unlisted_broker(self):
        data=self.data();data.pop('broker_id');data.pop('password');data['broker']='Forged'
        result=self.client.post('/api/v1/accounts/',data,content_type='application/json')
        self.assertEqual(result.status_code,400)
        self.assertEqual(TradingAccount.objects.count(),0)

    @patch('operations.account_onboarding.connect_registered')
    def test_both_modes_connect_with_same_pipeline_and_idempotent_metadata(self, connect):
        for mode in ('demo','live'):
            connect.return_value={'status':('DEMO' if mode=='demo' else 'LIVE')+'_LOGIN_VERIFIED'}
            data=self.data(environment=mode,login='123456' if mode=='demo' else '123457')
            first=self.client.post('/accounts/new/',data,secure=True,HTTP_X_REQUESTED_WITH='XMLHttpRequest')
            second=self.client.post('/accounts/new/',data,secure=True,HTTP_X_REQUESTED_WITH='XMLHttpRequest')
            self.assertEqual(first.status_code,200,first.content)
            self.assertTrue(first.json()['verified'])
            self.assertEqual(first.json()['url'],second.json()['url'])
            self.assertNotIn(data['password'],first.content.decode())
        self.assertEqual(TradingAccount.objects.count(),2)
        from operations.models import AccountRuntimeControl
        self.assertFalse(AccountRuntimeControl.objects.filter(desired='running').exists())

    @patch('operations.account_onboarding.connect_registered',side_effect=ValidationError('No host capacity'))
    def test_setup_failure_returns_saved_account_link_not_false_success(self, connect):
        data=self.data()
        response=self.client.post('/accounts/new/',data,secure=True,HTTP_X_REQUESTED_WITH='XMLHttpRequest')
        self.assertEqual(response.status_code,200)
        self.assertFalse(response.json()['verified'])
        self.assertIn('Connection incomplete',response.json()['message'])
        self.assertNotIn('No host capacity',response.json()['message'])
        self.assertIn('/connection/',response.json()['url'])
        self.assertNotIn(data['password'],response.content.decode())

    @patch('operations.account_onboarding.connect_registered')
    def test_cleartext_remote_password_rejected_before_registration(self, connect):
        response=self.client.post('/accounts/new/',self.data(),REMOTE_ADDR='192.0.2.1',HTTP_X_REQUESTED_WITH='XMLHttpRequest')
        self.assertEqual(response.status_code,400)
        self.assertIn('HTTPS',response.json()['error'])
        self.assertFalse(TradingAccount.objects.exists());connect.assert_not_called()

    def test_paginated_broker_search(self):
        Broker.objects.bulk_create([Broker(name=f'Broker {i:03}') for i in range(60)])
        response=self.client.get('/workspace/options/brokers/',{'q':'Broker','page':3}).json()
        self.assertEqual(response['results'],[])
        self.assertFalse(response['more'])

    @patch('operations.account_onboarding.connect_registered',return_value={'status':'DEMO_LOGIN_VERIFIED'})
    def test_legacy_server_catalogue_cannot_override_entered_account_server(self, connect):
        from .models import BrokerServer
        BrokerServer.objects.create(broker='Exness',server='Exness-UserChosen',environment='demo',active=False)
        response=self.client.post('/accounts/new/',self.data(),secure=True,HTTP_X_REQUESTED_WITH='XMLHttpRequest')
        self.assertEqual(response.status_code,200)
        self.assertTrue(response.json()['verified'])
        self.assertEqual(TradingAccount.objects.get().server,'Exness-UserChosen')

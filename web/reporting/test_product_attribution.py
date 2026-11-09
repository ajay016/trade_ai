import copy
import hashlib
import hmac
from io import StringIO
import json
from tempfile import TemporaryDirectory
from pathlib import Path
from django.test import TestCase,override_settings,RequestFactory
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.management import call_command
from trading.models import TradingAccount
from .broker_import import import_capture,fingerprint
from .attribution import attribute_product_capture
from .test_broker_import import fixture_report
from .models import Deal,DealAttribution
from .views import reports


@override_settings(ACCOUNT_FINGERPRINT_KEY='f'*40,REQUIRE_ROOT_MFA=False,REQUIRE_VERIFIED_EMAIL=False)
class ProductAttributionTests(TestCase):
    def setUp(self):
        users=get_user_model();self.actor=users.objects.create_superuser('owner','owner@example.test')
        self.customer=users.objects.create_user('customer','customer@example.test')
        self.other=users.objects.create_user('other','other@example.test')
        self.capture=fixture_report();identity=self.capture['account'];self.secret=b'f'*40
        self.account=TradingAccount.objects.create(owner=self.customer,label='Customer demo',broker='Fixture',
            server=identity['server'],masked_login='***',identity_fingerprint=fingerprint('Fixture',identity['server'],identity['login']))
        import_capture(self.account,self.capture)
        secret=hmac.new(self.secret,str(self.account.pk).encode(),hashlib.sha256).digest()
        self.binding=dict(version=1,account_id=str(self.account.pk),identity_fingerprint=self.account.identity_fingerprint,settings_digest='a'*64)
        self.ledger=dict(version=1,scope='product_demo:'+str(self.account.pk),settings_digest='a'*64,
            binding=hmac.new(secret,str([identity['login'],identity['server']]).encode(),hashlib.sha256).hexdigest(),
            attempts={'a':{'status':'CLOSED','request':{'signal_key':'channel-signal','allocation':1,'symbol':'XAUUSD','side':'BUY','volume':'.02'},
                          'evidence':{'history_verified':True,'position_id':99,'deal_tickets':[100]}}})

    def apply(self):return attribute_product_capture(self.account,self.actor,self.capture,self.ledger,self.binding,self.secret)

    def test_customer_report_uses_own_verified_bot_links_and_preserves_money(self):
        before=list(Deal.objects.values('pk','digest','profit','origin'))
        self.assertEqual(self.apply()['new_bot_links'],1);self.assertEqual(self.apply()['new_bot_links'],0)
        self.assertEqual(list(Deal.objects.values('pk','digest','profit','origin')),before)
        request=RequestFactory().get('/?origin=bot');request.user=self.customer
        self.assertEqual(json.loads(reports(request).content)['count'],1)
        request.user=self.other;self.assertEqual(json.loads(reports(request).content)['count'],0)

    def test_wrong_scope_account_identity_policy_or_key_rejected(self):
        for field,value in [('scope','owner_demo'),('scope','product_demo:other'),('binding','0'*64),('settings_digest','b'*64)]:
            saved=self.ledger[field];self.ledger[field]=value
            with self.subTest(field=field),self.assertRaises(ValidationError):self.apply()
            self.ledger[field]=saved
        for field,value in [('account_id','other'),('identity_fingerprint','0'*64)]:
            saved=self.binding[field];self.binding[field]=value
            with self.subTest(field=field),self.assertRaises(ValidationError):self.apply()
            self.binding[field]=saved
        self.secret=b'z'*40
        with self.assertRaises(ValidationError):self.apply()
        self.assertFalse(DealAttribution.objects.exists())

    def test_wrong_ticket_details_and_reused_ticket_roll_back(self):
        for field,value in [('position_id',1000),('type',0),('symbol','WRONG'),('volume',.03)]:
            saved=self.capture['deals'][0][field];self.capture['deals'][0][field]=value
            with self.subTest(field=field),self.assertRaises(ValidationError):self.apply()
            self.capture['deals'][0][field]=saved
        self.ledger['attempts']['b']=copy.deepcopy(self.ledger['attempts']['a'])
        with self.assertRaises(ValidationError):self.apply()
        self.assertFalse(DealAttribution.objects.exists())

    def test_unverified_deal_stays_unknown_not_manual(self):
        self.ledger['attempts']['a']['evidence']['history_verified']=False
        self.assertEqual(self.apply()['unmatched_trade_rows'],1)
        self.assertFalse(DealAttribution.objects.exists());self.assertEqual(Deal.objects.get(kind='trade').origin,'unknown')

    def test_customer_cannot_submit_attribution(self):
        self.actor=self.customer
        with self.assertRaises(ValidationError):self.apply()

    def test_real_account_uses_same_provenance_and_rejects_demo_capture(self):
        self.account.environment='live';self.account.save()
        with self.assertRaises(ValidationError):self.apply()
        self.capture['account']['environment']='live'
        self.assertEqual(self.apply()['new_bot_links'],1)
        self.assertEqual(self.apply()['new_bot_links'],0)
        self.assertEqual(DealAttribution.objects.count(),1)

    def test_demo_account_rejects_real_capture(self):
        self.capture['account']['environment']='live'
        with self.assertRaises(ValidationError):self.apply()
        self.assertFalse(DealAttribution.objects.exists())

    def test_cli_reads_only_fixed_product_workspace(self):
        with TemporaryDirectory() as folder,override_settings(ACCOUNT_RUNTIME_ROOT=Path(folder)):
            workspace=Path(folder)/'workspaces'/str(self.account.pk);workspace.mkdir(parents=True)
            (workspace/'binding.json').write_text(json.dumps(self.binding));(workspace/'native.json').write_text(json.dumps(self.ledger))
            source=Path(folder)/'capture.json';source.write_text(json.dumps(self.capture))
            output=StringIO();call_command('product_report_attribute',account=str(self.account.pk),owner='owner',
                file=str(source),product_account=True,stdout=output)
            self.assertEqual(json.loads(output.getvalue())['new_bot_links'],1)

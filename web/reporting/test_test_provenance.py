import copy,hashlib,hmac,json
from uuid import uuid4
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import TestCase,override_settings,RequestFactory
from .test_outcomes import outcome_fixture
from .broker_import import import_capture
from .attribution import attribute_product_capture,engine_binding
from .models import DealTestEvidence,Deal,SignalOutcome
from .views import deal_query,deal_data


@override_settings(ACCOUNT_FINGERPRINT_KEY='f'*40)
class TestProvenanceTests(TestCase):
    def setUp(self):
        self.actor=get_user_model().objects.create_superuser('tester','tester@example.test')
        self.account,self.capture,self.ledger,self.binding=outcome_fixture(self.actor)
        self.ledger['epoch']='test-epoch';self.ledger['attempts']={}
        self.source=str(uuid4())
        value=dict(binding=engine_binding(self.ledger),deals={str(d['ticket']):dict(source_account=self.source,
            position=d['position_id'],symbol=d['symbol'],entry_order=d['position_id']) for d in self.capture['deals']})
        secret=hmac.new(b'f'*40,str(self.account.pk).encode(),hashlib.sha256).digest()
        self.proof=dict(value=value,signature=hmac.new(secret,json.dumps(value,sort_keys=True,separators=(',',':')).encode(),hashlib.sha256).hexdigest())
        import_capture(self.account,self.capture)

    def apply(self):
        return attribute_product_capture(self.account,self.actor,self.capture,self.ledger,self.binding,b'f'*40,test_proof=self.proof)

    def test_signed_demo_rows_are_separate_from_channel_and_immutable_deals(self):
        before=list(Deal.objects.values_list('digest',flat=True))
        self.assertEqual(self.apply()['verified_test_rows'],4);self.apply()
        self.assertEqual(DealTestEvidence.objects.count(),4);self.assertFalse(SignalOutcome.objects.exists())
        self.assertEqual(before,list(Deal.objects.values_list('digest',flat=True)))
        request=RequestFactory().get('/',{'origin':'test'})
        from trading.models import TradingAccount
        query,*_=deal_query(request,TradingAccount.objects.filter(pk=self.account.pk))
        self.assertEqual(query.count(),4)
        self.assertEqual(deal_data(query.first())['origin'],'test')
        request=RequestFactory().get('/',{'origin':'unknown'})
        self.assertEqual(deal_query(request,TradingAccount.objects.all())[0].count(),0)
        request=RequestFactory().get('/',{'origin':'test'})
        self.assertEqual(deal_query(request,TradingAccount.objects.none())[0].count(),0)

    def test_tampered_proof_cannot_relabel_deals(self):
        self.proof['value']['deals'][str(self.capture['deals'][0]['ticket'])]['symbol']='OTHER'
        with self.assertRaises(ValidationError):self.apply()
        self.assertFalse(DealTestEvidence.objects.exists())

    def test_changed_epoch_rejected(self):
        self.ledger['epoch']='different'
        with self.assertRaises(ValidationError):self.apply()
        self.assertFalse(DealTestEvidence.objects.exists())

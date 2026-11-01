import copy
from datetime import timedelta
import hashlib
import hmac
from decimal import Decimal
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import TestCase, override_settings, RequestFactory
from .attribution import attribute_capture
from .broker_import import import_capture, owner_report_account
from .models import Deal, DealAttribution, BrokerSnapshot
from .reconciliation import audit_history
from .test_broker_import import fixture_report
from .views import reports


@override_settings(ACCOUNT_FINGERPRINT_KEY='f'*40,REQUIRE_ROOT_MFA=False,REQUIRE_VERIFIED_EMAIL=False)
class AttributionTests(TestCase):
    def setUp(self):
        self.owner=get_user_model().objects.create_superuser('owner','owner@example.test')
        self.data=fixture_report();self.secret=b'x'*40
        self.account=owner_report_account(self.owner,'Fixture',self.data)
        self.snapshot,_,_=import_capture(self.account,self.data)
        raw=self.data['account']
        self.ledger={'version':1,'scope':'owner_demo',
          'binding':hmac.new(self.secret,str([raw['login'],raw['server']]).encode(),hashlib.sha256).hexdigest(),
          'attempts':{'a':{'status':'CLOSED','request':{'signal_key':'fixture-signal','allocation':1,
              'symbol':'XAUUSD','side':'BUY','volume':'.02'},
              'evidence':{'history_verified':True,'position_id':99,'deal_tickets':[100]}}}}

    def run_attribute(self):
        return attribute_capture(self.account,self.owner,self.data,self.ledger,self.secret)

    def test_verified_sidecar_keeps_original_evidence_and_replay_is_idempotent(self):
        before=list(Deal.objects.values('pk','digest','origin'))
        self.assertEqual(self.run_attribute()['new_bot_links'],1)
        self.assertEqual(self.run_attribute()['new_bot_links'],0)
        self.assertEqual(list(Deal.objects.values('pk','digest','origin')),before)

    def test_wrong_account_binding_key_and_owner_rejected(self):
        for mutate in [lambda:setattr(self.account,'identity_fingerprint','0'*64),
                       lambda:self.ledger.update(binding='0'*64),
                       lambda:setattr(self.owner,'is_superuser',False)]:
            saved=(self.account.identity_fingerprint,self.ledger['binding'],self.owner.is_superuser)
            mutate()
            with self.assertRaises(ValidationError):self.run_attribute()
            self.account.identity_fingerprint,self.ledger['binding'],self.owner.is_superuser=saved
        self.assertEqual(DealAttribution.objects.count(),0)

    def test_unverified_and_unmatched_deals_remain_unknown_not_manual(self):
        self.ledger['attempts']['a']['evidence']['history_verified']=False
        self.assertEqual(self.run_attribute()['unmatched_trade_rows'],1)
        self.assertFalse(DealAttribution.objects.exists())

    def test_duplicate_ledger_ticket_and_wrong_position_do_not_retarget(self):
        self.ledger['attempts']['b']=copy.deepcopy(self.ledger['attempts']['a'])
        with self.assertRaises(ValidationError):self.run_attribute()
        del self.ledger['attempts']['b']
        self.ledger['attempts']['a']['evidence']['position_id']=888
        with self.assertRaises(ValidationError):self.run_attribute()
        self.assertFalse(DealAttribution.objects.exists())

    def test_stored_amount_mismatch_rolls_back(self):
        self.data['deals'][0]['profit']=100
        with self.assertRaises(ValidationError):self.run_attribute()
        self.assertFalse(DealAttribution.objects.exists())

    def test_changed_existing_attribution_is_rejected(self):
        self.run_attribute()
        self.ledger['attempts']['a']['request']['allocation']=2
        with self.assertRaises(ValidationError):self.run_attribute()
        self.assertEqual(DealAttribution.objects.get().allocation,1)

    def test_browser_api_origin_filter_uses_verified_attribution(self):
        import json
        self.run_attribute()
        request=RequestFactory().get('/?origin=bot');request.user=self.owner
        result=json.loads(reports(request).content)
        self.assertEqual(result['count'],1)
        self.assertEqual(result['rows'][0]['origin'],'bot')
        self.assertEqual(result['rows'][0]['allocation'],1)

    def test_audit_complete_window_matches_without_double_counting_overlap(self):
        result=audit_history(self.account,self.snapshot.window_start,self.snapshot.window_end)
        self.assertEqual(result['status'],'COVERED_ACCOUNTING_MATCHED')
        self.assertEqual(result['unknown_rows'],1)
        self.run_attribute()
        result=audit_history(self.account,self.snapshot.window_start,self.snapshot.window_end)
        self.assertEqual(result['verified_bot_rows'],1)
        self.assertEqual(result['unknown_rows'],0)
        self.assertFalse(result['signal_coverage_verified'])

    def test_audit_reports_gaps_and_mismatch(self):
        result=audit_history(self.account,self.snapshot.window_start-timedelta(days=1),self.snapshot.window_end)
        self.assertEqual(len(result['coverage_gaps']),1)
        self.assertEqual(result['status'],'INCOMPLETE_OR_MISMATCH')
        # Direct DB corruption injection, not an application update path.
        Deal.objects.filter(kind='trade').update(profit=Decimal('100'))
        self.assertFalse(audit_history(self.account,self.snapshot.window_start,self.snapshot.window_end)['latest_capture_accounting_matches'])

    def test_audit_empty_account_and_invalid_windows(self):
        with self.assertRaises(ValidationError):audit_history(self.account,self.snapshot.window_end,self.snapshot.window_start)
        start=self.snapshot.window_end+timedelta(days=1)
        result=audit_history(self.account,start,start+timedelta(days=1))
        self.assertEqual(len(result['coverage_gaps']),1)
        self.assertFalse(result['latest_capture_accounting_matches'])

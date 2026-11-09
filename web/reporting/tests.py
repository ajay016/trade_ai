from django.test import override_settings
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone as tz
from decimal import Decimal
from unittest.mock import patch
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import close_old_connections
from django.test import TestCase, TransactionTestCase
from django.utils import timezone
from trading.models import TradingAccount
from .models import Deal, Observation
from .services import record_deal, record_observation


def deal(at=None, **changes):
    return {"source_id":"fixture-1", "occurred_at":at or timezone.now(), "kind":"trade", "origin":"bot",
            "currency":"USD", "symbol":"XAUUSD", "side":"SELL", "entry":"out", "volume":"0.02", "profit":"10", **changes}


def observation(at=None, **changes):
    return {"source_id":"event-1", "occurred_at":at or timezone.now(), "status":"halted", "code":"BROKER_UNCONFIRMED",
            "operation":"modify", "attempt":2, "retryable":True, "broker_retcode":10009, **changes}


@override_settings(REQUIRE_ROOT_MFA=False)
@override_settings(REQUIRE_VERIFIED_EMAIL=False)
class ReportingTests(TestCase):
    def test_accounting_kind_filter_and_export_coverage_do_not_claim_completed_trades(self):
        from .models import CollectionProgress
        record_deal(self.account,deal(source_id='trade-kind'))
        record_deal(self.account,deal(source_id='cash-kind',kind='cashflow',origin='unknown',symbol='',side='',entry='',volume='0',profit='0',cashflow='200'))
        CollectionProgress.objects.create(account=self.account,covered_from=self.at,covered_until=timezone.now(),succeeded_at=timezone.now())
        result=self.client.get('/api/v1/reports/',{'kind':'cashflow','page':1}).json()
        self.assertEqual(result['count'],1)
        self.assertEqual(result['rows'][0]['kind'],'cashflow')
        self.assertIsNone(result['completed_trade_count'])
        self.assertEqual(result['record_type'],'broker_accounting_rows')
        text=self.client.get('/api/v1/reports/export/',{'kind':'trade'}).content.decode()
        self.assertIn('collected_until_utc',text);self.assertIn('broker_accounting_row',text)
        self.assertEqual(self.client.get('/api/v1/reports/',{'kind':'secret'}).status_code,400)

    def setUp(self):
        User=get_user_model()
        self.a=User.objects.create_user("alice","a@example.test")
        self.b=User.objects.create_user("bob","b@example.test")
        self.root=User.objects.create_superuser("root","r@example.test")
        self.account=TradingAccount.objects.create(owner=self.a,label="Alice",broker="Fixture",server="Fixture",masked_login="***1")
        self.other=TradingAccount.objects.create(owner=self.b,label="Bob",broker="Fixture",server="Fixture",masked_login="***2")
        self.client.force_login(self.a)
        self.at=timezone.now()-timedelta(minutes=10)

    def test_duplicate_ingestion_and_changed_evidence(self):
        payload=deal(self.at)
        first,created=record_deal(self.account,payload)
        again,created2=record_deal(self.account,dict(payload,profit=Decimal("10.00")))
        self.assertTrue(created);self.assertFalse(created2);self.assertEqual(first.pk,again.pk)
        with self.assertRaises(ValidationError): record_deal(self.account,dict(payload,profit="12"))
        self.assertEqual(Deal.objects.count(),1)

    def test_identity_scoped_to_account(self):
        record_deal(self.account,deal(self.at));record_deal(self.other,deal(self.at))
        self.assertEqual(Deal.objects.count(),2)

    def test_costs_cashflows_and_currencies_separate(self):
        record_deal(self.account,deal(self.at,source_id="entry",entry="in",profit="0",commission="-1"))
        record_deal(self.account,deal(self.at,profit="10",commission="-1",swap="-0.5",fee="-0.25"))
        record_deal(self.account,{"source_id":"deposit","occurred_at":self.at,"kind":"cashflow","origin":"manual","currency":"USD","cashflow":"100"})
        record_deal(self.account,deal(self.at,source_id="euro",currency="EUR",profit="5"))
        record_deal(self.other,deal(self.at,profit="999"))
        response=self.client.get('/api/v1/reports/').json()
        self.assertEqual(response['count'],4)
        self.assertEqual({t['currency']:Decimal(t['trading_net']) for t in response['totals']},{'USD':Decimal('7.25'),'EUR':Decimal('5')})
        self.assertEqual(Decimal(response['totals'][1]['cashflow']),Decimal('100'))
        self.assertFalse(response['reconciled'])

    def test_tenant_scope_for_report_export_and_incident(self):
        record_deal(self.other,deal(self.at));record_observation(self.other,observation(self.at))
        for route in ('reports/','reports/export/','observations/'):
            response=self.client.get('/api/v1/'+route,{'account':str(self.other.pk)})
            self.assertEqual(response.status_code,404)
        self.assertEqual(self.client.get('/api/v1/reports/').json()['count'],0)
        self.assertEqual(self.client.get('/api/v1/observations/').json()['observations'],[])

    def test_anonymous_and_staff_are_not_root(self):
        record_deal(self.other,deal(self.at))
        self.a.is_staff=True;self.a.save()
        self.assertEqual(self.client.get('/api/v1/reports/').json()['count'],0)
        self.client.logout()
        for route in ('reports/','reports/export/','observations/'):
            self.assertEqual(self.client.get('/api/v1/'+route).status_code,401)

    def test_root_can_read_all_but_cannot_post_execution_or_evidence(self):
        record_deal(self.other,deal(self.at));self.client.force_login(self.root)
        self.assertEqual(self.client.get('/api/v1/reports/').json()['count'],1)
        for route in ('reports/','observations/'):
            self.assertEqual(self.client.post('/api/v1/'+route,{},content_type='application/json').status_code,405)

    def test_timestamp_and_money_validation(self):
        for payload in (deal(datetime(2026,1,1)),deal(timezone.now()+timedelta(days=1)),deal(self.at,profit='NaN'),deal(self.at,profit='Infinity'),deal(self.at,volume='-1'),deal(self.at,currency='usd'),deal(self.at,entry=''),deal(self.at,profit='0.000000001')):
            with self.assertRaises(ValidationError): record_deal(self.account,payload)
        self.assertEqual(Deal.objects.count(),0)

    def test_reject_credentials_unknown_fields_and_cashflow_contamination(self):
        for payload in (deal(self.at,password='do-not-store'),deal(self.at,cashflow='100'),deal(self.at,kind='cashflow')):
            with self.assertRaises(ValidationError):record_deal(self.account,payload)
        with self.assertRaises(ValidationError):record_observation(self.account,observation(self.at,traceback='password=secret'))
        self.assertEqual(Observation.objects.count(),0)

    def test_half_open_window_and_origin(self):
        left=datetime(2026,1,1,tzinfo=tz.utc);right=left+timedelta(days=1)
        record_deal(self.account,deal(left));record_deal(self.account,deal(right,source_id='next',origin='manual'))
        response=self.client.get('/api/v1/reports/',{'start':'2026-01-01','end':'2026-01-02'}).json()
        self.assertEqual(response['count'],1)
        response=self.client.get('/api/v1/reports/',{'start':'2026-01-01','end':'2026-01-03','origin':'manual'}).json()
        self.assertEqual(response['count'],1);self.assertEqual(response['rows'][0]['origin'],'manual')

    def test_invalid_filters_and_cache_control(self):
        for query in ({'start':'bad'},{'start':'2026-01-02','end':'2026-01-01'},{'start':'2020-01-01','end':'2026-01-01'},{'offset':'-1'},{'offset':'bad'},{'origin':'unsafe'}):
            self.assertEqual(self.client.get('/api/v1/reports/',query).status_code,400)
        self.assertEqual(self.client.get('/api/v1/reports/',{'account':'wrong'}).status_code,404)
        self.assertIn('no-store',self.client.get('/api/v1/reports/')['Cache-Control'])

    def test_page_totals_are_not_page_totals_only(self):
        for i in range(101):record_deal(self.account,deal(self.at,source_id=f'row-{i}',profit='1'))
        first=self.client.get('/api/v1/reports/').json();second=self.client.get('/api/v1/reports/',{'offset':100}).json()
        self.assertEqual(len(first['rows']),100);self.assertEqual(len(second['rows']),1)
        self.assertEqual(Decimal(first['totals'][0]['trading_net']),Decimal(101))
        self.assertEqual(first['totals'],second['totals'])
        self.assertNotIn(second['rows'][0]['id'],[r['id'] for r in first['rows']])

    def test_export_literal_labels_and_owner_only(self):
        self.account.label='=HYPERLINK("bad")';self.account.save()
        record_deal(self.account,deal(self.at));record_deal(self.other,deal(self.at))
        response=self.client.get('/api/v1/reports/export/')
        self.assertEqual(response.status_code,200)
        text=response.content.decode();self.assertIn("'=HYPERLINK",text);self.assertNotIn('Bob',text)
        self.assertIn('attachment',response['Content-Disposition'])

    def test_stale_running_not_presented_as_running(self):
        record_observation(self.account,observation(self.at,status='running',code='HEARTBEAT'))
        state=self.client.get('/api/v1/observations/').json()['states'][0]
        self.assertEqual(state['status'],'unknown');self.assertEqual(state['last_reported_status'],'running');self.assertTrue(state['stale'])

    def test_no_heartbeat_is_unknown_not_failed(self):
        state=self.client.get('/api/v1/observations/').json()['states'][0]
        self.assertEqual(state['status'],'unknown');self.assertIsNone(state['age_seconds'])

    def test_out_of_order_observation_does_not_revert_current_state(self):
        record_observation(self.account,observation(timezone.now(),source_id='new',status='running',code='RECOVERED'))
        record_observation(self.account,observation(self.at))
        response=self.client.get('/api/v1/observations/').json()
        self.assertEqual(response['states'][0]['status'],'running')
        self.assertEqual(len(response['observations']),2)

    def test_observation_replay_and_application_immutability(self):
        payload=observation(self.at)
        obj,_=record_observation(self.account,payload)
        self.assertFalse(record_observation(self.account,payload)[1])
        with self.assertRaises(ValidationError):record_observation(self.account,dict(payload,status='failed'))
        with self.assertRaises(ValidationError):obj.save()
        with self.assertRaises(ValidationError):obj.delete()


@override_settings(REQUIRE_ROOT_MFA=False)
@override_settings(REQUIRE_VERIFIED_EMAIL=False)
class IngestionRaceTests(TransactionTestCase):
    def test_concurrent_duplicate_account_event_is_single_row(self):
        user=get_user_model().objects.create_user('race','race@example.test')
        account=TradingAccount.objects.create(owner=user,label='Race',broker='Fixture',server='Fixture',masked_login='***1')
        payload=deal()
        def submit(_):
            close_old_connections()
            try:return record_deal(account,payload)[1]
            finally:close_old_connections()
        with ThreadPoolExecutor(max_workers=4) as pool: results=list(pool.map(submit,range(4)))
        self.assertEqual(sum(results),1);self.assertEqual(Deal.objects.count(),1)

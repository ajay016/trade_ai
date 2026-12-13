import copy
import hashlib
import hmac
import json
import uuid
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch
from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import connection, transaction
from django.test import TestCase, TransactionTestCase, override_settings
from django.test.utils import CaptureQueriesContext
from django.utils import timezone
from trading.models import TradingAccount
from .attribution import attribute_product_capture
from .broker_import import import_capture, fingerprint
from .models import AllocationOutcome, SignalOutcome, Deal
from .test_broker_import import fixture_report


def outcome_fixture(user, *, mode='demo', signal='channel-001', label='Outcome account'):
    capture=fixture_report();at=timezone.now()-timedelta(minutes=1)
    capture.update(observed_at=at.isoformat(),window_end=at.isoformat(),window_start=(at-timedelta(days=2)).isoformat(),positions=[],deals=[])
    capture['account']['environment']=mode
    identity=capture['account']
    account=TradingAccount.objects.create(owner=user,label=label,broker='Fixture',server=identity['server'],
        environment=mode,masked_login='***',identity_fingerprint=fingerprint('Fixture',identity['server'],identity['login']))
    secret=hmac.new(b'f'*40,str(account.pk).encode(),hashlib.sha256).digest()
    binding=dict(version=1,account_id=str(account.pk),identity_fingerprint=account.identity_fingerprint,settings_digest='a'*64)
    ledger=dict(version=1,scope='product_demo:'+str(account.pk),settings_digest='a'*64,
        binding=hmac.new(secret,str([identity['login'],identity['server']]).encode(),hashlib.sha256).hexdigest(),attempts={})
    for allocation in (1,2):
        position=100+allocation;tickets=[allocation*10,allocation*10+1]
        for entry,ticket in enumerate(tickets):
            capture['deals'].append(dict(ticket=ticket,time_msc=int((at-timedelta(hours=2-entry)).timestamp()*1000),
                type=entry,entry=entry,position_id=position,symbol='XAUUSD',volume=.02,price=4000+entry*5,
                profit=10 if entry else 0,commission=-.5,swap=-.25 if entry else 0,fee=-.25 if entry else 0))
        ledger['attempts'][f'target-{allocation}']=dict(status='CLOSED',attempted_at=(at-timedelta(hours=2)).isoformat(),
            request=dict(signal_key=signal,allocation=allocation,symbol='XAUUSD',side='BUY',volume='.02'),
            evidence=dict(status='CLOSED',history_verified=True,position_id=position,deal_tickets=tickets,
                net_realized_usd='8.5',broker_amounts_signed=dict(profit='10',commission='-1',swap='-.25',fee='-.25')))
    return account,capture,ledger,binding


@override_settings(ACCOUNT_FINGERPRINT_KEY='f'*40)
class ReportLockTests(TransactionTestCase):
    def test_another_session_can_lock_account_during_history_projection(self):
        if connection.vendor != 'postgresql':
            self.skipTest('Requires PostgreSQL row locks')
        from .outcomes import projection
        owner = get_user_model().objects.create_superuser('collector', 'collector@example.test')
        account, capture, ledger, binding = outcome_fixture(owner)
        import_capture(account, capture)

        def renewal_lock():
            try:
                with transaction.atomic():
                    return TradingAccount.objects.select_for_update(nowait=True).get(pk=account.pk).pk
            finally:
                connection.close()

        def calculate(*args):
            if not checks:
                checks.append(pool.submit(renewal_lock).result(timeout=10))
            return projection(*args)

        checks = []
        with ThreadPoolExecutor(max_workers=1) as pool, patch('reporting.outcomes.projection', side_effect=calculate):
            result = attribute_product_capture(account,owner,capture,ledger,binding,b'f'*40)
        self.assertEqual(checks, [account.pk])
        self.assertEqual(result['new_bot_links'], 4)
        self.assertEqual(SignalOutcome.objects.get().state, 'COMPLETED')


@override_settings(ACCOUNT_FINGERPRINT_KEY='f'*40,REQUIRE_ROOT_MFA=False,REQUIRE_VERIFIED_EMAIL=False)
class OutcomeTests(TestCase):
    def setUp(self):
        users=get_user_model();self.owner=users.objects.create_superuser('owner','owner@example.test')
        self.customer=users.objects.create_user('customer','customer@example.test')
        self.other=users.objects.create_user('other','other@example.test')
        self.account,self.capture,self.ledger,self.binding=outcome_fixture(self.customer)
        self.client.force_login(self.customer)

    def apply(self):
        import_capture(self.account,self.capture)
        return attribute_product_capture(self.account,self.owner,self.capture,self.ledger,self.binding,b'f'*40)

    def test_changed_account_invalidates_staged_links_and_outcomes(self):
        from .models import DealAttribution
        import_capture(self.account, self.capture)
        TradingAccount.objects.filter(pk=self.account.pk).update(server='changed')
        with self.assertRaisesMessage(ValidationError, 'account changed'):
            attribute_product_capture(self.account,self.owner,self.capture,self.ledger,self.binding,b'f'*40)
        self.assertFalse(DealAttribution.objects.exists())
        self.assertFalse(AllocationOutcome.objects.exists())
        self.assertFalse(SignalOutcome.objects.exists())

    def test_refresh_large_history_batches_writes_while_lease_needs_account_lock(self):
        # Historical attempts do not require new deals in each overlapping capture.
        attempts = self.ledger['attempts']
        for n in range(164):
            for leg in (1, 2):
                attempt = copy.deepcopy(attempts[f'target-{leg}'])
                attempt.update(status='UNKNOWN', evidence={})
                attempt['request']['signal_key'] = f'historical-{n}'
                attempts[f'{n}-{leg}'] = attempt
        with CaptureQueriesContext(connection) as first:
            self.assertEqual(self.apply()['outcomes']['updated_allocations'], 330)
        self.assertLessEqual(sum('INSERT INTO "reporting_allocationoutcome"' in q['sql'] for q in first), 3)
        self.assertEqual(SignalOutcome.objects.count(), 165)
        ids = set(AllocationOutcome.objects.values_list('pk', flat=True))
        at = timezone.now() - timedelta(seconds=1)
        self.capture.update(collection_id=str(uuid.uuid4()), observed_at=at.isoformat(), window_end=at.isoformat())
        with CaptureQueriesContext(connection) as queries:
            result = self.apply()
        self.assertLess(len(queries), 36)
        self.assertEqual(result['outcomes'], {'updated_allocations':330, 'known_signals':165})
        self.assertEqual(set(AllocationOutcome.objects.filter(observed_at=at).values_list('pk', flat=True)), ids)
        self.assertEqual(SignalOutcome.objects.filter(observed_at=at).count(), 165)
        self.assertEqual(Decimal(SignalOutcome.objects.get(signal_key='channel-001').totals['USD']), 17)
        self.assertEqual(self.apply()['outcomes']['updated_allocations'], 0)

    def test_overlapping_capture_checks_all_deals_without_per_deal_queries(self):
        for n in range(1, 12):
            for original in self.capture['deals'][:4]:
                self.capture['deals'].append(dict(original, ticket=original['ticket'] + 100*n))
        with CaptureQueriesContext(connection) as first:
            self.assertEqual(self.apply()['unmatched_trade_rows'], 44)
        self.assertLess(len(first), 36)
        self.capture['collection_id'] = str(uuid.uuid4())
        with CaptureQueriesContext(connection) as queries:
            self.assertEqual(self.apply()['unmatched_trade_rows'], 44)
        self.assertLess(len(queries), 36)
        self.assertEqual(Deal.objects.count(), 48)
        self.capture['deals'][-1]['profit'] += 1
        with self.assertRaisesMessage(ValidationError, 'changed evidence'):
            attribute_product_capture(self.account,self.owner,self.capture,self.ledger,self.binding,b'f'*40)

    def test_small_group_projects_tp1_and_tp3_without_a_missing_middle_trade(self):
        for attempt in self.ledger['attempts'].values():
            attempt['request']['group_layout'] = {'allocations':[1,3]}
        self.ledger['attempts']['target-2']['request']['allocation'] = 3
        self.apply()
        summary = SignalOutcome.objects.get()
        self.assertEqual(summary.allocations, {'1':['CLOSED'], '3':['CLOSED']})
        self.assertEqual(summary.state, 'COMPLETED')

    def test_missing_third_allocation_cannot_finalize_the_signal(self):
        for attempt in self.ledger['attempts'].values():
            attempt['request']['group_layout'] = {'allocations':[1,2,3]}
        self.apply()
        self.assertEqual(SignalOutcome.objects.get().state, 'INCOMPLETE')

    def test_full_pair_costs_and_idempotent_import(self):
        self.assertEqual(self.apply()['outcomes']['updated_allocations'],2)
        self.assertEqual(self.apply()['outcomes']['updated_allocations'],0)
        self.assertEqual(Deal.objects.count(),4)
        self.assertEqual(list(AllocationOutcome.objects.values_list('net',flat=True)),[Decimal('8.5')]*2)
        summary=SignalOutcome.objects.get();self.assertEqual(summary.state,'COMPLETED');self.assertEqual(Decimal(summary.totals['USD']),17)

    def test_verified_partial_exit_is_open_until_all_volume_closes(self):
        closing=self.capture['deals'][1];closing['volume']=.01
        self.capture['positions']=[dict(ticket=901,identifier=101,symbol='XAUUSD',type=0,volume=.01,
            price_open=4000,price_current=4002,sl=3980,tp=4010,profit=2,swap=0,
            time_msc=self.capture['deals'][0]['time_msc'])]
        attempt=self.ledger['attempts']['target-1'];attempt['status']='FILLED';attempt['evidence']['status']='FILLED'
        self.apply();row=AllocationOutcome.objects.get(allocation=1)
        self.assertEqual(row.state,'OPEN');self.assertEqual(row.reason,'PARTIAL_EXIT_POSITION_OPEN')
        self.assertEqual(row.exit_volume,Decimal('.01'));self.assertIsNone(row.net)
        self.assertEqual(self.apply()['outcomes']['updated_allocations'],0)
        last=copy.deepcopy(closing);last.update(ticket=12,profit=3,time_msc=closing['time_msc']+1000)
        self.capture['deals'].append(last);self.capture['positions']=[]
        self.capture.update(collection_id=str(uuid.uuid4()),observed_at=timezone.now().isoformat())
        attempt['status']='CLOSED';attempt['evidence'].update(status='CLOSED',deal_tickets=[10,11,12],
            net_realized_usd='10.5',broker_amounts_signed=dict(profit='13',commission='-1.5',swap='-.5',fee='-.5'))
        self.apply();row.refresh_from_db()
        self.assertEqual(row.state,'CLOSED');self.assertEqual(row.net,Decimal('10.5'))

    def test_partial_history_without_matching_remainder_stays_incomplete(self):
        self.capture['deals'][1]['volume']=.01
        attempt=self.ledger['attempts']['target-1'];attempt['status']='FILLED';attempt['evidence']['status']='FILLED'
        self.capture['positions']=[dict(ticket=901,identifier=101,symbol='XAUUSD',type=0,volume=.02,
            price_open=4000,price_current=4002,sl=3980,tp=4010,profit=2,swap=0,
            time_msc=self.capture['deals'][0]['time_msc'])]
        self.apply();self.assertEqual(AllocationOutcome.objects.get(allocation=1).state,'INCOMPLETE')

    def test_tp1_closed_tp2_open_then_closed_and_older_capture(self):
        final=copy.deepcopy(self.capture);finalledger=copy.deepcopy(self.ledger)
        self.capture['deals']=[d for d in self.capture['deals'] if d['ticket']!=21]
        self.capture['positions']=[dict(ticket=999,identifier=102,symbol='XAUUSD',type=0,volume=.02,price_open=4000,
            price_current=4002,sl=3980,tp=4010,profit=4,swap=0,time_msc=self.capture['deals'][-1]['time_msc'])]
        attempt=self.ledger['attempts']['target-2'];attempt['status']='FILLED'
        attempt['evidence'].update(status='FILLED',deal_tickets=[20],net_realized_usd='-.5',broker_amounts_signed=dict(profit='0',commission='-.5',swap='0',fee='0'))
        self.apply();self.assertEqual(SignalOutcome.objects.get().state,'OPEN');self.assertEqual(SignalOutcome.objects.get().totals,{})
        old=copy.deepcopy(self.capture);oldledger=copy.deepcopy(self.ledger)
        final.update(collection_id=str(uuid.uuid4()),observed_at=(timezone.now()-timedelta(seconds=1)).isoformat())
        self.capture=final;self.ledger=finalledger;self.apply()
        self.assertEqual(SignalOutcome.objects.get().state,'COMPLETED')
        self.capture=old;self.ledger=oldledger;self.apply()
        self.assertEqual(SignalOutcome.objects.get().state,'COMPLETED')

    def test_missing_opening_deal_does_not_become_a_completed_trade(self):
        self.capture['deals']=[d for d in self.capture['deals'] if d['ticket']!=10]
        self.apply();row=AllocationOutcome.objects.get(allocation=1)
        self.assertEqual(row.state,'INCOMPLETE');self.assertIsNone(row.net)
        self.assertEqual(SignalOutcome.objects.get().totals,{})

    def native_open(self):
        self.capture['deals']=[d for d in self.capture['deals'] if d['entry']==0]
        for allocation in (1,2):
            self.capture['positions'].append(dict(ticket=900+allocation,identifier=100+allocation,
                symbol='XAUUSD',type=0,volume=.02,price_open=4000,price_current=4001,
                sl=3980,tp=4010,profit=2,swap=0,time_msc=self.capture['deals'][0]['time_msc']))
            attempt=self.ledger['attempts'][f'target-{allocation}'];attempt['status']='FILLED'
            attempt['request']['client_key']=f'key-{allocation}'
            proof=attempt['evidence'];proof.pop('history_verified')
            proof.update(status='FILLED',client_key=f'key-{allocation}',symbol='XAUUSD',side='BUY',
                volume='.02',history_lookup='POSITION',deal_tickets=[allocation*10],net_realized_usd='-.5',
                broker_amounts_signed=dict(profit='0',commission='-.5',swap='0',fee='0'))

    def test_actual_native_open_contract_is_attributed_and_shown_open(self):
        self.native_open();result=self.apply()
        self.assertEqual(result['new_bot_links'],2)
        self.assertEqual(list(AllocationOutcome.objects.values_list('state',flat=True)),['OPEN','OPEN'])
        self.assertEqual(SignalOutcome.objects.get().state,'OPEN')
        self.assertEqual(SignalOutcome.objects.get().totals,{})

    def test_native_open_still_requires_exact_identity_and_current_position(self):
        self.native_open();proof=self.ledger['attempts']['target-1']['evidence']
        original=copy.deepcopy(proof)
        for key,value in [('client_key','wrong'),('volume','.03'),('symbol','OTHER'),
                          ('history_lookup',None),('status','CLOSED'),('history_verified',False)]:
            with self.subTest(key=key):
                proof.clear();proof.update(original);proof[key]=value;self.apply()
                self.assertEqual(AllocationOutcome.objects.get(allocation=1).state,'INCOMPLETE')
        proof.clear();proof.update(original)
        self.capture['positions']=[];self.capture['collection_id']=str(uuid.uuid4());self.apply()
        self.assertEqual(AllocationOutcome.objects.get(allocation=1).state,'INCOMPLETE')

    def test_closed_native_shape_without_terminal_history_never_completes(self):
        self.native_open()
        attempt=self.ledger['attempts']['target-1'];attempt['status']='CLOSED';attempt['evidence']['status']='CLOSED'
        self.apply();self.assertEqual(AllocationOutcome.objects.get(allocation=1).state,'INCOMPLETE')

    def test_cost_mismatch_missing_and_uncertain_proofs_not_final(self):
        proof=self.ledger['attempts']['target-1']['evidence']
        for value in ('123',None,'NaN'):
            with self.subTest(value=value):
                proof['net_realized_usd']=value;self.apply()
                self.assertEqual(AllocationOutcome.objects.get(allocation=1).state,'INCOMPLETE')
        proof['net_realized_usd']='8.5';proof['history_verified']=False;self.apply()
        self.assertIsNone(AllocationOutcome.objects.get(allocation=1).net)

    def test_partial_exit_and_partial_entry_not_completed(self):
        for entry in (0,1):
            with self.subTest(entry=entry):
                self.capture['collection_id']=str(uuid.uuid4())
                # Separate transaction/database fixture for immutable broker rows.
                self.capture['deals'][entry]['volume']=.01
                if entry==0:
                    self.apply();self.assertEqual(AllocationOutcome.objects.get(allocation=1).state,'INCOMPLETE')
                else:
                    from .outcomes import projection
                    rows={d.source_id:d for d in Deal.objects.select_related('attribution')}
                    rows['mt5:10'].volume=Decimal('.02');rows['mt5:11'].volume=Decimal('.01')
                    self.assertEqual(projection(self.ledger['attempts']['target-1'],self.capture,rows)['state'],'INCOMPLETE')

    def test_split_exit_with_all_costs_can_complete(self):
        exitrow=self.capture['deals'][1];exitrow['volume']=.01;exitrow['profit']=5
        extra=copy.deepcopy(exitrow);extra.update(ticket=12,profit=5,commission=0,swap=0,fee=0)
        self.capture['deals'].append(extra);self.ledger['attempts']['target-1']['evidence']['deal_tickets'].append(12)
        self.apply();self.assertEqual(AllocationOutcome.objects.get(allocation=1).state,'CLOSED')

    def test_missing_target_keeps_signal_incomplete(self):
        del self.ledger['attempts']['target-2'];self.apply()
        self.assertEqual(SignalOutcome.objects.get().state,'INCOMPLETE')

    def test_confirmed_canceled_pending_target_and_closed_target(self):
        attempt=self.ledger['attempts']['target-2'];attempt.update(status='CANCELED',order_ticket=999)
        attempt['evidence']=dict(status='CANCELED',history_verified=True,net_realized_usd='0',broker_amounts_signed=dict.fromkeys(('profit','commission','swap','fee'),'0'))
        self.capture['deals']=self.capture['deals'][:2];self.apply()
        self.assertEqual(AllocationOutcome.objects.get(allocation=2).state,'NO_TRADE')
        self.assertEqual(Decimal(SignalOutcome.objects.get().totals['USD']),Decimal('8.5'))
        attempt['evidence']['history_verified']=False;self.apply()
        self.assertEqual(SignalOutcome.objects.get().state,'INCOMPLETE')

    def test_real_and_demo_share_report_path_without_execution(self):
        self.account.environment='live';self.account.save();self.capture['account']['environment']='live'
        self.apply();self.assertEqual(SignalOutcome.objects.get().state,'COMPLETED')

    def test_wrong_identity_and_duplicate_ticket_roll_back(self):
        self.ledger['attempts']['target-2']['evidence']['deal_tickets']=[10,11]
        with self.assertRaises(ValidationError):self.apply()
        self.assertFalse(AllocationOutcome.objects.exists())

    def test_account_and_customer_isolation_for_api_export_and_html(self):
        self.apply()
        for endpoint in ('/api/v1/outcomes/','/api/v1/outcomes/export/','/trades/'):
            with self.subTest(endpoint=endpoint):
                self.assertEqual(self.client.get(endpoint,{'view':'signals'}).status_code,200)
                self.client.force_login(self.other)
                self.assertEqual(self.client.get(endpoint,{'view':'signals','account':str(self.account.pk)}).status_code,404)
                self.client.force_login(self.customer)
        self.client.force_login(self.owner)
        self.assertNotContains(self.client.get('/trades/?view=signals'),'channel-001')
        self.assertContains(self.client.get('/trades/?view=signals&scope=fleet'),'channel-001')

    def test_date_window_uses_exit_and_includes_earlier_entry_cost(self):
        self.capture['deals'][0]['time_msc']-=24*60*60*1000
        self.apply();day=AllocationOutcome.objects.get(allocation=1).closed_at.date()
        data=self.client.get('/api/v1/outcomes/',{'start':str(day),'end':str(day+timedelta(days=1))}).json()
        self.assertEqual(data['paging']['count'],2);self.assertEqual(Decimal(data['rows'][0]['net']),Decimal('8.5'))

    def test_csv_escaping_and_invalid_filters(self):
        self.ledger['attempts']['target-1']['request']['signal_key']='=unsafe';self.apply()
        response=self.client.get('/api/v1/outcomes/export/')
        self.assertIn("'=unsafe",response.content.decode());self.assertIn('collected_until_utc',response.content.decode())
        for query in ({'view':'bad'},{'state':'fake'},{'sort':'secret'},{'page_size':1000},{'start':'bad'}):
            with self.subTest(query=query):self.assertEqual(self.client.get('/api/v1/outcomes/',query).status_code,400)

    def test_same_broker_tickets_on_other_accounts_do_not_link(self):
        self.apply()
        other=TradingAccount.objects.create(owner=self.other,label='Another',broker='Other',server='Another',masked_login='***')
        from .services import record_deal
        from .tests import deal
        record_deal(other,deal(source_id='mt5:10'))
        self.assertFalse(AllocationOutcome.objects.filter(account=other).exists())

    def test_position_still_present_prevents_closed_claim(self):
        self.capture['positions']=[dict(ticket=999,identifier=101,symbol='XAUUSD',type=0,volume=.02,price_open=4000,
            price_current=4002,sl=3980,tp=4010,profit=4,swap=0,time_msc=self.capture['deals'][0]['time_msc'])]
        self.apply();self.assertEqual(AllocationOutcome.objects.get(allocation=1).state,'INCOMPLETE')

    def test_historical_entry_can_be_loaded_from_prior_capture_page(self):
        opening=copy.deepcopy(self.capture)
        opening['deals']=[d for d in opening['deals'] if d['entry']==0]
        import_capture(self.account,opening)
        attribute_product_capture(self.account,self.owner,opening,self.ledger,self.binding,b'f'*40)
        self.assertEqual(SignalOutcome.objects.get().state,'INCOMPLETE')
        self.capture['collection_id']=str(uuid.uuid4())
        self.capture['deals']=[d for d in self.capture['deals'] if d['entry']==1]
        self.apply()
        self.assertEqual(SignalOutcome.objects.get().state,'COMPLETED')
        self.assertEqual(Decimal(SignalOutcome.objects.get().totals['USD']),17)

    def test_account_removal_also_removes_only_its_outcomes(self):
        self.apply()
        from trading.account_removal import remove
        remove(self.customer,self.account.pk,self.account.label)
        self.assertFalse(AllocationOutcome.objects.exists());self.assertFalse(SignalOutcome.objects.exists())

    def test_mixed_currencies_in_same_signal_do_not_get_added_together(self):
        self.apply()
        # A reporting projection must still preserve currencies if a broker's
        # accounting currency changes across distinct positions.
        row=AllocationOutcome.objects.get(allocation=2);row.currency='EUR';row.save()
        from .outcomes import project_verified_ledger
        newer=copy.deepcopy(self.capture);newer['observed_at']=(timezone.now()-timedelta(seconds=1)).isoformat()
        row.observed_at=timezone.now();row.save()
        project_verified_ledger(self.account,newer,self.ledger,'b'*64)
        totals=SignalOutcome.objects.get().totals
        self.assertEqual(set(totals),{'USD','EUR'});self.assertEqual(Decimal(totals['EUR']),Decimal('8.5'))


@override_settings(ACCOUNT_FINGERPRINT_KEY='f'*40,REQUIRE_ROOT_MFA=False,REQUIRE_VERIFIED_EMAIL=False)
class UnsentTargetOutcomeTests(TestCase):
    def setUp(self):
        from .attribution import engine_binding
        self.owner=get_user_model().objects.create_superuser('partialowner','partial@example.test')
        self.account,self.capture,self.ledger,self.binding=outcome_fixture(self.owner)
        self.ledger['epoch']='fixture-epoch'
        self.ledger['attempts'].pop('target-2')
        self.capture['deals']=self.capture['deals'][:2]
        request=self.ledger['attempts']['target-1']['request']
        self.engine=dict(version=1,account_key=engine_binding(self.ledger),
            settings_digest=self.ledger['settings_digest'],signals={'channel-001':dict(state='SETTLED',
                completion='PARTIAL_PAIR_CLOSED',unsent_allocations=[2],legs=[dict(request=copy.deepcopy(request),status='CLOSED')])})
        import_capture(self.account,self.capture)

    def apply(self):
        return attribute_product_capture(self.account,self.owner,self.capture,self.ledger,self.binding,b'f'*40,engine=self.engine)

    def test_bound_explicit_unsent_target_is_partial_not_complete_or_missing(self):
        self.apply();row=SignalOutcome.objects.get()
        self.assertEqual(row.state,'PARTIAL');self.assertEqual(row.allocations,{'1':['CLOSED'],'2':['NOT_SENT']})
        self.assertEqual(Decimal(row.totals['USD']),Decimal('8.5'))
        self.assertEqual(AllocationOutcome.objects.count(),1)  # No invented trade.
        self.client.force_login(self.owner)
        # Query path is verified by the existing report view tests; directly test
        # the public wording independently of route aliases.
        from .outcome_views import row_data
        self.assertIn('not sent',row_data(row)['explanation'])

    def test_missing_marker_or_conflicting_request_remains_incomplete(self):
        record=self.engine['signals']['channel-001'];record.pop('unsent_allocations');self.apply()
        self.assertEqual(SignalOutcome.objects.get().state,'INCOMPLETE')
        record['unsent_allocations']=[2];record['legs'][0]['request']['volume']='.05';self.apply()
        self.assertEqual(SignalOutcome.objects.get().state,'INCOMPLETE')

    def test_conflicting_engine_layout_cannot_hide_a_missing_third_leg(self):
        record = self.engine['signals']['channel-001']
        record['allocations'] = [1, 2]
        self.ledger['attempts']['target-1']['request']['group_layout'] = {'allocations':[1, 2, 3]}
        with self.assertRaises(ValidationError):
            self.apply()
        self.assertFalse(SignalOutcome.objects.exists())

    def test_wrong_account_epoch_rejected_without_projecting(self):
        self.engine['account_key']='wrong'
        with self.assertRaises(ValidationError):self.apply()
        self.assertFalse(SignalOutcome.objects.exists())

    def test_unrelated_ledger_does_not_downgrade_verified_partial(self):
        self.apply()
        other=copy.deepcopy(self.ledger);other['attempts']={}
        attribute_product_capture(self.account,self.owner,self.capture,other,self.binding,b'f'*40)
        self.assertEqual(SignalOutcome.objects.get().state,'PARTIAL')

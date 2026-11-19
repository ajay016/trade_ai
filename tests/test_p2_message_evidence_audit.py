from dataclasses import asdict
from datetime import datetime,UTC,timedelta
from unittest import TestCase
import json

from trading_app.p2.signals.synthetic import observation
from trading_app.p2.schemas import CaptureMode
from trading_app.p2.signals.evidence_audit import build,render
from trading_app.p2.shadow.inputs import fingerprint


class EvidenceAuditTests(TestCase):
    def row(self,mid,text,*,live=True,reply=None):
        at=datetime(2026,10,20,12,tzinfo=UTC)+timedelta(seconds=mid)
        e=observation(message_id=mid,text=text,published_at=at,observed_at=at+timedelta(seconds=1),reply_to_message_id=reply,
                      capture_mode=CaptureMode.LIVE if live else CaptureMode.BACKFILL,
                      delivery_context='TIMELINESS_UNVERIFIED' if live else 'HISTORY_RETRIEVAL')
        obs=json.loads(json.dumps(asdict(e),default=str))
        key=f'{e.transport}:{e.chat_id}:{mid}'
        return dict(key=key,revision=fingerprint(obs),provider_id='fxtradingvision_vip',observation=obs)

    def audit(self,rows,native=None,management=None,provisional=None):
        return build({r['revision']:r for r in rows},native or {},management or {},provisional or {},['2026-10-20'])

    def test_partial_amendment_timing_attaches_only_to_the_exact_native_target(self):
        row = self.row(1, 'SELL GOLD @ 3000\nTP1: 2995\nTP2: 2990\nSL: 3020')
        legs = [dict(operation=dict(action='AMEND_PROTECTION', allocation=i), key=str(i), client_key='leg'+str(i))
                for i in (1, 2)]
        detail = dict(revision=row['revision'], operations=legs, at='2026-10-20T12:00:04+00:00',
            deadline='2026-10-20T12:00:12+00:00', outcomes={'1':'CONFIRMED','2':'P2_MANAGEMENT_EXPIRED'})
        action = dict(operation=legs[0]['operation'], client_key='leg1', status='CONFIRMED', send_count=1,
                      confirmed_at='2026-10-20T12:00:11.250+00:00')
        def audit():
            return self.audit([row], management={'actions':{'1':action}}, provisional={'details':{row['key']:detail}})
        report = audit()
        first, second = report['messages'][0]['detail_timing']
        self.assertEqual((first['receipt_to_prepared_ms'], first['confirmation_to_deadline_ms']), (2000, 750))
        self.assertEqual(first['native_send_count'], 1)
        self.assertIsNone(second['native_send_count'])
        self.assertEqual(second['outcome'], 'P2_MANAGEMENT_EXPIRED')
        self.assertIn('confirmation_to_deadline_ms', render(report))
        action['client_key']='another leg'
        self.assertIsNone(audit()['messages'][0]['detail_timing'][0]['confirmation_to_deadline_ms'])
        detail['revision']='different revision'
        self.assertEqual(audit()['messages'][0]['detail_timing'], [])

    def test_history_only_and_live_missing_evidence_are_distinct(self):
        r=self.audit([self.row(1,'OPEN GOLD SELLS',live=False),self.row(2,'OPEN GOLD BUYS')])
        self.assertEqual([m['verdict'] for m in r['messages']],['NO_LIVE_RECEIPT_IN_RETAINED_JOURNAL','NO_CONFIRMED_ACTION_EVIDENCE'])
        self.assertEqual(r['days'][0]['allocations_filled'],0)

    def test_received_while_session_declined_is_evidence_of_a_known_skip(self):
        row=self.row(1,'OPEN GOLD SELLS')
        row['demo_decision']={'outcome':'SESSION_NOT_ACCEPTING_ORDERS'}
        result=self.audit([row])
        self.assertEqual(result['messages'][0]['verdict'],'RECEIVED_WHILE_SESSION_NOT_ACCEPTING')
        self.assertEqual(result['days'][0]['allocations_filled'],0)

    def test_claim_is_not_action_and_size_cannot_be_a_trade(self):
        r=self.audit([self.row(1,'TP1 hit'),self.row(2,'DOUBLE LOTSIZE'),self.row(3,'Move SL to entry')])
        self.assertEqual([m['actionable'] for m in r['messages']],[False,False,True])

    def test_keeps_every_revision_without_double_counting_messages(self):
        a=self.row(1,'OPEN GOLD SELLS');b=self.row(1,'OPEN GOLD SELLS\nDOUBLE LOTSIZE')
        r=self.audit([a,b]);self.assertEqual((r['days'][0]['messages'],r['days'][0]['revisions']),(1,2))
        self.assertEqual(len(r['messages'][0]['revisions']),2)

    def test_native_fill_and_explicit_reply_links_not_latest_guess(self):
        a=self.row(1,'OPEN GOLD SELLS');b=self.row(2,'Close TP1 here',reply=1);c=self.row(3,'Close TP1 here',reply=999)
        req=dict(signal_key=fingerprint(a['key']),allocation=1,side='SELL',volume='.02',sl='3020',tp='2995')
        native=dict(attempts={'client':dict(request=req,status='CLOSED',evidence=dict(history_verified=True,fill=dict(at='2026-10-20T12:00:02+00:00')))})
        r=self.audit([a,b,c],native)
        self.assertEqual(r['days'][0]['allocations_filled'],1)
        self.assertEqual(r['days'][0]['groups_filled'],1)
        self.assertTrue(r['messages'][1]['explicit_reply_native_evidence'])
        self.assertFalse(r['messages'][2]['explicit_reply_native_evidence'])

    def test_html_escapes_channel_content(self):
        page=render(self.audit([self.row(1,'<script>alert(1)</script>')]))
        self.assertNotIn('<script>alert(1)</script>',page)
        self.assertIn('&lt;script&gt;',page)
        self.assertIn('does not establish which code version',page)
        self.assertNotIn('not deployed to the running process',page)

    def test_detail_alias_does_not_hide_blocked_or_missing_allocation_outcomes(self):
        row=self.row(1,'SELL GOLD @ 3000\nTP1: 2995\nTP2: 2990\nSL: 3020')
        for status,outcomes in [('PARTIAL_OR_BLOCKED',{}),('PREPARED',{}),
                                ('UPDATED',{'one':'CONFIRMED'}),
                                ('UPDATED',{'one':'CONFIRMED','two':'SUPERSEDED_CLOSED'})]:
            with self.subTest(status=status,outcomes=outcomes):
                detail=dict(status=status,operations=[{'key':'one'},{'key':'two'}],outcomes=outcomes)
                result=self.audit([row],provisional={'details':{row['key']:detail}})
                self.assertEqual(result['messages'][0]['verdict'],'DETAIL_LINKED_UPDATES_UNCONFIRMED')
        detail=dict(status='UPDATED',operations=[{'key':'one'},{'key':'two'}],
                    outcomes={'one':'CONFIRMED','two':'ALREADY_PROTECTED'})
        result=self.audit([row],provisional={'details':{row['key']:detail}})
        self.assertEqual(result['messages'][0]['verdict'],'DETAIL_UPDATES_CONFIRMED')

    def test_offset_publication_and_fill_use_the_same_utc_day(self):
        row=self.row(1,'OPEN GOLD SELLS')
        row['observation']['published_at']='2026-10-21T01:00:00+06:00'
        row['observation']['observed_at']='2026-10-21T01:00:01+06:00'
        req=dict(signal_key=fingerprint(row['key']),allocation=1,side='SELL',volume='.02',sl='3020',tp='2995')
        native=dict(attempts={'client':dict(request=req,status='CLOSED',evidence=dict(fill=dict(at='2026-10-21T01:00:02+06:00')))})
        result=self.audit([row],native)
        self.assertEqual(result['messages'][0]['date'],'2026-10-20')
        self.assertEqual(result['days'][0]['messages'],1)
        self.assertEqual(result['days'][0]['allocations_filled'],1)
        self.assertEqual(result['days'][0]['groups_filled'],1)
        self.assertIn('<td>2026-10-20T19:00:00+00:00</td>',render(result))

    def closed_detail_fixture(self):
        source=self.row(1,'OPEN GOLD SELLS')
        details=self.row(10,'SELL GOLD @ 3000\nTP1: 2995\nTP2: 2990\nSL: 3020')
        signal=fingerprint(source['key'])
        native={'attempts':{}}
        for leg in (1,2):
            native['attempts'][str(leg)]=dict(status='CLOSED',request=dict(signal_key=signal,
                allocation=leg,side='SELL',volume='.02',sl='3020',tp='2995'),evidence=dict(
                    status='CLOSED',history_verified=True,position_id=100+leg,
                    fill=dict(at='2026-10-20T12:00:02+00:00',volume='.02'),
                    close=dict(at='2026-10-20T18:00:09+06:00',volume='.02')))
        provisional={'details':{details['key']:dict(status='NO_OPEN_ALLOCATIONS',target_key=signal,
            target_message_id=1,operations=[],outcomes={})}}
        return source,details,native,provisional

    def test_closed_targets_before_publication_are_explained_not_claimed_amended(self):
        source,details,native,provisional=self.closed_detail_fixture()
        report=self.audit([source,details],native,provisional=provisional)
        row=report['messages'][1]
        self.assertEqual(row['verdict'],'DETAIL_TARGETS_ALREADY_CLOSED')
        self.assertEqual(len(row['detail_closed_targets']),2)
        self.assertIn('before this message was published',row['explanations'][-1])
        self.assertEqual(report['days'][0]['allocations_filled'],2)
        self.assertIn('detail_closed_targets',render(report))

    def test_closed_detail_verdict_requires_both_exact_verified_targets(self):
        changes=[
            lambda n,d:n['attempts'].pop('2'),
            lambda n,d:n['attempts']['2'].update(status='OPEN'),
            lambda n,d:n['attempts']['2']['evidence'].update(history_verified=False),
            lambda n,d:n['attempts']['2']['evidence'].update(status='OPEN'),
            lambda n,d:n['attempts']['2']['evidence']['close'].update(at='2026-10-20T12:00:11+00:00'),
            lambda n,d:n['attempts']['2']['evidence']['close'].update(volume='.01'),
            lambda n,d:n['attempts']['2']['evidence']['fill'].update(volume='NaN'),
            lambda n,d:n['attempts']['2']['evidence']['fill'].update(at='2026-10-20T12:00:10+00:00'),
            lambda n,d:n['attempts']['2']['evidence']['close'].update(at='bad'),
            lambda n,d:n['attempts']['2']['evidence'].update(position_id=101),
            lambda n,d:n['attempts']['2']['evidence'].update(position_id='00101'),
            lambda n,d:n['attempts']['2']['request'].update(allocation=1),
            lambda n,d:n['attempts']['1']['request'].update(allocation=True),
            lambda n,d:d.update(target_key='different-account-or-source'),
            lambda n,d:d.update(target_message_id=999),
        ]
        for change in changes:
            with self.subTest(case=changes.index(change)):
                source,details,native,provisional=self.closed_detail_fixture()
                change(native,provisional['details'][details['key']])
                result=self.audit([source,details],native,provisional=provisional)
                row=result['messages'][1]
                self.assertEqual(row['verdict'],'DETAIL_LINKED_UPDATES_UNCONFIRMED')
                self.assertEqual(row.get('detail_closed_targets',[]),[])

    def test_revisions_order_by_instant_not_offset_text(self):
        a=self.row(1,'OPEN GOLD SELLS');b=self.row(1,'OPEN GOLD SELLS NOW')
        a['observation']['observed_at']='2026-10-20T14:00:01+06:00'
        b['observation']['observed_at']='2026-10-20T09:00:00+00:00'
        result=self.audit([b,a])
        self.assertEqual(result['messages'][0]['revisions'][0]['revision'],a['revision'])

    def test_known_wrapped_rejections_are_not_missing_evidence(self):
        for code in ('PROVISIONAL_P2_DEMO_STALE_SIGNAL','CONTEXT_ENTRY_P2_DEMO_ENTRY_DISTANCE',
                     'CORRECTED_ENTRY_P2_DEMO_STALE_QUOTE','EDIT_PREDATES_SESSION'):
            with self.subTest(code=code):
                row=self.row(1,'OPEN GOLD SELLS');row['demo_decision']={'outcome':code}
                self.assertEqual(self.audit([row])['messages'][0]['verdict'],'RECEIVED_BLOCKED_SEE_REASON')
        row=self.row(1,'OPEN GOLD SELLS');row['demo_decision']={'outcome':'NO_DECISION_RECORDED'}
        self.assertEqual(self.audit([row])['messages'][0]['verdict'],'NO_CONFIRMED_ACTION_EVIDENCE')

    def test_publisher_account_delivery_is_not_a_fill_or_another_accounts_decision(self):
        from trading_app.p2.signals.evidence_audit import build_account
        from trading_app.p2.storage.journal import Journal
        from trading_app.p2.schemas import MessageEventKind
        from dataclasses import replace
        e=observation(message_id=1,text='OPEN GOLD SELLS',published_at=datetime(2026,10,20,12,tzinfo=UTC),
                      observed_at=datetime(2026,10,20,12,0,1,tzinfo=UTC),capture_mode=CaptureMode.LIVE)
        payload=dict(message_id=1,text=e.text,kind='new',published_at=e.published_at.isoformat(),
            observed_at=e.observed_at.isoformat(),edited_at=None,reply_to=None,reply_to_chat_id=None,capture_mode='LIVE_CAPTURE')
        receipts=[dict(id=1,chat_id=e.chat_id,provider='fxtradingvision_vip',payload=payload,received_at=e.observed_at.isoformat())]
        revision=Journal.revision(e)[1]
        deliveries=[dict(receipt_id=1,account_id='other',state='done',decision=dict(revision=revision,outcome='P2_DEMO_STALE_SIGNAL'))]
        report=build_account({}, {}, {}, {}, ['2026-10-20'],account_id='mine',receipts=receipts,deliveries=deliveries)
        m=report['messages'][0]
        self.assertEqual(m['verdict'],'NO_ACCOUNT_DELIVERY_IN_RETAINED_EVIDENCE')
        self.assertFalse(m['account_journal_receipt']);self.assertEqual(m['outcomes'],[])
        deliveries[0]['account_id']='mine'
        report=build_account({}, {}, {}, {}, ['2026-10-20'],account_id='mine',receipts=receipts,deliveries=deliveries)
        self.assertEqual(report['messages'][0]['verdict'],'RECEIVED_BLOCKED_SEE_REASON')
        self.assertEqual(report['days'][0]['allocations_filled'],0)
        deliveries[0]['decision']['revision']='different-edit'
        report=build_account({}, {}, {}, {}, ['2026-10-20'],account_id='mine',receipts=receipts,deliveries=deliveries)
        self.assertEqual(report['messages'][0]['verdict'],'ACCOUNT_DELIVERY_WITHOUT_JOURNAL_EVIDENCE')

    def test_source_deletion_is_visible_without_inventing_execution(self):
        from trading_app.p2.signals.evidence_audit import build_account
        receipts=[]
        for number,kind,text in ((1,'new','OPEN GOLD SELLS'),(2,'delete',None)):
            receipts.append(dict(id=number,chat_id=123,provider='fxtradingvision_vip',received_at='2026-10-20T12:00:01+00:00',
                payload=dict(message_id=1,kind=kind,text=text,published_at='2026-10-20T12:00:00+00:00',
                    observed_at=f'2026-10-20T12:00:0{number}+00:00',capture_mode='LIVE_CAPTURE')))
        report=build_account({}, {}, {}, {}, ['2026-10-20'],account_id='mine',receipts=receipts,deliveries=[])
        self.assertTrue(report['messages'][0]['source_deleted'])
        self.assertEqual(report['days'][0]['allocations_filled'],0)
        self.assertEqual(report['messages'][0]['verdict'],'NO_ACCOUNT_DELIVERY_IN_RETAINED_EVIDENCE')

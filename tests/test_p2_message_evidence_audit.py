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

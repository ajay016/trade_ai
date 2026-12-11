import asyncio
from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest

from trading_app.p2.demo.account_publisher import audit_reconnect, reconnect_checkpoints
from trading_app.p2.signals.fallback import agreed_intent, observation, reviewed_action
from trading_app.p2.signals.workflow import understand


def event(text):
    now = '2026-12-11T12:44:00+00:00'
    return observation(dict(kind='new', capture_mode='LIVE_CAPTURE', message_id=12, text=text,
                            published_at=now, observed_at=now, reply_to=None, reply_to_chat_id=None), -123)


class DecemberManagement(unittest.TestCase):
    def test_reviewed_calls(self):
        cases = [
            ('MOVE ALL GOLD ATOPLOSSES TO 3702', ['AMEND_SL'], '3702'),
            ('MOVE ALL GOLD ATOPLOSSES TO 3695\n\nWe gonna open extra gold buys soon, be ready.!\n\nWe going for the jackpot.', ['AMEND_SL'], '3695'),
            ('Nice.\nThat’s another opportunity. Wait for my sign.\nMove all gold stoplosses to 3695.', ['AMEND_SL'], '3695'),
            ('Move gold stoplosses one more time to 3806.\n&\nopen extra gold sells here at 3790.', ['AMEND_SL','ADD'], '3806'),
            ('Move all gold stoplosses to 3797.\nOpen the gold sell limit with double lotsize.\n3783-3784 area is a perfect sell area.', ['AMEND_SL','SIZE'], '3797'),
            ('Come in…\nAnyone with balls?\nOpening extra gold buys here.', ['ADD'], None),
            ('Opening one extra gold buy here at 3710.\nLET’S GO UP NOW.', ['ADD'], '3710'),
            ('Nice.\nExtra buy of 3710 is running + 110 pips profit.\nTake profits on that one here.', ['CLOSE'], '3710'),
            ('CLOSE ALL GOLD SELLS HERE! WITH SMALL LOSS!', ['CLOSE'], None),
            ('IF A TP HITS\nMOVE YOUR SL BACK TO ENTRY DIRECTLY!', ['MOVE_SL_TO_ENTRY'], None)]
        for text, expected, price in cases:
            with self.subTest(text=text):
                operations = understand(event(text), 'fxtradingvision').operations
                self.assertEqual([op.action for op in operations], expected)
                self.assertEqual(operations[0].price, price)
        self.assertEqual(operations[0].condition, 'BROKER_TP_HIT')

    def test_model_basket_scope_requires_explicit_evidence(self):
        text = 'Adjust all our gold stops to 3695'
        proposal = dict(action='move_sl', side='unspecified', scope='all_gold', allocation='all_open',
                        price='3695', condition=None, evidence=text)
        self.assertEqual(agreed_intent(text, dict(outcome='proposal', actions=[proposal])).operations[0].scope, 'BASKET')
        for key,value in [('price','3696'), ('scope','trade_group'), ('side','buy')]:
            self.assertIsNone(agreed_intent(text, dict(outcome='proposal', actions=[dict(proposal, **{key:value})])))
        for prefix in ('Never ', 'If a TP hits, ', 'Yesterday we said '):
            self.assertIsNone(reviewed_action(prefix + text))
            self.assertFalse(understand(event(prefix+'MOVE ALL GOLD ATOPLOSSES TO 3695'),'fxtradingvision').operations)

    def test_conditional_stop_needs_verified_tp_on_the_same_group(self):
        from trading_app.p2.demo.workflow_execution import group_tp_hit
        leg = {'signal_key':'group', 'allocation':2}
        other = {'signal_key':'other', 'allocation':1}
        status = {'status':'CLOSED','history_verified':True,'closed_by_tp':False}
        broker = SimpleNamespace(read=lambda:{'attempts':{'a':{'request':leg},'b':{'request':other}}},
                                 evidence=lambda row: status if row == leg else dict(status,closed_by_tp=True))
        self.assertFalse(group_tp_hit(broker, leg))
        status['closed_by_tp'] = True
        self.assertTrue(group_tp_hit(broker, leg))

    def test_reply_to_confirmed_details_uses_exact_owned_deleted_group(self):
        from trading_app.p2.demo.workflow_execution import qualify_deleted
        nodes = {'22':{'confirmed_detail_target':'21'}}
        w = SimpleNamespace(chat_id=-123,state={'nodes':nodes})
        snapshot = {'allocations':[{'idea_id':'21','deleted_source':True,'source_key':'telegram-mtproto:-123:21','side':'SELL'}]}
        row = {'observation':{'reply_to_message_id':22}}
        for expected, node in [(True,dict(nodes['22'])), (False,{'targets':['21']}), (False,{'confirmed_detail_target':'21','invalidated':True})]:
            nodes['22'] = node
            link = {'operation':{'action':'MOVE_SL_TO_ENTRY','scope':'CONTEXT'},'targets':[]}
            qualify_deleted(w,{'links':[link]},snapshot,row)
            self.assertEqual(link['targets'], ['21'] if expected else [])

    def test_interrupted_audit_survives_newer_live_receipts(self):
        import json
        from trading_app.p2.telegram_gateway.recorder_source import SourceError
        class Source:
            live_since = datetime(2026,12,11,13,tzinfo=UTC)
            async def history(self, chat, before, limit):
                if self.fail:
                    raise SourceError('OFFLINE')
                return SimpleNamespace(events=[event('Close now')], next_before=12, exhausted=True)
        source = Source()
        with TemporaryDirectory() as folder:
            outbox = SimpleNamespace(path=Path(folder)/'live.json', routes={-123:1},
                read=lambda:{'publish_timings':[{'stream':1,'message_id':11},{'stream':2,'message_id':33}]})
            self.assertEqual(reconnect_checkpoints(outbox),{'1':11,'2':33})
            source.fail = True
            asyncio.run(audit_reconnect(source,outbox,{'1':11}))
            cursor = Path(folder)/'receipt_review/stream-1/recovery.json'
            self.assertEqual(json.loads(cursor.read_text())['state'],'pending')
            source.fail = False
            asyncio.run(audit_reconnect(source,outbox,{'1':20}))
            self.assertEqual(json.loads(cursor.read_text())['state'],'complete')
            self.assertTrue((cursor.parent/'12.json').exists())

    def test_reconnect_archives_past_posts_outside_the_live_queue(self):
        class Source:
            live_since = datetime(2026,12,11,13,tzinfo=UTC)
            async def history(self, chat, before, limit):
                return SimpleNamespace(events=[event('Close all gold sells')], next_before=12, exhausted=True)
        with TemporaryDirectory() as folder:
            outbox = SimpleNamespace(path=Path(folder)/'live.json', routes={-123:1})
            asyncio.run(audit_reconnect(Source(),outbox,{'1':11}))
            self.assertFalse(outbox.path.exists())
            self.assertIn('HISTORICAL_BACKFILL',(Path(folder)/'receipt_review/stream-1/12.json').read_text())

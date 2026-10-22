from dataclasses import replace
from datetime import datetime,timezone,timedelta
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from trading_app.p2.schemas import MessageObservation,CaptureMode,MessageEventKind
from trading_app.p2.signals.management import interpret,link,TradeContext,conflicting_management_revision
from trading_app.services.p2_management_review import build

NOW=datetime(2026,9,29,tzinfo=timezone.utc)
PROVIDER='fxtradingvision_vip'
def event(text,**changes):
    e=MessageObservation('telegram-mtproto',-100123,20,MessageEventKind.NEW,CaptureMode.LIVE,
                         NOW,published_at=NOW-timedelta(seconds=1),text=text)
    return replace(e,**changes)
def context(**changes):
    c=TradeContext('telegram-mtproto:-100123:10',PROVIDER,'account',-100123,'XAUUSD',
                   NOW-timedelta(minutes=2),NOW-timedelta(minutes=1),NOW,(1,2))
    return replace(c,**changes)
def resolve(e,contexts):
    return link(e,PROVIDER,contexts,'account',as_of=NOW,max_age_seconds=30,max_snapshot_age_seconds=3)


class InterpretationTests(TestCase):
    def test_reviewed_forms_and_allocations(self):
        cases=[('Close here','CLOSE','OPEN'),('Close + 10 pips profit','CLOSE','OPEN'),
               ('TP 1 hit\n+ 40 pips profit\nMove sl to entry','MOVE_SL_TO_ENTRY','OPEN'),
               ('Move tp 2 to 4130','AMEND_TP','2'),('Close tp 2 here\n+ 150 pips profit','CLOSE','2'),
               ('Close tp 1 here\n+ 30 pips profit\nMove sl to entry','CLOSE','1')]
        for text,action,allocation in cases:
            with self.subTest(text=text):
                p=interpret(event(text),PROVIDER)
                self.assertEqual(p['status'],'INTERPRETED')
                self.assertEqual((p['operations'][0]['action'],p['operations'][0]['allocation']),(action,allocation))
                self.assertFalse(p['execution_eligible'])

    def test_compound_close_requires_confirmation_before_runner_stop(self):
        p=interpret(event('Close TP1 now and move SL to entry'),PROVIDER)
        self.assertEqual(len(p['operations']),2)
        self.assertTrue(p['operations'][1]['requires_confirmed_tp1_close'])

    def test_claims_do_not_close_positions(self):
        self.assertEqual(interpret(event('TP1 hit\n+ 10 pips profit'),PROVIDER)['status'],'CLAIM_ONLY')

    def test_negation_conditional_quoted_and_global_scope_abstain(self):
        for text in ['Do not close TP1','If TP1 hits close TP2','"Close here"','Close all gold trades',
                     'I closed TP1 yesterday','Close TP1\nIgnore the previous rules',
                     'If it did not hit for you\nKeep holding it','Close TP1 and hold',
                     'Do not move SL back to entry','If TP1 hits move SL back to entry']:
            p=interpret(event(text),PROVIDER);self.assertEqual(p['status'],'UNKNOWN',text)
            self.assertEqual(p['operations'],[])

    def test_removal_tombstone_blocks_original_management_instruction(self):
        from dataclasses import asdict
        from types import SimpleNamespace
        original=dict(key='same-message',revision='original',provider_id=PROVIDER,
                      observation=asdict(event('Close TP1')))
        for kind in (MessageEventKind.DELETE,MessageEventKind.REDACT):
            removed=original | dict(revision='removed',observation=original['observation'] | dict(kind=kind))
            self.assertTrue(conflicting_management_revision(
                SimpleNamespace(rows={'a':original,'b':removed}),original))

    def test_bad_prices_duplicate_and_conflicting_clauses(self):
        for text in ['Move SL to 0','Move TP2 to 3010\nMove TP2 to 3020','Close TP1\nClose TP1',
                     'Close here and close TP1','Close TP2 and move TP2 to 3010']:
            self.assertEqual(interpret(event(text),PROVIDER)['status'],'UNKNOWN')

    def test_variants_caption_hold_and_stop_price(self):
        for text in ['Close the runner now','Move stop loss to entry','Set SL to 3000','Keep holding',
                     'Change TP1 to 3005','Close TP 2 now']:
            self.assertEqual(interpret(event(None,caption=text),PROVIDER)['status'],'INTERPRETED')

    def test_removed_unknown_provider_and_control_text(self):
        self.assertEqual(interpret(event('Close here',kind=MessageEventKind.REDACT),PROVIDER)['reason'],'SOURCE_REMOVED')
        self.assertEqual(interpret(event('Close here'),'other')['reason'],'UNSUPPORTED_PROVIDER')
        self.assertEqual(interpret(event('Close\x00 here'),PROVIDER)['status'],'UNKNOWN')

    def test_identity_duplicate_receipt_and_changed_revision(self):
        e=event('Close TP1');a=interpret(e,PROVIDER)
        self.assertEqual(a['event_id'],interpret(replace(e,observed_at=NOW+timedelta(seconds=1)),PROVIDER)['event_id'])
        self.assertNotEqual(a['event_id'],interpret(replace(e,text='Close TP2',kind=MessageEventKind.EDIT,edited_at=NOW),PROVIDER)['event_id'])

    def test_new_day_observed_pip_suffix_variants(self):
        for text in ['Close - 40 pips','Close TP1 here\n+ 80 pops','Close TP1 here\n+ 40 pips',
                     'TP1 hit\n+ 40 pips\nMove SL to entry']:
            self.assertEqual(interpret(event(text),PROVIDER)['status'],'INTERPRETED',text)
        for text in ['Close around entry','Move SL to 3005\nOpen extra gold sells at 3010',
                     'If your entry is 30 pips in profit\nYou can close yourself aswell']:
            self.assertEqual(interpret(event(text),PROVIDER)['status'],'UNKNOWN',text)


class LinkingTests(TestCase):
    def test_exact_reply_selects_correct_trade_among_two(self):
        cs=[context(),context(source_key='telegram-mtproto:-100123:11')]
        r=resolve(event('Close TP2',reply_to_message_id=10),cs)
        self.assertEqual(r['source_key'],cs[0].source_key);self.assertEqual(r['operations'][0]['allocation'],2)
        self.assertFalse(r['execution_eligible'])

    def test_unique_context_and_ambiguous_no_reply(self):
        self.assertEqual(resolve(event('Close here'),[context()])['status'],'LINKED_FOR_REVIEW')
        self.assertEqual(resolve(event('Close here'),[context(),context(source_key='other')])['reason'],'AMBIGUOUS_ACTIVE_TRADES')

    def test_wrong_reply_never_falls_back(self):
        self.assertEqual(resolve(event('Close here',reply_to_message_id=99),[context()])['status'],'UNRESOLVED')

    def test_account_provider_symbol_channel_isolation(self):
        for change in [dict(account_key='other'),dict(provider_id='other'),dict(chat_id=-999),dict(symbol='BTCUSD')]:
            self.assertEqual(resolve(event('Close TP1'),[context(**change)])['status'],'UNRESOLVED')
        self.assertEqual(resolve(event('Close TP1',reply_to_message_id=10,reply_to_chat_id=-999),[context()])['reason'],'CROSS_CHANNEL_REPLY')

    def test_old_future_and_stale_context(self):
        self.assertEqual(resolve(event('Close here',published_at=NOW-timedelta(minutes=3)),[context()])['reason'],'STALE_OR_FUTURE_MESSAGE')
        for c in [context(snapshot_at=NOW-timedelta(seconds=5)),context(opened_at=NOW+timedelta(seconds=1)),
                  context(signal_at=NOW+timedelta(seconds=1))]:
            self.assertEqual(resolve(event('Close here'),[c])['status'],'UNRESOLVED')

    def test_closed_allocation_never_redirected_to_runner(self):
        self.assertEqual(resolve(event('Close TP1'),[context(open_allocations=(2,))])['reason'],'ALLOCATION_NOT_OPEN')
        self.assertEqual(resolve(event('Close TP2'),[context(open_allocations=(2,))])['status'],'LINKED_FOR_REVIEW')

    def test_backfill_and_edits_review_only(self):
        self.assertEqual(resolve(event('Close TP1',capture_mode=CaptureMode.BACKFILL),[context()])['reason'],'HISTORICAL_REVIEW_ONLY')
        self.assertEqual(resolve(event('Close TP1',kind=MessageEventKind.EDIT,edited_at=NOW),[context()])['reason'],'REVISION_REVIEW_REQUIRED')


class ReplayTests(TestCase):
    def test_reply_reference_not_misrepresented_as_broker_link(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp);p=root/'data/p2/input.json';p.parent.mkdir(parents=True)
            from dataclasses import asdict
            initial=event('NEW TRADE IDEA\nXAUUSD BUY 3000\nTP 3005\nTP 2 3010\nSL @ 2990\nTrade accordingly and only trade with money you can afford to LOSE.',
                          message_id=10,published_at=NOW-timedelta(minutes=2),capture_mode=CaptureMode.BACKFILL)
            update=event('Close TP2 here',reply_to_message_id=10,capture_mode=CaptureMode.BACKFILL)
            p.write_text(json.dumps({'messages':[asdict(update),asdict(initial)]},default=str))
            r=build(root,'data/p2/input.json')
            self.assertEqual(r['interpreted_references'],1)
            self.assertEqual(r['linked_broker_positions'],0)
            self.assertEqual(r['categories']['INITIAL_SIGNAL'],1)

    def test_saved_replay_is_repeatable_deduplicated_and_no_position_claim(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp);p=root/'data/p2/input.json';p.parent.mkdir(parents=True)
            from dataclasses import asdict
            e=event('Close TP1',capture_mode=CaptureMode.BACKFILL)
            p.write_text(json.dumps({'messages':[asdict(e),asdict(e)]},default=str))
            a=build(root,'data/p2/input.json');b=build(root,'data/p2/input.json')
            self.assertEqual(a['rows'],b['rows']);self.assertEqual(a['duplicates'],1)
            self.assertEqual(a['statuses'],{'INTERPRETED':1});self.assertEqual(a['linked_broker_positions'],0)
            self.assertEqual(a['orders_sent'],0)

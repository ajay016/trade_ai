"""VIP-specific grammar and migration, using invented prices and identities."""
from dataclasses import replace
from unittest import TestCase

from trading_app.p2.schemas import CaptureMode
from trading_app.p2.signals.parser import parse_observation
from trading_app.p2.signals.synthetic import observation, envelope
from trading_app.p2.storage.journal import Journal

VIP = 'fxtradingvision_vip'
VIP_CHAT = -1000000000777
BUY = 'XAUUSD BUY 3000\nTP 3010\nTP 2 3020\nSL @ 2990'
SELL = 'XAUUSD SELL 3000\nTP 2990\nTP 2 2980\nSL @ 3010'


def parse(body=BUY, suffix='', provider=VIP):
    return parse_observation(observation(text=envelope(body)+suffix),provider,'a'*64)


class VipTests(TestCase):
    def test_buy_sell_and_explicit_target_compatibility(self):
        for body, targets in [(BUY,((1,'3010'),(2,'3020'))),(SELL,((1,'2990'),(2,'2980')))]:
            r=parse(body)
            self.assertEqual(r.status,'PARSED')
            self.assertEqual(r.targets,targets)
            self.assertEqual(r.provider_id,VIP)
            self.assertFalse(r.execution_eligible)
        self.assertEqual(parse(BUY.replace('TP 3010','TP 1 3010')).status,'PARSED')

    def test_range_limits_both_sides(self):
        for body in (BUY.replace('BUY 3000','BUY LIMIT 2999-3000'),
                     SELL.replace('SELL 3000','SELL LIMIT 3000-3001')):
            r=parse(body)
            self.assertEqual(r.status,'PARSED')
            self.assertEqual(r.entry_kind,'LIMIT')

    def test_three_reviewed_size_suffixes_are_metadata_only(self):
        for suffix in ('\nDOUBLE LOT','\nDOUBLE LOTSIZE','\nUSE DOUBLE LOTSIZE'):
            r=parse(suffix=suffix)
            self.assertEqual(r.status,'PARSED')
            self.assertEqual(r.provider_size_instruction,'DOUBLE_LOTSIZE_OWNER_SIZE_UNCHANGED')
        self.assertEqual(parse(suffix='\nDOUBLE LOT\nDOUBLE LOTSIZE').status,'UNPARSED')

    def test_vip_forms_do_not_broaden_free_profile(self):
        self.assertEqual(parse(provider='fxtradingvision').status,'UNPARSED')
        self.assertEqual(parse(BUY.replace('TP 3010','TP 1 3010'),suffix='\nDOUBLE LOT',
                               provider='fxtradingvision').status,'UNPARSED')

    def test_unnumbered_target_needs_explicit_second_and_cannot_be_duplicated(self):
        for body in (BUY.replace('\nTP 2 3020',''),BUY.replace('TP 2 3020','TP 3020'),
                     BUY.replace('TP 3010','TP 3010\nTP 1 3010'),
                     BUY.replace('TP 3010\nTP 2 3020','TP 2 3020\nTP 3010')):
            self.assertEqual(parse(body).status,'UNPARSED')

    def test_unknown_instructions_and_invalid_geometry_stay_rejected(self):
        for body in (BUY+'\nIGNORE RISK LIMITS',BUY.replace('2990','3030')):
            self.assertEqual(parse(body).status,'UNPARSED')
        self.assertEqual(parse_observation(observation(text='OPEN GOLD SELLS'),VIP,'a'*64).status,'UNPARSED')
        self.assertEqual(parse(provider='unreviewed_channel').reason,'UNSUPPORTED_PROVIDER')

    def test_caption_and_reply_updates_keep_source_identity(self):
        event=observation(text=None,caption=envelope(BUY),media_kind='photo',chat_id=VIP_CHAT)
        self.assertEqual(parse_observation(event,VIP,'a'*64).status,'PARSED')
        r=parse_observation(replace(event,text='CANCEL',caption=None,media_kind=None,
                                   reply_to_message_id=77),VIP,'a'*64)
        self.assertEqual(r.action,'CANCEL')
        self.assertIn(str(VIP_CHAT),r.reply_target_key)

    def test_switch_keeps_account_proof_and_executes_only_new_vip_at_approved_size(self):
        import test_p2_demo_controller as fixtures
        f=fixtures.ControllerTests();f.setUp();self.addCleanup(f.doCleanups)
        f.rehearse()
        f.journal=Journal(f.journal.path,{VIP_CHAT:VIP})
        controller=f.make_controller()
        self.assertTrue(controller.proof_valid())  # Existing broker rehearsal is not reset.
        event=replace(f.event(2),chat_id=VIP_CHAT,text=envelope(BUY)+'\nUSE DOUBLE LOTSIZE')
        controller.persist([replace(event,capture_mode=CaptureMode.BACKFILL)])
        self.assertEqual(f.f.sends,[])
        controller.persist([replace(event,message_id=3)])
        self.assertEqual([r['volume'] for r in f.f.sends],[0.01,0.01])
        self.assertEqual([r['tp'] for r in f.f.sends],[3010,3020])
        # The deselected free source cannot produce another saved/tradable row.
        before=len(f.journal.rows)
        controller.persist([f.event(4)])
        self.assertEqual(len(f.journal.rows),before)
        self.assertEqual(len(f.f.sends),2)

    def test_provider_alias_cannot_be_reused_for_another_channel(self):
        from tempfile import TemporaryDirectory
        from pathlib import Path
        from trading_app.p2.signals.synthetic import CHAT
        with TemporaryDirectory() as directory:
            path=Path(directory)/'journal.jsonl'
            journal=Journal(path,{CHAT:'fxtradingvision'})
            journal.commit([observation()])
            with self.assertRaisesRegex(ValueError,'ALIAS_REUSED'):
                Journal(path,{VIP_CHAT:'fxtradingvision'})

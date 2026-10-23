"""Owner-selected three-group cap; native/Telegram boundaries are synthetic."""
from unittest import TestCase
from unittest.mock import patch
import test_p2_group_capacity_deleted as fixtures
from trading_app.p2.demo.controller import seal,unseal
from trading_app.p2.demo.group_capacity import stage,configure_capacity
from trading_app.p2.demo.native_groups import NativeGroups
from trading_app.p2.storage.journal import atomic_json

class ThreeGroupTests(TestCase):
    def setUp(self):
        self.fixture=fixtures.CapacityDeletedTests();self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups);self.f=self.fixture.f
        f=self.f;self.base=f.n.root/'concurrency_approval.json'
        atomic_json(self.base,seal(unseal(f.n.root/'distance-concurrent.json',f.f.secret),f.f.secret))
        self.key=f.n.root/'capacity-key';self.key.write_bytes(f.f.secret)

    def stage(self,count):
        f=self.f
        with patch('trading_app.services.p2_demo_run.paths',return_value={'key':self.key,'ledger':f.b.path}),patch(
                'trading_app.services.p2_demo_run.draft',return_value=f.c.settings):
            return stage(f.n.root,count)

    def enable(self):
        f=self.f;store=NativeGroups(f.b).store()
        if not store.path.exists():atomic_json(store.path,store.read())
        self.stage(3);configure_capacity(f.b,self.base,f.f.secret)

    def test_three_pairs_fourth_blocked_then_close_frees_slot(self):
        f=self.f;digest=f.c.settings.digest
        f.emit('OPEN NEW GOLD SELLS',1);self.enable()
        f.emit('OPEN NEW GOLD SELLS',2);f.emit('OPEN NEW GOLD SELLS',3)
        self.assertEqual(len(f.n.positions),6,f.decision(3))
        f.emit('OPEN NEW GOLD SELLS',4)
        self.assertEqual(f.decision(4)['outcome'],'P2_GROUP_COUNT_LIMIT')
        self.assertEqual(len(f.n.sends),6)
        f.emit('Close this here',5,reply_to_message_id=3)
        f.emit('OPEN NEW GOLD BUYS',6)
        self.assertEqual(len(f.n.positions),6,f.decision(6));self.assertEqual(len(f.n.sends),8)
        f.b.concurrency_guard()
        f.c.last_roundtrip=f.n.clock.now().isoformat();f.c.status('CONNECTED_IDLE')
        import json
        report=json.loads(f.c.report_path.read_text())
        self.assertEqual(report['max_active_groups'],3)
        self.assertEqual(report['group_capacity_policy'],'COUNT_LIMITED')
        self.assertEqual(f.c.settings.digest,digest);self.assertFalse(f.c.engine.read()['halted'])

    def test_repeated_extra_uses_three_total_slots_and_funding_still_blocks(self):
        f=self.f;self.enable();f.emit('OPEN GOLD SELLS',1)
        f.emit('OPEN EXTRA GOLD SELLS',2,reply_to_message_id=1)
        f.emit('OPEN EXTRA GOLD SELLS',3,reply_to_message_id=1)
        self.assertEqual(len(f.n.positions),6,f.decision(3))
        f.emit('OPEN EXTRA GOLD SELLS',4,reply_to_message_id=1)
        self.assertEqual(f.decision(4)['outcome'],'P2_GROUP_COUNT_LIMIT')
        f.emit('Close this here',5,reply_to_message_id=3)
        f.m.account.margin_free=1
        f.emit('OPEN GOLD BUYS',6)
        self.assertEqual(len(f.n.sends),6)
        self.assertNotEqual(f.decision(6)['outcome'],'P2_GROUP_COUNT_LIMIT')

    def test_replace_only_unadopted_policy_without_touching_running_state(self):
        f=self.f;before=self.base.read_bytes();self.stage(None)
        result=self.stage(3);self.assertEqual(result['max_groups'],3)
        self.assertEqual(self.base.read_bytes(),before);self.assertFalse(hasattr(f.b,'group_capacity_limit'))
        self.enable();policy=self.base.with_name('group_capacity_approval.json');saved=policy.read_bytes()
        with self.assertRaisesRegex(ValueError,'ALREADY_ADOPTED'):self.stage(None)
        self.assertEqual(policy.read_bytes(),saved)
        f.b.concurrency_guard()

    def test_partial_counts_as_one_group(self):
        f=self.f;self.enable();original=f.m.order_send
        def send(request):
            result=original(request)
            if len(f.n.sends)==1:f.m.account.margin_free=1
            return result
        with patch.object(f.m,'order_send',send):f.emit('OPEN GOLD SELLS',1)
        self.assertEqual(len(f.n.positions),1)
        f.m.account.margin_free=600
        f.emit('OPEN GOLD SELLS',2);f.emit('OPEN GOLD SELLS',3);f.emit('OPEN GOLD SELLS',4)
        self.assertEqual(len(f.n.positions),5)
        self.assertEqual(f.decision(4)['outcome'],'P2_GROUP_COUNT_LIMIT')

"""Exact owner sizing, immutable requests, crash recovery and no native sends."""
from dataclasses import asdict,replace
from unittest import TestCase
from unittest.mock import patch
import json
import test_p2_recovery_inspection as fixtures
from trading_app.p2.demo.settings_migration import migrate,rollback,guard,transaction_path
from trading_app.p2.demo.controller import seal,unseal
from trading_app.p2.demo.native_broker import NativeBroker
from trading_app.p2.demo.concurrency import configure
from trading_app.p2.demo.native_groups import NativeGroups
from trading_app.p2.demo.engine import Engine
from trading_app.p2.storage.journal import atomic_json


class MigrationTests(TestCase):
    def setUp(self):
        self.f=fixtures.InspectionTests();self.f.setUp();self.addCleanup(self.f.doCleanups)
        self.root=self.f.root;self.old=self.f.f.settings;self.secret=self.f.f.secret
        self.native=self.f.f.f;self.p=self.f.paths
        for name in ('management_approval','stop_cap_approval','replacement_approval'):
            self.p[name]=self.root/(name+'.json')
        self.native.close(0,1);self.native.close(0,1)
        self.proposal=self.root/'data/p2/demo/settings.proposed.json'
        atomic_json(self.proposal,dict(proposal=asdict(self.old),settings_digest=self.old.digest))
        from trading_app.p2.demo.management_execution import POLICY
        atomic_json(self.p['management_approval'],seal(dict(policy=POLICY,scope='owner_demo',
            settings_digest=self.old.digest,account_key=self.f.b.account_key()),self.secret))
        self.addCleanup(patch.stopall)
        patch('trading_app.services.p2_demo_run.paths',return_value=self.p).start()
        patch('trading_app.p2.demo.settings_migration.acceptance_ready',return_value=None).start()
        self.original=json.loads(self.p['ledger'].read_text())
        self.halt=self.p['engine'].with_suffix('.stop').read_bytes()
        self.sends=len(self.native.sends)

    def run_migration(self):
        return migrate(self.native.source,self.old,self.root,self.root/'scratch','0.02',2,self.native.clock.now)

    def test_settings_changed_history_and_halt_preserved(self):
        r=self.run_migration();self.assertEqual(r['status'],'P2_SETTINGS_APPLIED')
        revised=replace(self.old,lots_per_allocation='0.02')
        b=NativeBroker(self.native.source,revised,self.p['ledger'],self.p['engine'],self.secret,clock=self.native.clock.now)
        configure(b,self.root/'concurrency_approval.json',self.secret)
        state=b.read()
        for k in ('epoch','binding','starting_balance','baseline_equity'):
            self.assertEqual(state[k],self.original[k])
        for key,attempt in self.original['attempts'].items():
            self.assertEqual(state['attempts'][key]['request'],attempt['request'])
        self.assertEqual(Engine(b.engine_path,revised,self.native.clock.now).read()['settings_digest'],revised.digest)
        self.assertEqual(NativeGroups(b).store().read()['binding']['max_groups'],2)
        self.assertEqual(b.engine_path.with_suffix('.stop').read_bytes(),self.halt)
        self.assertEqual(len(self.native.sends),self.sends)
        self.assertEqual(revised.max_combined_risk_usd,self.old.max_combined_risk_usd)

    def test_repeat_is_idempotent(self):
        self.run_migration();before=self.p['ledger'].read_bytes()
        r=migrate(self.native.source,replace(self.old,lots_per_allocation='0.02'),self.root,
                  self.root/'again','0.02',2,self.native.clock.now)
        self.assertEqual(r['status'],'P2_SETTINGS_ALREADY_APPLIED')
        self.assertEqual(self.p['ledger'].read_bytes(),before)

    def test_equity_stop_migration_preserves_open_requests_positions_and_halt(self):
        from trading_app.p2.demo.equity_sizing import POLICY as SIZE, DISTANCE_RISK
        from trading_app.p2.demo.equity_stop import POLICY as STOP
        from trading_app.p2.demo.run_control import recover_halt
        result=migrate(self.native.source,self.old,self.root,self.root/'initial',SIZE,2,self.native.clock.now)
        self.assertEqual(result['status'],'P2_SETTINGS_APPLIED')
        old=replace(self.old,lots_per_allocation=SIZE,max_combined_risk_usd=DISTANCE_RISK)
        b=NativeBroker(self.native.source,old,self.p['ledger'],self.p['engine'],self.secret,clock=self.native.clock.now)
        configure(b,self.root/'concurrency_approval.json',self.secret)
        recover_halt(b,old,self.p['approval'],self.secret,self.root/'recovered.json',self.native.clock.now)
        self.f.f.settings=old;self.native.broker=b
        c=self.f.f.make_controller()
        self.native.m.raw.time_msc=int(self.native.clock.now().timestamp()*1000)
        c.persist([self.f.f.event(20)])
        self.assertEqual(len(self.native.positions),2)
        before_positions=[vars(p).copy() for p in self.native.positions]
        before_requests={k:a['request'] for k,a in b.read()['attempts'].items()}
        sends=len(self.native.sends)
        result=migrate(self.native.source,old,self.root,self.root/'newpolicy',SIZE,2,
                       self.native.clock.now,stop_policy=STOP)
        self.assertEqual(result['status'],'P2_SETTINGS_APPLIED',result)
        self.assertTrue(result['inspection']['open_positions_preserved'])
        self.assertFalse(result['halt_cleared'])
        self.assertEqual([vars(p) for p in self.native.positions],before_positions)
        self.assertEqual(len(self.native.sends),sends)
        changed=json.loads(self.p['ledger'].read_text())
        self.assertEqual({k:a['request'] for k,a in changed['attempts'].items()},before_requests)
        new=replace(old,max_combined_risk_usd=STOP)
        self.assertEqual(changed['settings_digest'],new.digest)
        self.assertEqual(migrate(self.native.source,new,self.root,self.root/'againstop',SIZE,2,
                         self.native.clock.now,stop_policy=STOP)['status'],'P2_SETTINGS_ALREADY_APPLIED')

    def test_recovered_controller_uses_new_lots_and_old_history(self):
        self.run_migration()
        revised=replace(self.old,lots_per_allocation='0.02')
        b=NativeBroker(self.native.source,revised,self.p['ledger'],self.p['engine'],self.secret,clock=self.native.clock.now)
        configure(b,self.root/'concurrency_approval.json',self.secret)
        from trading_app.p2.demo.run_control import recover_halt
        recover_halt(b,revised,self.p['approval'],self.secret,self.root/'test_recovery.json',self.native.clock.now)
        self.f.f.settings=revised;self.native.broker=b
        c=self.f.f.make_controller()
        self.native.m.raw.time_msc=int(self.native.clock.now().timestamp()*1000)
        # New sizing is validated and executed on this first eligible receipt.
        c.persist([self.f.f.event(20)])
        self.assertEqual([r['volume'] for r in self.native.sends[self.sends:]],[0.02,0.02])

    def test_crash_blocks_start_and_rolls_back_then_retries(self):
        def fail(path,value):
            if path==self.p['engine']:raise OSError('invented crash')
            atomic_json(path,value)
        with patch('trading_app.p2.demo.settings_migration.atomic_json',side_effect=fail):
            with self.assertRaises(OSError):self.run_migration()
        with self.assertRaisesRegex(ValueError,'INTERRUPTED'):guard(self.root)
        rollback(self.root,self.secret);guard(self.root)
        self.assertEqual(json.loads(self.p['ledger'].read_text()),self.original)
        self.assertEqual(self.run_migration()['status'],'P2_SETTINGS_APPLIED')

    def test_open_account_blocks_without_settings_change(self):
        with patch.object(self.native.m,'orders_get',return_value=[object()]):
            r=self.run_migration()
        self.assertEqual(r['status'],'P2_SETTINGS_MIGRATION_BLOCKED')
        self.assertFalse(transaction_path(self.root).exists())
        self.assertEqual(json.loads(self.proposal.read_text())['settings_digest'],self.old.digest)

    def test_wrong_settings_request_is_rejected(self):
        with self.assertRaisesRegex(ValueError,'UNSUPPORTED_REQUEST'):
            migrate(self.native.source,self.old,self.root,self.root/'scratch','0.04',2)

    def test_acceptance_failure_preserves_files(self):
        with patch('trading_app.p2.demo.settings_migration.acceptance_ready',side_effect=ValueError('P2_WORKFLOW_ACCEPTANCE_REQUIRED')):
            with self.assertRaisesRegex(ValueError,'ACCEPTANCE_REQUIRED'):self.run_migration()
        self.assertFalse(transaction_path(self.root).exists())

    def test_rollback_does_not_overwrite_external_changes(self):
        def fail(path,value):
            if path==self.p['engine']:raise OSError('invented crash')
            atomic_json(path,value)
        with patch('trading_app.p2.demo.settings_migration.atomic_json',side_effect=fail):
            with self.assertRaises(OSError):self.run_migration()
        atomic_json(self.p['ledger'],dict(self.original,external_change=True))
        with self.assertRaisesRegex(ValueError,'EXTERNAL_CHANGE'):rollback(self.root,self.secret)

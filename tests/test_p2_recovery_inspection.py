"""Inspection reuses actual recovery logic without changing live journals."""
import json
from unittest import TestCase
from unittest.mock import patch
from contextlib import redirect_stdout
from io import StringIO
from dataclasses import asdict
from pathlib import Path

import test_p2_demo_controller as fixtures
from trading_app.p2.demo.recovery_inspection import inspect_recovery, inventory, ReadOnlyModule
from trading_app.p2.storage.journal import atomic_json


class InspectionTests(TestCase):
    def setUp(self):
        self.f=fixtures.ControllerTests();self.f.setUp();self.addCleanup(self.f.doCleanups)
        self.f.rehearse();self.f.controller.persist([self.f.event(2)])
        self.b=self.f.f.broker;self.root=self.f.root
        self.key=self.root/'identity.key';self.key.write_bytes(self.f.secret)
        self.paths=dict(ledger=self.b.path,engine=self.b.engine_path,approval=self.f.approval,
                        key=self.key,pending_approval=self.root/'pending_approval.json')
        atomic_json(self.b.engine_path.with_suffix('.stop'),dict(stopped=True,cause='invented'))

    def check(self):
        before=inventory(self.root);sends=len(self.f.f.sends)
        with patch('trading_app.services.p2_demo_run.paths',return_value=self.paths):
            result=inspect_recovery(self.f.f.source,self.f.settings,self.root,
                                    self.root/'scratch',self.f.f.clock.now)
        self.assertEqual(before,inventory(self.root))
        self.assertEqual(len(self.f.f.sends),sends)
        self.assertTrue(result['source_state_unchanged'])
        self.assertFalse(result['halt_cleared']);self.assertFalse(result['orders_enabled'])
        return result

    def test_flat_reconciled_account_passes_without_clearing_original_halt(self):
        self.f.f.close(0,1);self.f.f.close(0,1)
        r=self.check()
        self.assertEqual(r['status'],'P2_RECOVERY_INSPECTION_PASSED')
        self.assertEqual(r['open_position_count'],0)
        self.assertTrue(r['restart_check_would_pass'])
        self.assertTrue(self.b.engine_path.with_suffix('.stop').exists())

    def test_owned_open_account_passes_without_clearing_original_halt(self):
        r=self.check()
        self.assertEqual(r['status'],'P2_RECOVERY_INSPECTION_PASSED')
        self.assertEqual(r['open_position_count'],2)
        self.assertTrue(r['restart_check_would_pass'])

    def test_missing_protection_is_reported_without_repair(self):
        self.f.f.positions[0].sl=0
        r=self.check()
        self.assertEqual(r['status'],'P2_RECOVERY_INSPECTION_BLOCKED')
        self.assertIn(r['error'],('P2_DEMO_RECONCILIATION_REQUIRED','P2_DEMO_RECOVERY_UNOWNED_EXPOSURE'))
        self.assertEqual(r['positions_without_sl'],1)
        self.assertEqual(self.f.f.positions[0].sl,0)

    def test_unknown_exposure_does_not_become_flat(self):
        self.f.f.m.positions_get=lambda:None
        r=self.check()
        self.assertEqual(r['error'],'P2_DEMO_EXPOSURE_UNKNOWN')
        self.assertNotIn('open_position_count',r)

    def test_changed_account_blocks(self):
        self.f.f.m.account.login='different-invented-account'
        r=self.check()
        self.assertEqual(r['status'],'P2_RECOVERY_INSPECTION_BLOCKED')
        self.assertNotIn('balance_usd',r)

    def test_missing_engine_blocks_before_connection(self):
        self.b.engine_path.unlink()
        with patch.object(self.f.f.source,'initialize') as initialize:
            r=self.check()
        initialize.assert_not_called()
        self.assertEqual(r['error'],'P2_RECOVERY_INSPECTION_SOURCE_MISSING')

    def test_unexpected_failure_is_redacted_and_does_not_clear_halt(self):
        with patch('trading_app.p2.demo.recovery_inspection.recover_halt',side_effect=RuntimeError('private account text')):
            r=self.check()
        self.assertNotIn('private account text',json.dumps(r))
        self.assertEqual(r['status'],'P2_RECOVERY_INSPECTION_BLOCKED')

    def test_source_change_invalidates_success(self):
        original=self.f.f.source.close
        def changed():
            atomic_json(self.root/'external_change.json',dict(changed=True));original()
        with patch.object(self.f.f.source,'close',side_effect=changed),patch('trading_app.services.p2_demo_run.paths',return_value=self.paths):
            r=inspect_recovery(self.f.f.source,self.f.settings,self.root,self.root/'scratch',self.f.f.clock.now)
        self.assertFalse(r['source_state_unchanged'])
        self.assertEqual(r['error'],'P2_RECOVERY_INSPECTION_SOURCE_CHANGED')

    def test_native_submission_is_forbidden(self):
        proxy=ReadOnlyModule(self.f.f.m)
        for name in ('order_send','order_check'):
            with self.assertRaisesRegex(ValueError,'SUBMISSION_FORBIDDEN'):
                getattr(proxy,name)

    def test_missing_history_blocks_without_resetting_original_state(self):
        self.f.f.m.history_deals_get=lambda *args,**kwargs:None
        r=self.check()
        self.assertEqual(r['status'],'P2_RECOVERY_INSPECTION_BLOCKED')
        self.assertFalse(r['restart_check_would_pass'])

    def test_cli_selects_inspection_mode_and_nonzero_on_block(self):
        from trading_app.services.p2_demo_account import main
        with patch('trading_app.services.p2_demo_account.run',return_value={'status':'P2_RECOVERY_INSPECTION_BLOCKED'}) as run,redirect_stdout(StringIO()):
            result=main(['recovery-check','--terminal-path','invented.exe'])
        self.assertEqual(result,2)
        self.assertEqual(run.call_args.kwargs,{'recovery_check':True})
        self.assertEqual(run.call_args.args[1],'invented.exe')

    def test_parent_removes_scratch_after_timeout_result(self):
        from trading_app.services.p2_demo_account import run
        (self.root/'pyproject.toml').touch()
        proposal=self.root/'data/p2/demo/settings.proposed.json'
        atomic_json(proposal,dict(proposal=asdict(self.f.settings),settings_digest=self.f.settings.digest))
        scratch_paths=[]
        def timed_out(worker,path,timeout):
            self.assertEqual(timeout,30)
            scratch=Path(context.return_value.Process.call_args.kwargs['args'][-1])
            (scratch/'copied.json').write_text('invented')
            scratch_paths.append(scratch)
            return dict(status='P2_EXNESS_CHECK_BLOCKED',error='P2_MT5_CHECK_TIMEOUT')
        with patch('trading_app.services.p2_demo_account.load_settings',return_value=self.f.f.source.settings),patch('trading_app.services.p2_demo_account.multiprocessing.get_context') as context:
            with patch('trading_app.services.p2_demo_account.bounded_worker',side_effect=timed_out):
                r=run(self.root,recovery_check=True)
        self.assertEqual(r['error'],'P2_MT5_CHECK_TIMEOUT')
        self.assertTrue(scratch_paths)
        self.assertTrue(all(not p.exists() for p in scratch_paths))

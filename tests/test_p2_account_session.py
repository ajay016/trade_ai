"""Exclusive local account ownership, no installed terminal or order calls."""
from dataclasses import replace
from unittest import TestCase
from unittest.mock import Mock
import subprocess
import sys
import uuid

import test_p2_account_controller as fixtures
from trading_app.p2.demo.account_session import AccountSession


class AccountSessionTests(TestCase):
    def setUp(self):
        self.f=fixtures.AccountControllerTests();self.f.setUp();self.addCleanup(self.f.doCleanups)

    def session(self,factory=None,binding=None):
        return AccountSession(binding or self.f.f.binding,self.f.f.root,factory or (lambda folder:self.f.make()))

    def test_duplicate_account_or_terminal_never_initializes_second_controller(self):
        factory=Mock()
        with self.session():
            for binding in (self.f.f.binding,replace(self.f.f.binding,account_id=str(uuid.uuid4()))):
                with self.assertRaisesRegex(RuntimeError,'ALREADY_RUNNING'):
                    with self.session(factory,binding):pass
        factory.assert_not_called()

    def test_shutdown_disarms_old_controller_and_preserves_positions_and_ledgers(self):
        with self.session() as session:
            event=self.f.event('OPEN GOLD BUYS',1);session.deliver([event])
            self.assertEqual(len(self.f.n.positions),2)
            controller=session.controller
        self.assertEqual(len(self.f.n.positions),2)
        with self.assertRaisesRegex(ValueError,'SESSION_NOT_ACTIVE'):
            session.deliver([event])
        with self.assertRaisesRegex(ValueError,'SESSION_NOT_ACTIVE'):
            controller.broker.authorization_guard()
        with self.assertRaisesRegex(ValueError,'SESSION_NOT_ACTIVE'):
            controller.guard()
        self.f.b=self.f.f.make()
        with self.session() as resumed:
            resumed.deliver([event])
            self.assertEqual(len(self.f.n.sends),2)

    def test_failed_factory_releases_locks_without_clearing_halt(self):
        stop=self.f.b.engine_path.with_suffix('.stop');stop.write_text('saved fault')
        with self.assertRaisesRegex(RuntimeError,'synthetic startup failure'):
            with self.session(Mock(side_effect=RuntimeError('synthetic startup failure'))):pass
        with self.session() as session:
            self.assertTrue(session.active)
            self.assertEqual(stop.read_text(),'saved fault')
        self.assertFalse(self.f.n.sends)

    def test_different_account_and_terminal_can_run_side_by_side(self):
        other=fixtures.AccountControllerTests();other.setUp();self.addCleanup(other.doCleanups)
        # Use one host root so the test exercises both locks, not isolated roots.
        with self.session(),AccountSession(other.f.binding,self.f.f.root,
                lambda folder: self.other_controller(other,folder)):
            self.assertFalse(self.f.n.sends+other.n.sends)

    def other_controller(self,other,folder):
        from trading_app.p2.storage.journal import Journal
        from trading_app.p2.signals.synthetic import CHAT,PROVIDER
        other.f.root=self.f.f.root;other.b=other.f.make();other.root=folder
        other.journal=Journal(folder/'messages.jsonl',{CHAT:PROVIDER})
        return other.make()

    def test_process_exit_releases_os_lock_without_deleting_evidence(self):
        path=self.f.root/'crash-test.lock'
        code="from trading_app.p2.storage.journal import WriterLock; from pathlib import Path; import os,sys; lock=WriterLock(Path(sys.argv[1])); lock.__enter__(); os._exit(7)"
        result=subprocess.run([sys.executable,'-c',code,str(path)],timeout=10,capture_output=True)
        self.assertEqual(result.returncode,7,result.stderr.decode())
        from trading_app.p2.storage.journal import WriterLock
        with WriterLock(path):self.assertTrue(path.exists())

    def test_concurrent_deliveries_cannot_reorder_receipts(self):
        from concurrent.futures import ThreadPoolExecutor
        with self.session() as session,session.delivery_lock,ThreadPoolExecutor(max_workers=1) as pool:
            with self.assertRaisesRegex(ValueError,'DELIVERY_BUSY'):
                pool.submit(session.deliver,[]).result()
        self.assertFalse(self.f.n.sends)

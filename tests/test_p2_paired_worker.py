"""Check the paired account entry point with real manifest parsing and no MT5 calls."""
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from uuid import uuid4

import test_p2_account_runtime as fixtures


class PairedWorkerTests(TestCase):
    def setUp(self):
        from contextlib import ExitStack
        self.stack = self.enterContext(ExitStack())
        root = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.enterContext(patch.object(sys, 'path', [str(Path(__file__).resolve().parents[1]/'web'), *sys.path]))
        from operations import remote_agent, terminal_worker
        self.worker = terminal_worker
        for module in (remote_agent, terminal_worker):
            self.enterContext(patch.object(module, 'ROOT', root/'worker'))
            self.enterContext(patch.object(module, 'TERMINALS', root/'terminals'))
        runtime = fixtures.RuntimeTests()
        self.addCleanup(runtime.doCleanups)
        runtime.setUp()
        self.manifest = runtime.config()
        self.account = self.manifest['binding']['account_id']
        self.manifest['binding']['terminal_path'] = str(root/'terminals'/self.account.replace('-','')/'terminal64.exe')
        self.manifest['workspace'] = str(root/'worker'/'workspaces')
        self.path = root/'worker'/'configs'/(self.account+'.json')
        self.path.parent.mkdir(parents=True)
        self.path.write_text(json.dumps(self.manifest))
        self.command = self.enterContext(patch('trading_app.services.p2_account_worker.main', return_value=0))

    def test_launch_modes_preserve_bound_manifest_and_private_stdin(self):
        for action in ('prepare','reconcile','run','close-all'):
            with self.subTest(action=action):
                extra = ['--close-command',str(uuid4())] if action=='close-all' else []
                self.worker.main([action,'--account',self.account,*extra])
                self.command.assert_called_once_with([action,'--config',str(self.path),'--secrets-stdin',*extra])
                self.command.reset_mock()

    def test_transfer_only_reconciles_the_ticket_manifest(self):
        transfer=str(uuid4())
        path=self.worker.ROOT/'transfers'/transfer/'manifest.json'
        path.parent.mkdir(parents=True)
        self.path.rename(path)
        args=['--account',self.account,'--transfer',transfer]
        self.worker.main(['reconcile',*args])
        with self.assertRaisesRegex(ValueError,'ACCOUNT_TERMINAL_PATH_MISMATCH'):
            self.worker.main(['run',*args])
        self.command.assert_called_once_with(['reconcile','--config',str(path),'--secrets-stdin'])

    def test_mismatched_account_cannot_start_a_worker(self):
        self.manifest['binding']['account_id']=str(uuid4())
        self.path.write_text(json.dumps(self.manifest))
        with self.assertRaisesRegex(ValueError,'ACCOUNT_TERMINAL_PATH_MISMATCH'):
            self.worker.main(['run','--account',self.account])
        self.command.assert_not_called()

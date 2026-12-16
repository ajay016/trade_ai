import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import Mock, patch
from uuid import uuid4
from django.test import SimpleTestCase
from django.core.exceptions import ValidationError
from .terminal_activation import probe_outcome
from .worker_diagnostics import read_check, terminal_failure


class TerminalDiagnosticTests(SimpleTestCase):
    def test_agent_rejects_invalid_or_unsafe_results(self):
        for value in (False,1,None,'0'):
            data = dict(code='ACCOUNT_TERMINAL_TRADING_READY',orders_sent=value)
            self.assertEqual(terminal_failure(SimpleNamespace(returncode=0,stdout=json.dumps(data))),
                             'ACCOUNT_TERMINAL_UNAVAILABLE')
        self.assertEqual(terminal_failure(SimpleNamespace(returncode=54,stdout='')),'ACCOUNT_TERMINAL_PROBE_TIMEOUT')
        with patch('operations.worker_diagnostics.subprocess.run') as run:
            run.return_value=SimpleNamespace(returncode=1,stdout='private-password')
            self.assertEqual(read_check([],{},0),{'status':'ACCOUNT_REMOTE_CHECK_FAILED'})
            run.return_value=SimpleNamespace(returncode=1,stdout='P2_MT5_IDENTITY_MISMATCH\n')
            self.assertEqual(read_check([],{},0),{'status':'P2_MT5_IDENTITY_MISMATCH'})
            run.side_effect = subprocess.TimeoutExpired('probe',45)
            self.assertEqual(read_check([],{},0),{'status':'ACCOUNT_REMOTE_CHECK_TIMEOUT'})

    def test_agent_activation_reports_the_terminal_error_without_launching_trading(self):
        from . import remote_agent as remote
        account = str(uuid4())
        agent=object.__new__(remote.Agent)
        agent.data={'origin':'https://test.invalid'}
        agent.post=Mock()
        with TemporaryDirectory() as folder, patch.object(remote, 'ROOT',Path(folder)), \
                patch.object(remote,'TERMINALS',Path(folder)/'terminals'), \
                patch('operations.provisioning_files.verify_managed_release'), \
                patch.object(remote,'seal',return_value=b'sealed'), \
                patch.object(subprocess,'CREATE_NO_WINDOW',0,create=True), \
                patch.object(subprocess,'run') as run, patch.object(subprocess,'Popen') as popen:
            target=remote.TERMINALS/account.replace('-','')/'terminal64.exe'
            manifest=dict(origin=agent.data['origin'],workspace=str(remote.ROOT/'workspaces'),
                          binding=dict(account_id=account,terminal_path=str(target)))
            def request():
                return dict(action='activate',job='ticket',manifest=manifest,sha256='fixture',
                    secrets=dict(identity='key',identity_proof='proof'),
                    activation=dict(credentials={'password':'private-password'},host='host',version='v'))
            failure='ACCOUNT_TERMINAL_IPC_UNAVAILABLE'
            run.return_value=SimpleNamespace(returncode=0,stdout=json.dumps(dict(code=failure,orders_sent=0)))
            agent.launch(account,request())
            agent.post.assert_called_once_with('result',account=account,job='ticket',result={'status':failure})
            self.assertNotIn('private-password',str(run.call_args))
            self.assertEqual(run.call_args.args[0][-2:],['--account',account])
            run.side_effect=[self.result(),SimpleNamespace(returncode=1,stdout='P2_MT5_SYMBOL_UNAVAILABLE')]
            agent.launch(account,request())
            self.assertEqual(run.call_args.args[0][-4:],['operations.terminal_worker','reconcile','--account',account])
            self.assertEqual(agent.post.call_args.kwargs['result'],{'status':'P2_MT5_SYMBOL_UNAVAILABLE'})
            popen.assert_not_called()

    def result(self, **changes):
        return SimpleNamespace(returncode=0,stdout=json.dumps(dict(code='ACCOUNT_TERMINAL_TRADING_READY',orders_sent=0,**changes)))

    def test_ready_requires_exact_no_order_proof(self):
        self.assertEqual(probe_outcome(self.result(),'fixture'),'ACCOUNT_TERMINAL_TRADING_READY')
        for data in ([],{}, {'code':'ACCOUNT_TERMINAL_TRADING_READY','orders_sent':False},
                     {'code':'ACCOUNT_TERMINAL_TRADING_READY','orders_sent':1}, {'code':'private secret'}):
            with self.assertRaisesRegex(ValidationError,'ACCOUNT_TERMINAL_PREPARATION_UNCONFIRMED'):
                probe_outcome(SimpleNamespace(returncode=0,stdout=json.dumps(data)),'fixture')

    def test_diagnostics_preserve_safe_location_not_raw_messages(self):
        data=dict(code='ACCOUNT_TRADING_TERMINAL_UNAVAILABLE',orders_sent=0,
                  failure_type='RuntimeError',failure_location='journal.py:98',secret='private-password')
        with self.assertLogs('operations.terminal_activation',level='WARNING') as logs:
            with self.assertRaisesRegex(ValidationError,'ACCOUNT_TRADING_TERMINAL_UNAVAILABLE'):
                probe_outcome(SimpleNamespace(returncode=0,stdout=json.dumps(data)),'fixture')
        self.assertIn('journal.py:98',str(logs.output));self.assertNotIn('private-password',str(logs.output))
        data.update(failure_type='password=secret',failure_location='C:/private/secret.py:98')
        with self.assertLogs('operations.terminal_activation',level='WARNING') as logs:
            with self.assertRaises(ValidationError):
                probe_outcome(SimpleNamespace(returncode=0,stdout=json.dumps(data)),'fixture')
        self.assertNotIn('secret',str(logs.output));self.assertIn('unavailable',str(logs.output))

import json
from types import SimpleNamespace
from django.test import SimpleTestCase
from django.core.exceptions import ValidationError
from .terminal_activation import probe_outcome


class TerminalDiagnosticTests(SimpleTestCase):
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

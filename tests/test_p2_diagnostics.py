import contextlib
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from trading_app.p2.storage.diagnostics import failure_diagnostics, record_error
from trading_app.p2.storage.journal import atomic_json, status_json


class DiagnosticTests(TestCase):
    def test_heartbeat_skips_device_flush_but_final_status_and_ledger_are_durable(self):
        with TemporaryDirectory() as temp, patch('trading_app.p2.storage.journal.os.fsync') as sync:
            target = Path(temp) / 'status.json'
            for state in ('CONNECTED_IDLE', 'RECORDING', 'RUNNING'):
                self.assertTrue(status_json(target, {'state': state}))
                self.assertEqual(json.loads(target.read_text()), {'state': state})
            sync.assert_not_called()
            for state in ('STOPPED', 'FAILED', 'WAITING_FOR_MT5'):
                self.assertTrue(status_json(target, {'state': state}))
            self.assertEqual(sync.call_count, 3)
            atomic_json(Path(temp) / 'ledger.json', {'state': 'RUNNING'})
            self.assertEqual(sync.call_count, 4)

    def test_atomic_error_has_target_operation_and_independent_saved_history(self):
        with TemporaryDirectory() as temp:
            target = Path(temp)/'data/p2/reports/demo_controller.json'
            with patch('trading_app.p2.storage.journal.replace_with_retry',
                       side_effect=PermissionError(13, 'PRIVATE ACCOUNT SECRET')):
                self.assertFalse(status_json(target, {'state': 'CONNECTED_IDLE'}))
                with self.assertRaises(PermissionError) as raised:
                    atomic_json(target, {'financial': 'must fail'})
            self.assertEqual(failure_diagnostics(raised.exception)['affected_file'],
                             'data/p2/reports/demo_controller.json')
            logs = list((Path(temp)/'data/p2/logs').glob('errors-*.jsonl'))
            text = logs[0].read_text()
            self.assertNotIn('PRIVATE', text)
            self.assertNotIn(temp, text)
            records = [json.loads(line) for line in text.splitlines()]
            self.assertEqual(len(records), 2)
            self.assertEqual(records[0]['operation'], 'atomic_replace')
            self.assertEqual(records[0]['os_error_number'], 13)

    def test_disk_full_still_propagates_for_status(self):
        with TemporaryDirectory() as temp, patch(
            'trading_app.p2.storage.journal.replace_with_retry', side_effect=OSError(28, 'secret')
        ), self.assertRaises(OSError):
            status_json(Path(temp)/'status.json', {})

    def test_log_failure_falls_back_without_exposing_private_text(self):
        with patch('pathlib.Path.mkdir', side_effect=OSError('secret')), \
             contextlib.redirect_stderr(io.StringIO()) as output:
            self.assertFalse(record_error(Path('unused'), 'telegram_connect', ValueError('API secret')))
        self.assertIn('P2_ERROR_LOG_WRITE_FAILED', output.getvalue())
        self.assertNotIn('API secret', output.getvalue())

    def test_hidden_cause_type_retained_without_rpc_message_or_filename(self):
        try:
            try:
                raise OSError(10060, 'secret session', 'private-account.session')
            except OSError:
                raise RuntimeError('safe wrapper') from None
        except RuntimeError as error:
            result = failure_diagnostics(error)
        self.assertEqual(result['cause_type'], type(OSError(10060, 'synthetic')).__name__)
        self.assertEqual(result['cause_os_error_number'], 10060)
        self.assertNotIn('private', json.dumps(result))

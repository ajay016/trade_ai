import contextlib
from io import StringIO
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from deploy import transfer_trading as transfer


class OperatorTests(unittest.TestCase):
    def test_only_five_fields_leave_local_environment(self):
        with TemporaryDirectory() as directory, patch.object(transfer, 'run') as command, patch.object(
                sys, 'path', [str(transfer.ROOT / 'src'), *sys.path]):
            root = Path(directory)
            (root/'.env').write_text(
                'WEB_SECRET_KEY=private\nP2_UNKNOWN=private\nWEB_NOWPAYMENTS_API_KEY=private\n'
                'P2_API_ID=1\nP2_API_HASH=' + 'a'*32 + '\nP2_CHANNELS=\'{"fixture":-1000000000011}\'\n'
                'P2_RETENTION_DAYS=10\nP2_TERMS_REVIEWED_ON=2026-01-01\n', encoding='utf8')
            command.return_value = {'broker':'exness','records':[{'policy':{'providers':{'-1000000000011':'fixture'}}}]}
            value = transfer.package('Exness', root)
            self.assertNotIn(b'private', value)
            self.assertEqual(set(json.loads(value)['data']['telegram']), set(transfer.FIELDS))
            command.return_value['records'][0]['policy']['providers']['-1000000000011'] = 'different'
            with self.assertRaises(transfer.Failure):
                transfer.package('Exness', root)

    def test_ssh_uses_private_stdin_and_checks_host_key(self):
        args = type('Args', (), dict(target='example.invalid', worker='vps', machine='server',
                    broker='Exness', owner='operator', host_key='SHA256:'+'a'*43))
        with patch.object(transfer.subprocess, 'run') as plink, patch.object(transfer, 'run') as remote:
            plink.return_value.returncode = 0
            remote.return_value = dict(status='checked', payment='sandbox', policies=1,
                                       new_policies=1, new_telegram_file=True, runtime_differences=[])
            stream = StringIO()
            with contextlib.redirect_stdout(stream):
                transfer.remote(args, 'check', b'private-packet')
            command, packet = remote.call_args.args
            self.assertIn(args.host_key, command)
            self.assertIn('default_transaction_read_only=on', command[-1])
            self.assertNotIn('private-packet', ' '.join(command)+stream.getvalue())
            self.assertEqual(packet, b'private-packet')

    def test_no_repeat_writes_and_no_false_success_on_failed_comparison(self):
        args = ['transfer', 'apply', '--target','example.invalid','--machine','server','--worker','host',
                '--owner','operator','--host-key','SHA256:'+'a'*43]
        with patch.object(sys, 'argv', args), patch.object(transfer, 'package', return_value=b'dummy'), patch.object(
                transfer, 'remote') as remote, contextlib.redirect_stdout(StringIO()), contextlib.redirect_stderr(StringIO()):
            remote.return_value = dict(new_policies=0, new_telegram_file=False)
            self.assertEqual(transfer.main(), 0)
            self.assertEqual(remote.call_count, 1)
            remote.reset_mock()
            remote.return_value['new_policies'] = 1
            self.assertEqual(transfer.main(), 1)
            self.assertEqual([call.args[1] for call in remote.call_args_list], ['check','apply','check'])

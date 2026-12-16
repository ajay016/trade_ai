import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest import skipUnless
from unittest.mock import Mock, patch
from uuid import uuid4

from django.core.exceptions import ValidationError
from django.test import SimpleTestCase, override_settings

from .publisher_setup import TELEGRAM_FIELDS, telegram_process, validate_collector


@skipUnless(os.name == "posix", "Uses the Linux central Python interpreter")
class LinuxCollectorValidationTests(SimpleTestCase):
    @override_settings(WORKER_GATEWAY_ENABLED=True,LIVE_SIGNALS_ENABLED=True)
    def test_supervisor_waits_for_settings_and_finished_login(self):
        from .management.commands import product_signal_collector as collector
        with TemporaryDirectory() as root, self.settings(BASE_DIR=Path(root)/'web'), patch.object(
                collector,'telegram_process',return_value=(sys.executable,{})) as env, patch.object(
                collector,'prepared_publisher',return_value=('waiting_for_routes',None)) as publisher:
            self.assertEqual(collector.readiness(),('waiting_for_telegram_settings',None))
            env.return_value=(sys.executable,dict.fromkeys(TELEGRAM_FIELDS,'fixture'))
            self.assertEqual(collector.readiness(),('waiting_for_telegram_login',None))
            folder=Path(root)/'data/product_platform/telegram_collector'
            folder.mkdir(parents=True)
            (folder/'telegram.session').touch()
            (folder/'web-login.json').touch()
            self.assertEqual(collector.readiness(),('waiting_for_telegram_login',None))
            publisher.assert_not_called()
            (folder/'web-login.json').unlink()
            self.assertEqual(collector.readiness(),('waiting_for_routes',None))
            (folder/'collector.stop').touch()
            self.assertEqual(collector.readiness(),('stopped_by_owner',None))

    @override_settings(REMOTE_WORKER_ORIGIN='https://gateway.example.invalid')
    def test_revocation_ends_child_and_discards_ephemeral_route_file(self):
        from .management.commands import product_signal_collector as collector
        key=Mock(pk=uuid4(),encrypted_secret='encrypted')
        with patch.object(collector,'validate_collector'), patch.object(collector,'cipher') as cipher, patch.object(
                collector,'telegram_process',return_value=(sys.executable,{})), patch.object(
                collector,'close_old_connections'), patch.object(collector,'readiness',return_value=('waiting_for_owner',None)), patch.object(
                collector.subprocess,'Popen') as launch:
            cipher.return_value.decrypt.return_value=b'private-key'
            child=launch.return_value
            child.poll.return_value=None
            collector.collect_prepared({'-1000000000011':1},key,sleep=lambda _:None)
            child.terminate.assert_called_once()
            child.wait.assert_called_once()
            args=launch.call_args.args[0]
            self.assertNotIn('private-key',' '.join(args))
            self.assertEqual(launch.call_args.kwargs['env'],{'PRODUCT_PUBLISHER_HMAC_SECRET':'private-key'})
            self.assertFalse(Path(args[-1]).exists())

    def test_login_and_validation_share_only_the_telegram_fields(self):
        from portal.telegram_login import run_step

        with TemporaryDirectory() as folder, patch.dict(os.environ, {}, clear=False):
            for name in TELEGRAM_FIELDS:
                os.environ.pop(name, None)
            envfile = Path(folder) / 'collector.env'
            envfile.write_text(
                'P2_API_ID=1\nP2_API_HASH=' + '0' * 32 +
                '\nP2_CHANNELS=\'{"fixture":-1000000000011}\'\nP2_RETENTION_DAYS=10\n'
                'P2_TERMS_REVIEWED_ON=2026-01-01\nPRODUCT_PUBLISHER_HMAC_SECRET=private\n'
                'P2_UNKNOWN=secret\n', encoding='utf-8')
            with patch('operations.publisher_setup.COLLECTOR_SETTINGS', envfile):
                validate_collector({-1000000000011: 1}, 'https://gateway.example.invalid', str(uuid4()))
                os.environ.update(P2_API_ID='2', WEB_SECRET_KEY='private', OPENAI_API_KEY='private')
                with patch('portal.telegram_login.subprocess.run') as call:
                    call.return_value.stdout = b'{"status":"disconnected"}'
                    self.assertEqual(run_step('check', 'a' * 32, ''), 'disconnected')
                    self.assertEqual(call.call_args.args[0],
                                     [sys.executable, '-m', 'trading_app.services.product_telegram_login'])
                    env = call.call_args.kwargs['env']
                    self.assertEqual(env['P2_API_ID'], '2')
                    self.assertIn('PYTHONPATH', env)
                    self.assertEqual({k for k in env if k.startswith('P2_')}, set(TELEGRAM_FIELDS))
                    self.assertFalse({'PRODUCT_PUBLISHER_HMAC_SECRET', 'WEB_SECRET_KEY', 'OPENAI_API_KEY'} & env.keys())

    def test_missing_collector_file_preserves_development_settings(self):
        with TemporaryDirectory() as folder, patch.dict(os.environ, P2_API_ID='3'), patch(
                'operations.publisher_setup.COLLECTOR_SETTINGS', Path(folder) / 'absent'):
            interpreter, env = telegram_process()
            self.assertEqual(interpreter, sys.executable)
            self.assertEqual(env['P2_API_ID'], '3')

    @patch.dict(os.environ, {
        "P2_API_ID": "1", "P2_API_HASH": "0" * 32,
        "P2_CHANNELS": '{"fixture":-1000000000011}', "P2_RETENTION_DAYS": "1",
        "P2_TERMS_REVIEWED_ON": "2026-01-01",
    })
    def test_local_subprocess_checks_allowlist_without_connecting(self):
        origin, key = "https://gateway.example.invalid", str(uuid4())
        validate_collector({-1000000000011: 1}, origin, key)
        with self.assertRaisesMessage(ValidationError, "allowlist"):
            validate_collector({-1000000000022: 1}, origin, key)

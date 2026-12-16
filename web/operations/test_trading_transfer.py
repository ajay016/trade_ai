"""End-to-end fixture imports into a disposable test DB and private settings directory."""
from copy import deepcopy
from dataclasses import asdict
import os
import sys
from unittest import skipUnless
from unittest.mock import patch

from django.conf import settings
from django.core.exceptions import PermissionDenied
from django.test import TestCase, override_settings
from dotenv import dotenv_values

from worker_gateway.models import HostConnection, Worker, Credential
from . import account_configuration as config
from . import trading_transfer as transfer
from .automation import preset_for
from .models import (AccountRuntimeControl, AccountExecutionApproval, BrokerAutomationPreset,
                     BrokerTerminalTemplate, LiveSignalRoute)
from .test_provisioning import PreparationFixtures


@skipUnless(os.name == 'posix', 'The deployment target uses Linux ownership and mode bits')
@override_settings(REMOTE_WORKER_ORIGIN='https://gateway.example.invalid:18445', NOWPAYMENTS_ENVIRONMENT='sandbox')
class TradingTransferTests(PreparationFixtures, TestCase):
    def setUp(self):
        super().setUp()
        sys.path.insert(0, str(settings.BASE_DIR.parent / 'src'))
        self.addCleanup(sys.path.pop, 0)
        from trading_app.p2.demo.account_adapter import AccountSettings
        from .fleet import register_host
        policy = AccountSettings(expected_server='Exness-MT5Trial14', broker_symbol='XAUUSDm',
            lots_per_allocation='0.01', max_combined_risk_usd='30', loss_limit_usd='50',
            max_spread='1', max_entry_deviation='1', slippage_buffer='0', cost_buffer_usd='0',
            max_signal_age_seconds='10', max_quote_age_seconds='1')
        self.template.broker = '*'
        self.template.save()
        self.row = BrokerAutomationPreset.objects.create(template=self.template, server='exness-mt5trial14',
            actor=self.root, policy=dict(version=1, settings=asdict(policy), settings_digest=policy.digest,
            origin='https://source.example.invalid', providers={'-1000000000011':'fixture'},
            source_clock='utc', retention_days=10))
        self.host = register_host('dest', 'mt5_readonly', 3, 1)
        HostConnection.objects.create(host=self.host, worker=Worker.objects.create(label='fixture'))
        self.target = BrokerTerminalTemplate.objects.create(host=self.host, broker='exness',
            sha256='0'*64, size=123, actor=self.root)
        self.values = {'P2_API_ID':'1', 'P2_API_HASH':'a'*32, 'P2_CHANNELS':'{"fixture":-1000000000011}',
                       'P2_TERMS_REVIEWED_ON':'2026-01-01', 'P2_RETENTION_DAYS':'10'}
        self.source = transfer.export_reviewed('exness')
        self.path = self.folder / 'collector.env'
        override = override_settings(ACCOUNT_RUNTIME_ROOT=self.folder/'runtime')
        override.enable()
        self.addCleanup(override.disable)

    def packet(self):
        data = dict(source=self.source, telegram=self.values)
        return config.encoded(dict(data=data, digest=config.digest(data)))

    def load(self, apply=True, actor=None, raw=None):
        return transfer.import_reviewed(actor or self.root, 'dest', 'exness', raw or self.packet(),
                                        apply=apply, path=self.path, gid=os.getgid())

    def test_check_apply_repeat_and_original_scope(self):
        self.assertNotIn('origin', self.source['records'][0]['policy'])
        self.assertEqual(self.load(False)['new_policies'], 1)
        self.assertFalse(self.path.exists())
        self.assertFalse(BrokerAutomationPreset.objects.filter(template=self.target).exists())
        self.assertEqual(self.load()['new_policies'], 1)
        self.assertEqual(self.path.stat().st_mode & 0o777, 0o640)
        before = self.path.stat().st_ino
        self.assertEqual(dict(dotenv_values(self.path, interpolate=False)), self.values)
        self.assertFalse(self.load()['new_telegram_file'])
        self.assertEqual(self.path.stat().st_ino, before)
        self.assertEqual(self.load(False)['new_policies'], 0)
        preset = BrokerAutomationPreset.objects.get(template=self.target)
        self.assertEqual(preset.server, self.row.server)
        self.assertEqual(preset.policy, dict(self.row.policy, origin=settings.REMOTE_WORKER_ORIGIN))
        self.assertEqual(preset.renew_while_active, self.row.renew_while_active)
        self.assertEqual(transfer.export_reviewed('exness'), self.source)
        self.row.delete()
        for env, server in [('demo','Exness-MT5Trial17'), ('live','Exness-MT5Real7')]:
            self.a.broker, self.a.environment, self.a.server = 'Exness', env, server
            with patch('operations.capacity.fits',return_value=True):
                self.assertEqual(preset_for(self.a), preset)
        for model in (LiveSignalRoute, AccountExecutionApproval, AccountRuntimeControl, Credential):
            self.assertFalse(model.objects.exists())

    def test_no_payment_secrets_or_account_fields(self):
        self.values['WEB_NOWPAYMENTS_API_KEY'] = 'never'
        with self.assertRaises(transfer.TransferError):
            self.load()
        del self.values['WEB_NOWPAYMENTS_API_KEY']
        self.source['records'][0]['policy']['key_id'] = 'never'
        with self.assertRaises(transfer.TransferError):
            self.load()
        self.assertFalse(self.path.exists())

    def test_new_worker_inherits_same_scope_and_conflicting_override_stops_import(self):
        from .worker_release import apply_reviewed_preset
        from .fleet import register_host
        with patch.dict(os.environ, P2_API_ID='2'), self.assertRaises(transfer.TransferError):
            self.load()
        self.assertFalse(self.path.exists())
        self.load()
        original = BrokerAutomationPreset.objects.get(template=self.target)
        second = register_host('second', 'mt5_readonly', 2, 1)
        HostConnection.objects.create(host=second, worker=Worker.objects.create(label='other'))
        with patch('operations.worker_release.compatible_presets', return_value=BrokerAutomationPreset.objects.all()):
            copy = apply_reviewed_preset(self.root, second.pk, original.pk)
            self.assertEqual(copy.server, self.row.server)
            self.assertEqual(copy.policy, original.policy)
            self.assertEqual(copy, apply_reviewed_preset(self.root, second.pk, original.pk))
        self.assertFalse(BrokerAutomationPreset.objects.filter(server='*').exists())

    def test_reject_bad_digest_and_tampering(self):
        with self.assertRaises(transfer.TransferError):
            self.load(raw=self.packet().replace(b'Trial14',b'Trial16'))
        self.source['records'][0]['policy']['settings']['max_spread'] = '100'
        with self.assertRaises(transfer.TransferError):
            self.load()
        self.assertFalse(self.path.exists())

    def test_no_unauthorized_or_production_payment_target(self):
        with self.assertRaises(PermissionDenied):
            self.load(actor=self.user)
        with self.settings(NOWPAYMENTS_ENVIRONMENT='production'), self.assertRaises(transfer.TransferError):
            self.load()
        self.assertFalse(self.path.exists())

    def test_existing_file_and_mismatched_channel(self):
        self.path.write_text('P2_API_ID=2\n')
        self.path.chmod(0o640)
        with self.assertRaises(transfer.TransferError):
            self.load()
        self.assertEqual(self.path.read_text(), 'P2_API_ID=2\n')
        self.values['P2_CHANNELS'] = '{"fixture":-1000000000022}'
        with self.assertRaises(transfer.TransferError):
            self.load()
        self.assertFalse(BrokerAutomationPreset.objects.filter(template=self.target).exists())

    def test_duplicate_sources_must_agree(self):
        other = deepcopy(self.row.policy)
        other['retention_days'] = 3
        BrokerAutomationPreset.objects.create(template=self.target, server=self.row.server,
            actor=self.root, policy=other)
        with self.assertRaises(transfer.TransferError):
            transfer.export_reviewed('exness')
        with self.assertRaises(transfer.TransferError):
            self.load()
        self.assertFalse(self.path.exists())

    def test_refuse_active_automation(self):
        AccountRuntimeControl.objects.create(account=self.a, desired='running')
        with self.assertRaises(transfer.TransferError):
            self.load()
        self.assertFalse(self.path.exists())

    def test_rollback_on_install_error(self):
        with patch.object(transfer, '_publish', side_effect=OSError), self.assertRaises(OSError):
            self.load()
        self.assertFalse(BrokerAutomationPreset.objects.filter(template=self.target).exists())
        self.assertFalse(self.path.exists())

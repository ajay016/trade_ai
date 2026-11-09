import importlib.util
import os
from pathlib import Path
from unittest.mock import Mock,patch
from django.test import SimpleTestCase

spec=importlib.util.spec_from_file_location('acceptance_runner',Path(__file__).resolve().parents[1]/'scripts/demo_pair_acceptance.py')
runner=importlib.util.module_from_spec(spec);spec.loader.exec_module(runner)


class DemoAcceptanceIsolationTests(SimpleTestCase):
    def test_only_selected_accounts_are_checked_for_intent_and_lease(self):
        from operations.models import AccountRuntimeControl,AccountLease
        controls=Mock();leases=Mock()
        controls.filter.return_value.exclude.return_value.exists.return_value=False
        leases.filter.return_value.exists.return_value=False
        with patch.object(AccountRuntimeControl,'objects',controls),patch.object(AccountLease,'objects',leases):
            self.assertTrue(runner.source_workers_idle(['selected-demo']))
        controls.filter.assert_called_once_with(account_id__in=['selected-demo'])
        self.assertEqual(leases.filter.call_args.kwargs['account_id__in'],['selected-demo'])

    def test_selected_running_account_or_live_lease_blocks_acceptance(self):
        from operations.models import AccountRuntimeControl,AccountLease
        for running,leased in ((True,False),(False,True)):
            controls=Mock();leases=Mock()
            controls.filter.return_value.exclude.return_value.exists.return_value=running
            leases.filter.return_value.exists.return_value=leased
            with patch.object(AccountRuntimeControl,'objects',controls),patch.object(AccountLease,'objects',leases):
                self.assertFalse(runner.source_workers_idle(['selected-demo']))

    def test_test_gateway_refuses_operational_database(self):
        with patch.dict(os.environ,{'WEB_DB_NAME':'product','WEB_DB_PORT':'5432'}):
            with self.assertRaisesRegex(RuntimeError,'Isolated acceptance database required'):
                runner.isolated_gateway()

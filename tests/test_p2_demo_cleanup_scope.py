"""Cleanup selection never touches terminals outside its named acceptance run."""
import importlib.util
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock,patch
from uuid import uuid4


class CleanupScopeTests(TestCase):
    def test_selected_account_only_and_missing_account_refused(self):
        spec=importlib.util.spec_from_file_location('cleanup_test',Path(__file__).resolve().parents[1]/'web/scripts/close_demo_acceptance_positions.py')
        module=importlib.util.module_from_spec(spec)
        native=Mock();native.initialize.return_value=False
        with patch.dict('sys.modules',{'MetaTrader5':native}):spec.loader.exec_module(module)
        with TemporaryDirectory() as folder,patch.dict(os.environ,{'WEB_ACCOUNT_FINGERPRINT_KEY':'k'*32}):
            module.ROOT=Path(folder);run='acceptance_demo_20261109_190218_575309'
            base=module.ROOT/'data/product_platform/acceptance'/run/'runtime'
            selected=str(uuid4());other=str(uuid4())
            for account in (other,selected):
                workspace=base/'workspaces'/account;workspace.mkdir(parents=True)
                (workspace/'native.json').write_text('{"attempts":{}}')
                binding={'account_id':account,'identity_fingerprint':'proof','terminal_path':account+'.exe'}
                (workspace/'binding.json').write_text(json.dumps(binding))
                (base/'configs').mkdir(exist_ok=True)
                (base/'configs'/(account+'.json')).write_text(json.dumps({'binding':binding}))
            with self.assertRaisesRegex(ValueError,'not in this acceptance run'):
                module.close_test_positions(run,str(uuid4()))
            native.initialize.assert_not_called()
            with self.assertRaisesRegex(ValueError,'terminal unavailable'):
                module.close_test_positions(run,selected,running=lambda _:True)
            native.initialize.assert_called_once_with(selected+'.exe',timeout=5000)
            native.order_send.assert_not_called()

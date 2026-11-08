"""Permission verification must bind real/demo mode before and after observation."""
import hashlib
import hmac
import json
from pathlib import Path
import sys
from types import SimpleNamespace as Bag
from unittest import TestCase
from unittest.mock import Mock

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'web'))
from operations.trading_terminal_probe import inspect


class TerminalModeTests(TestCase):
    def test_both_modes_verify_permissions_without_sending_or_switching_accounts(self):
        path=(Path(__file__).resolve().parent/'synthetic-terminal'/'terminal64.exe')
        key='synthetic-key-32-bytes-for-tests-only'
        identity=hmac.new(key.encode(),json.dumps(['fixture','fixture-server','123']).encode(),hashlib.sha256).hexdigest()
        for environment,mode in [('demo',0),('live',2)]:
            with self.subTest(environment=environment):
                account=Bag(login=123,server='Fixture-Server',trade_mode=mode,trade_allowed=True,trade_expert=True)
                mt5=Mock()
                mt5.initialize.return_value=True
                mt5.terminal_info.return_value=Bag(path=str(path.parent),data_path=str(path.parent),connected=True)
                mt5.account_info.return_value=account
                mt5.positions_get.return_value=[];mt5.orders_get.return_value=[]
                job=dict(broker='Fixture',server='Fixture-Server',key=key,fingerprint=identity,environment=environment)
                _,exposure=inspect(mt5,path,job,portable=True)
                mt5.initialize.assert_called_once_with(str(path),portable=True,timeout=8000)
                self.assertFalse(exposure)
                mt5.order_send.assert_not_called();mt5.login.assert_not_called()
                account.trade_mode=2 if mode==0 else 0
                with self.assertRaisesRegex(ValueError,'IDENTITY_MISMATCH'):inspect(mt5,path,job,portable=True)
                account.trade_mode=mode
                switched=Bag(**{**vars(account),'trade_mode':2 if mode==0 else 0})
                mt5.account_info.side_effect=[account,switched]
                with self.assertRaisesRegex(ValueError,'EXPOSURE_UNKNOWN'):inspect(mt5,path,job,portable=True)
                mt5.order_send.assert_not_called()

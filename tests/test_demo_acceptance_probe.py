"""Acceptance must never confuse a login, stale quote or wrong account with readiness."""
from datetime import datetime, timezone, timedelta
import importlib.util
from pathlib import Path
from types import SimpleNamespace as NS
from unittest import TestCase
from unittest.mock import Mock, patch
from trading_app.p2.demo.account_adapter import identity_fingerprint

spec=importlib.util.spec_from_file_location('demo_acceptance_probe',Path(__file__).resolve().parents[1]/'web/scripts/demo_acceptance_probe.py')
module=importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class AcceptanceProbeTests(TestCase):
    def setUp(self):
        self.now=datetime(2026,11,7,12,tzinfo=timezone.utc)
        self.path=str(Path('demo-terminal/terminal64.exe').resolve())
        self.policy=dict(broker_name='Exness',expected_server='Demo-Server',broker_symbol='XAUUSDm',max_quote_age_seconds='5')
        self.key='a'*32
        self.manifest=dict(settings=self.policy,source_clock='utc',binding=dict(terminal_path=self.path,
            identity_fingerprint=identity_fingerprint(NS(**self.policy),123,self.key.encode())))
        self.mt5=Mock(ACCOUNT_TRADE_MODE_DEMO=0)
        self.mt5.initialize.return_value=True
        self.mt5.account_info.return_value=NS(trade_mode=0,server='Demo-Server',login=123,trade_allowed=True,trade_expert=True)
        self.mt5.terminal_info.return_value=NS(path=str(Path(self.path).parent),connected=True,trade_allowed=True)
        self.mt5.positions_get.return_value=()
        self.mt5.orders_get.return_value=()
        self.mt5.symbol_info_tick.return_value=NS(bid=4000,ask=4000.2,time_msc=int(self.now.timestamp()*1000))

    def result(self):
        result=module.probe(self.mt5,self.manifest,self.key,now=self.now,running=lambda _:True)
        self.mt5.order_send.assert_not_called()
        self.mt5.order_check.assert_not_called()
        return result

    def test_fresh_quote_is_not_a_fill(self):
        self.assertEqual(self.result()['status'],'FRESH_DEMO_QUOTE')
        self.mt5.shutdown.assert_called_once()

    def test_clock_sampled_after_tick_ipc(self):
        order=[]
        quote=self.mt5.symbol_info_tick.return_value
        self.mt5.symbol_info_tick.side_effect=lambda _: (order.append('tick') or quote)
        with patch.object(module,'datetime',wraps=datetime) as clock:
            clock.now.side_effect=lambda _: (order.append('clock') or self.now)
            result=module.probe(self.mt5,self.manifest,self.key,running=lambda _:True)
        self.assertEqual(result['status'],'FRESH_DEMO_QUOTE')
        self.assertEqual(order,['tick','clock'])
        self.mt5.order_send.assert_not_called()

    def test_inspection_keeps_nonflat_status_and_never_sends(self):
        self.mt5.positions_get.return_value=[NS(identifier=42,ticket=42,type=0,symbol='XAUUSDm',
            volume=.02,price_open=3999.,sl=3990.,tp=4010.)]
        self.mt5.symbol_info.return_value=NS(trade_tick_size=.001,trade_stops_level=10,
                                           trade_freeze_level=5,point=.001)
        result=module.probe(self.mt5,self.manifest,self.key,now=self.now,running=lambda _:True,inspect_exposure=True)
        self.assertEqual(result['status'],'ACCOUNT_NOT_FLAT')
        self.assertEqual(result['quote_status'],'FRESH_DEMO_QUOTE')
        self.assertEqual(result['position_details'][0]['identifier'],42)
        self.assertAlmostEqual(result['stops_distance'],.01)
        self.mt5.order_send.assert_not_called();self.mt5.order_check.assert_not_called()

    def test_missing_terminal_is_not_started_by_read_only_probe(self):
        result=module.probe(self.mt5,self.manifest,self.key,now=self.now,running=lambda _:False)
        self.assertEqual(result['status'],'TERMINAL_UNAVAILABLE')
        self.mt5.initialize.assert_not_called()

    def test_weekend_future_and_missing_quotes(self):
        for age in (6,3600,-1):
            self.mt5.symbol_info_tick.return_value.time_msc=int((self.now-timedelta(seconds=age)).timestamp()*1000)
            self.assertEqual(self.result()['status'],'STALE_QUOTE')
        self.mt5.symbol_info_tick.return_value=None
        self.assertEqual(self.result()['status'],'QUOTE_UNAVAILABLE')

    def test_broker_clock_applied_without_changing_policy(self):
        self.manifest['source_clock']='icmarkets-server'
        self.mt5.symbol_info_tick.return_value.time_msc+=2*3600*1000
        self.assertEqual(self.result()['status'],'FRESH_DEMO_QUOTE')

    def test_wrong_login_real_mode_and_different_terminal_are_rejected(self):
        account=self.mt5.account_info.return_value
        for attr,value in [('login',999),('trade_mode',2),('server','Other')]:
            original=getattr(account,attr);setattr(account,attr,value)
            self.assertEqual(self.result()['status'],'DEMO_IDENTITY_MISMATCH')
            setattr(account,attr,original)
        self.mt5.terminal_info.return_value.path=str(Path(self.path).parent/'other')
        self.assertEqual(self.result()['status'],'DEMO_IDENTITY_MISMATCH')

    def test_exposure_must_be_known_and_flat(self):
        self.mt5.positions_get.return_value=None
        self.assertEqual(self.result()['status'],'EXPOSURE_UNAVAILABLE')
        self.mt5.positions_get.return_value=[NS(ticket=42)]
        self.assertEqual(self.result()['status'],'ACCOUNT_NOT_FLAT')
        self.mt5.positions_get.return_value=()
        self.mt5.orders_get.return_value=[NS(ticket=43)]
        self.assertEqual(self.result()['status'],'ACCOUNT_NOT_FLAT')

    def test_permission_and_connect_failures_do_not_send(self):
        self.mt5.terminal_info.return_value.trade_allowed=False
        self.assertEqual(self.result()['status'],'TRADING_PERMISSION_UNAVAILABLE')
        self.mt5.initialize.return_value=False
        self.assertEqual(self.result()['status'],'TERMINAL_UNAVAILABLE')

    def test_invalid_quote_values_never_qualify(self):
        for field,value in (('bid',float('nan')),('ask',float('inf')),('time_msc',0)):
            quote=self.mt5.symbol_info_tick.return_value
            previous=getattr(quote,field);setattr(quote,field,value)
            self.assertEqual(self.result()['status'],'QUOTE_UNAVAILABLE')
            setattr(quote,field,previous)

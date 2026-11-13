"""Both registered modes use actual execution code with injected MT5 fakes only."""
from dataclasses import replace, asdict
from datetime import timedelta
from uuid import uuid4
from unittest import TestCase
from unittest.mock import patch
import test_p2_account_adapter as fixtures
from trading_app.p2.demo.product_source import ProductMT5Source
from trading_app.p2.demo.engine import plans, account_mode_allowed
from trading_app.p2.demo.account_runtime import RuntimeClient
from trading_app.p2.shadow.quote_capture import CaptureError
import test_p2_account_controller as controller_fixtures
import test_p2_account_messages as message_fixtures


class RealModeControllerTests(controller_fixtures.AccountControllerTests):
    environment='live'


class RealModeMessageTests(message_fixtures.AccountMessageTests):
    environment='live'


import test_p2_account_runtime as runtime_fixtures


class RealModeRuntimeTests(runtime_fixtures.RuntimeTests):
    """Run the activation/reconciliation launcher too, not just order paths."""
    environment='live'


class AccountModeTests(TestCase):
    def test_recovery_keeps_permission_mode_and_legacy_guards_without_sends(self):
        from trading_app.p2.demo.run_control import recover_verified_broker
        for environment in ('demo','live'):
            f=self.fixture(environment)
            facts=f.broker.snapshot()
            for changes,error in (({'terminal_algo_trading':False,'trade_allowed':False},'TERMINAL_ALGO_TRADING_OFF'),
                                  ({'connected':False},'ACCOUNT_OR_TERMINAL_INVALID'),
                                  ({'hedging':False},'ACCOUNT_OR_TERMINAL_INVALID'),
                                  ({'trade_allowed':False},'ACCOUNT_OR_TERMINAL_INVALID'),
                                  ({'execution_environment':'wrong'},'ACCOUNT_OR_TERMINAL_INVALID')):
                with self.subTest(environment=environment,changes=changes), \
                     patch.object(f.broker,'snapshot',return_value=dict(facts,**changes)), \
                     self.assertRaisesRegex(ValueError,error):
                    recover_verified_broker(f.broker,f.settings,f.root/'recovery-test.json',f.clock.now)
            if environment=='live':
                with self.assertRaisesRegex(ValueError,'ACCOUNT_OR_TERMINAL_INVALID'):
                    recover_verified_broker(f.broker,f.f.settings,f.root/'recovery-test.json',f.clock.now)
            f.source.module.account_info().trade_mode=0 if environment=='live' else 2
            with self.assertRaises((ValueError,CaptureError)):
                recover_verified_broker(f.broker,f.settings,f.root/'recovery-test.json',f.clock.now)
            self.assertFalse(f.f.sends)

    def test_pending_orders_cancellation_and_restart_for_both_modes(self):
        for environment in ('demo','live'):
            with self.subTest(environment=environment):
                f=self.fixture(environment)
                f.pending_environment=environment
                f.test_product_pending_pair_cancel_and_restart_do_not_duplicate_orders()

    def fixture(self, environment):
        f=fixtures.AccountAdapterTests();f.setUp();self.addCleanup(f.doCleanups)
        original=asdict(f.settings)
        f.source.module.account_info().trade_mode=2 if environment=='live' else 0
        f.source=ProductMT5Source(f.source.settings,module=f.source.module,clock=f.clock.now,environment=environment)
        f.binding=replace(f.binding,account_id=str(uuid4()),environment=environment)
        f.broker=f.make()
        self.assertEqual(asdict(f.settings),original)
        return f

    def test_same_entry_management_and_failure_scenarios_for_both_modes(self):
        scenarios=[
            'test_actual_native_entry_path_uses_private_ledger_and_fresh_each_allocation',
            'test_tp1_close_sl_to_entry_tp2_update_and_close_are_account_owned',
            'test_lost_ack_restart_never_replays_unknown_entry',
            'test_reject_partial_and_unprotected_fill_keep_second_leg_unsent',
            'test_expiry_between_allocations_and_foreign_grant_never_authorize_send',
            'test_terminal_change_after_construction_prevents_native_send',
            'test_expired_long_lived_changed_operation_and_request_grants_rejected',
        ]
        for environment in ('demo','live'):
            for name in scenarios:
                with self.subTest(environment=environment,scenario=name):
                    f=self.fixture(environment)
                    getattr(f,name)()

    def test_mode_flip_and_legacy_real_snapshot_are_rejected_without_sends(self):
        for environment in ('demo','live'):
            with self.subTest(environment=environment):
                f=self.fixture(environment)
                snapshot=f.broker.snapshot()
                self.assertIs(snapshot['demo'],environment=='demo')
                self.assertTrue(account_mode_allowed(snapshot,f.settings))
                if environment=='live':self.assertFalse(account_mode_allowed(snapshot,f.f.settings))
                f.source.module.account_info().trade_mode=0 if environment=='live' else 2
                with self.assertRaises((ValueError,CaptureError)):f.execute()
                self.assertFalse(f.f.sends)

    def test_rollover_client_validates_binding_and_does_not_expose_secret(self):
        f=self.fixture('live')
        client=RuntimeClient('https://localhost:8443',str(uuid4()),'a'*64,4)
        value=dict(account_id=f.binding.account_id,previous_key_id=client.key_id,key_id=str(uuid4()),
                   secret='b'*64,expires_at=(f.clock.now()+timedelta(days=30)).isoformat())
        updated=client.with_rollover({'credential_rollover':value},f.binding,f.clock.now())
        self.assertEqual(updated.epoch,4)
        self.assertEqual(updated.secret,'b'*64)
        self.assertNotIn('b'*64,repr(updated))
        self.assertEqual(client.secret,'a'*64)
        for changes in ({'account_id':str(uuid4())},{'previous_key_id':str(uuid4())},
                        {'key_id':client.key_id},{'secret':'invalid'}, {'expires_at':f.clock.now().isoformat()}):
            with self.subTest(changes=list(changes)),self.assertRaisesRegex(ValueError,'ROLLOVER_INVALID'):
                client.with_rollover({'credential_rollover':dict(value,**changes)},f.binding,f.clock.now())
        self.assertFalse(f.f.sends)


import test_p2_account_close_all as close_fixtures


class RealModeCloseTests(close_fixtures.CloseAllTests):
    def setUp(self):
        super().setUp()
        self.b.product_binding.environment="live"
        self.m.account_info.return_value.trade_mode=2

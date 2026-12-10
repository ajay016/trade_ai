"""Shared demo/live execution code, injected broker only; no native MT5 import."""
from decimal import Decimal
from unittest import TestCase
from unittest.mock import patch

import test_p2_account_modes as modes
import test_p2_account_controller as controllers
from trading_app.p2.demo.native_groups import NativeGroups
from trading_app.p2.demo.run_control import recover_verified_broker


class ZeroMarginRecoveryTests(TestCase):
    def test_first_connection_at_zero_and_restart_preserve_entry_guard(self):
        from dataclasses import replace
        from uuid import uuid4
        from trading_app.p2.demo.equity_sizing import POLICY, PROVIDER_RISK
        from trading_app.p2.demo.account_funds import require_entry_funds
        for environment in ('demo', 'live'):
            with self.subTest(environment=environment):
                f = self.fixture(environment)
                f.settings = replace(f.settings, lots_per_allocation=POLICY, max_combined_risk_usd=PROVIDER_RISK)
                binding = replace(f.binding, account_id=str(uuid4()))
                account = f.source.module.account_info()
                account.equity = account.balance = account.margin_free = 0
                broker = f.make(binding)
                key = broker.account_key()
                for observed in (broker, f.make(binding)):
                    self.assertEqual(observed.account_key(), key)
                    self.assertEqual(Decimal(observed.read()['starting_balance']), 0)
                    with self.assertRaisesRegex(ValueError, 'EQUITY_NOT_POSITIVE'):
                        require_entry_funds(observed.snapshot())
                self.assertFalse(f.f.sends)

    def test_zero_equity_does_not_establish_a_zero_fixed_margin_ceiling(self):
        from dataclasses import replace
        from uuid import uuid4
        f = self.fixture('live')
        binding = replace(f.binding, account_id=str(uuid4()))
        account = f.source.module.account_info()
        account.equity = account.balance = 0
        with self.assertRaisesRegex(ValueError, 'ACCOUNT_OPENING_EQUITY_REQUIRED'):
            f.make(binding)
        self.assertFalse((f.root / binding.account_id / 'native.json').exists())
        self.assertFalse(f.f.sends)

    def fixture(self, environment):
        helper = modes.AccountModeTests()
        self.addCleanup(helper.doCleanups)
        return helper.fixture(environment)

    def test_both_allocations_zero_margin_reconcile_without_duplicate_or_risk_changes(self):
        for environment in ('demo', 'live'):
            with self.subTest(environment=environment):
                f = self.fixture(environment)
                digest = f.settings.digest
                with patch.object(f.source.module, 'order_calc_margin', return_value=0.0):
                    self.assertEqual(f.execute()['state'], 'OPEN_PAIR')
                    result = NativeGroups(f.broker).sync()
                    self.assertEqual(Decimal(result['margin']), 0)
                    self.assertGreater(Decimal(result['risk']), 0)
                    self.assertEqual(f.execute()['state'], 'OPEN_PAIR')
                    self.assertEqual(len(f.f.sends), 2)
                    f.f.close(0, 5); f.f.close(0, 5)
                    result = recover_verified_broker(f.broker, f.settings, f.root/'recovery.json', f.clock.now)
                    self.assertEqual(result['orders_sent_this_command'], 0)
                    self.assertEqual(len(f.f.sends), 2)
                    self.assertEqual(f.settings.digest, digest)

    def test_invalid_broker_margin_never_sends(self):
        for environment in ('demo', 'live'):
            for margin in (None, -1, float('nan'), float('inf'), True):
                with self.subTest(environment=environment, margin=margin):
                    f = self.fixture(environment)
                    with patch.object(f.source.module, 'order_calc_margin', return_value=margin):
                        with self.assertRaises(ValueError): f.execute()
                    self.assertFalse(f.f.sends)
                    self.assertFalse(f.broker.read()['attempts'])

    def test_zero_margin_still_reserves_stop_risk_and_rejects_insufficient_funds(self):
        for environment in ('demo','live'):
            f = self.fixture(environment)
            f.source.module.account_info().margin_free = 1
            with patch.object(f.source.module,'order_calc_margin',return_value=0.0):
                result = f.execute()
                self.assertEqual(result['state'], 'SETTLED')
                self.assertEqual(result['retry_rejection'], 'P2_DEMO_COMBINED_MARGIN_LIMIT')
                self.assertEqual(result['unsent_allocations'], [1, 2])
            self.assertFalse(f.f.sends)

    def test_zero_equity_closed_account_can_reconcile_but_cannot_enter(self):
        for environment in ('demo', 'live'):
            with self.subTest(environment=environment):
                f = self.fixture(environment)
                with patch.object(f.source.module, 'order_calc_margin', return_value=0.0):
                    f.execute()
                    f.f.close(0, -49.87); f.f.close(0, -49.87)
                    account = f.source.module.account_info()
                    account.equity = account.balance = account.margin_free = 0
                    result = recover_verified_broker(f.broker, f.settings, f.root/'recovery.json', f.clock.now)
                    self.assertEqual(result['status'], 'P2_DEMO_RESTART_CHECK_PASSED')
                    self.assertEqual(result['equity_usd'], '0')
                    self.assertFalse(result['orders_enabled'])
                    from trading_app.p2.demo.engine import plans, candidate
                    with self.assertRaisesRegex(ValueError, 'P2_ACCOUNT_EQUITY_NOT_POSITIVE'):
                        plans(candidate(f.f.row, f.clock.now(), f.settings), f.broker.snapshot(), f.settings, f.clock.now())
                    self.assertEqual(len(f.f.sends), 2)

    def test_signed_observation_does_not_allow_unfunded_entry(self):
        from trading_app.p2.demo.account_funds import require_entry_funds
        for environment in ('demo', 'live'):
            f = self.fixture(environment)
            for equity, free, error in ((-5, -10, 'EQUITY_NOT_POSITIVE'), (100, -1, 'FREE_MARGIN_NEGATIVE')):
                f.source.module.account_info().equity = equity
                f.source.module.account_info().margin_free = free
                facts = f.broker.snapshot()
                self.assertEqual(Decimal(facts['equity_usd']), equity)
                with self.assertRaisesRegex(ValueError, error): require_entry_funds(facts)
            for invalid in (None, float('nan'), float('inf'), True):
                f.source.module.account_info().equity = invalid
                with self.assertRaises(ValueError): f.broker.snapshot()
            self.assertFalse(f.f.sends)

    def test_open_extra_details_and_targeted_management_at_zero_margin(self):
        for environment in ('demo', 'live'):
            for scenario in ('test_first_open_details_tp1_break_even_tp2_and_next_signal',
                             'test_extra_later_details_and_reply_close_only_target_child'):
                with self.subTest(environment=environment, scenario=scenario):
                    f = controllers.AccountControllerTests(); f.environment = environment
                    f.setUp(); self.addCleanup(f.doCleanups)
                    digest = f.b.settings.digest
                    with patch.object(f.m, 'order_calc_margin', return_value=0.0):
                        getattr(f, scenario)()
                    self.assertEqual(f.b.settings.digest, digest)

    def test_lost_response_with_zero_margin_is_not_resent(self):
        for environment in ('demo', 'live'):
            f = self.fixture(environment)
            with patch.object(f.source.module, 'order_calc_margin', return_value=0.0):
                f.test_lost_ack_restart_never_replays_unknown_entry()

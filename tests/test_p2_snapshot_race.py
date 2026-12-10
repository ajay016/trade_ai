"""Production native reconciliation with fills/closures injected between reads."""
from copy import deepcopy
from decimal import Decimal as D
import json
from unittest import TestCase
from unittest.mock import patch
from types import SimpleNamespace as Bag

import test_p2_native_broker as native
import test_p2_pending_native as pending


class SnapshotRaceTests(TestCase):
    def setUp(self):
        self.f = native.NativeBrokerTests()
        self.f.setUp()
        self.addCleanup(self.f.doCleanups)
        self.f.execute()
        self.b = self.f.broker
        # Native account_info returns immutable values, not a live mutable bag.
        self.account = self.f.m.account_info
        self.f.m.account_info = lambda: deepcopy(self.account())

    def test_engine_reuses_only_verified_closures_from_the_current_snapshot(self):
        self.f.close(0, 2)
        with patch.object(self.b, 'evidence', wraps=self.b.evidence) as seen:
            state = self.f.engine.reconcile(self.b, monitoring=True)
        record, = state['signals'].values()
        for leg in record['legs']:
            reads = [call for call in seen.call_args_list if call.args[0] == leg['request']]
            self.assertEqual(len(reads), 1 if leg['status'] == 'CLOSED' else 2)
        self.f.close(0, 3)
        self.assertEqual(next(iter(self.f.engine.reconcile(self.b, monitoring=True)['signals'].values()))['state'], 'SETTLED')

    def test_previously_closed_positions_share_one_exposure_read_in_a_snapshot(self):
        self.f.close(0, 2)
        self.f.close(0, 3)
        self.b.reconcile()
        with patch.object(self.b, 'evidence', wraps=self.b.evidence) as reads:
            result = self.b.snapshot()
        self.assertEqual(result['positions'], [])
        self.assertEqual(reads.call_count, 2)
        positions = [call.kwargs['snapshot_positions'] for call in reads.call_args_list]
        self.assertIsNotNone(positions[0])
        self.assertIs(positions[0], positions[1])

    def test_closed_history_reuse_requires_identical_current_deals_and_no_exposure(self):
        self.f.close(0, 2)
        self.b.reconcile()
        state = self.b.read()
        attempt = next(a for a in state['attempts'].values() if a['status'] == 'CLOSED')
        pos = attempt['position_id']
        deals = {pos:[d for d in self.f.deals if d.position_id == pos]}
        with patch.object(self.b, 'evidence', wraps=self.b.evidence) as reads:
            proof = self.b._ledger_evidence(attempt, state, [], deals)
            self.assertEqual(proof, self.b._ledger_evidence(attempt, state, [], deals))
            self.assertEqual(reads.call_count, 1)
            deals[pos][-1].commission -= 1
            changed = self.b._ledger_evidence(attempt, state, [], deals)
            self.assertNotEqual(changed['net_realized_usd'], proof['net_realized_usd'])
            self.assertEqual(reads.call_count, 2)
            self.b._ledger_evidence(attempt, state, [Bag(identifier=pos)], deals)
            self.assertEqual(reads.call_count, 3)

    def during_evidence(self, action, *, after=False):
        original = self.b.evidence
        fired = []
        def evidence(request, **kwargs):
            if fired:
                return original(request, **kwargs)
            fired.append(True)
            if after:
                result = original(request, **kwargs)
                action()
                return result
            action()
            return original(request, **kwargs)
        return patch.object(self.b, 'evidence', side_effect=evidence)

    def assert_recovered(self, remaining):
        with patch('trading_app.p2.demo.native_broker.time.sleep'):
            result = self.b.snapshot()
        self.assertEqual(len(result['positions']), remaining)
        self.assertAlmostEqual(D(result['balance_usd']), D('100')+D(result['realized_net_usd']), places=8)
        self.assertEqual(len(self.f.sends), 2)
        self.assertFalse(self.f.engine.read()['halted'])
        self.assertEqual(self.b.last_snapshot_diagnostics['outcome'], 'RECOVERED')
        return result

    def test_account_scan_retries_if_native_ledger_changes_during_broker_reads(self):
        from trading_app.p2.storage.journal import atomic_json
        def change_ledger():
            state = self.b.read()
            first = next(iter(state['attempts'].values()))
            first['evidence_checked_at'] = self.f.clock.now().isoformat() + ' (updated)'
            atomic_json(self.b.path, state)
        with self.during_evidence(change_ledger):
            self.assert_recovered(2)

    def test_tp_close_between_balance_and_history(self):
        with self.during_evidence(lambda: self.f.close(0, 6)):
            self.assert_recovered(1)

    def test_sl_close_between_balance_and_history(self):
        with self.during_evidence(lambda: self.f.close(0, -20)):
            self.assert_recovered(1)

    def test_two_closes_between_reads(self):
        def close_pair():
            self.f.close(0, 6)
            self.f.close(0, -20)
        with self.during_evidence(close_pair):
            self.assert_recovered(0)

    def test_close_after_own_evidence_before_account_history(self):
        # Force the account-wide history branch used by an account with deposits.
        self.b.path.with_suffix('.movements.json').write_text(json.dumps(dict(
            account_key=self.b.account_key(), events={}, cashflow_usd='0',
            external_realized_usd='0', external_loss_usd='0')))
        for deal in self.f.deals:
            deal.time_msc = int(self.f.clock.now().timestamp()*1000)
        def close():
            self.f.close(0, 6)
            self.f.deals[-1].time_msc = int(self.f.clock.now().timestamp()*1000)
        with self.during_evidence(close, after=True):
            self.assert_recovered(1)
        self.assertEqual(self.b.last_snapshot_diagnostics['failed_reads'][0]['code'],
                         'P2_DEMO_UNMAPPED_CONTROLLER_DEAL')

    def test_close_after_balanced_fast_path_is_still_detected(self):
        from trading_app.p2.demo import account_movements
        original = account_movements.reconcile
        fired = []
        def reconcile(*args):
            result = original(*args)
            if not fired:
                fired.append(True)
                self.f.close(0, 6)
            return result
        with patch.object(account_movements, 'reconcile', side_effect=reconcile):
            self.assert_recovered(1)

    def test_break_even_close_detected_even_if_balance_unchanged(self):
        with self.during_evidence(lambda: self.f.close(0, .08)):
            self.assert_recovered(1)

    def test_ordinary_floating_price_changes_do_not_retry(self):
        def tick():
            self.f.positions[0].profit = 4
            self.f.m.account.equity += 4
        with self.during_evidence(tick), patch.object(self.b, '_snapshot_once', wraps=self.b._snapshot_once) as read:
            self.b.snapshot()
        self.assertEqual(read.call_count, 1)

    def test_persistent_mismatch_remains_blocked_with_numeric_diagnostics(self):
        self.f.m.account.balance += 10
        with patch('trading_app.p2.demo.native_broker.time.sleep') as sleep:
            with self.assertRaisesRegex(ValueError, 'UNRECONCILED_BALANCE_CHANGE'):
                self.f.engine.reconcile(self.b)
        self.assertEqual(sleep.call_count, 2)
        report = json.loads(self.b.path.with_suffix('.snapshot-check.json').read_text())
        self.assertEqual(report['outcome'], 'BLOCKED')
        self.assertEqual(len(report['failed_reads']), 3)
        self.assertAlmostEqual(float(report['failed_reads'][-1]['unexplained_usd']), 10)
        self.assertNotIn('login', json.dumps(report))
        self.assertEqual(len(self.f.sends), 2)

    def test_identity_error_not_retried(self):
        with patch.object(self.b, '_snapshot_once', side_effect=ValueError('P2_MT5_IDENTITY_CHANGED')) as read:
            with self.assertRaisesRegex(ValueError, 'IDENTITY_CHANGED'):
                self.b.snapshot()
        self.assertEqual(read.call_count, 1)

    def test_external_manual_close_still_requires_explicit_resume(self):
        def external_close():
            self.f.deals.append(Bag(ticket=12345, order=42, position_id=42, magic=0,
                type=1, profit=5, commission=0, swap=0, fee=0,
                time_msc=int(self.f.clock.now().timestamp()*1000)))
            self.f.m.account.balance += 5
        with self.during_evidence(external_close), patch('trading_app.p2.demo.native_broker.time.sleep'):
            with self.assertRaisesRegex(ValueError, 'ACCOUNT_MOVEMENTS_REQUIRE_RESUME'):
                self.b.snapshot()
        self.assertFalse(self.b.path.with_suffix('.movements.json').exists())
        self.assertEqual(len(self.f.sends), 2)

    def test_account_history_lag_recovers_but_persistent_unmapped_deal_blocks(self):
        original = self.b._snapshot_once
        for code in ('P2_DEMO_ACCOUNT_HISTORY_INCOMPLETE', 'P2_DEMO_UNMAPPED_CONTROLLER_DEAL'):
            with self.subTest(code=code):
                with patch.object(self.b, '_snapshot_once', side_effect=[ValueError(code), original()]), \
                        patch('trading_app.p2.demo.native_broker.time.sleep'):
                    self.assertEqual(len(self.b.snapshot()['positions']), 2)
                with patch.object(self.b, '_snapshot_once', side_effect=ValueError(code)) as read, \
                        patch('trading_app.p2.demo.native_broker.time.sleep'):
                    with self.assertRaisesRegex(ValueError, code):
                        self.b.snapshot()
                self.assertEqual(read.call_count, 3)
        self.assertEqual(len(self.f.sends), 2)

    def test_diagnostic_disk_failure_does_not_undo_recovered_snapshot(self):
        with self.during_evidence(lambda: self.f.close(0, 6)), \
                patch('trading_app.p2.demo.native_broker.atomic_json', side_effect=OSError('disk')):
            self.assert_recovered(1)

    def test_continuously_changing_exposure_has_bounded_reads(self):
        with patch.object(self.b, '_snapshot_once', side_effect=ValueError('P2_DEMO_SNAPSHOT_CHANGED')) as read, \
                patch('trading_app.p2.demo.native_broker.time.sleep'):
            with self.assertRaisesRegex(ValueError, 'SNAPSHOT_CHANGED'):
                self.b.snapshot()
        self.assertEqual(read.call_count, 3)
        self.assertEqual(len(self.f.sends), 2)


class PendingSnapshotTests(TestCase):
    def test_pending_fill_during_snapshot_reloads_exposure_without_resend(self):
        f = pending.PendingNativeTests()
        f.setUp()
        self.addCleanup(f.doCleanups)
        f.execute()
        broker = f.f.broker
        original = broker.evidence
        fired = []
        def evidence(request, **kwargs):
            if not fired:
                fired.append(True)
                f.fill(f.pending[0])
            return original(request, **kwargs)
        with patch.object(broker, 'evidence', side_effect=evidence), \
                patch('trading_app.p2.demo.native_broker.time.sleep'):
            facts = broker.snapshot()
        self.assertEqual(len(facts['pending_orders']), 1)
        self.assertEqual(len(facts['positions']), 1)
        self.assertNotEqual(facts['positions'][0]['signal_key'], 'EXISTING_EXPOSURE')
        self.assertEqual(len(f.calls), 2)
        self.assertEqual(broker.last_snapshot_diagnostics['outcome'], 'RECOVERED')

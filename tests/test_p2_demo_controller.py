"""Complete foreground logic against invented signals and fake native responses."""
from dataclasses import replace
from datetime import timedelta
import json
from unittest import TestCase
from unittest.mock import patch

import test_p2_native_broker as fixtures
from trading_app.p2.demo.controller import DemoController, bind_consent, consent, seal, unseal
from trading_app.p2.schemas import CaptureMode, MessageEventKind
from trading_app.p2.shadow.synthetic import message
from trading_app.p2.signals.synthetic import CHAT, PROVIDER
from trading_app.p2.storage.journal import Journal, atomic_json
from trading_app.p2.telegram_gateway.fake_recorder import FakeRecorderSource
from trading_app.services.p2_demo_run import approve, paths, run, revise_delivery


class ControllerTests(TestCase):
    def setUp(self):
        self.f = fixtures.NativeBrokerTests(); self.f.setUp(); self.addCleanup(self.f.doCleanups)
        self.root, self.settings = self.f.root, self.f.settings
        self.secret = b'invented-private-key-for-tests-only'
        self.approval, self.proof = self.root/'approval.json', self.root/'proof.json'
        self.journal = Journal(self.root/'controller.jsonl', {CHAT: PROVIDER})
        consent(self.approval, self.settings, self.secret, self.f.clock.now(), self.settings.digest)
        self.controller = self.make_controller()

    def make_controller(self):
        return DemoController(FakeRecorderSource(), self.journal, self.root/'recorder_status.json', 10,
            broker=self.f.broker, settings=self.settings, report_path=self.root/'controller_report.json',
            clock=self.f.clock.now, approval_path=self.approval, proof_path=self.proof, secret=self.secret,
            expires_at=(self.f.clock.now()+timedelta(hours=1)).isoformat())

    def event(self, mid=1, **kw):
        return message(mid=mid, observed_at=self.f.clock.now(), published_at=self.f.clock.now(), **kw)

    def test_provider_double_size_note_does_not_change_approved_lots(self):
        self.rehearse()
        event = self.event(2)
        event = replace(event, text=event.text + "\nDOUBLE LOTSIZE")
        self.controller.persist([event])
        self.assertEqual(len(self.f.sends), 2)
        self.assertEqual([request['volume'] for request in self.f.sends], [0.01, 0.01])

    def rehearse(self):
        # Seed an independently completed read-only rehearsal for tests of
        # later-session behavior. Startup execution has separate direct tests.
        from trading_app.p2.demo.coordinator import ShadowRecorder
        ShadowRecorder.persist(self.controller, [self.event()])
        revision = next(iter(self.controller.passed_revisions))
        row = self.journal.rows[revision]
        atomic_json(self.proof, seal(dict(account_key=self.f.broker.account_key(),
            settings_digest=self.settings.digest, revision=revision,
            checked_at=row['demo_shadow']['checked_at']), self.secret))
        self.assertTrue(self.controller.proof_valid())
        self.assertEqual(self.f.sends, [])

    def test_first_live_edit_executes_once_and_keeps_provenance(self):
        self.rehearse()
        event = self.event(2, kind=MessageEventKind.EDIT, edited_at=self.f.clock.now())
        event = replace(event, text=event.text.removesuffix('.'))
        self.controller.persist([event])
        self.assertEqual(len(self.f.sends), 2)
        row = next(r for r in self.journal.rows.values() if r['observation']['message_id']==2)
        self.assertEqual(row['observation']['kind'], 'EDIT')
        self.assertIsNotNone(row['observation']['edited_at'])
        self.controller.persist([event])
        self.f.clock.sleep(1)
        self.controller.persist([replace(event, edited_at=self.f.clock.now(), observed_at=self.f.clock.now())])
        self.assertEqual(len(self.f.sends), 2)
        self.assertEqual(self.controller.message_outcomes['EDIT_HAS_PRIOR_SNAPSHOT'], 1)

    def test_first_edit_validates_and_executes_same_signal(self):
        self.controller.persist([self.event(kind=MessageEventKind.EDIT, edited_at=self.f.clock.now())])
        self.assertTrue(self.controller.proof_valid())
        self.assertEqual(len(self.f.sends), 2)

    def test_first_edit_before_session_or_stale_never_executes(self):
        self.rehearse()
        old = self.f.clock.now()-timedelta(seconds=1)
        self.controller.persist([replace(self.event(2, kind=MessageEventKind.EDIT, edited_at=self.f.clock.now()), published_at=old)])
        self.assertEqual(self.controller.message_outcomes['EDIT_PREDATES_SESSION'], 1)
        event = self.event(3, kind=MessageEventKind.EDIT, edited_at=self.f.clock.now())
        self.f.clock.sleep(float(self.settings.max_signal_age_seconds)+1)
        self.controller.persist([replace(event, observed_at=self.f.clock.now(), edited_at=self.f.clock.now())])
        self.assertFalse(self.f.sends)
        self.assertEqual(self.controller.message_outcomes['P2_DEMO_STALE_SIGNAL'], 1)

    def test_edited_backfill_is_not_a_new_live_entry(self):
        self.rehearse()
        event = self.event(2, capture_mode=CaptureMode.BACKFILL, kind=MessageEventKind.EDIT, edited_at=self.f.clock.now())
        self.controller.persist([event])
        self.controller.persist([replace(event, capture_mode=CaptureMode.LIVE)])
        self.assertFalse(self.f.sends)

    def test_status_exposes_exact_parse_failure(self):
        self.rehearse()
        self.controller.persist([replace(self.event(2), text=self.event(2).text+'\nUNKNOWN INSTRUCTION')])
        self.controller.last_roundtrip = self.f.clock.now().isoformat()
        self.controller.status('CONNECTED_IDLE')
        report = json.loads(self.controller.report_path.read_text())
        self.assertEqual(report['reasons']['UNRECOGNIZED_SIGNAL_FOOTER'], 1)
        self.assertEqual(report['last_message_decision']['parse_reason'], 'UNRECOGNIZED_SIGNAL_FOOTER')
        self.assertEqual(report['controller_version'], 'signal-risk-5')
        self.assertFalse(self.f.sends)

    def test_known_adverse_fill_monitored_then_later_signal_executes(self):
        self.rehearse()
        send=self.f.m.order_send
        def slipped(request):
            result=send(request)
            if len(self.f.sends)==1:
                self.f.positions[-1].price_open += .359
                self.f.deals[-1].price += .359
            return result
        self.f.m.order_send=slipped
        self.controller.persist([self.event(2)])
        self.assertEqual(len(self.f.sends),2)
        record=next(iter(self.controller.engine.read()['signals'].values()))
        self.assertEqual(record['state'],'OPEN_PAIR')
        self.assertEqual(record['legs'][0].get('fill_warning'),'P2_DEMO_SLIPPAGE_EXCEEDED')
        self.assertFalse(self.controller.engine.read()['halted'])
        self.controller.reconcile()
        self.assertIsNone(self.controller.execution_error)
        self.assertEqual(self.controller.group_reservations['status'],'RECONCILED')
        self.controller.persist([self.event(3)])
        self.assertEqual(len(self.f.sends),2)  # Legacy fixture has no concurrency approval.
        self.f.close(0,3.82)
        self.f.close(0,3.82)
        self.controller.reconcile()
        self.assertEqual(next(iter(self.controller.engine.read()['signals'].values()))['state'],'SETTLED')
        self.controller.persist([self.event(4)])
        self.assertEqual(len(self.f.sends),4)
        self.assertFalse(self.controller.engine.read()['halted'])

    def test_report_sharing_violation_does_not_stop_next_signal(self):
        from pathlib import Path
        from trading_app.p2.storage.cache_cleanup import pending
        self.rehearse()
        self.journal.path=self.root/'data/p2/raw/journal.jsonl'
        self.journal.path.parent.mkdir(parents=True)
        self.journal.compact()
        folder=self.root/'data/p2/reports/exit_comparison';folder.mkdir(parents=True)
        locked=folder/'index.html';locked.write_text('private cached report')
        unlink=Path.unlink
        def deny(path,*a,**kw):
            if path==locked:
                error=PermissionError('injected sharing violation');error.winerror=32
                raise error
            return unlink(path,*a,**kw)
        with patch.object(Path,'unlink',deny), patch('trading_app.p2.storage.cache_cleanup.time.sleep'):
            self.controller.persist([self.event(2)])
            self.assertEqual(len(self.f.sends),2)
            self.assertFalse(self.journal.failed)
            self.assertEqual(pending(self.journal.path),['exit_comparison'])
            self.f.close(0,4);self.f.close(0,8)
            self.controller.reconcile()
            self.controller.persist([self.event(3)])
            self.assertEqual(len(self.f.sends),4)
        self.assertEqual(pending(self.journal.path,retry=True),[])
        self.assertFalse(locked.exists())

    def test_first_signal_executes_two_protected_legs(self):
        self.controller.persist([self.event()])
        self.assertEqual(len(self.f.sends), 2)
        self.assertEqual([r['tp'] for r in self.f.sends], [3010,3020])
        self.assertTrue(all(r['sl'] == 2990 and r['volume'] == .01 for r in self.f.sends))
        self.controller.last_roundtrip = self.f.clock.now().isoformat()
        self.controller.status('CONNECTED_IDLE')
        self.assertEqual(json.loads(self.controller.report_path.read_text())['submission_attempts_total'], 2)

    def test_batch_executes_first_and_checks_exposure_before_second(self):
        self.controller.persist([self.event(), self.event(2)])
        self.assertTrue(self.controller.proof_valid())
        self.assertEqual(len(self.f.sends), 2)
        self.assertEqual(self.controller.execution_reasons['P2_DEMO_RECONCILIATION_REQUIRED'], 1)

    def test_restart_deduplication_and_loss_reconciliation(self):
        self.rehearse(); self.controller.persist([self.event(2)])
        self.f.close(0, -11); self.f.close(0, -11)
        restarted = self.make_controller()
        restarted.reconcile()
        self.assertGreater(float(restarted.result['loss_used_usd']), 22)
        self.assertEqual(next(iter(restarted.engine.read()['signals'].values()))['state'], 'SETTLED')
        restarted.persist([self.event(2)])
        self.assertEqual(len(self.f.sends), 2)

    def test_deleted_proof_revalidates_and_executes_next_signal(self):
        self.rehearse()
        self.journal.redact([next(iter(self.journal.rows.values()))['key']])
        self.assertFalse(self.controller.proof_valid())
        self.controller.persist([self.event(2)])
        self.assertEqual(len(self.f.sends), 2)

    def test_backfill_edit_and_pre_session_are_never_trades(self):
        self.rehearse()
        self.controller.persist([self.event(2, capture_mode=CaptureMode.BACKFILL)])
        self.controller.persist([self.event(3), self.event(3, kind=MessageEventKind.EDIT, edited_at=self.f.clock.now(),
            body=message().text.replace('2990','2989'))])
        self.controller.persist([message(mid=4, observed_at=self.f.clock.now()-timedelta(seconds=1),
                                         published_at=self.f.clock.now()-timedelta(seconds=1))])
        self.assertFalse(self.f.sends)

    def test_approval_tampering_and_settings_changes_block(self):
        value = unseal(self.approval, self.secret)
        value['settings_digest'] = 'changed'
        atomic_json(self.approval, {'value': value, 'signature': '0'*64})
        with self.assertRaisesRegex(ValueError, 'APPROVAL_INVALID'): self.make_controller()
        with self.assertRaisesRegex(ValueError, 'NOT_APPROVED'):
            consent(self.root/'bad.json', self.settings, self.secret, self.f.clock.now(), 'bad')

    def test_account_binding_and_repeated_approval_preserved(self):
        value = consent(self.approval, self.settings, self.secret, self.f.clock.now(), self.settings.digest)
        self.assertEqual(value['account_key'], self.f.broker.account_key())
        value['account_key'] = 'different'
        atomic_json(self.approval, seal(value, self.secret))
        with self.assertRaisesRegex(ValueError, 'ACCOUNT_CHANGED'): self.make_controller()

    def test_stop_and_session_expiry_prevent_sends(self):
        self.rehearse()
        self.controller.expires_at = self.f.clock.now().isoformat()
        self.controller.persist([self.event(2)])
        self.controller = self.make_controller()
        self.controller.engine.stop()
        self.controller.persist([self.event(3)])
        self.assertFalse(self.f.sends)

    def test_lost_ack_halts_no_restart_resend(self):
        self.rehearse(); self.f.behaviors = ['lost_ack']
        self.controller.persist([self.event(2)])
        self.assertEqual(len(self.f.sends), 1)
        self.assertTrue(self.controller.engine.read()['halted'])
        self.make_controller().persist([self.event(3)])
        self.assertEqual(len(self.f.sends), 1)

    def test_proof_tampering_cannot_arm(self):
        self.rehearse()
        value = json.loads(self.proof.read_text()); value['signature'] = '0'*64
        atomic_json(self.proof, value)
        with self.assertRaisesRegex(ValueError, 'APPROVAL_INVALID'): self.controller.guard()
        self.assertFalse(self.f.sends)

    def test_pending_pair_blocks_another_signal(self):
        self.rehearse(); self.controller.persist([self.event(2), self.event(3)])
        self.assertEqual(len(self.f.sends), 2)
        self.assertEqual(self.controller.execution_reasons['P2_DEMO_RECONCILIATION_REQUIRED'], 1)

    def test_identical_edit_does_not_block_proof_or_duplicate_execution(self):
        self.controller.persist([self.event(), self.event(kind=MessageEventKind.EDIT, edited_at=self.f.clock.now())])
        self.assertTrue(self.controller.proof_valid())
        self.controller.persist([self.event(2), self.event(2, kind=MessageEventKind.EDIT, edited_at=self.f.clock.now())])
        self.assertEqual(len(self.f.sends), 2)

    def test_second_send_rechecks_durable_stop(self):
        self.rehearse()
        send = self.f.m.order_send
        def stop_after_first(request):
            result = send(request)
            self.controller.engine.stop()
            return result
        self.f.m.order_send = stop_after_first
        self.controller.persist([self.event(2)])
        self.assertEqual(len(self.f.sends), 1)

    def test_cli_approval_no_ledger_and_missing_key_not_recreated(self):
        (self.root/'pyproject.toml').touch()
        from dataclasses import asdict
        atomic_json(self.root/'data/p2/demo/settings.proposed.json',
                    {'proposal': asdict(self.settings), 'settings_digest': self.settings.digest})
        result = approve(self.root, self.settings.digest)
        self.assertFalse(result['orders_enabled'])
        p = paths(self.root)
        self.assertFalse(p['ledger'].exists())
        self.assertEqual(approve(self.root, self.settings.digest), result)
        p['key'].unlink()
        with self.assertRaisesRegex(ValueError, 'KEY_MISSING'): approve(self.root, self.settings.digest)

    def test_invalid_duration_does_not_connect(self):
        for seconds in (0, 3601):
            with self.assertRaisesRegex(ValueError, 'DURATION_INVALID'): run(self.root, seconds)

    def test_timing_correction_preserves_binding_and_anchor(self):
        from dataclasses import asdict
        (self.root/'pyproject.toml').touch()
        atomic_json(self.root/'data/p2/demo/settings.proposed.json',
                    {'proposal':asdict(self.settings),'settings_digest':self.settings.digest})
        approve(self.root,self.settings.digest)
        p=paths(self.root)
        ledger=self.f.broker.read(); atomic_json(p['ledger'],ledger)
        result=revise_delivery(self.root,self.settings.digest,300)
        after=json.loads(p['ledger'].read_text())
        self.assertEqual(after['epoch'],ledger['epoch'])
        self.assertEqual(after['baseline_equity'],ledger['baseline_equity'])
        approval=unseal(p['approval'],p['key'].read_bytes())
        self.assertEqual(approval['previous_settings_digest'],self.settings.digest)
        self.assertEqual(approval['settings']['max_signal_age_seconds'],'300')
        self.assertEqual(approval['settings']['max_combined_risk_usd'],self.settings.max_combined_risk_usd)
        self.assertFalse(result['orders_enabled'])

    def test_timing_correction_refuses_any_execution_state(self):
        from dataclasses import asdict
        (self.root/'pyproject.toml').touch()
        atomic_json(self.root/'data/p2/demo/settings.proposed.json',
                    {'proposal':asdict(self.settings),'settings_digest':self.settings.digest})
        approve(self.root,self.settings.digest)
        paths(self.root)['engine'].touch()
        with self.assertRaisesRegex(ValueError,'UNUSED_ACCOUNT'):
            revise_delivery(self.root,self.settings.digest,300)

    def test_small_future_tick_waits_without_rewriting_receipt(self):
        captured = []
        original = self.f.source.poll
        def poll():
            result = original()
            captured.append(result)
            return result
        self.f.m.raw.time_msc += 170
        with patch.object(self.f.source, 'poll', side_effect=poll), \
             patch('trading_app.p2.demo.native_checks.time.sleep', side_effect=self.f.clock.sleep) as sleeper:
            facts = self.f.broker.snapshot()
        self.assertEqual(sleeper.call_count, 1)
        self.assertEqual(facts['quote_received_at'], captured[0]['received_at'])
        self.assertEqual(facts['quote_quality_at_receipt'], 'SOURCE_TIME_FUTURE')
        from trading_app.p2.shadow.inputs import timestamp
        self.assertLessEqual(timestamp(facts['quote_at']), self.f.clock.now())

    def test_large_future_tick_or_clock_not_advancing_stays_blocked(self):
        self.f.m.raw.time_msc += 30000
        with patch('trading_app.p2.demo.native_checks.time.sleep') as sleeper:
            with self.assertRaisesRegex(ValueError, 'SOURCE_TIME_FUTURE'): self.f.broker.snapshot()
            sleeper.assert_not_called()
        self.f.m.raw.time_msc -= 29830
        with patch('trading_app.p2.demo.native_checks.time.sleep'):
            with self.assertRaisesRegex(ValueError, 'SOURCE_TIME_FUTURE'): self.f.broker.snapshot()

    def test_cli_worker_failure_suppresses_private_error_and_closes_source(self):
        from trading_app.services.p2_demo_run import session
        from types import SimpleNamespace
        source = SimpleNamespace(initialize=lambda: (_ for _ in ()).throw(RuntimeError('PRIVATE_LOGIN')),
                                 close=lambda: None)
        with patch('trading_app.services.p2_demo_run.LocalMT5Source', return_value=source), \
             patch.object(source, 'close') as closed:
            session(self.root, None, None, self.settings, 60)
        closed.assert_called_once()
        result = paths(self.root)['report'].read_text()
        self.assertNotIn('PRIVATE_LOGIN', result)
        report = json.loads(result)
        self.assertFalse(report['orders_enabled'])
        self.assertEqual(report['error_type'], 'RuntimeError')
        self.assertTrue(any('trading_app/services/p2_demo_run.py:' in p for p in report['code_locations']))
        self.assertNotIn(str(self.root), result)

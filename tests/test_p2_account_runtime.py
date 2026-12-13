from dataclasses import replace,asdict
from datetime import timedelta
import json
from io import StringIO
from unittest import TestCase
from unittest.mock import Mock,patch
from trading_app.p2.demo.account_runtime import AccountRuntime,validate_lease
from trading_app.p2.demo.account_launcher import load_config,run
import test_p2_account_messages as fixtures


class RuntimeTests(TestCase):
    def setUp(self):
        self.f=fixtures.AccountMessageTests();self.f.environment=getattr(self,'environment','demo')
        self.f.setUp();self.addCleanup(self.f.doCleanups)
        self.s=self.f.session;self.c=self.s.controller;self.client=self.f.client;self.client.epoch=3
        self.client.claim.return_value={'status':'EMPTY'}
        self.client.close_claim.return_value={'status':'EMPTY'}
        self.client.lease.side_effect=lambda *a:dict(status='RUNTIME_LEASE_GRANTED',
            account_id=self.s.binding.account_id,epoch=3,
            expires_at=(self.c.clock()+timedelta(seconds=30)).isoformat())
        self.runtime=AccountRuntime(self.s,self.client,sleep=lambda t:None)

    def test_transient_mt5_disconnect_retries_only_renewal_in_same_epoch(self):
        from trading_app.p2.demo.account_authorization_client import LeaseUnavailable
        lease = self.client.lease.side_effect()
        self.client.lease.side_effect = [LeaseUnavailable('PRODUCT_OBSERVATION_UNAVAILABLE') for _ in range(18)] + [lease]
        pauses = []
        def record(delay):
            if not self.client.claim.called:
                pauses.append(delay)
                self.client.close_claim.assert_not_called()
                runtime = json.loads(self.runtime.status_path.read_text())
                self.assertEqual(runtime['state'], 'WAITING_FOR_MT5')
                self.assertFalse(runtime['orders_enabled'])
        self.runtime.sleep = record
        self.runtime.run(max_steps=19)
        self.assertEqual(pauses, [1]*18)
        self.assertEqual([call.args[-1] for call in self.client.lease.call_args_list], [3]*19)
        self.client.claim.assert_called_once()
        self.assertFalse(self.f.f.n.sends)

    def test_expired_observer_wait_cannot_acquire_another_epoch(self):
        from trading_app.p2.demo.account_authorization_client import LeaseUnavailable
        self.client.lease.side_effect = [LeaseUnavailable('PRODUCT_OBSERVATION_UNAVAILABLE'),
                                         LeaseUnavailable('PRODUCT_LEASE_EXPIRED')]
        with self.assertRaisesRegex(LeaseUnavailable, 'PRODUCT_OBSERVATION_EXPIRED'):
            self.runtime.run(max_steps=5)
        self.assertEqual(self.client.lease.call_count, 2)
        self.client.claim.assert_not_called()
        self.client.close_claim.assert_not_called()
        self.assertFalse(self.f.f.n.sends)

    def test_quiet_channel_still_monitors_and_renews(self):
        with patch.object(self.c,'status',wraps=self.c.status) as status:
            self.runtime.run(max_steps=2)
        self.assertEqual(self.client.lease.call_count,2)
        self.assertEqual(status.call_count,2)
        self.assertFalse(self.f.f.n.sends)

    def test_pacing_counts_work_time_and_preserves_transport_backoff(self):
        for cost, result, expected in ((0.25,'EMPTY',0.55),(2.5,'EMPTY',0),(0.25,'PROCESSING_RECORDED',0),
                                       (2.5,'PRODUCT_GRANT_UNAVAILABLE',2)):
            with self.subTest(result=result,cost=cost):
                now = [0.]
                def step():
                    now[0] += cost
                    if result == 'PRODUCT_GRANT_UNAVAILABLE':
                        raise ValueError(result)
                    return result
                self.runtime.monotonic = lambda: now[0]
                self.runtime.sleep = Mock()
                with patch.object(self.runtime,'step',side_effect=step):
                    self.runtime.run(max_steps=1)
                self.runtime.sleep.assert_called_once_with(expected)

    def test_empty_close_hint_skips_one_roundtrip_and_pending_close_has_priority(self):
        lease = self.client.lease.side_effect
        self.client.lease.side_effect = lambda *a: dict(lease(*a),close_pending=False)
        self.runtime.step()
        self.client.close_claim.assert_not_called()
        self.client.claim.assert_called_once()
        self.client.reset_mock()
        self.client.lease.side_effect = lambda *a: dict(lease(*a),close_pending=True)
        self.runtime.step()
        names = [call[0] for call in self.client.mock_calls]
        self.assertLess(names.index('close_claim'), names.index('claim'))

    def test_channel_option_comes_from_account_lease_defaults_off(self):
        original=self.client.lease.side_effect
        self.client.lease.side_effect=lambda *args:dict(original(*args),channel_lot_increases=True)
        self.runtime.run(max_steps=1)
        self.assertTrue(self.c.broker.channel_lot_increases)
        self.client.lease.side_effect=original
        self.runtime.run(max_steps=1)
        self.assertFalse(self.c.broker.channel_lot_increases)
        self.assertFalse(self.f.f.n.sends)

    def test_rollover_replaces_transport_and_authorizer_without_restarting_controller(self):
        replacement=Mock(epoch=3)
        replacement.lease.side_effect=self.client.lease.side_effect
        replacement.claim.return_value={'status':'EMPTY'}
        replacement.close_claim.return_value={'status':'EMPTY'}
        lease=self.client.lease.side_effect()
        lease['credential_rollover']={'secret':'private-rotation-fixture'}
        self.client.lease.side_effect=None;self.client.lease.return_value=lease
        self.client.with_rollover.return_value=replacement
        self.runtime.run(max_steps=2)
        self.assertIs(self.runtime.session.controller,self.c)
        self.assertIs(self.runtime.client,replacement)
        self.assertIs(self.c.broker.authorize_product,replacement)
        self.client.lease.assert_called_once()
        replacement.lease.assert_called_once()
        self.assertEqual(replacement.claim.call_count,2)
        self.assertFalse(self.c.engine.read()['halted'])
        self.assertFalse(self.f.f.n.sends)
        self.assertNotIn('private-rotation-fixture',self.runtime.status_path.read_text())

    def test_owner_close_runs_before_channel_messages_and_bypasses_engine_pause(self):
        self.c.execution_error='P2_MANAGEMENT_UNCONFIRMED'
        self.client.close_claim.return_value={'status':'OWNER_CLOSE_ALL','command_id':'fixture'}
        value={'status':'UNCERTAIN','positions':2,'pending':0,'unresolved':1,'observed_at':self.c.clock().isoformat()}
        with patch('trading_app.p2.demo.account_close_all.CloseAllExecutor') as executor,patch.object(self.c,'status') as status:
            executor.return_value.step.return_value=value
            self.runtime.run(max_steps=2)
        self.assertEqual(executor.return_value.step.call_count,2)
        self.client.claim.assert_not_called();status.assert_not_called()
        self.assertEqual(self.client.close_ack.call_count,2)

    def test_owner_close_failure_stays_visible_without_stopping_pump_or_consuming_signals(self):
        self.client.close_claim.return_value={'status':'OWNER_CLOSE_ALL','command_id':'fixture'}
        with patch('trading_app.p2.demo.account_close_all.CloseAllExecutor') as executor:
            executor.return_value.step.side_effect=ValueError('OWNER_CLOSE_BROKER_READ_FAILED')
            self.runtime.run(max_steps=2)
            self.assertEqual(executor.return_value.step.call_count,2)
        self.client.claim.assert_not_called();self.client.close_ack.assert_not_called()

    def test_four_slow_network_failures_leave_time_for_same_epoch_renewal(self):
        original = self.client.lease.side_effect
        elapsed = [0.]
        delays = []
        self.runtime.monotonic = lambda: elapsed[0]
        def renew(*args):
            if len(delays) < 4:
                elapsed[0] += 2
                raise ValueError('PRODUCT_GRANT_UNAVAILABLE')
            self.assertLess(elapsed[0], 30)
            return original()
        def sleep(delay):
            if not self.client.claim.called:
                delays.append(delay)
                elapsed[0] += delay
                self.client.close_claim.assert_not_called()
        self.runtime.sleep = sleep
        self.client.lease.side_effect = renew
        self.runtime.run(max_steps=5)
        self.assertEqual(delays, [2,4,4,4])
        self.assertEqual(elapsed[0], 22)
        self.assertEqual([c.args[-1] for c in self.client.lease.call_args_list], [3]*5)
        self.client.claim.assert_called_once()
        self.assertFalse(self.f.f.n.sends)
        slow = json.loads(self.runtime.status_path.read_text())['last_slow_phase']
        self.assertEqual(slow['phase'], 'lease_request')
        self.assertEqual(slow['duration_ms'], 2000)
        self.assertEqual(set(slow), {'phase','duration_ms','at'})

    def test_stalled_maintenance_cannot_keep_expired_epoch_alive(self):
        from trading_app.p2.demo.account_authorization_client import LeaseUnavailable
        elapsed = [0.]
        self.runtime.monotonic = lambda: elapsed[0]
        self.client.lease.side_effect = [self.client.lease.side_effect(), LeaseUnavailable('PRODUCT_LEASE_EXPIRED')]
        def stall(*args):
            elapsed[0] += 31
        with patch.object(self.c, 'status', side_effect=stall):
            with self.assertRaisesRegex(LeaseUnavailable,'PRODUCT_LEASE_EXPIRED'):
                self.runtime.run(max_steps=2)
        self.client.claim.assert_called_once()
        data = json.loads(self.runtime.status_path.read_text())
        self.assertEqual(data['state'], 'FAILED')
        self.assertEqual(data['last_slow_phase']['phase'], 'account_maintenance')
        self.assertEqual(data['last_slow_phase']['duration_ms'], 31000)
        self.assertFalse(self.f.f.n.sends)

    def test_transport_failure_recovers_without_controller_halt(self):
        original=self.client.lease.side_effect
        self.client.lease.side_effect=[ValueError('PRODUCT_GRANT_UNAVAILABLE'),original()]
        self.runtime.run(max_steps=2)
        self.assertEqual(self.client.claim.call_count,1)
        self.assertFalse(self.c.engine.read()['halted'])

    def test_sustained_broker_outage_releases_session_for_readonly_host_recovery(self):
        from trading_app.p2.shadow.quote_capture import AccountInfoUnavailable
        self.f.send('OPEN GOLD BUYS',70)
        before=len(self.f.f.n.sends)
        self.client.claim.return_value={'status':'EMPTY'}
        self.runtime.sleep=lambda seconds:self.f.f.clock.sleep(5.1)
        self.c.last_reconciled=None
        with patch.object(self.c.broker.source,'check_identity',side_effect=AccountInfoUnavailable()):
            with self.assertRaisesRegex(ValueError,'PRODUCT_BROKER_UNAVAILABLE'):
                self.runtime.run(max_steps=12)
        self.assertIsNone(self.c.execution_error)
        self.assertFalse(self.c.engine.read()['halted'])
        self.assertEqual(len(self.f.f.n.sends),before)
        self.assertEqual(len(self.f.f.n.positions),2)
        self.assertEqual(json.loads(self.runtime.status_path.read_text())['state'],'FAILED')

    def test_short_broker_outage_does_not_force_restart(self):
        self.c.broker_error='ACCOUNT_INFO_UNAVAILABLE'
        self.c.broker_unavailable_since=self.c.clock().isoformat()
        with patch.object(self.c,'status'):
            self.runtime.run(max_steps=1)
        self.assertFalse(self.c.engine.read()['halted'])

    def test_wrong_epoch_expires_session_without_claim_or_broker_send(self):
        value=self.client.lease.side_effect();value['epoch']=4
        self.client.lease.side_effect=None;self.client.lease.return_value=value
        with self.assertRaisesRegex(ValueError,'LEASE_INVALID'):self.runtime.run(max_steps=1)
        self.client.claim.assert_not_called();self.assertFalse(self.f.f.n.sends)

    def test_stop_and_session_expiry_never_poll_or_close_positions(self):
        self.f.send('OPEN GOLD BUY',1)
        self.client.reset_mock();self.c.stop_path.touch()
        self.runtime.run(max_steps=1)
        self.client.claim.assert_not_called();self.client.lease.assert_not_called()
        self.assertEqual(len(self.f.f.n.positions),2)
        self.c.stop_path.unlink();self.c.expires_at=self.c.clock().isoformat()
        self.runtime.run(max_steps=1);self.client.lease.assert_not_called()

    def test_lost_ack_recovery_and_next_signal_through_loop(self):
        first=self.f.job('OPEN GOLD BUY',1)
        self.client.claim.return_value=first
        self.client.acknowledge.side_effect=[ValueError('PRODUCT_GRANT_UNAVAILABLE'),{'status':'PROCESSING_ACKNOWLEDGED'}]
        self.runtime.run(max_steps=2)
        self.assertEqual(len(self.f.f.n.sends),2)
        self.client.acknowledge.side_effect=None
        self.client.claim.return_value=self.f.job('OPEN EXTRA GOLD BUY',2,1)
        self.runtime.run(max_steps=1)
        self.assertEqual(len(self.f.f.n.sends),4)

    def test_retry_budget_and_private_failure_sanitization(self):
        self.client.lease.side_effect=ValueError('PRODUCT_GRANT_UNAVAILABLE')
        with self.assertRaises(ValueError):self.runtime.run(max_steps=10)
        self.assertEqual(self.client.lease.call_count,5)
        self.client.lease.side_effect=RuntimeError('private-password')
        with self.assertRaises(RuntimeError):self.runtime.run(max_steps=1)
        self.assertNotIn('private-password',self.runtime.status_path.read_text())

    def config(self):
        return dict(version=1,binding=asdict(self.s.binding),settings=asdict(self.c.settings),
            settings_digest=self.c.settings.digest,workspace=str(self.s.root),
            providers={str(k):v for k,v in self.c.journal.providers.items()},retention_days=10,
            expires_at=self.c.expires_at,origin='https://test.example',key_id='11111111-1111-1111-1111-111111111111',source_clock='utc')

    def test_manifest_requires_exact_risk_and_feature_fields(self):
        path=self.s.root/'config.json';value=self.config();path.write_text(json.dumps(value))
        self.assertEqual(load_config(path).settings,self.c.settings)
        for change in ('digest','missing','feature','duplicate'):
            value=self.config()
            if change=='digest':value['settings_digest']='0'*64
            if change=='missing':del value['settings']['max_spread']
            if change=='feature':del value['settings']['features']['pending_enabled']
            raw=json.dumps(value)
            if change=='duplicate':raw=raw.replace('"version": 1','"version": 1,"version": 1')
            path.write_text(raw)
            with self.assertRaisesRegex(ValueError,'CONFIG_INVALID'):load_config(path)

    def test_real_launcher_uses_locked_factory_and_shuts_down_source(self):
        path=self.s.root/'config.json';path.write_text(json.dumps(self.config()));config=load_config(path)
        self.s.__exit__(None,None,None)
        source=self.f.f.f.source;source.initialize=Mock();source.close=Mock()
        result=run(config,self.f.f.f.secret,'a'*64,source_factory=lambda c:source,
                   client_factory=lambda *a:self.client,clock=self.c.clock,prepare_only=True)
        self.assertEqual(result['orders_sent'],0)
        source.initialize.assert_called_once();source.close.assert_called_once()
        self.client.lease.assert_not_called();self.assertFalse(self.f.f.n.sends)

    def test_cli_manifest_inspection_and_private_stdin_transport(self):
        from trading_app.services.p2_account_worker import main
        path=self.s.root/'config.json';path.write_text(json.dumps(self.config()))
        output=StringIO()
        with patch('sys.stdout',output):self.assertEqual(main(['validate','--config',str(path)]),0)
        inspected=json.loads(output.getvalue())
        self.assertEqual(inspected['identity'],self.s.binding.identity_fingerprint)
        self.assertEqual(inspected['terminal_path'],self.s.binding.terminal_path)
        import hashlib
        self.assertEqual(inspected['manifest_digest'],hashlib.sha256(json.dumps(
            self.config(),sort_keys=True,separators=(',',':')).encode()).hexdigest())
        output=StringIO()
        with patch('sys.stdin',StringIO(json.dumps({'identity':'i'*32,'transport':'secret-not-for-logs'}))), \
             patch('sys.stdout',output),patch('trading_app.services.p2_account_worker.run') as launched:
            launched.return_value={'status':'INJECTED_TEST_NO_ORDERS'}
            self.assertEqual(main(['run','--config',str(path),'--secrets-stdin']),0)
        self.assertEqual(launched.call_args.args[1:],(b'i'*32,'secret-not-for-logs'))
        self.assertNotIn('secret-not-for-logs',output.getvalue())
        self.assertFalse(self.f.f.n.sends)

    def recover(self):
        path=self.s.root/'config.json';path.write_text(json.dumps(self.config()));config=load_config(path)
        self.s.__exit__(None,None,None)
        source=self.f.f.f.source;source.initialize=Mock();source.close=Mock()
        return run(config,self.f.f.f.secret,'a'*64,source_factory=lambda c:source,
                   client_factory=lambda *a:self.client,clock=self.c.clock,reconcile_only=True)

    def test_read_only_recovery_flat_clears_halt_but_never_arms_or_starts(self):
        from trading_app.p2.storage.journal import atomic_json
        state=self.c.engine.read();state['halted']=True;state['account_key']=self.c.broker.account_key()
        atomic_json(self.c.engine.path,state)
        self.c.engine.path.with_suffix('.stop').touch()
        self.c.stop_path.touch()
        result=self.recover()
        self.assertEqual(result['status'],'ACCOUNT_RECONCILED_START_SEPARATELY')
        self.assertFalse(self.c.engine.read()['halted']);self.assertTrue(self.c.stop_path.exists())
        self.client.lease.assert_not_called();self.assertFalse(self.f.f.n.sends)

    def test_read_only_recovery_preserves_both_open_allocations(self):
        from trading_app.p2.storage.journal import atomic_json
        self.f.send('OPEN GOLD BUY',1)
        before=list(self.f.f.n.sends)
        state=self.c.engine.read();state['halted']=True;atomic_json(self.c.engine.path,state)
        self.c.engine.path.with_suffix('.stop').touch()
        result=self.recover()
        self.assertEqual(result['open_position_count'],2)
        self.assertEqual(self.f.f.n.sends,before)
        self.assertEqual(len(self.f.f.n.positions),2)
        self.client.lease.assert_not_called()

    def test_first_recovery_preserves_manual_positions_and_pending_without_engine(self):
        from types import SimpleNamespace as Bag
        from copy import deepcopy
        position=Bag(identifier=90001,ticket=90001,magic=0,comment='',symbol='XAUUSDm',
            type=1,volume=.02,price_open=3000.,sl=3020.,tp=2990.,profit=0.,swap=0.)
        order=Bag(ticket=90002,magic=0,comment='',symbol='XAUUSDm',type=3,
            volume_current=.02,price_open=3010.,sl=3030.,tp=2990.)
        self.f.f.n.positions.append(position)
        self.f.f.m.orders_get=lambda **kwargs:[order]
        before=deepcopy([vars(position),vars(order)])
        self.assertFalse(self.c.engine.path.exists())
        self.c.stop_path.touch()
        result=self.recover()
        self.assertEqual(result['status'],'ACCOUNT_RECONCILED_START_SEPARATELY')
        self.assertEqual((result['open_position_count'],result['pending_order_count']),(1,1))
        self.assertEqual([vars(position),vars(order)],before)
        self.assertEqual(self.c.engine.read()['signals'],{})
        self.assertTrue(self.c.stop_path.exists())
        self.client.lease.assert_not_called();self.assertFalse(self.f.f.n.sends)

    def test_missing_engine_cannot_hide_existing_bot_attempts(self):
        self.f.send('OPEN GOLD BUY',1)
        before=list(self.f.f.n.sends)
        self.c.engine.path.unlink()
        with self.assertRaisesRegex(ValueError,'EXECUTION_STATE_MISSING'):self.recover()
        self.assertFalse(self.c.engine.path.exists())
        self.assertEqual(self.f.f.n.sends,before)
        self.client.lease.assert_not_called()

    def test_first_recovery_rejects_foreign_exposure_without_engine(self):
        from types import SimpleNamespace as Bag
        self.f.f.n.positions.append(Bag(identifier=90001,ticket=90001,magic=123,comment='other EA',
            symbol='XAUUSDm',type=1,volume=.02,price_open=3000.,sl=3020.,tp=2990.,profit=0.,swap=0.))
        with self.assertRaisesRegex(ValueError,'EXECUTION_STATE_MISSING'):self.recover()
        self.assertFalse(self.c.engine.path.exists())
        self.client.lease.assert_not_called();self.assertFalse(self.f.f.n.sends)

    def test_uncertain_recovery_preserves_halt_and_never_submits(self):
        from trading_app.p2.storage.journal import atomic_json
        self.f.send('OPEN GOLD BUY',1);before=list(self.f.f.n.sends)
        state=self.c.engine.read();state['halted']=True;atomic_json(self.c.engine.path,state)
        self.c.engine.path.with_suffix('.stop').touch()
        self.f.f.n.positions.clear()
        with self.assertRaises(ValueError):self.recover()
        self.assertTrue(self.c.engine.read()['halted']);self.assertTrue(self.c.engine.path.with_suffix('.stop').exists())
        self.assertEqual(self.f.f.n.sends,before)

    def test_payment_acceptance_hold_blocks_cached_mt5_calls_until_released(self):
        from trading_app.p2.demo.recovery_inspection import AcceptanceModule
        hold = self.s.root / 'no-orders.acceptance'
        hold.touch()
        native = Mock()
        module = AcceptanceModule(native, hold)
        send = module.order_send
        for operation in (send, module.order_check):
            with self.assertRaisesRegex(ValueError, 'ACCEPTANCE_ORDERS_BLOCKED'):
                operation({})
        native.order_send.assert_not_called()
        native.order_check.assert_not_called()
        self.assertIs(module.account_info(), native.account_info.return_value)
        hold.unlink()
        send({})
        native.order_send.assert_called_once_with({})

    def test_prepare_defence_refuses_accidental_native_send(self):
        path=self.s.root/'config.json';path.write_text(json.dumps(self.config()));config=load_config(path)
        self.s.__exit__(None,None,None)
        source=self.f.f.f.source;source.initialize=Mock();source.close=Mock()
        with patch('trading_app.p2.demo.account_launcher.AccountNativeBroker.snapshot',
                   side_effect=lambda **kw:source.module.order_send({})):
            with self.assertRaisesRegex(ValueError,'SUBMISSION_FORBIDDEN'):
                run(config,self.f.f.f.secret,'a'*64,source_factory=lambda c:source,
                    client_factory=lambda *a:self.client,clock=self.c.clock,prepare_only=True)
        self.assertFalse(self.f.f.n.sends)

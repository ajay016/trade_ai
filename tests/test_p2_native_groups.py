"""Native/controller integration, invented account and order effects only."""
from copy import deepcopy
from unittest import TestCase
from unittest.mock import patch

import test_p2_native_broker as native
from trading_app.p2.demo.native_groups import NativeGroups, contract


class NativeGroupTests(TestCase):
    def setUp(self):
        self.f=native.NativeBrokerTests();self.f.setUp();self.addCleanup(self.f.doCleanups)
        self.b=self.f.broker;self.adapter=NativeGroups(self.b)

    def test_pair_reserved_before_first_native_call(self):
        send=self.f.m.order_send;seen=[]
        def wrapped(request):
            state=self.adapter.store().read()
            seen.append(len(next(iter(state['groups'].values()))['legs']))
            return send(request)
        with patch.object(self.f.m,'order_send',side_effect=wrapped):self.f.execute()
        self.assertEqual(seen,[2,2])
        self.assertEqual(self.adapter.sync()['status'],'RECONCILED')
        self.assertEqual(self.adapter.store().binding['max_groups'],1)

    def test_confirmed_closes_release_each_leg_and_restart_does_not_send(self):
        self.f.execute();initial=self.adapter.sync();self.f.close(0,5)
        half=self.adapter.sync();self.assertLess(float(half['risk']),float(initial['risk']))
        self.f.close(0,5)
        self.assertEqual(NativeGroups(self.f.make_broker()).sync()['risk'],'0')
        self.assertEqual(len(self.f.sends),2)

    def test_slow_history_check_requires_fresh_final_flat_observation(self):
        from trading_app.p2.demo.manual_exposure import observe
        def slow_history(*args):
            result = observe(*args)
            self.f.clock.sleep(65)
            return result
        self.f.execute()
        with patch('trading_app.p2.demo.manual_exposure.observe', side_effect=slow_history):
            with self.assertRaisesRegex(ValueError, 'STALE_SNAPSHOT'):
                self.adapter.sync()
            self.f.close(0, 5)
            self.f.close(0, 5)
            self.assertEqual(self.adapter.sync()['status'], 'RECONCILED')
        self.assertEqual(len(self.f.sends), 2)

    def test_broker_amounts_not_contract_size_estimate(self):
        self.f.execute();requests=[a['request'] for a in self.b.read()['attempts'].values()]
        with patch.object(self.f.m,'order_calc_profit',return_value=-12.34),patch.object(self.f.m,'order_calc_margin',return_value=3.21):
            value=self.adapter.amounts(requests[0])
        self.assertAlmostEqual(float(value['risk']),12.34+float(self.b.settings.cost_buffer_usd)/2)
        self.assertEqual(float(value['margin']),3.21)

    def test_calculation_unavailable_blocks_send(self):
        with patch.object(self.adapter.__class__,'amounts',side_effect=ValueError('P2_GROUP_BROKER_CALCULATION_UNAVAILABLE')):
            with self.assertRaisesRegex(ValueError,'CALCULATION_UNAVAILABLE'):self.f.execute()
        self.assertEqual(self.f.sends,[])

    def test_lost_ack_preserves_pair_risk_and_never_retries(self):
        self.f.behaviors=['lost_ack']
        with self.assertRaises(TimeoutError):self.f.execute()
        before=self.adapter.store().exposure(self.adapter.store().read())['risk']
        with self.assertRaises(ValueError):self.adapter.sync()
        self.assertEqual(self.adapter.store().exposure(self.adapter.store().read())['risk'],before)
        self.assertEqual(len(self.f.sends),1)

    def test_reservation_write_failure_sends_nothing(self):
        with patch('trading_app.p2.demo.group_reservations.atomic_json',side_effect=OSError('injected disk fault')):
            with self.assertRaises(OSError):self.f.execute()
        self.assertEqual(self.f.sends,[])

    def test_immutable_contract_allows_only_price_risk_refresh(self):
        self.f.execute();r=next(iter(self.b.read()['attempts'].values()))['request']
        self.assertEqual(contract(r),contract(dict(r,price='3001.01',combined_risk_usd='30')))
        for field,value in [('volume','.02'),('sl','2980'),('tp','3030'),('side','SELL'),('allocation',2 if r['allocation']==1 else 1)]:
            self.assertNotEqual(contract(r),contract(dict(r,**{field:value})))

    def test_second_allocation_price_refresh_keeps_pair_identity(self):
        send=self.f.m.order_send
        def wrapped(request):
            result=send(request)
            if len(self.f.sends)==1:
                self.f.m.raw.bid+=.01;self.f.m.raw.ask+=.01
            return result
        with patch.object(self.f.m,'order_send',side_effect=wrapped):self.f.execute()
        self.assertEqual(len(self.f.sends),2)
        self.assertNotEqual(self.f.sends[0]['price'],self.f.sends[1]['price'])
        self.assertEqual(self.adapter.sync()['status'],'RECONCILED')

    def test_partial_pair_close_then_readonly_recovery_releases_unsent_leg(self):
        from trading_app.p2.demo.run_control import recover_halt
        admit=NativeGroups.admit
        def fail_second(adapter,pair,request):
            admit(adapter,pair,request)
            if request['allocation']==2:raise ValueError('injected before second intent')
        with patch.object(NativeGroups,'admit',fail_second):
            with self.assertRaisesRegex(ValueError,'injected'):self.f.execute()
        self.assertEqual(len(self.f.sends),1)
        self.f.close(0,5)
        with patch('trading_app.p2.demo.run_control.bind_consent'):
            recover_halt(self.b,self.f.settings,self.f.root/'approval',b'test',self.f.root/'recovery.json',self.f.clock.now)
        self.assertEqual(self.adapter.sync()['risk'],'0')
        self.assertFalse(self.f.engine.reconcile(self.b)['halted'])
        self.assertEqual(len(self.f.sends),1)

    def test_unowned_position_rejected(self):
        self.f.execute();self.f.positions.append(deepcopy(self.f.positions[0]))
        self.f.positions[-1].identifier=99999
        with self.assertRaisesRegex(ValueError,'EXPOSURE_UNVERIFIED'):self.adapter.sync()

    def test_legacy_positions_do_not_create_migration_requirement(self):
        # Existing installations have no group file. Sync leaves them alone.
        self.assertEqual(self.adapter.sync()['status'],'NOT_INITIALIZED')
        self.assertFalse(self.adapter.path.exists())

    def test_readonly_resume_retires_proven_unsent_reservation(self):
        from trading_app.p2.demo.run_control import recover_halt
        admit=NativeGroups.admit
        def fail_after_reservation(adapter,pair,request):
            admit(adapter,pair,request)
            raise ValueError('injected before native intent')
        with patch.object(NativeGroups,'admit',fail_after_reservation):
            with self.assertRaisesRegex(ValueError,'injected'):self.f.execute()
        self.assertFalse(self.b.read()['attempts'])
        with patch('trading_app.p2.demo.run_control.bind_consent'):
            result=recover_halt(self.b,self.f.settings,self.f.root/'approval',b'test',self.f.root/'recovery.json',self.f.clock.now)
        self.assertEqual(result['status'],'P2_DEMO_RESTART_CHECK_PASSED')
        self.assertEqual(self.adapter.sync()['risk'],'0')
        self.assertFalse(self.f.engine.reconcile(self.b)['halted'])
        self.assertFalse(self.f.sends)

    def test_unknown_attempt_is_never_called_unsent(self):
        from trading_app.p2.demo.run_control import recover_halt
        self.f.behaviors=['lost_ack']
        with self.assertRaises(TimeoutError):self.f.execute()
        with patch('trading_app.p2.demo.run_control.bind_consent'):
            with self.assertRaises(ValueError):recover_halt(self.b,self.f.settings,self.f.root/'approval',b'test',self.f.root/'recovery.json',self.f.clock.now)
        self.assertEqual(len(self.f.sends),1)


class GroupManagementIntegration(TestCase):
    def test_reservation_fault_does_not_disable_valid_tp1_close(self):
        import test_p2_management_execution as fixtures
        f=fixtures.ManagementExecutionTests();f.setUp();self.addCleanup(f.doCleanups)
        adapter=NativeGroups(f.b)
        with patch.object(NativeGroups,'sync',side_effect=ValueError('P2_GROUP_EXPOSURE_CHANGED')):
            f.c.reconcile()
        self.assertEqual(f.c.group_reservations['status'],'BLOCKED')
        f.m.raw.time_msc=int(f.c.clock().timestamp()*1000)
        f.update('Close TP1 here\nMove SL to entry')
        self.assertEqual(len(f.calls),2)
        self.assertEqual(len(f.f.f.positions),1)
        result=adapter.sync()
        self.assertEqual(result['status'],'RECONCILED')
        self.assertGreater(float(result['risk']),0)

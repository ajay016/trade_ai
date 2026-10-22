"""Real controller/native adapter with quote races; no MT5 or Telegram network."""
from contextlib import contextmanager
from copy import deepcopy
from unittest import TestCase
from unittest.mock import patch

import test_p2_controller_stream as streams
from trading_app.p2.demo.native_groups import NativeGroups
from trading_app.p2.storage.journal import atomic_json


class QuoteRetryTests(TestCase):
    def setUp(self):
        self.stream = streams.ControllerStreamTests()
        self.stream.setUp()
        self.addCleanup(self.stream.doCleanups)
        self.f = self.stream.f
        from trading_app.p2.storage.journal import Journal
        from trading_app.p2.signals.synthetic import CHAT
        self.f.f.journal = Journal(self.f.n.root/'vip-retry.jsonl', {CHAT:'fxtradingvision_vip'})
        self.f.c = self.f.f.make_controller()
        self.f.c.expires_at = None
        self.f.c.retention_days = 36500
        self.f.c.stop_path = self.f.n.root/'retry-stop.json'
        self.f.c.engine.retry_sleep = lambda seconds: None

    @contextmanager
    def race(self, *, failures=1, allocation=1, delta=-.3, after=None, force_recheck=True):
        """Move the real fake quote AFTER admission, inside native submit/check."""
        f = self.f
        submit, check = f.b.submit, f.b.check
        active = [False]
        count = [0]
        def guarded(request):
            active[0] = True
            try:
                return submit(request)
            except Exception as error:
                from trading_app.p2.demo.quote_guard import NoSendQuoteMove
                if isinstance(error, NoSendQuoteMove) and after:
                    after(request)
                raise
            finally:
                active[0] = False
        def moving(request):
            if active[0] and request['allocation'] == allocation and count[0] < failures:
                count[0] += 1
                f.m.raw.bid = round(f.m.raw.bid + delta, 3)
                f.m.raw.ask = round(f.m.raw.ask + delta, 3)
                if force_recheck:
                    # Inject a proven pre-send check failure, independently of
                    # the removed intermediate-price movement gate.
                    raise ValueError('P2_DEMO_PRICE_MOVED_RECHECK_REQUIRED')
            return check(request)
        with patch.object(f.b, 'submit', side_effect=guarded), patch.object(f.b, 'check', side_effect=moving):
            yield count

    def details(self, mid, reply, side='SELL'):
        text = ('NEW TRADE IDEA\nSELL GOLD @ 3000\nTP1: 2996\nTP2: 2990\nSL: 3018\n'
                if side == 'SELL' else
                'NEW TRADE IDEA\nBUY GOLD @ 3001\nTP1: 3006\nTP2: 3011\nSL: 2983\n')
        return self.stream.message(mid, text + 'Trade accordingly and only trade with money you can afford to LOSE', reply)

    def test_first_native_check_race_then_overlapping_extra_details_closes_and_next_group(self):
        s, f = self.stream, self.f
        first = {}
        def save():
            first.update({p.identifier:(p.sl,p.tp) for p in f.n.positions})
        def unchanged():
            self.assertEqual({p.identifier:(p.sl,p.tp) for p in f.n.positions
                              if p.identifier in first}, first)
        with self.race(failures=2) as count:
            s.run_stream([
                s.message(17592, 'OPEN NEW GOLD SELLS'),
                lambda:s.assert_state(2,2), self.details(17594,17592), save,
                s.message(17595, 'OPEN EXTRA GOLD SELLSSS',17592),
                self.details(17596,17595), unchanged, lambda:s.assert_state(4,4),
                s.message(17601,'Move SL to 3017',17596), unchanged,
                s.message(17602,'Move TP2 to 2989',17596), unchanged,
                s.message(17597, 'Close this here',17596), unchanged,
                s.message(17598, 'Close this here',17594), lambda:s.assert_state(4,0),
                s.message(17599, 'OPEN GOLD BUYS'), self.details(17600,17599,'BUY'),
                lambda:s.assert_state(6,2)])
        self.assertEqual(count[0],2)
        self.assertEqual(f.decision(17594)['outcome'],'PROVISIONAL_DETAILS_UPDATED')
        self.assertEqual(f.decision(17596)['outcome'],'PROVISIONAL_DETAILS_UPDATED')
        before = len(f.n.sends), len(f.calls)
        f.c.persist(list(s.saved.values()))
        self.assertEqual((len(f.n.sends),len(f.calls)),before)
        records=list(f.c.engine.read()['signals'].values())
        self.assertEqual(len(records[0]['quote_rejections']),2)
        refreshes=next(iter(NativeGroups(f.b).store().read()['groups'].values()))['quote_refreshes']
        self.assertEqual({r['request']['allocation'] for r in refreshes},{1,2})

    def test_buy_first_race_updates_details(self):
        s=self.stream
        with self.race(allocation=1,delta=.3):
            s.run_stream([s.message(1,'OPEN GOLD BUYS'),self.details(2,1,'BUY'),
                          lambda:s.assert_state(2,2)])
        self.assertEqual(self.f.decision(2)['outcome'],'PROVISIONAL_DETAILS_UPDATED')

    def test_second_allocation_keeps_first_fill_immutable(self):
        s,f=self.stream,self.f
        with self.race(allocation=2,delta=-.3):
            s.run_stream([s.message(1,'OPEN GOLD SELLS'),self.details(2,1),
                          lambda:s.assert_state(2,2)])
        self.assertEqual(len(f.n.sends),2)
        self.assertNotEqual(f.n.sends[0]['price'],f.n.sends[1]['price'])

    def test_expired_unsent_pair_settles_and_next_signal_still_works(self):
        s,f=self.stream,self.f
        def expire(request):
            f.n.clock.sleep(11)
            f.m.raw.time_msc=int(f.n.clock.now().timestamp()*1000)
        with self.race(failures=1,delta=0,after=expire):
            s.run_stream([s.message(1,'OPEN GOLD SELLS'),lambda:s.assert_state(0,0),
                          self.details(2,1),s.message(3,'OPEN GOLD SELLS'),
                          self.details(4,3),lambda:s.assert_state(2,2)])
        record=next(iter(f.c.engine.read()['signals'].values()))
        self.assertEqual(record['completion'],'UNSENT_QUOTE_MOVED')
        self.assertEqual(record['retry_rejection'],'P2_DEMO_STALE_SIGNAL')
        self.assertEqual(f.decision(2)['outcome'],'PROVISIONAL_DETAILS_NO_OPEN_ALLOCATIONS')

    def test_lost_ack_after_refresh_is_not_retried(self):
        s,f=self.stream,self.f
        f.n.behaviors=['lost_ack']
        with self.race():
            s.run_stream([s.message(1,'OPEN GOLD SELLS'),s.message(2,'OPEN GOLD SELLS')],complete=False)
        s.assert_state(1,1,healthy=False)
        self.assertEqual(len(f.b.read()['attempts']),1)

    def test_generic_submit_error_with_price_code_is_not_a_retry_proof(self):
        s,f=self.stream,self.f
        def ambiguous(request):
            raise ValueError('P2_DEMO_PRICE_MOVED_RECHECK_REQUIRED')
        with patch.object(f.b,'submit',side_effect=ambiguous) as submit:
            s.run_stream([s.message(1,'OPEN GOLD SELLS')],complete=False)
        self.assertEqual(submit.call_count,1)
        self.assertTrue(f.c.engine.read()['halted'])

    def test_refresh_refuses_changed_target_or_volume_or_lineage_or_native_attempt(self):
        f=self.f
        # Capture the exact first retry boundary, after reservation and no-send proof.
        prepare=f.b.prepare_pair
        checks=[]
        def checked(pair):
            if not checks and f.b.pairs and any(r.get('quote_rejections') for r in f.c.engine.read()['signals'].values()):
                store=NativeGroups(f.b).store()
                before=store.path.read_bytes()
                for field,value in [('tp','2994'),('volume','0.09'),('valid_until','2099-01-01T00:00:00+00:00'),
                                    ('entry_lineage',{'role':'HEDGE','parent':'wrong'})]:
                    changed=deepcopy(pair);changed[1][field]=value
                    with self.assertRaisesRegex(ValueError,'REQUEST_CHANGED'):
                        NativeGroups(f.b).refresh_unsent(changed)
                    self.assertEqual(store.path.read_bytes(),before)
                native=f.b.read();altered=deepcopy(native)
                altered['attempts'][pair[0]['client_key']]={'status':'UNCERTAIN'}
                atomic_json(f.b.path,altered)
                try:
                    with self.assertRaisesRegex(ValueError,'REQUEST_CHANGED'):
                        NativeGroups(f.b).refresh_unsent(pair)
                finally:
                    atomic_json(f.b.path,native)
                checks.append(True)
            return prepare(pair)
        with self.race(),patch.object(f.b,'prepare_pair',side_effect=checked):
            f.emit('OPEN GOLD SELLS',1)
        self.assertTrue(checks)
        self.assertEqual(len(f.n.sends),2,f.decision(1))
    def test_incident_prices_and_wording_later_details_update_both_fills(self):
        s,f=self.stream,self.f
        s.price(4120.273,4120.513)
        with self.race(delta=.274):
            s.run_stream([s.message(17592,'OPEN NEW GOLD SELLS'),
                s.message(17593,'HIGH LOTSIZE'),
                s.message(17594,'NEW TRADE IDEA\nXAUUSD SELL 4121\nTP 4117\nTP 2 4105\nSL @ 4135\n'
                          'Trade accordingly and only trade with money you can afford to LOSE'),
                lambda:s.assert_state(2,2)])
        self.assertEqual(f.decision(17594)['outcome'],'PROVISIONAL_DETAILS_UPDATED')
        self.assertEqual([p.sl for p in f.n.positions],[4135,4135])
        self.assertEqual([p.tp for p in f.n.positions],[4117,4105])

    def test_retry_outside_entry_distance_skips_without_halting_next_signal(self):
        s,f=self.stream,self.f
        with self.race(delta=-3):
            s.run_stream([s.message(1,'OPEN GOLD SELLS'),lambda:s.assert_state(0,0),
                          s.message(2,'OPEN GOLD SELLS'),lambda:s.assert_state(2,2)])
        self.assertEqual(f.decision(1)['outcome'],'PROVISIONAL_P2_DEMO_ENTRY_DISTANCE')

    def test_retry_expired_receipt_never_extends_deadline(self):
        s,f=self.stream,self.f
        def expire(request):
            f.n.clock.sleep(61)
            f.m.raw.time_msc=int(f.n.clock.now().timestamp()*1000)
        with self.race(after=expire):
            s.run_stream([s.message(1,'OPEN GOLD SELLS'),lambda:s.assert_state(0,0),
                          s.message(2,'OPEN GOLD SELLS'),lambda:s.assert_state(2,2)])
        record=next(r for r in f.c.engine.read()['signals'].values() if r.get('quote_rejections'))
        self.assertEqual(record['retry_rejection'],'P2_DEMO_STALE_SIGNAL')

    def test_refresh_disk_failure_sends_nothing_and_halts(self):
        s,f=self.stream,self.f
        from trading_app.p2.demo import native_groups
        write=native_groups.atomic_json
        def fail(path,state):
            if any(g.get('quote_refreshes') for g in state.get('groups',{}).values()):
                raise OSError('injected refresh write failure')
            return write(path,state)
        with self.race(),patch.object(native_groups,'atomic_json',side_effect=fail):
            s.run_stream([s.message(1,'OPEN GOLD SELLS')],complete=False)
        s.assert_state(0,0,healthy=False)

    def test_crash_after_first_pair_refresh_reconciles_without_reentry(self):
        s,f=self.stream,self.f
        prepare=f.b.prepare_pair
        def crash(pair):
            prepare(pair)
            if any(r.get('quote_rejections') for r in f.c.engine.read()['signals'].values()):
                raise RuntimeError('injected crash after reservation refresh')
        with self.race(),patch.object(f.b,'prepare_pair',side_effect=crash):
            s.run_stream([s.message(1,'OPEN GOLD SELLS')],complete=False)
        self.assertFalse(f.n.sends)
        from trading_app.p2.demo.run_control import recover_halt
        saved=f.c.engine.read()
        without_proof=deepcopy(saved)
        for r in without_proof['signals'].values():
            r.pop('quote_rejections',None)
        atomic_json(f.b.engine_path,without_proof)
        with patch('trading_app.p2.demo.run_control.bind_consent'):
            with self.assertRaisesRegex(ValueError,'RECONCILIATION_REQUIRED'):
                recover_halt(f.b,f.b.settings,f.f.approval,f.f.secret,
                             f.n.root/'blocked.json',f.n.clock.now)
        atomic_json(f.b.engine_path,saved)
        with patch('trading_app.p2.demo.run_control.bind_consent'):
            result=recover_halt(f.b,f.b.settings,f.f.approval,f.f.secret,
                                f.n.root/'recovered.json',f.n.clock.now)
        self.assertEqual(result['status'],'P2_DEMO_RESTART_CHECK_PASSED')
        self.assertEqual(NativeGroups(f.b).sync()['risk'],'0')
        self.assertFalse(f.n.sends)
    def test_second_allocation_exhaustion_keeps_first_and_can_close_then_continue(self):
        s,f=self.stream,self.f
        def expire(request):
            f.n.clock.sleep(11)
            f.m.raw.time_msc=int(f.n.clock.now().timestamp()*1000)
        with self.race(failures=1,allocation=2,delta=0,after=expire):
            s.run_stream([s.message(1,'OPEN GOLD SELLS'),lambda:s.assert_state(1,1),
                          s.message(2,'Close this here',1),lambda:s.assert_state(1,0),
                          s.message(3,'OPEN GOLD SELLS'),lambda:s.assert_state(3,2)])
        self.assertEqual(f.decision(1)['outcome'],'PROVISIONAL_P2_DEMO_STALE_SIGNAL')

    def test_fresh_eligible_quote_moving_over_point_one_sends_both_without_retry(self):
        s,f=self.stream,self.f
        with self.race(failures=2,delta=.3,force_recheck=False):
            s.run_stream([s.message(1,'OPEN GOLD SELLS'),self.details(2,1),
                          lambda:s.assert_state(2,2),s.message(3,'Close this here',2),
                          s.message(4,'OPEN GOLD BUYS'),lambda:s.assert_state(4,2)])
        first=next(r for r in f.c.engine.read()['signals'].values() if r['legs'][0]['request']['side']=='SELL')
        self.assertFalse(first.get('quote_rejections'))
        for leg in first['legs']:
            attempt=f.b.read()['attempts'][leg['request']['client_key']]
            if leg['request']['allocation']==1:
                self.assertNotEqual(attempt['request']['price'],attempt['submitted_price'])
            self.assertEqual(attempt['submitted_price'],f.b.evidence(attempt['request'])['submitted_price'])
        self.assertFalse(first.get('unsent_allocations'))

    def test_four_proven_unsent_failures_recover_inside_original_deadline(self):
        s,f=self.stream,self.f
        with self.race(failures=4,delta=0):
            s.run_stream([s.message(1,'OPEN GOLD SELLS'),lambda:s.assert_state(2,2)])
        record=next(iter(f.c.engine.read()['signals'].values()))
        self.assertEqual(len(record['quote_rejections']),4)

    def test_final_check_distance_failure_does_not_crash_or_send(self):
        s=self.stream
        with self.race(delta=-3,force_recheck=False):
            s.run_stream([s.message(1,'OPEN GOLD SELLS'),lambda:s.assert_state(0,0),
                          s.message(2,'OPEN GOLD SELLS'),lambda:s.assert_state(2,2)])

    def test_adverse_movement_before_send_is_not_mislabeled_fill_slippage(self):
        s,f=self.stream,self.f
        with self.race(failures=1,delta=-.3,force_recheck=False):
            s.run_stream([self.details(1,None),lambda:s.assert_state(2,2)])
        record=next(iter(f.c.engine.read()['signals'].values()))
        self.assertFalse(record.get('quote_rejections'))
        self.assertEqual(record['state'],'OPEN_PAIR')
        first=record['legs'][0]
        self.assertNotEqual(first['request']['price'],f.b.evidence(first['request'])['submitted_price'])
        self.assertNotIn('fill_warning',first)

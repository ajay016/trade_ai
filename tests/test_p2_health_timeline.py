"""Offline health sampling: preserve failures without inventing uptime or causes."""
from datetime import UTC, datetime, timedelta
import json
from unittest import TestCase

from trading_app.p2.demo.health_timeline import add_observation, observe, summarize_health


class HealthTests(TestCase):
    def setUp(self):
        self.now = datetime(2026, 9, 24, 9, tzinfo=UTC)
        self.start = (self.now-timedelta(hours=1)).isoformat()
        self.c = {'heartbeat_at': self.now.isoformat(), 'last_reconciled_at': self.now.isoformat(),
                  'started_at': self.start, 'state': 'CONNECTED_IDLE', 'mode': 'DEMO_EXECUTION',
                  'orders_enabled': True, 'quote_quality': 'OK', 'last_error': None}

    def test_health_categories_and_stale_status_overrides_old_readiness(self):
        for updates, status in [({}, 'READY'), ({'state':'FAILED'}, 'HALTED'),
                ({'mode':'EXECUTION_PAUSED','orders_enabled':False}, 'EXECUTION_PAUSED'),
                ({'state':'STOPPED'}, 'STOPPED'), ({'mode':'WAITING_FOR_MT5'}, 'WAITING_FOR_MT5'),
                ({'quote_quality':'STALE_QUOTE'}, 'NOT_READY'),
                ({'heartbeat_at':None}, 'STATUS_UNAVAILABLE'),
                ({'heartbeat_at':(self.now+timedelta(seconds=1)).isoformat()}, 'CLOCK_WARNING')]:
            with self.subTest(status=status):
                self.assertEqual(observe(self.c | updates, self.now)['status'], status)
        self.assertEqual(observe(self.c, self.now+timedelta(seconds=31))['status'], 'STALE_STATUS')

    def test_pause_recovery_same_minute_and_idempotence(self):
        points = add_observation([], self.c, self.now, self.start)
        self.assertEqual(add_observation(points, self.c, self.now, self.start), points)
        paused = self.c | {'mode':'WAITING_FOR_MT5', 'orders_enabled':False,
                         'last_error':'P2_MT5_ACCOUNT_INFO_UNAVAILABLE'}
        points = add_observation(points, paused, self.now+timedelta(seconds=5), self.start)
        points = add_observation(points, self.c, self.now+timedelta(seconds=10), self.start)
        self.assertEqual([p['status'] for p in points], ['READY','WAITING_FOR_MT5','READY'])

    def test_execution_pause_never_counts_as_healthy_acceptance(self):
        from trading_app.p2.demo.acceptance import healthy_sample
        paused=self.c | {'mode':'EXECUTION_PAUSED','message_collection_active':True}
        self.assertFalse(healthy_sample(paused,self.now))
        self.assertEqual(observe(paused,self.now)['status'],'EXECUTION_PAUSED')

    def test_unsampled_hours_never_become_downtime(self):
        points = add_observation([], self.c, self.now, self.start)
        later = self.now+timedelta(hours=8)
        points = add_observation(points, self.c, later, self.start)
        report = summarize_health(points, self.start)
        self.assertEqual(report['unobserved_intervals'], 2)  # Initial hour and later gap.
        self.assertEqual([p['status'] for p in report['timeline']],
                         ['UNOBSERVED','READY','UNOBSERVED','STALE_STATUS'])
        self.assertEqual(report['timeline'][2]['observations'], 0)
        self.assertNotIn('uptime_seconds', report)

    def test_adjacent_points_group_but_new_session_does_not(self):
        points = add_observation([], self.c, self.now, self.start)
        later = self.now+timedelta(minutes=1)
        c = self.c | {'heartbeat_at':later.isoformat(),'last_reconciled_at':later.isoformat()}
        points = add_observation(points, c, later, self.start)
        groups = summarize_health(points, self.start)['timeline']
        self.assertEqual(groups[-1]['observations'], 2)
        points = add_observation(points, c | {'started_at':later.isoformat()}, later, self.start)
        self.assertEqual(summarize_health(points, self.start)['timeline'][-1]['observations'], 1)

    def test_only_whitelisted_fields_and_sanitized_errors_are_saved(self):
        c = self.c | {'last_error':'password=<script>SECRET</script>', 'login':'PRIVATE',
                     'phone':'PRIVATE', 'started_at':'PRIVATE', 'raw_body':'PRIVATE'}
        point = observe(c, self.now)
        serialized = json.dumps(point)
        self.assertNotIn('SECRET', serialized)
        self.assertNotIn('PRIVATE', serialized)
        self.assertEqual(point['error'], 'ERROR_DETAILS_SUPPRESSED')

    def test_reason_separates_quote_reconciliation_and_readiness(self):
        for changes, reason in [({'quote_quality':'STALE_QUOTE'},'QUOTE_NOT_READY'),
                ({'last_reconciled_at':None},'RECONCILIATION_NOT_RECENT'),
                ({'orders_enabled':False,'mode':'WAITING_FOR_FRESH_SHADOW'},'FRESH_SHADOW_REQUIRED'),
                ({'orders_enabled':False},'ORDERS_DISABLED')]:
            self.assertEqual(observe(self.c | changes, self.now)['reason'], reason)

    def inline_status(self):
        return self.c | {'controller_version':'signal-risk-5','mode':'WAITING_FOR_FRESH_SHADOW',
            'orders_enabled':False,'fresh_signal_shadow_verified':False,
            'owner_approved':True,'telegram_connected_once':True,'stop_requested':False,
            'group_reservations':{'status':'RECONCILED'},
            'last_telegram_roundtrip_at':self.now.isoformat()}

    def test_inline_wait_is_distinct_from_enabled_orders_and_old_rehearsal(self):
        from trading_app.p2.demo.acceptance import add_sample
        c=self.inline_status()
        self.assertEqual(observe(c,self.now)['status'],'READY_FOR_SIGNAL_VALIDATION')
        self.assertFalse(observe(c,self.now)['orders_enabled'])
        self.assertEqual(len(add_sample([],c,self.now,self.start)),1)
        self.assertEqual(observe(c | {'controller_version':'signal-risk-4'},self.now)['status'],'NOT_READY')

    def test_inline_readiness_requires_current_connections_and_no_blockers(self):
        from trading_app.p2.demo.acceptance import healthy_sample
        c=self.inline_status()
        for change in (
            {'owner_approved':False}, {'telegram_connected_once':False},
            {'stop_requested':True}, {'group_reservations':{'status':'BLOCKED'}},
            {'group_reservations':None}, {'state':'POLICY_NOT_RUNNING'},
            {'quote_quality':'STALE'}, {'last_error':'P2_TEST_FAILURE'},
            {'heartbeat_at':None}, {'last_reconciled_at':'bad'},
            {'last_telegram_roundtrip_at':None},
            {'last_telegram_roundtrip_at':(self.now-timedelta(seconds=46)).isoformat()},
            {'last_telegram_roundtrip_at':(self.now+timedelta(seconds=1)).isoformat()},
        ):
            with self.subTest(change=change):
                self.assertFalse(healthy_sample(c | change,self.now))
                self.assertNotEqual(observe(c | change,self.now)['status'],'READY_FOR_SIGNAL_VALIDATION')
        self.assertEqual(observe(c,self.now+timedelta(seconds=31))['status'],'STALE_STATUS')

    def test_inline_wait_to_execution_is_a_preserved_transition(self):
        points=add_observation([],self.inline_status(),self.now,self.start)
        points=add_observation(points,self.c,self.now+timedelta(seconds=5),self.start)
        self.assertEqual([p['status'] for p in points],['READY_FOR_SIGNAL_VALIDATION','READY'])

    def test_clock_regression_and_storage_bound_are_explicit(self):
        points = add_observation([], self.c, self.now, self.start)
        with self.assertRaisesRegex(ValueError,'CLOCK_REGRESSION'):
            add_observation(points,self.c,self.now-timedelta(seconds=1),self.start)
        with self.assertRaisesRegex(ValueError,'BOUND_REACHED'):
            add_observation(points*50000,self.c,self.now+timedelta(minutes=1),self.start)

    def test_real_build_upgrades_old_observations_and_preserves_execution_files(self):
        import test_p2_demo_acceptance as fixtures
        from trading_app.services.p2_demo_acceptance import build,render
        f = fixtures.AcceptanceTests(); f.setUp(); self.addCleanup(f.doCleanups)
        root,p,raw = f.build_fixture()
        tracked = [p['engine'],p['ledger'],p['report'],p['pending_approval'],raw]
        before = {path:path.read_bytes() for path in tracked}
        first,page = build(root,now=f.now)
        observation_path = page.parent/'observations.json'
        old = json.loads(observation_path.read_text())
        old.pop('health_observations')  # Previous version's observation file.
        observation_path.write_text(json.dumps(old))
        second,_ = build(root,now=f.now)
        self.assertEqual(second['health_observations']['observation_count'],1)
        self.assertEqual(first['status'],second['status'])
        self.assertEqual(first['day_samples'],second['day_samples'])
        self.assertIn('Controller health history',page.read_text())
        self.assertEqual({path:path.read_bytes() for path in tracked},before)
        second['health_observations']['timeline'][-1]['reason']='<script>unsafe</script>'
        self.assertNotIn('<script>',render(second))
        self.assertIn('&lt;script&gt;',render(second))

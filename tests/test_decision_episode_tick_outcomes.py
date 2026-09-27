"""Synthetic quote ordering, cost math, stop bounds and source isolation."""

import gzip
import io
import json
from contextlib import redirect_stderr, redirect_stdout
from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

import numpy as np

from trading_app.decision_episodes.artifacts import write_protocol
from trading_app.decision_episodes.chart_dataset import file_hash
from trading_app.decision_episodes.outcomes import context
from trading_app.decision_episodes.protocol import build_protocol, content_hash
from trading_app.decision_episodes.tick_outcomes import (
    QuoteWindow, barrier, geometry_labels, label_tick_checkpoint, ms, iso,
    path_labels, supervision_labels, wait_labels,
)
from trading_app.decision_episodes.tick_source import TickCache, read_tick_chunk, tick_chunks
from trading_app.decision_episodes.tick_outcome_dataset import OUTPUT, build_tick_outcome_dataset, inspect_tick_outcome_dataset
from trading_app.services.decision_episode_tick_outcome_dataset import main
from test_decision_episode_chart import START, bar, build_fixture, write_json

T = ms(START)+60*60000


def quotes(seconds=260*60, spacing=1000):
    times = np.arange(T-1000, T+seconds*1000+1, spacing, dtype=np.int64)
    return QuoteWindow(times, np.full(len(times), 100.), np.full(len(times), 100.1), coverage_end=int(times[-1])+1)


class TickMathTests(TestCase):
    def test_latency_reference_and_deadline(self):
        q = QuoteWindow([T-1, T, T+249, T+250, T+251], [100]*5, [100.1]*5, coverage_end=T+6000)
        self.assertEqual(q.reference(T), 0)
        self.assertEqual(q.entry(T), (3, None))
        q = QuoteWindow([T+5001], [100], [100.1], coverage_end=T+6000)
        self.assertIsNone(q.entry(T)[0])
        q = QuoteWindow([T+5000], [100], [100.1], coverage_end=T+6000)
        self.assertEqual(q.entry(T)[0], 0)

    def test_invalid_first_eligible_not_skipped(self):
        q = QuoteWindow([T+250, T+251], [100, 100], [99, 100.1], coverage_end=T+6000)
        self.assertIsNone(q.entry(T)[0])

    def test_flat_costs_once_both_sides(self):
        q = quotes()
        entry = q.entry(T)[0]
        for side in ('LONG', 'SHORT'):
            row = path_labels(q, entry, side, .01, .01)[0]
            self.assertIsNone(row['censor_reason'])
            for c in row['costs']:
                self.assertAlmostEqual(c['endpoint_net_ticks'], -12*c['cost_multiplier'])
                self.assertEqual(c['mfe_ticks'], 0)

    def test_variable_exit_spread_short_not_long(self):
        q = quotes()
        e = q.entry(T)[0]
        q.ask[e+120] = 100.5
        long = path_labels(q, e, 'LONG', .01, .01)[0]['costs'][0]
        short = path_labels(q, e, 'SHORT', .01, .01)[0]['costs'][0]
        self.assertAlmostEqual(long['endpoint_net_ticks'], -12)
        self.assertAlmostEqual(short['endpoint_net_ticks'], -52)

    def test_observed_order_resolves_same_minute_barrier(self):
        for side, stop, zone, bids in (
            ('LONG', 99, 102, [100, 102, 98]),
            ('SHORT', 102, 99, [100, 98, 103]),
        ):
            q = QuoteWindow([T+250, T+500, T+750], bids, np.array(bids)+.1, coverage_end=T+1000)
            e = barrier(q, 0, side, stop, zone)
            self.assertEqual(e['event'], 'ZONE')
            self.assertEqual(e['at'], iso(T+500))

    def test_quote_gap_prevents_later_winning_event(self):
        q = QuoteWindow([T, T+6000], [100, 103], [100.1, 103.1], coverage_end=T+10000)
        event = barrier(q, 0, 'LONG', 99, 102, boundary=T+7000)
        self.assertIsNone(event['event'])
        self.assertIn('STALE', event['censor_reason'])

    def test_five_second_endpoint_inclusive_then_stale(self):
        q = QuoteWindow([T, T+6000], [100, 100], [100.1, 100.1], coverage_end=T+20000)
        self.assertIsNone(q.prefix(0, T+5000)[1])
        self.assertIsNotNone(q.prefix(0, T+5001)[1])

    def test_exact_five_second_internal_gap_is_allowed(self):
        q = QuoteWindow([T, T+5000, T+10000], [100]*3, [100.1]*3, coverage_end=T+20000)
        self.assertIsNone(q.prefix(0, T+10000)[1])

    def test_conflicting_same_timestamp_not_given_artificial_order(self):
        q = QuoteWindow([T, T+1, T+1], [100, 103, 97], [100.1, 103.1, 97.1], coverage_end=T+1000)
        e = barrier(q, 0, 'LONG', 98, 102, boundary=T+500)
        self.assertIsNone(e['event'])
        self.assertIsNotNone(e['censor_reason'])
        same = QuoteWindow([T, T, T+1], [100]*3, [100.1]*3, coverage_end=T+1000)
        self.assertTrue(same.valid.all())

    def test_nonpositive_nonfinite_crossed_quotes_censor(self):
        for bid, ask in ((0, 1), (100, 99), (float('nan'), 100), (100, float('inf'))):
            q = QuoteWindow([T, T+1], [100, bid], [100.1, ask], coverage_end=T+1000)
            self.assertIsNotNone(q.prefix(0, T+2)[1])

    def test_reference_strictly_past_and_fresh(self):
        self.assertIsNone(QuoteWindow([T], [100], [100.1], coverage_end=T+1000).reference(T))
        self.assertIsNone(QuoteWindow([T-5001], [100], [100.1], coverage_end=T+1000).reference(T))

    def test_wait_crossing_quoted_price_and_latency(self):
        q = quotes()
        e = q.entry(T)[0]
        q.bid[e+2:] += 1
        q.ask[e+2:] += 1
        row = wait_labels(q, T, e, {'V': 2}, 'LONG', 100.1, .01, .01)['rows'][1]
        self.assertEqual(row['entry_time'], iso(q.t[e+2]))
        self.assertAlmostEqual(row['quote_fill_price'], 101.11)
        self.assertIsNotNone(row['path_values'][0]['costs'])

    def test_wait_cannot_resume_after_gap(self):
        q = QuoteWindow([T-1, T+250, T+6000], [100, 100, 103], [100.1, 100.1, 103.1], coverage_end=T+2000000)
        row = wait_labels(q, T, 1, {'V': 2}, 'LONG', 100.1, .01, .01)['rows'][1]
        self.assertEqual(row['fill_or_expiry'], 'CENSORED')
        self.assertIsNone(row['entry_time'])

    def test_wait_expiry_excludes_exact_deadline(self):
        q = quotes()
        i = int(np.searchsorted(q.t, T+15*60000))
        q.bid[i:] += 5
        q.ask[i:] += 5
        row = wait_labels(q, T, q.entry(T)[0], {'V': 2}, 'LONG', 100.1, .01, .01)['rows'][1]
        self.assertEqual(row['fill_or_expiry'], 'EXPIRED')

    def test_supervision_no_stop_recovery_and_no_double_entry_cost(self):
        q = quotes()
        e = q.entry(T)[0]
        # Canonical LONG stop97.1; hit after three minute boundaries.
        at = T+3*60000+2000
        i = int(np.searchsorted(q.t, at))
        q.bid[i] = 90
        q.ask[i] = 90.1
        q.bid[i+1:] = 110
        q.ask[i+1:] = 110.1
        r = supervision_labels(q, T, e, {'V': 2, 'low': 99, 'ask_high': 101.1}, 'LONG', 100.1, .01, .01)
        self.assertEqual(len(r['rows']), 3)
        self.assertTrue(all(x['checkpoint_utc'] < iso(at) for x in r['rows']))
        self.assertAlmostEqual(r['rows'][0]['immediate_close_net_ticks'], -12)
        self.assertAlmostEqual(r['rows'][0]['remaining_path'][0]['values']['incremental_endpoint_ticks'], 0)
        self.assertEqual(r['rows'][-1]['remaining_path'][0]['censor_reason'], 'HARD_STOP_ALREADY_ENDED_EPISODE')

    def test_both_sides_analytical_rising_path(self):
        q = quotes()
        e = q.entry(T)[0]
        change = (q.t-q.t[e]) / 1000 * .01
        q.bid += change
        q.ask += change
        for side, sign in (('LONG', 1), ('SHORT', -1)):
            for r in path_labels(q, e, side, .01, .01):
                for c in r['costs']:
                    self.assertAlmostEqual(c['endpoint_net_ticks'], sign*r['horizon_minutes']*60-12*c['cost_multiplier'], places=6)

    def test_future_append_does_not_change_complete_short_horizon(self):
        q = quotes()
        short = QuoteWindow(q.t[:500], q.bid[:500], q.ask[:500], coverage_end=int(q.t[499])+1)
        e = q.entry(T)[0]
        self.assertEqual(path_labels(q, e, 'LONG', .01, .01)[:2], path_labels(short, e, 'LONG', .01, .01)[:2])

    def test_warmup_does_not_block_direct_paths(self):
        q = quotes()
        r = label_tick_checkpoint([bar(i) for i in range(55, 60)], q, point=.01, tick_size=.01)
        self.assertIsNotNone(r['sides']['LONG']['paths'][0]['costs'])
        self.assertEqual(r['sides']['LONG']['geometry']['censor_reason'], 'VOLATILITY_WARMUP')

    def test_invalid_geometry_does_not_get_repaired(self):
        q = QuoteWindow([T], [90], [90.1], coverage_end=T+5000)
        r = geometry_labels(q, 0, {'V': 2, 'low': 99, 'ask_high': 101.1}, 'LONG', 100.1, .01, .01)
        self.assertTrue(all(x['censor_reason'] == 'INVALID_AT_QUOTED_FILL' for x in r['rows']))

    def test_units_order_and_precision(self):
        with self.assertRaises(ValueError):
            QuoteWindow([T+1, T], [100]*2, [100.1]*2, coverage_end=T+5000)
        with self.assertRaises(ValueError):
            ms(datetime(2024, 1, 1, microsecond=1, tzinfo=UTC))
        with self.assertRaises(ValueError):
            label_tick_checkpoint([bar(59)], quotes(), point=0, tick_size=.01)


def tick_fixture(root):
    _, protocol = build_fixture(root)
    source = root/'data/raw/mt5/xauusd/tick_history/test-ticks'
    begin, end = ms(START), ms(START)+126*60000
    request = {'source': 'mt5_compressed_tick_history', 'broker_name': 'ICMarkets', 'account_type': 'demo',
               'broker_pricing_type': 'STANDARD', 'broker_symbol': 'XAUUSD',
               'tick_time_rule': 'BROKER_SEASONAL_OFFSET', 'orders_enabled': False,
               'requested_start': iso(begin), 'requested_end': iso(end)}
    request['content_sha256'] = content_hash(request)
    req = write_json(source/'request.json', request)
    inventories = []
    for name, lo, hi in (('001', begin, begin+63*60000), ('002', begin+63*60000, end)):
        folder = source/'chunks'/name
        folder.mkdir(parents=True)
        path = folder/'ticks.jsonl.gz'
        with gzip.open(path, 'wt') as f:
            for t in range(lo, hi, 1000):
                f.write(json.dumps({'canonical_symbol': 'XAUUSD', 'broker_symbol': 'XAUUSD', 'event_time': iso(t),
                                    'retrieved_at': iso(end+1), 'bid': '100', 'ask': '100.1'})+'\n')
        m = {'source': 'mt5_compressed_tick_history_chunk', 'chunk_id': name, 'orders_enabled': False,
             'range_semantics': 'start_inclusive_end_exclusive', 'requested_start': iso(lo), 'requested_end': iso(hi),
             'file': {'path': path.name, 'bytes': path.stat().st_size, 'sha256': file_hash(path)},
             'quality': {'tick_count': (hi-lo)//1000, 'out_of_order_tick_count': 0,
                         'first_tick_time': iso(lo), 'last_tick_time': iso(hi-1000)}}
        m['content_sha256'] = content_hash(m)
        record = write_json(folder/'manifest.json', m)
        inventories.append({'path': f'chunks/{name}/manifest.json', 'sha256': record['sha256']})
    protocol['binding']['sources']['ticks'] = {'root': source.relative_to(root).as_posix(), 'request_sha256': req['sha256'],
                                              'manifests': inventories, 'manifest_set_sha256': content_hash([x['sha256'] for x in inventories])}
    p = build_protocol(protocol_id='tick-test', binding=protocol['binding'], created_at=datetime.now(UTC))
    path = write_protocol(output_root=root/'data/research_protocols/xauusd/decision_episode_build', protocol=p)
    return path.parent, p


class TickDatasetTests(TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        self.path, self.p = tick_fixture(self.root)

    def build(self, name='tick-01', limit=None):
        return build_tick_outcome_dataset(workspace=self.root, protocol_path=self.path, dataset_id=name, max_checkpoints=limit)

    def test_full_build_counts_and_no_p2_or_sealed_reads(self):
        original = Path.open
        def guard(path, mode='r', *args, **kwargs):
            if 'r' in mode:
                self.assertNotIn('p2', path.parts)
                self.assertNotIn('holdout', path.parts)
                self.assertNotEqual(path.name, 'DO_NOT_READ.jsonl')
            return original(path, mode, *args, **kwargs)
        with patch.object(Path, 'open', guard):
            output = self.build()
            r = inspect_tick_outcome_dataset(output, verify_shards=True)['report']
        self.assertEqual(r['counts']['tick_records'], 7560)
        self.assertEqual(r['counts']['tick_chunks'], 2)
        self.assertEqual(r['counts']['labeled_checkpoints'], 25)
        self.assertEqual(r['counts']['rows:paths'], 50)
        self.assertFalse(r['model_ready'])
        self.assertFalse(r['orders_enabled'])

    def test_smoke_drains_and_checks_entire_bound_source(self):
        r = inspect_tick_outcome_dataset(self.build(limit=2))['report']
        self.assertEqual(r['counts']['labeled_checkpoints'], 2)
        self.assertEqual(r['counts']['tick_records'], 7560)
        self.assertEqual(r['coverage'], 'LIMITED_SMOKE_NOT_FULL_SUBSET')

    def test_cross_chunk_path_and_cache_accounting(self):
        cache = TickCache(tick_chunks(self.root, self.p))
        q = cache.at(ms(START)+62*60000)
        e = q.entry(ms(START)+62*60000)[0]
        self.assertIsNone(path_labels(q, e, 'LONG', .01, .01)[1]['censor_reason'])
        cache.at(ms(START)+64*60000)
        cache.finish()
        self.assertEqual(cache.tick_count, 7560)

    def test_no_overwrite_and_deterministic_shards(self):
        a = self.build()
        with self.assertRaises(FileExistsError):
            self.build()
        b = self.build('tick-02')
        for f in a.glob('*.gz'):
            self.assertEqual(f.read_bytes(), (b/f.name).read_bytes())

    def test_bad_source_payload_rejected_before_publication(self):
        payload = self.root/self.p['binding']['sources']['ticks']['root']/'chunks/001/ticks.jsonl.gz'
        with payload.open('ab') as f:
            f.write(b'x')
        with self.assertRaisesRegex(ValueError, 'hash/size'):
            self.build()
        self.assertFalse((self.root/OUTPUT/'tick-01').exists())

    def test_bad_output_hash_detected(self):
        p = self.build()
        f = next(p.glob('*.gz'))
        data = bytearray(f.read_bytes())
        data[-1] ^= 1
        f.write_bytes(data)
        with self.assertRaisesRegex(ValueError, 'hash/size'):
            inspect_tick_outcome_dataset(p, verify_shards=True)

    def test_row_validation_symbol_time_retrieval(self):
        item = tick_chunks(self.root, self.p)[0]
        path, manifest, start, end = item
        with gzip.open(path, 'rt') as f:
            rows = [json.loads(x) for x in f]
        original = dict(rows[0])
        for change, message in (({'broker_symbol': 'BTCUSD'}, 'symbol'),
                                ({'event_time': iso(end)}, 'range'),
                                ({'retrieved_at': iso(start-1)}, 'retrieval')):
            rows[0] = {**original, **change}
            with gzip.open(path, 'wt') as f:
                for row in rows:
                    f.write(json.dumps(row)+'\n')
            manifest['file']['sha256'] = file_hash(path)
            with self.assertRaisesRegex(ValueError, message):
                read_tick_chunk(item)

    def test_low_disk_bad_id_and_limit(self):
        with patch('trading_app.decision_episodes.tick_outcome_dataset.shutil.disk_usage') as disk:
            disk.return_value.free = 0
            with self.assertRaises(OSError):
                self.build()
        with self.assertRaises(ValueError):
            self.build('../escape')
        with self.assertRaises(ValueError):
            self.build(limit=0)

    def test_cli_inspect_safe_failure(self):
        p = self.build()
        with redirect_stdout(io.StringIO()) as out:
            self.assertEqual(main(['inspect', '--dataset', str(p), '--verify-shards', '--examples']), 0)
        self.assertIn('training=False', out.getvalue())
        with redirect_stderr(io.StringIO()):
            self.assertEqual(main(['inspect', '--dataset', str(self.root/'missing')]), 1)

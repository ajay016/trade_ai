"""Hand-calculated labels, chronology, censoring and immutable offline artifacts."""

import gzip
import io
import json
from collections import Counter
from contextlib import redirect_stderr, redirect_stdout
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from trading_app.decision_episodes.chart_features import MINUTE
from trading_app.decision_episodes.outcomes import (
    context, first_barrier, geometry_labels, grid, label_checkpoint, stops,
    supervision_labels, wait_labels,
)
from trading_app.decision_episodes.outcome_dataset import (
    OUTPUT, STATUS, build_outcome_dataset, inspect_outcome_dataset, iter_checkpoints,
)
from trading_app.services.decision_episode_outcome_dataset import main
from test_decision_episode_chart import START, bar, build_fixture


def sample(hourly=False):
    n = 60 if hourly else 25
    return [bar(i) for i in range(n)], [bar(i) for i in range(n, n+241)]


def label(past, future):
    return label_checkpoint(past, future, point=0.01, tick_size=0.01)


class OutcomeMathTests(TestCase):
    def test_flat_prices_costs_counted_once(self):
        past, future = sample()
        r = label(past, future)
        self.assertEqual(r['price_only'][0]['values']['endpoint_price_ticks'], 0)
        for side in ('LONG', 'SHORT'):
            row = r['sides'][side]
            self.assertEqual(row['entry_time'], (past[-1].end+MINUTE).isoformat())
            self.assertAlmostEqual(row['paths'][0]['costs'][0]['endpoint_net_ticks'], -12)
            self.assertAlmostEqual(row['paths'][0]['costs'][1]['endpoint_net_ticks'], -18)
            self.assertAlmostEqual(row['paths'][0]['costs'][2]['endpoint_net_ticks'], -24)
            self.assertAlmostEqual(row['paths'][0]['costs'][0]['mfe_ticks'], 88)
            self.assertAlmostEqual(row['paths'][0]['costs'][0]['mae_ticks'], 112)

    def test_price_only_is_independent_of_spread(self):
        past, future = sample()
        a = label(past, future)['price_only']
        b = label([replace(x, spread=7) for x in past], [replace(x, spread=9) for x in future])['price_only']
        self.assertEqual(a, b)

    def test_variable_spread_long_entry_short_exit(self):
        past, future = sample()
        future[1] = replace(future[1], spread=.2)
        future[2] = replace(future[2], spread=.5)
        r = label(past, future)
        self.assertAlmostEqual(r['sides']['LONG']['paths'][0]['costs'][0]['endpoint_net_ticks'], -22)
        self.assertAlmostEqual(r['sides']['SHORT']['paths'][0]['costs'][0]['endpoint_net_ticks'], -52)

    def test_decision_minute_not_proxy_fill_and_horizon_from_fill(self):
        past, future = sample()
        future[0] = bar(25, 1000)
        future[2] = bar(27, 105)
        r = label(past, future)
        self.assertAlmostEqual(r['sides']['LONG']['paths'][0]['costs'][0]['endpoint_net_ticks'], 488)
        self.assertAlmostEqual(r['sides']['SHORT']['paths'][0]['costs'][0]['endpoint_net_ticks'], -512)
        self.assertEqual(r['sides']['LONG']['paths'][0]['label_end'], (START+28*MINUTE).isoformat())

    def test_first_extreme_tie_retained_and_zero_excursions_null_time(self):
        past, future = sample()
        r = label(past, future)
        self.assertEqual(r['sides']['LONG']['paths'][0]['costs'][0]['mfe_interval'][0], future[1].start.isoformat())
        r = label(past, [replace(x, high=100, low=100) for x in future])
        self.assertEqual(r['sides']['LONG']['paths'][0]['costs'][0]['mfe_ticks'], 0)
        self.assertIsNone(r['sides']['LONG']['paths'][0]['costs'][0]['mfe_interval'])

    def test_gap_short_horizon_survives_long_horizon_censored(self):
        past, future = sample()
        del future[4]
        r = label(past, future)
        self.assertIsNone(r['sides']['LONG']['paths'][0]['censor_reason'])
        self.assertEqual(r['sides']['LONG']['paths'][1]['censor_reason'], 'MISSING_EXECUTABLE_MINUTE')
        self.assertIsNone(r['sides']['LONG']['paths'][1]['costs'])

    def test_gap_before_entry_never_jumps_forward(self):
        past, future = sample()
        r = label(past, future[1:])
        self.assertIsNone(r['sides']['LONG']['entry_time'])
        self.assertEqual(r['sides']['LONG']['paths'][0]['censor_reason'], 'MISSING_EXECUTABLE_MINUTE')

    def test_source_end_not_loss(self):
        past, future = sample()
        r = label(past, future[:2])
        self.assertEqual(r['sides']['SHORT']['paths'][0]['censor_reason'], 'SOURCE_END')
        self.assertIsNone(r['sides']['SHORT']['paths'][0]['costs'])

    def test_scale_and_structure_are_past_only_and_exclude_current_extreme(self):
        past, future = sample()
        past[-1] = replace(past[-1], high=110)
        c = context(past, .01)
        self.assertEqual(c['low'], 99)
        self.assertAlmostEqual(c['ask_high'], 101.1)
        self.assertAlmostEqual(c['V'], 2.45)
        self.assertEqual(label(past, future)['frozen_context'], label(past, [bar(i, 1000) for i in range(25, 266)])['frozen_context'])

    def test_warmup_does_not_block_price_labels(self):
        past, future = sample()
        r = label(past[-5:], future)
        self.assertIsNone(r['frozen_context'])
        self.assertIsNotNone(r['price_only'][0]['values'])
        self.assertEqual(r['sides']['LONG']['geometry']['censor_reason'], 'VOLATILITY_WARMUP')

    def test_grid_rounds_away(self):
        self.assertEqual(grid(99.991, .01, False), 99.99)
        self.assertEqual(grid(100.001, .01, True), 100.01)
        self.assertEqual(grid(100, .01, True), 100)

    def test_stop_dedup_preserves_listed_order(self):
        past, _ = sample()
        ctx = {'V': 1, 'low': 99.11, 'ask_high': 101}
        rows = stops(past, ctx, 'LONG', .01, .01)
        self.assertEqual(rows[0][0], 'STRUCTURE_20')
        self.assertNotIn('VOL_1_0', [name for name, _ in rows])

    def test_same_candle_both_barriers_is_censored_both_sides(self):
        b = bar(1, high=103, low=97)
        for side, stop, zone in (('LONG', 98, 102), ('SHORT', 102, 98)):
            event = first_barrier([b], side, stop, zone)
            self.assertEqual(event['event'], 'AMBIGUOUS')
            self.assertEqual(event['censor_reason'], 'AMBIGUOUS_M1_BARRIER_ORDER')

    def test_open_stop_precedes_later_zone_not_ambiguous(self):
        event = first_barrier([bar(1, 100, high=103, low=97, open_=97)], 'LONG', 98, 102)
        self.assertEqual(event['event'], 'STOP')
        self.assertEqual(event['event_interval'][0], event['event_interval'][1])

    def test_short_stop_uses_ask(self):
        b = replace(bar(1, high=101, low=100), spread=.5)
        self.assertEqual(first_barrier([b], 'SHORT', 101.4)['event'], 'STOP')

    def test_invalid_stop_at_gap_fill(self):
        past, future = sample()
        future[1] = bar(26, 90)
        r = label(past, future)
        self.assertTrue(all(x['censor_reason'] == 'INVALID_AT_PROXY_FILL' for x in r['sides']['LONG']['geometry']['rows']))

    def test_wait_latency_minute_is_not_exact_fill(self):
        past, future = sample()
        rows = wait_labels(past, future, context(past, .01), 'LONG', .01)['rows']
        self.assertTrue(all(x['fill_or_expiry'] == 'INTERVAL_CENSORED' for x in rows))
        self.assertTrue(all(x['entry_time'] is None for x in rows))

    def test_wait_later_open_trigger_and_expiry(self):
        past, _ = sample()
        future = [bar(i, high=100, low=100) for i in range(25, 266)]
        ctx = context(past, .01)
        rows = wait_labels(past, future, ctx, 'LONG', .01)['rows']
        self.assertTrue(all(x['fill_or_expiry'] == 'EXPIRED' for x in rows))
        future[1] = bar(26, 101)
        row = wait_labels(past, future, ctx, 'LONG', .01)['rows'][1]
        self.assertEqual(row['fill_or_expiry'], 'TRIGGER_AT_PROXY_OPEN')
        self.assertEqual(row['entry_time'], future[1].start.isoformat())
        self.assertEqual(row['followup_status'], 'M1_PROXY_PATH_FROM_ESTABLISHED_OPEN')
        self.assertIsNotNone(row['path_values'][0]['costs'])
        self.assertEqual(row['path_values'][0]['label_end'], future[2].end.isoformat())

    def test_wait_after_15m_not_selected(self):
        past, _ = sample()
        future = [bar(i, high=100, low=100) for i in range(25, 266)]
        future[15] = bar(40, 110)
        rows = wait_labels(past, future, context(past, .01), 'LONG', .01)['rows']
        self.assertTrue(all(x['fill_or_expiry'] == 'EXPIRED' for x in rows))

    def test_no_supervision_at_or_after_stop_or_recovery(self):
        past, future = sample(hourly=True)
        future[4] = bar(64, 90)
        future[5] = bar(65, 120)
        r = label(past, future)['sides']['LONG']['supervision']
        self.assertEqual(len(r['rows']), 3)
        self.assertEqual(r['stop_event']['index'], 3)
        self.assertEqual(r['terminal_reason'], 'HARD_STOP_ALREADY_ENDED_EPISODE')
        self.assertTrue(all(x['checkpoint_utc'] <= future[4].start.isoformat() for x in r['rows']))
        self.assertIsNone(r['rows'][-1]['remaining_path'][0]['values'])

    def test_remaining_movement_does_not_recharge_entry(self):
        past, future = sample(hourly=True)
        r = label(past, future)['sides']['LONG']['supervision']['rows'][0]
        self.assertAlmostEqual(r['immediate_close_net_ticks'], -12)
        self.assertAlmostEqual(r['remaining_path'][0]['values']['incremental_endpoint_ticks'], 0)

    def test_future_append_cannot_change_completed_horizon(self):
        past, future = sample()
        a, b = label(past, future[:70]), label(past, future)
        for side in ('LONG', 'SHORT'):
            self.assertEqual(a['sides'][side]['paths'][:-1], b['sides'][side]['paths'][:-1])
        self.assertEqual(a['price_only'][:-1], b['price_only'][:-1])

    def test_nonhourly_seed_no_supervision(self):
        self.assertEqual(label(*sample())['sides']['LONG']['supervision']['status'], 'NOT_HOURLY_SEED')

    def test_analytical_rising_path_both_sides_every_horizon(self):
        past, _ = sample()
        # Fill at minute26 BID=100; each subsequent minute rises by .1.
        future = [bar(i, 100+(i-26)*.1, high=100+(i-26)*.1+.05,
                      low=100+(i-26)*.1-.05) for i in range(25, 281)]
        r = label(past, future)
        for side, sign in (('LONG', 1), ('SHORT', -1)):
            for row in r['sides'][side]['paths']:
                h = row['horizon_minutes']
                for cost in row['costs']:
                    expected = (sign*(h-1)*.1-cost['cost_multiplier']*.12)/.01
                    self.assertAlmostEqual(cost['endpoint_net_ticks'], expected)

    def test_short_supervision_ends_at_ask_stop(self):
        past, future = sample(hourly=True)
        future[3] = replace(future[3], spread=10)
        r = label(past, future)['sides']['SHORT']['supervision']
        self.assertEqual(len(r['rows']), 2)
        self.assertEqual(r['stop_event']['index'], 2)

    def test_short_wait_mirrors_long(self):
        past, _ = sample()
        future = [bar(i, high=100, low=100) for i in range(25, 281)]
        future[1] = bar(26, 99)
        r = wait_labels(past, future, context(past, .01), 'SHORT', .01)['rows'][1]
        self.assertEqual(r['fill_or_expiry'], 'TRIGGER_AT_PROXY_OPEN')
        self.assertAlmostEqual(r['proxy_price'], 98.99)
        self.assertIsNone(r['path_values'][-1]['censor_reason'])

    def test_supervision_gap_no_future_recovery(self):
        past, future = sample(hourly=True)
        del future[5]
        r = label(past, future)['sides']['LONG']['supervision']
        self.assertEqual(len(r['rows']), 4)
        self.assertEqual(r['terminal_reason'], 'MISSING_EXECUTABLE_MINUTE')
        self.assertIsNone(r['rows'][-1]['remaining_path'][0]['values'])

    def test_month_boundary_does_not_censor_contiguous_path(self):
        from datetime import UTC, datetime
        past, future = sample()
        delta = datetime(2024, 1, 31, 23, 35, tzinfo=UTC)-START
        shifted = [[replace(b, start=b.start+delta, end=b.end+delta) for b in seq]
                   for seq in (past, future)]
        r = label(*shifted)
        self.assertTrue(all(x['censor_reason'] is None for x in r['sides']['LONG']['paths']))

    def test_invalid_units_order_and_bar_interval_rejected(self):
        past, future = sample()
        with self.assertRaises(ValueError):
            label_checkpoint(past, future, point=float('nan'), tick_size=.01)
        with self.assertRaises(ValueError):
            label(past, [future[1], future[0]])
        with self.assertRaises(ValueError):
            label(past, [replace(future[0], end=future[0].end+MINUTE)])

    def test_checkpoint_stream_no_outcome_filter_and_lookahead_bound(self):
        counts = Counter()
        rows = list(iter_checkpoints([bar(i) for i in range(600)], counts))
        self.assertEqual(len(rows), 120)
        self.assertTrue(all(len(p) <= 21 and len(f) <= 255 for p, f in rows))
        self.assertEqual(len(rows[-1][1]), 0)


class OutcomeDatasetTests(TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        self.protocol_path, self.protocol = build_fixture(self.root)

    def build(self, name='outcomes-01', limit=None):
        return build_outcome_dataset(workspace=self.root, protocol_path=self.protocol_path,
                                     dataset_id=name, max_checkpoints=limit)

    def test_build_side_counts_separate_files_and_no_p2_tick_reads(self):
        original = Path.open
        def guard(path, mode='r', *args, **kwargs):
            if 'r' in mode:
                self.assertNotIn('p2', path.parts)
                self.assertNotIn('tick_history', path.parts)
                self.assertNotEqual(path.name, 'DO_NOT_READ.jsonl')
            return original(path, mode, *args, **kwargs)
        with patch.object(Path, 'open', guard):
            output = self.build()
            result = inspect_outcome_dataset(output, verify_shards=True)
        r = result['report']
        self.assertEqual(r['status'], STATUS)
        self.assertEqual(r['counts']['labeled_checkpoints'], 25)
        self.assertEqual(r['counts']['rows:paths'], 50)
        self.assertFalse(r['model_ready'])
        self.assertFalse(r['orders_enabled'])
        self.assertEqual(len(list(output.glob('*.gz'))), 5)
        with gzip.open(next(output.glob('*.price_paths.jsonl.gz')), 'rt') as handle:
            rows = [json.loads(x) for x in handle]
        self.assertEqual(len(rows), 25)
        self.assertTrue(all('features' not in r and r['role'] == 'DEVELOPMENT_LABEL_ONLY' for r in rows))

    def test_limited_build_is_explicit_but_source_counts_verified(self):
        r = inspect_outcome_dataset(self.build(limit=3))['report']
        self.assertEqual(r['coverage'], 'LIMITED_SMOKE_NOT_FULL_DATASET')
        self.assertEqual(r['counts']['m1_bars'], 125)
        self.assertEqual(r['counts']['eligible_checkpoints'], 25)
        self.assertEqual(r['counts']['labeled_checkpoints'], 3)

    def test_no_overwrite_deterministic_shards(self):
        a = self.build()
        with self.assertRaises(FileExistsError):
            self.build()
        b = self.build('outcomes-02')
        for p in a.glob('*.gz'):
            self.assertEqual(p.read_bytes(), (b/p.name).read_bytes())

    def test_source_corruption_no_output_published(self):
        payload = self.root/self.protocol['binding']['sources']['m1']['root']/'chunks/001/bars_m1.jsonl'
        with payload.open('ab') as handle:
            handle.write(b'\n')
        with self.assertRaisesRegex(ValueError, 'hash mismatch'):
            self.build()
        self.assertFalse((self.root/OUTPUT/'outcomes-01').exists())

    def test_output_corruption_inspect_detects(self):
        path = self.build()
        file = next(path.glob('*.gz'))
        data = bytearray(file.read_bytes())
        data[-1] ^= 1
        file.write_bytes(data)
        with self.assertRaisesRegex(ValueError, 'hash mismatch'):
            inspect_outcome_dataset(path, verify_shards=True)

    def test_capacity_failure_cleans_partial(self):
        self.protocol['binding']['capacity_counts']['m1_timestamps'] += 1
        with patch('trading_app.decision_episodes.outcome_dataset.load_protocol', return_value=self.protocol):
            with self.assertRaisesRegex(ValueError, 'capacity'):
                self.build()
        self.assertEqual(list((self.root/OUTPUT).iterdir()), [])

    def test_low_disk_unsafe_path_and_limit(self):
        with patch('trading_app.decision_episodes.outcome_dataset.shutil.disk_usage') as disk:
            disk.return_value.free = 0
            with self.assertRaises(OSError):
                self.build()
        with self.assertRaises(ValueError):
            self.build('../escape')
        with self.assertRaises(ValueError):
            self.build(limit=0)

    def test_cli_inspect_and_safe_error(self):
        path = self.build()
        with redirect_stdout(io.StringIO()) as out:
            self.assertEqual(main(['inspect', '--dataset', str(path), '--verify-shards', '--examples']), 0)
        self.assertIn('training=False', out.getvalue())
        with redirect_stderr(io.StringIO()):
            self.assertEqual(main(['inspect', '--dataset', str(self.root/'missing')]), 1)

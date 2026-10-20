"""Sufficient tie certificates checked against every permutation of small groups."""
from datetime import timedelta
from itertools import permutations, product
import json
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

import numpy as np

import test_p2_dynamic_exit_dataset as base
from trading_app.p2 import exit_ties as m
from trading_app.p2 import prospective_market as market


def add_group(a, second, bids):
    group = np.repeat(a[second:second+1],len(bids))
    group['bid'] = bids
    group['ask'] = np.asarray(bids)+.2
    return np.concatenate([a[:second],group,a[second+1:]])


def run(a,row=base.ROW):
    bars,values = base.inputs()
    return m.episode_rows(a,row,bars,values,'train')


class TieTests(TestCase):
    def exhaustive(self,a,row=base.ROW):
        """Compare certificate result against all orders, without tie censorship."""
        _,groups = m.classify_ties(a,row)
        self.assertTrue(groups)
        self.assertTrue(all(g['certified'] for g in groups),groups)
        wanted = run(a,row)[:2]
        ranges = [np.flatnonzero(a['time_msc']==g['at_msc']) for g in groups]
        for choices in product(*(list(permutations(indices)) for indices in ranges)):
            changed=a.copy()
            for indices,choice in zip(ranges,choices):
                changed[indices]=a[list(choice)]
            with patch.object(m,'classify_ties',return_value=([],[])):
                self.assertEqual(run(changed,row)[:2],wanted)

    def test_no_ties_matches_original_math(self):
        for side in (-1,1):
            a=base.ticks();a['bid'][120:]=98;a['ask'][120:]=98.2
            row=dict(base.ROW,side=side)
            new=run(a,row);old=base.run(a,row)
            # IDs intentionally bind the new protocol; all numerical behavior agrees.
            for records in (new[0],new[1],old[0],old[1]):
                for r in records:r.pop('decision_id')
            self.assertEqual(new,old)

    def test_pre_tp1_inert_groups_preserve_extrema_for_all_orders(self):
        a=add_group(base.ticks(),20,[99.9,100.1,100.05])
        # Insert later group by timestamp, avoiding index shifts after first insert.
        i=int(np.searchsorted(a['time_msc'],40000))
        a=add_group(a,i,[100.15,100.05])
        a['bid'][a['time_msc']>=120000]=98;a['ask'][a['time_msc']>=120000]=98.2
        self.exhaustive(a)

    def test_target_crossings_have_fixed_fill_independent_of_order(self):
        a=base.ticks()
        a=add_group(a,100,[101.1,102.5,101.5])
        self.exhaustive(a)

    def test_post_tp1_activation_with_positive_quotes_is_invariant(self):
        a=base.ticks();a['bid'][30:]=101.4;a['ask'][30:]=101.6
        a=add_group(a,31,[100.8,101.5])
        a['bid'][a['time_msc']>=90000]=100.2;a['ask'][a['time_msc']>=90000]=100.4
        self.exhaustive(a)
        self.assertEqual(run(a)[0][0]['phase'],'POST_TP1')

    def test_sell_uses_ask_and_inert_ties_are_invariant(self):
        a=add_group(base.ticks(),20,[100.,100.1,99.9])
        a['bid'][a['time_msc']>=120000]=102;a['ask'][a['time_msc']>=120000]=102.2
        self.exhaustive(a,dict(base.ROW,side=-1))

    def test_seeded_certified_groups_match_permutation_oracle(self):
        rng=np.random.default_rng(20261020)
        certified=0
        for side in (-1,1):
            for _ in range(40):
                a=base.ticks()
                # Include favorable/adverse prices and two independently ordered
                # groups. Certification, not outcome preference, chooses cases.
                a=add_group(a,30,rng.uniform(98.5,101.5,2))
                index=int(np.searchsorted(a['time_msc'],100000))
                a=add_group(a,index,rng.uniform(98.5,101.5,2))
                a['bid'][a['time_msc']>=150000]=97 if side==1 else 103
                a['ask'][a['time_msc']>=150000]=97.2 if side==1 else 103.2
                row=dict(base.ROW,side=side)
                if all(g['certified'] for g in m.classify_ties(a,row)[1]):
                    self.exhaustive(a,row);certified+=1
        self.assertGreater(certified,20)

    def test_entry_decision_close_and_horizon_quotes_stay_censored(self):
        for second in (1,61,62,7200):
            with self.subTest(second=second):
                a=add_group(base.ticks(),second,[100,100.1])
                blocked,details=m.classify_ties(a,base.ROW)
                self.assertTrue(blocked)
                self.assertIn('SAMPLED_PRICE',details[0]['reasons'])
                f,y,_=run(a)
                if second==1:self.assertFalse(f)
                else:self.assertTrue(not y or any(x['choice'] is None for x in y))

    def test_stop_overshoot_and_tp_sl_same_time_not_guessed(self):
        for bids in ([98,97.5],[98,102.5]):
            a=add_group(base.ticks(),100,bids)
            self.assertIn('ORIGINAL_STOP_PRICE_OR_EVENT_ORDER',m.classify_ties(a,base.ROW)[1][0]['reasons'])
            self.assertIsNone(run(a)[1][0]['choice'])

    def test_runner_activation_race_and_runner_stop_price_not_guessed(self):
        for second,bids in ((31,[100.2,100.8]),(90,[100.1,100.2])):
            a=base.ticks();a['bid'][30:]=101.4;a['ask'][30:]=101.6
            a=add_group(a,second,bids)
            self.assertIn('RUNNER_STOP_PRICE_OR_ACTIVATION_ORDER',m.classify_ties(a,base.ROW)[1][0]['reasons'])

    def test_gap_invalid_quote_and_regression_remain_blocked(self):
        a=add_group(base.ticks(),20,[100,100.1])
        a=a[(a['time_msc']<100000)|(a['time_msc']>=110000)]
        self.assertIsNone(run(a)[1][0]['choice'])
        b=base.ticks();b['bid'][100]=float('nan')
        self.assertIsNone(run(b)[1][0]['choice'])
        b=base.ticks();b['time_msc'][100]=0
        self.assertEqual(run(b)[2],{'TIMESTAMP_REGRESSION':1})

    def test_future_change_cannot_change_existing_decision_features(self):
        a=add_group(base.ticks(),20,[100,100.1])
        b=a.copy();b['bid'][b['time_msc']>=120000]=98;b['ask'][b['time_msc']>=120000]=98.2
        self.assertEqual(run(a)[0][0],run(b)[0][0])
        self.assertNotEqual(run(a)[1][0],run(b)[1][0])

    def test_identical_ties_are_not_conflicts_and_inputs_unchanged(self):
        a=add_group(base.ticks(),20,[100,100])
        before=a.copy();self.assertEqual(m.classify_ties(a,base.ROW),([],[]))
        run(a);np.testing.assert_array_equal(a,before)

    def test_build_freezes_binding_and_preserves_original_snapshot(self):
        import test_p2_prospective_dataset as fixtures
        f=fixtures.DatasetTests();f.setUp();self.addCleanup(f.doCleanups)
        path=f.root/market.OUTPUT/'plan.json';plan=json.loads(path.read_bytes())
        plan['end']=(f.start+timedelta(minutes=135)).isoformat();path.write_text(json.dumps(plan))
        manifest=f.root/market.OUTPUT/'manifest.json';value=json.loads(manifest.read_bytes())
        value['plan_sha256']=market.digest(path.read_bytes());manifest.write_text(json.dumps(value))
        f.ready();original=f.build()
        for name in (m.PROTOCOL,m.exit_activity.PROTOCOL):
            (f.root/name).write_bytes(Path(name).read_bytes())
        m.exit_activity.build(f.root)
        snapshot=f.root/m.prospective_dataset.OUTPUT/'snapshots'/original['snapshot']
        before={p:p.read_bytes() for p in snapshot.iterdir() if p.is_file()}
        result=m.build(f.root)
        self.assertEqual(result['orders_sent'],0);self.assertEqual(result['training_fits'],0)
        self.assertFalse(result['training_ready'])
        self.assertEqual(m.build(f.root)['outputs'],result['outputs'])
        for p,raw in before.items():self.assertEqual(p.read_bytes(),raw)
        (f.root/m.PROTOCOL).write_bytes(Path(m.PROTOCOL).read_bytes()+b'\n')
        with self.assertRaisesRegex(ValueError,'FROZEN_BINDING_CHANGED'):m.build(f.root)

    def test_report_escapes_text(self):
        html=m.render(dict(status='<script>x</script>',stages=[]))
        self.assertNotIn('<script>',html)

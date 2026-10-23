"""Immutable offline research registration; all inputs synthetic."""
from copy import deepcopy
from datetime import datetime, UTC, timedelta
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from trading_app.p2 import exit_experiment as m
from trading_app.services.p2_exit_experiment import main


class ExperimentTests(unittest.TestCase):
    def setUp(self):
        temp=TemporaryDirectory();self.addCleanup(temp.cleanup);self.root=Path(temp.name)
        (self.root/'docs').mkdir()
        for name in (m.PROTOCOL,'docs/p2_dynamic_exit_protocol.json','docs/p2_exit_activity_protocol.json',
                     'docs/p2_exit_ties_protocol.json','docs/p2_exit_extension_protocol.json'):
            (self.root/name).write_bytes(Path(name).read_bytes())
        self.now=datetime(2026,1,10,12,tzinfo=UTC)
        bounds=[datetime(2026,1,d,tzinfo=UTC).isoformat() for d in (1,3,5,7)]
        self.sources={}
        for name in m.SOURCES:
            rows={n:[] for n in m.FILES}
            blocks=[(1,10),(3,5),(5,10)] if name=='exit_ties' else [(7,5)]
            for day,count in blocks:
                for i in range(count):
                    epoch=int(datetime(2026,1,day,tzinfo=UTC).timestamp())+7200+i*7500
                    ep=f'{name}:{day}:{i}'
                    rows['episodes.jsonl'].append(dict(episode=ep,decision_epoch=epoch,status='ASSEMBLED'))
                    for phase,offset in [('PRE_TP1',60),('POST_TP1',120)]:
                        key=ep+phase; at=(epoch+offset)*1000
                        rows['decisions.jsonl'].append(dict(decision_id=key,episode=ep,split='SOURCE',phase=phase,
                            decision_at_msc=at,last_quote_at_msc=at,feature_bar_closed_epoch=at//1000,
                            features=dict.fromkeys(m.FEATURES,1.),open_allocations=2 if phase=='PRE_TP1' else 1,
                            provenance='REGISTERED_WINDOW_RECONSTRUCTION_NOT_LIVE_DECISIONS',live_receipt_parity=False))
                        rows['outcomes.jsonl'].append(dict(decision_id=key,episode=ep,split='SOURCE',
                            status='GROSS_PROXY_RESOLVED',close_minus_hold_atr=1.,choice='CLOSE',outcome_end_msc=at+1000,net_label=None))
            stages=[dict(split=s,phase=p,resolved_episodes=n,decision_rows=n,resolved_rows=n)
                for s,n in [('train',10),('validation',5),('evaluation',15)] for p in ('PRE_TP1','POST_TP1')]
            report=dict(status='READY_FOR_PROTOCOL',window_start=bounds[0] if name=='exit_ties' else bounds[-1],
                window_end=bounds[-1] if name=='exit_ties' else datetime(2026,1,9,tzinfo=UTC).isoformat(),
                partition_boundaries_utc=bounds,original_boundaries_unchanged=bounds,stages=stages)
            self.sources[name]=(report,rows)
        self.write_sources()

    def write_sources(self):
        hashes={}
        for name,(report,rows) in self.sources.items():
            folder=self.root/'data/p2/reports'/name;folder.mkdir(parents=True,exist_ok=True)
            raw={n:b''.join(m.encoded(r)+b'\n' for r in items) for n,items in rows.items()}
            for n,v in raw.items():(folder/n).write_bytes(v)
            report['outputs']={n:m.sha(v) for n,v in raw.items()}
            (folder/'report.json').write_bytes(m.encoded(report))
            binding={} if name=='exit_ties' else dict(registration=dict(prior=hashes['exit_ties']))
            (folder/'binding.json').write_bytes(m.encoded(binding))
            hashes[name]={n:m.sha((folder/n).read_bytes()) for n in ('report.json','binding.json',*m.FILES)}

    def register(self):return m.register(self.root,now=self.now)

    def test_fixed_budget_and_future_window_without_training(self):
        r=self.register();self.assertEqual(r['max_fits'],12);self.assertEqual(r['training_fits'],0)
        self.assertFalse(r['execution_eligible']);self.assertEqual(r['orders_sent'],0)
        self.assertEqual(r['holdout']['start'],'2026-01-11T00:00:00+00:00')
        self.assertEqual(r['holdout']['end'],'2026-01-25T00:00:00+00:00')
        fits=json.loads((self.root/m.OUTPUT/'fit_plan.json').read_bytes())
        self.assertEqual(len({x['fit_id'] for x in fits}),12)
        self.assertEqual({x['model']['family'] for x in fits},{'RIDGE','TREE'})

    def test_repeat_and_status_do_not_roll_window_or_rewrite_frozen_files(self):
        r=self.register();folder=self.root/m.OUTPUT
        before={p.name:p.read_bytes() for p in folder.iterdir() if p.is_file()}
        self.assertEqual(m.register(self.root,now=self.now+timedelta(days=30)),r)
        self.assertEqual(m.verify(self.root),r)
        self.assertEqual(before,{p.name:p.read_bytes() for p in folder.iterdir() if p.is_file()})

    def test_frozen_inputs_and_source_partitions_remain_unchanged(self):
        before={p:p.read_bytes() for p in (self.root/'data/p2/reports').rglob('*.jsonl')}
        self.register()
        self.assertTrue(all(p.read_bytes()==v for p,v in before.items()))
        rows=[json.loads(v) for v in (self.root/m.OUTPUT/'decisions.jsonl').read_bytes().splitlines()]
        self.assertTrue(all(r['split']=='development_evaluation' for r in rows if r['source_block']=='exit_extension'))
        self.assertTrue(all(r['source_split']=='SOURCE' for r in rows))

    def test_outcome_sign_cannot_change_selection(self):
        r=self.register()
        source=deepcopy(self.sources)
        for _,rows in source.values():
            for label in rows['outcomes.jsonl']:label.update(close_minus_hold_atr=-1.,choice='HOLD')
        _,stages,exclusions=m.assemble(source)
        self.assertEqual(stages,r['stages']);self.assertEqual(exclusions,r['exclusions'])

    def test_extension_does_not_reopen_old_boundary_purges(self):
        source=deepcopy(self.sources);report,data=source['exit_ties']
        epoch=int(datetime.fromisoformat(report['window_end']).timestamp())-3600
        ep=dict(episode='old-purged',decision_epoch=epoch,status='ASSEMBLED')
        data['episodes.jsonl'].append(ep)
        row=deepcopy(data['decisions.jsonl'][0]);label=deepcopy(data['outcomes.jsonl'][0])
        row.update(episode=ep['episode'],decision_id='old-purged:1',decision_at_msc=(epoch+60)*1000,
            last_quote_at_msc=(epoch+60)*1000,feature_bar_closed_epoch=epoch+60)
        label.update(episode=ep['episode'],decision_id=row['decision_id'],outcome_end_msc=(epoch+120)*1000)
        data['decisions.jsonl'].append(row);data['outcomes.jsonl'].append(label)
        rows,_,excluded=m.assemble(source)
        self.assertEqual(excluded['purged_decision_rows'],1)
        self.assertFalse(any(r['episode']=='old-purged' for r in rows['decisions']))

    def test_future_feature_or_label_leakage_rejected(self):
        for field in ('quote','bar','outcome'):
            source=deepcopy(self.sources);r=source['exit_ties'][1]['decisions.jsonl'][0]
            if field=='quote':r['last_quote_at_msc']=r['decision_at_msc']+1
            elif field=='bar':r['feature_bar_closed_epoch']=r['decision_at_msc']//1000+60
            else:source['exit_ties'][1]['outcomes.jsonl'][0]['outcome_end_msc']=r['decision_at_msc']+100000000
            with self.subTest(field=field),self.assertRaisesRegex(ValueError,'CAUSALITY|OUTCOME_HORIZON'):m.assemble(source)

    def test_censored_is_not_zero_or_missing_label(self):
        source=deepcopy(self.sources)
        source['exit_ties'][1]['outcomes.jsonl'][0].update(status='CENSORED_BRANCH',close_minus_hold_atr=0.,choice=None,outcome_end_msc=None)
        with self.assertRaisesRegex(ValueError,'LABEL_AVAILABILITY'):m.assemble(source)

    def test_duplicate_or_orphan_labels_rejected(self):
        for change in ('duplicate','orphan'):
            source=deepcopy(self.sources);ys=source['exit_ties'][1]['outcomes.jsonl']
            extra=deepcopy(ys[0])
            if change=='orphan':extra['decision_id']='orphan'
            ys.append(extra)
            with self.subTest(change=change),self.assertRaisesRegex(ValueError,'DUPLICATE_LABEL|ORPHAN_LABEL'):m.assemble(source)

    def test_unknown_or_nonfinite_features_rejected(self):
        for value in (float('nan'),float('inf'),True):
            source=deepcopy(self.sources);source['exit_ties'][1]['decisions.jsonl'][0]['features']['atr14']=value
            with self.assertRaisesRegex(ValueError,'ROW_SCHEMA'):m.assemble(source)

    def test_source_tampering_blocks_status(self):
        self.register();p=self.root/'data/p2/reports/exit_ties/decisions.jsonl';p.write_bytes(p.read_bytes()+b'\n')
        with self.assertRaisesRegex(ValueError,'SOURCE_HASH'):m.verify(self.root)

    def test_protocol_change_after_registration_blocks(self):
        self.register();p=self.root/m.PROTOCOL;d=json.loads(p.read_bytes());d['models'][0]['alpha']=2;p.write_bytes(m.encoded(d))
        with self.assertRaisesRegex(ValueError,'BINDING_CHANGED'):m.verify(self.root)

    def test_export_and_manifest_tampering_block(self):
        self.register();p=self.root/m.OUTPUT/'fit_plan.json';old=p.read_bytes();p.write_bytes(b'[]')
        with self.assertRaisesRegex(ValueError,'OUTPUT_CHANGED'):m.verify(self.root)
        p.write_bytes(old);p=self.root/m.OUTPUT/'manifest.json';d=json.loads(p.read_bytes());d['holdout']['start']='2000-01-01T00:00:00+00:00';p.write_bytes(m.encoded(d))
        with self.assertRaisesRegex(ValueError,'MANIFEST_CHANGED'):m.verify(self.root)

    def test_partial_publication_not_overwritten(self):
        p=self.root/m.OUTPUT/'protocol.json';p.parent.mkdir(parents=True);p.write_text('partial')
        with self.assertRaisesRegex(ValueError,'PARTIAL_REGISTRATION'):self.register()
        self.assertEqual(p.read_text(),'partial')

    def test_holdout_cannot_overlap_development(self):
        with self.assertRaisesRegex(ValueError,'HOLDOUT_OVERLAP'):
            m.register(self.root,now=datetime(2026,1,5,tzinfo=UTC))

    def test_source_changes_during_registration_do_not_publish(self):
        original=m.inputs;calls=[]
        def changing(root):
            p,s,b=original(root);calls.append(1)
            if len(calls)>1:b['changed']=True
            return p,s,b
        with patch.object(m,'inputs',side_effect=changing),self.assertRaisesRegex(ValueError,'CHANGED_DURING_BUILD'):self.register()
        self.assertFalse((self.root/m.OUTPUT/'manifest.json').exists())

    def test_live_files_are_not_touched_and_report_is_escaped(self):
        live=self.root/'data/p2/demo/owner_demo';live.mkdir(parents=True)
        (live/'engine.json').write_text('LIVE SENTINEL')
        self.register();self.assertEqual((live/'engine.json').read_text(),'LIVE SENTINEL')
        r=m.verify(self.root);r['status']='<script>bad</script>';m.publish(self.root,r)
        self.assertNotIn('<script>',(self.root/m.REPORT/'index.html').read_text())

    def test_cli_missing_source_returns_failure_without_private_error(self):
        from contextlib import redirect_stdout
        from io import StringIO
        out=StringIO()
        with patch('trading_app.services.p2_exit_experiment.Path.cwd',return_value=self.root),patch(
                'trading_app.services.p2_exit_experiment.verify',side_effect=RuntimeError('private-secret')),redirect_stdout(out):
            self.assertEqual(main(['status']),2)
        self.assertNotIn('private-secret',out.getvalue())

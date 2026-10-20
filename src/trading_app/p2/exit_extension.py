"""One isolated historical development extension; no execution or model fitting."""
from collections import Counter
from datetime import datetime, UTC
from io import BytesIO
import json
from pathlib import Path

import numpy as np

from trading_app.p2 import prospective_market as market, prospective_dataset as dataset
from trading_app.p2 import exit_ties, exit_capacity, market_features
from trading_app.p2.config import local_path
from trading_app.p2.storage.journal import WriterLock, atomic_json, replace_with_retry

PROTOCOL = 'docs/p2_exit_extension_protocol.json'
WORKSPACE = 'data/p2/research/exit_extension_v1'
OUTPUT = 'data/p2/reports/exit_extension'


def workspace(root):
    # Existing collectors/loaders run beneath a separate research root. Their
    # original paths, bindings and the live controller's locks remain untouched.
    return local_path(Path(root), WORKSPACE)


def protocol(root):
    p = json.loads(local_path(Path(root), PROTOCOL).read_bytes())
    expected = dict(start='2026-10-13T18:10:00+00:00', end='2026-10-19T18:10:00+00:00',
                    page_seconds=300, max_pages=1728, max_rows=5000000, max_bytes=104857600,
                    extension_embargo_seconds=3600, max_wall_seconds=1800)
    if any(p.get(k) != v for k,v in expected.items()) or any(
            p.get(k) is not False for k in ('orders_enabled','training_enabled','promotion_enabled')):
        raise ValueError('P2_EXIT_EXTENSION_PROTOCOL')
    return p


def prior(root):
    folder = local_path(Path(root), exit_ties.OUTPUT)
    report = json.loads((folder/'report.json').read_bytes())
    if report['window_end'] != protocol(root)['start']:
        raise ValueError('P2_EXIT_EXTENSION_NONADJACENT')
    files = ['report.json', 'binding.json', *report['outputs']]
    hashes = {n:market.digest((folder/n).read_bytes()) for n in files}
    if any(hashes[n] != h for n,h in report['outputs'].items()):
        raise ValueError('P2_EXIT_EXTENSION_PRIOR_CHANGED')
    return report, hashes


def binding(root):
    p = protocol(root); old, hashes = prior(root)
    return dict(protocol=market.digest(local_path(Path(root), PROTOCOL).read_bytes()),
        prior=hashes, old_boundaries=old['partition_boundaries_utc'],
        capacity_protocol=market.digest(local_path(Path(root), 'docs/p2_exit_activity_protocol.json').read_bytes()),
        code={Path(m.__file__).name:market.digest(Path(m.__file__).read_bytes())
              for m in (market, dataset, exit_ties, exit_capacity, market_features)},
        algorithm=market.digest(Path(__file__).read_bytes()))


def register(root):
    w = workspace(root); p = protocol(root)
    with WriterLock(w/'.secrets/extension.lock'):
        if (w/'binding.json').exists():
            return inspect(root)
        frozen = binding(root)
        folder = w/market.OUTPUT
        if (folder/'manifest.json').exists():
            raise ValueError('P2_EXIT_EXTENSION_UNBOUND_SOURCE')
        plan = dict(p, registered_at=datetime.now(UTC).isoformat(),warmup_minutes=180)
        atomic_json(folder/'plan.json', plan)
        atomic_json(folder/'manifest.json',dict(state='REGISTERED',
            plan_sha256=market.digest((folder/'plan.json').read_bytes()),next_from=p['start'],
            pages=[],rows=0,bytes=0,source_identity=None,orders_sent=0,training_fits=0,
            training_ready=False,last_error=None))
        atomic_json(w/'binding.json', frozen)
        return inspect(root)


def inspect(root):
    w = workspace(root); p = protocol(root)
    if json.loads((w/'binding.json').read_bytes()) != binding(root):
        raise ValueError('P2_EXIT_EXTENSION_BINDING_CHANGED')
    m = market.inspect(w)
    plan = json.loads((w/market.OUTPUT/'plan.json').read_bytes())
    if any(plan.get(k) != v for k,v in p.items()):
        raise ValueError('P2_EXIT_EXTENSION_PLAN_CHANGED')
    if len(m['pages']) > p['max_pages'] or m['rows'] > p['max_rows'] or m['bytes'] > p['max_bytes']:
        raise ValueError('P2_EXIT_EXTENSION_BUDGET')
    return m


class BudgetSource:
    """Check each compressed page BEFORE the reused collector commits it."""
    def __init__(self, source, manifest, plan):
        self.source, self.plan = source, plan
        self.rows, self.size = manifest['rows'], manifest['bytes']

    def initialize(self): self.source.initialize()
    def close(self): self.source.close()
    def market_identity(self): return self.source.market_identity()

    def read(self, start, end):
        raw = self.source.read(start,end)
        self.ticks, _ = market.page_quality(raw,start,end)
        if self.rows+len(self.ticks) > self.plan['max_rows']:
            raise ValueError('P2_EXIT_EXTENSION_LIMIT_REACHED')
        return raw

    def read_bars(self, start, end):
        bars = self.source.read_bars(start,end)
        if bars is None: raise ValueError('P2_PROSPECTIVE_BARS_UNAVAILABLE')
        stream=BytesIO(); np.savez_compressed(stream,ticks=self.ticks,bars=bars)
        size=len(stream.getvalue())
        if self.size+size > self.plan['max_bytes']:
            raise ValueError('P2_EXIT_EXTENSION_LIMIT_REACHED')
        self.rows+=len(self.ticks); self.size+=size
        return bars


def collect(root, source, *, max_pages=12, now=None, receipt_clock=market.clock):
    w=workspace(root)
    with WriterLock(w/'.secrets/extension.lock'):
        m=inspect(root)
        if m['state'] in ('BUDGET_REACHED','WINDOW_QUERIED'): return m
        result=market.collect(w,BudgetSource(source,m,protocol(root)),
                              max_pages=max_pages,now=now,receipt_clock=receipt_clock)
        if result.get('last_error') == 'P2_EXIT_EXTENSION_LIMIT_REACHED':
            result['state']='BUDGET_REACHED'
            atomic_json(w/market.OUTPUT/'manifest.json',result)
        return result


def merge_capacity(old, added):
    """Never repartition old rows or unpurge its old end boundary."""
    stages=[]
    for original in old['stages']:
        row=dict(original)
        extra=next(r for r in added['stages'] if r['split']==row['split'] and r['phase']==row['phase'])
        if row['split']=='evaluation':
            for k in ('decision_rows','resolved_rows','censored_rows','independent_episodes','resolved_episodes'):
                row[k]=row.get(k,0)+extra.get(k,0)
        row['shortfall']=max(0,row['minimum_resolved_episodes']-row['resolved_episodes'])
        stages.append(row)
    return stages


def build(root):
    root=Path(root); w=workspace(root); folder=local_path(root,OUTPUT)
    with WriterLock(w/'.secrets/extension.lock'):
        m=inspect(root); p=protocol(root)
        if m['state'] not in ('WINDOW_QUERIED','BUDGET_REACHED'):
            raise ValueError('P2_EXIT_EXTENSION_COLLECTION_INCOMPLETE')
        source_hash=market.digest(json.dumps(m,sort_keys=True).encode())
        build_binding=dict(source=source_hash,registration=json.loads((w/'binding.json').read_bytes()))
        if (folder/'binding.json').exists() and json.loads((folder/'binding.json').read_bytes())!=build_binding:
            raise ValueError('P2_EXIT_EXTENSION_FROZEN_REPORT_CHANGED')
        atomic_json(folder/'binding.json',build_binding)
        bars,ticks,receipts,samples,revisions=dataset.load_pages(w,m)
        episodes=[]; decisions=[]; outcomes=[]; alignment={'status':'NO_DATA'}; selection={}
        start=int(datetime.fromisoformat(p['start']).timestamp())
        end=int(datetime.fromisoformat(p['end']).timestamp())
        if bars is not None and len(bars):
            values,_=market_features.compute_features(bars)
            alignment=market_features.alignment(bars,samples,(-120,-60,0,60,120),.01)
            selected,selection=dataset.select_registered(bars,values,start,end)
            aligned=alignment['status']=='SAMPLED_RELATIVE_ALIGNMENT' and alignment['best']['offset_minutes']==0
            for row in selected:
                at=row['decision_epoch']; record=dict(row)
                # One-hour separation from old source, plus full reserved paths.
                # These filters cannot inspect outcomes or choose winning setups.
                if at<start+p['extension_embargo_seconds']: state='EXTENSION_EMBARGO'
                elif at+7203>=end: state='OUTSIDE_REGISTERED_HORIZON'
                elif at+7203>datetime.fromisoformat(m['next_from']).timestamp(): state='PENDING_HORIZON'
                elif not aligned: state='ALIGNMENT_UNRESOLVED'
                else:
                    window=ticks[(ticks['time_msc']>=at*1000)&(ticks['time_msc']<=(at+7203)*1000)]
                    f,y,q=exit_ties.episode_rows(window,row,bars,values,'DEVELOPMENT_EXTENSION')
                    for r in f:
                        r.update(provenance='REGISTERED_WINDOW_RECONSTRUCTION_NOT_LIVE_DECISIONS',
                                 live_receipt_parity=False,feature_bar_received_at=receipts[r['feature_bar_closed_epoch']-60])
                    decisions.extend(f); outcomes.extend(y); record['quality']=q
                    state='ASSEMBLED' if f else 'NO_USABLE_DECISIONS'
                record['status']=state; episodes.append(record)
        old,_=prior(root)
        bounds=[datetime.fromisoformat(v).timestamp() for v in old['partition_boundaries_utc']]
        bounds[-1]=end
        cap=json.loads(local_path(root,'docs/p2_exit_activity_protocol.json').read_bytes())
        added=exit_capacity.audit(dict(start=old['window_start'],end=p['end']),
            dict(source_window_complete=m['state']=='WINDOW_QUERIED',alignment=alignment),
            episodes,decisions,outcomes,cap,boundaries=bounds)
        stages=merge_capacity(old,added)
        ready=m['state']=='WINDOW_QUERIED' and alignment.get('status')=='SAMPLED_RELATIVE_ALIGNMENT' and alignment['best']['offset_minutes']==0 and not any(r['shortfall'] for r in stages)
        report=dict(status='READY_FOR_PROTOCOL' if ready else 'INCONCLUSIVE',
            window_start=p['start'],window_end=p['end'],collection_state=m['state'],
            pages=len(m['pages']),nonempty_pages=sum(x['tick_rows']>0 for x in m['pages']),
            ticks=m['rows'],compressed_bytes=m['bytes'],source_bars=0 if bars is None else len(bars),
            alignment=alignment,later_bar_revisions_ignored=revisions,selection=selection,
            selected_episodes=len(episodes),episode_statuses=dict(Counter(r['status'] for r in episodes)),
            decision_rows=len(decisions),resolved_labels=sum(y['choice'] is not None for y in outcomes),
            censored_labels=sum(y['choice'] is None for y in outcomes),stages=stages,
            original_stages=old['stages'],additional_stages=added['stages'],
            original_boundaries_unchanged=old['partition_boundaries_utc'],
            orders_sent=0,training_fits=0,training_ready=False,untouched_evaluation=False,
            next_step='FREEZE_MODEL_PROTOCOL_AND_LATER_UNTOUCHED_EVALUATION' if ready else 'CLOSE_CAPACITY_ATTEMPT_NO_AUTOMATIC_EXTENSION',
            limits=old['limits']+['Added block is development evidence, not a new untouched test.'])
        hashes={}
        for name,rows in dict(episodes=episodes,decisions=decisions,outcomes=outcomes).items():
            payload=''.join(json.dumps(r,allow_nan=False)+'\n' for r in rows).encode()
            temp=folder/(name+'.tmp'); temp.write_bytes(payload)
            replace_with_retry(temp,folder/(name+'.jsonl')); hashes[name+'.jsonl']=market.digest(payload)
        report['outputs']=hashes
        atomic_json(folder/'report.json',report)
        html=exit_capacity.render(report).replace('P2 exit ML data capacity','P2 bounded exit extension').replace('Exit ML data capacity','Bounded exit-data extension')
        (folder/'index.html').write_text(html,encoding='utf-8')
        return report

"""Causal pre/post-TP1 decision features and separate gross counterfactual labels."""
from collections import Counter
from datetime import UTC,datetime,timedelta
import hashlib
from html import escape
import json
from pathlib import Path

import numpy as np

from trading_app.p2.config import local_path
from trading_app.p2.market_features import load_array,NAMES
from trading_app.p2.market_outcomes import TickStore,TICK_ROOT,BAR_ROOT,FEATURE_ROOT,partition,splits
from trading_app.p2.ml_preparation import read_metadata,digest
from trading_app.p2.storage.journal import WriterLock,atomic_json,replace_with_retry

PROTOCOL='docs/p2_dynamic_exit_protocol.json'
OUTPUT='data/p2/reports/dynamic_exit_dataset'


def availability_splits(metadata):
    pages=[p for p in metadata['pages'] if p['rows']]
    if not pages:raise ValueError('P2_DYNAMIC_EXIT_NO_TICK_ENVELOPE')
    start=datetime.fromisoformat(min(p['requested_from_utc'] for p in pages)).replace(hour=0,minute=0,second=0,microsecond=0)
    last=datetime.fromisoformat(max(p['requested_until_utc_exclusive'] for p in pages))
    end=last.replace(hour=0,minute=0,second=0,microsecond=0)
    if last>end:end+=timedelta(days=1)
    if (end-start).days<5:raise ValueError('P2_DYNAMIC_EXIT_SHORT_ENVELOPE')
    return splits(start.isoformat(),end.isoformat())


def episode_rows(ticks,row,bars,values,split):
    """Select decisions using only the exposed prefix; labels use a separate future branch."""
    features=[];labels=[];counts=Counter()
    if not len(ticks):return features,labels,{'NO_TICK_COVERAGE':1}
    ts=ticks['time_msc'];d=row['side'];atr=row['atr'];start=row['decision_epoch']*1000;end=start+7200000
    if d not in (-1,1) or not np.isfinite(atr) or atr<=0:raise ValueError('P2_DYNAMIC_EXIT_INVALID_SETUP')
    if np.any(np.diff(ts)<0):return features,labels,{'TIMESTAMP_REGRESSION':1}
    e=int(np.searchsorted(ts,start+1000))
    if e>=len(ts) or ts[e]>start+3000:return features,labels,{'NO_ENTRY_QUOTE':1}
    valid=np.isfinite(ticks['bid'])&np.isfinite(ticks['ask'])&(ticks['bid']>0)&(ticks['ask']>=ticks['bid'])
    bad=np.flatnonzero(~valid).tolist()
    bad.extend((np.flatnonzero(np.diff(ts)>5000)+1).tolist())
    conflict=(np.diff(ts)==0)&((np.diff(ticks['bid'])!=0)|(np.diff(ticks['ask'])!=0))
    bad.extend(np.flatnonzero(conflict).tolist())
    unsafe=min((i for i in bad if i>=e),default=len(ts))
    if not valid[e] or unsafe==e:return features,labels,{'INVALID_OR_AMBIGUOUS_ENTRY':1}
    entry=float(ticks['ask'][e] if d==1 else ticks['bid'][e])+d*.1
    prices=ticks['bid'] if d==1 else ticks['ask'];move=d*(prices-entry)
    indexes=np.arange(len(ts));active=(indexes>=e)&(indexes<unsafe)&(ts<=end)
    def first(mask):
        hits=np.flatnonzero(active&mask);return int(hits[0]) if len(hits) else len(ts)
    stop=first(move<=-2*atr);tp1=first(move>=atr);tp2=first(move>=2*atr)
    runner_stop=stop;activation=None
    if tp1<stop and tp1<len(ts):
        # Original stop remains before the assumed delayed amendment activates.
        eligible=first((ts>=ts[tp1]+1000)&(move>0))
        if eligible<len(ts):
            activation=int(ts[eligible])
            entry_stop=first((ts>=activation)&(move<=0))
            runner_stop=min(stop,entry_stop)
    horizon=int(np.searchsorted(ts,end))
    def event(stop_i,target_i,target_atr):
        i=min(stop_i,target_i)
        if i<len(ts):
            kind='SL' if stop_i<=target_i else 'TP'
            return dict(at=int(ts[i]),price=float(prices[i] if kind=='SL' else entry+d*target_atr*atr)-d*.1,kind=kind)
        if horizon<len(ts) and horizon<unsafe and ts[horizon]<=end+2000:
            return dict(at=int(ts[horizon]),price=float(prices[horizon])-d*.1,kind='HORIZON')
        return dict(at=None,price=None,kind='UNKNOWN')
    exits=[event(stop,tp1,1),event(runner_stop,tp2,2)]
    completed=bars['time']+60
    for at in range(int(ts[e])+60000,end,60000):
        q=int(np.searchsorted(ts,at,side='right'))-1
        if q>=unsafe or (unsafe<len(ts) and ts[unsafe]<=at):counts['CENSORED_PREFIX']+=1;break
        if q<e or at-ts[q]>2000:counts['NO_CURRENT_QUOTE']+=1;continue
        opened=[i for i,x in enumerate(exits) if x['at'] is None or x['at']>at]
        if not opened:break
        phase='POST_TP1' if exits[0]['kind']=='TP' and exits[0]['at']<=at else 'PRE_TP1'
        bi=int(np.searchsorted(completed,at//1000,side='right'))-1
        if bi<0 or not 0<=at/1000-completed[bi]<60 or not np.isfinite(values[bi]).all():
            counts['MISSING_CAUSAL_FEATURES']+=1;continue
        key=digest([row['episode'],at,PROTOCOL]);pnl=float(move[q])/atr
        vector=dict(zip(NAMES,map(float,values[bi])))
        protected=activation is not None and activation<=at
        vector.update(side=d,age_seconds=(at-int(ts[e]))/1000,unrealized_atr=pnl,entry_stop_active=int(protected),
            spread_atr=float(ticks['ask'][q]-ticks['bid'][q])/atr,
            maximum_favorable_atr=float(np.max(move[e:q+1]))/atr,
            maximum_adverse_atr=float(np.min(move[e:q+1]))/atr,
            stop_distance_atr=pnl if protected else pnl+2,
            target_distance_atr=(2 if phase=='POST_TP1' else 1)-pnl,
            since_tp1_seconds=(at-exits[0]['at'])/1000 if phase=='POST_TP1' else 0.)
        features.append(dict(decision_id=key,episode=row['episode'],split=split,phase=phase,
            decision_at_msc=at,last_quote_at_msc=int(ts[q]),feature_bar_closed_epoch=int(completed[bi]),
            provenance='HISTORICAL_RECONSTRUCTION',open_allocations=len(opened),features=vector))
        ci=int(np.searchsorted(ts,at+1000));close=[];hold=[];last=[]
        close_available=ci<len(ts) and ci<unsafe and ts[ci]<=at+3000
        for leg in opened:
            x=exits[leg]
            if x['at'] is not None and x['at']<=at+1000:
                close.append(x['price']);last.append(x['at'])
            elif close_available:
                close.append(x['price'] if x['at'] is not None and x['at']<=ts[ci] else float(prices[ci])-d*.1)
                last.append(int(ts[ci]))
            else:close.append(None)
            hold.append(x['price'])
            if x['at'] is not None:last.append(x['at'])
        resolved=all(x is not None for x in close+hold)
        advantage=d*(sum(close)-sum(hold))/(len(opened)*atr) if resolved else None
        labels.append(dict(decision_id=key,episode=row['episode'],split=split,
            status='GROSS_PROXY_RESOLVED' if resolved else 'CENSORED_BRANCH',
            close_minus_hold_atr=advantage,choice=('CLOSE' if advantage>1e-12 else 'HOLD' if advantage< -1e-12 else 'TIE') if resolved else None,
            outcome_end_msc=max(last) if resolved else None,net_label=None))
    counts['DECISIONS']=len(features)
    return features,labels,dict(counts)


def build(root):
    root=Path(root);p,_,_=read_metadata(local_path(root,PROTOCOL))
    if p['training_enabled'] or p['orders_enabled']:raise ValueError('P2_DYNAMIC_EXIT_RESEARCH_ONLY')
    old,_,_=read_metadata(local_path(root,'data/p2/reports/market_outcomes/report.json'))
    source_binding,_,_=read_metadata(local_path(root,'data/p2/reports/market_outcomes/binding.json'))
    tm,tm_hash,_=read_metadata(local_path(root,TICK_ROOT+'/manifest.json'))
    fm,fm_hash,_=read_metadata(local_path(root,FEATURE_ROOT+'/report.json'))
    bm,bm_hash,_=read_metadata(local_path(root,BAR_ROOT+'/manifest.json'))
    source=local_path(root,'data/p2/reports/market_outcomes/episodes.jsonl').read_bytes()
    if (hashlib.sha256(source).hexdigest()!=old['episode_sha256'] or tm_hash!=source_binding['tick_manifest'] or
            fm_hash!=source_binding['feature_report'] or bm_hash!=source_binding['bar_manifest']):
        raise ValueError('P2_DYNAMIC_EXIT_SOURCE_CHANGED')
    if fm['alignment']['status']!='SAMPLED_RELATIVE_ALIGNMENT' or fm['alignment']['best']['offset_minutes']!=0:
        raise ValueError('P2_DYNAMIC_EXIT_RELATIVE_ALIGNMENT_UNRESOLVED')
    boundaries=availability_splits(tm)
    binding=dict(protocol=digest(p),episodes=old['episode_sha256'],source_binding=source_binding,partitions=boundaries)
    folder=local_path(root,OUTPUT)
    with WriterLock(local_path(root,'.secrets/p2/dynamic_exit_dataset.lock')):
        if (folder/'binding.json').exists() and json.loads((folder/'binding.json').read_text())!=json.loads(json.dumps(binding)):
            raise ValueError('P2_DYNAMIC_EXIT_BINDING_CHANGED')
        atomic_json(folder/'binding.json',binding)
        bars=load_array(local_path(root,BAR_ROOT+'/bars.npz'),bm['sha256'],'bars')
        values=load_array(local_path(root,FEATURE_ROOT+'/features.npz'),fm['feature_sha256'],'values')
        times=load_array(local_path(root,FEATURE_ROOT+'/features.npz'),fm['feature_sha256'],'source_open_epoch')
        if values.shape!=(len(bars),len(NAMES)) or not np.array_equal(times,bars['time']):raise ValueError('P2_DYNAMIC_EXIT_FEATURE_ROWS')
        store=TickStore(root,tm);reasons=Counter();groups={};episode_count=0
        names=('decisions','outcomes','episodes');streams=[(folder/(n+'.jsonl.tmp')).open('w',encoding='utf-8') for n in names]
        try:
            for line in source.splitlines():
                original=json.loads(line);episode_count+=1
                # Do not reuse previously computed outcomes in decision selection.
                row={k:original[k] for k in ('episode','decision_epoch','warmup_epoch','atr','side')}
                split=partition(row['warmup_epoch'],row['decision_epoch'],boundaries)
                if split=='PURGED':a,b,quality=[],[],{'OUTSIDE_OR_PURGED_TICK_PARTITION':1}
                else:
                    t=row['decision_epoch']*1000
                    a,b,quality=episode_rows(store.window(t,t+7203000),row,bars,values,split)
                reasons.update(quality)
                for feature,label in zip(a,b):
                    streams[0].write(json.dumps(feature,allow_nan=False)+'\n');streams[1].write(json.dumps(label,allow_nan=False)+'\n')
                    k=split+':'+feature['phase'];g=groups.setdefault(k,dict(rows=0,resolved=0,CLOSE=0,HOLD=0,TIE=0,episodes=set(),resolved_episodes=set()))
                    g['rows']+=1;g['episodes'].add(row['episode'])
                    if label['choice'] is not None:
                        g['resolved']+=1;g[label['choice']]+=1;g['resolved_episodes'].add(row['episode'])
                streams[2].write(json.dumps(dict(episode=row['episode'],split=split,quality=quality))+'\n')
        finally:
            for stream in streams:stream.close()
        for name in names:replace_with_retry(folder/(name+'.jsonl.tmp'),folder/(name+'.jsonl'))
        for g in groups.values():
            g['episodes']=len(g['episodes']);g['resolved_episodes']=len(g['resolved_episodes'])
        report=dict(status='DYNAMIC_EXIT_PROXY_DATASET_BUILT',generated_at=datetime.now(UTC).isoformat(),
            protocol=p['version'],source_episodes=episode_count,partitions=boundaries,groups=groups,quality=dict(reasons),
            tick_pages_verified=len(store.verified),orders_sent=0,training_fits=0,net_labels_available=False,
            training_enabled=False,untouched_final_test=False,limits=p['limits'],
            outputs={n:hashlib.sha256((folder/(n+'.jsonl')).read_bytes()).hexdigest() for n in names})
        atomic_json(folder/'report.json',report)
        html='<!doctype html><html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>P2 dynamic exit dataset</title><style>body{font:17px system-ui;max-width:1100px;margin:32px auto}td,th{padding:10px;border-bottom:1px solid #ddd}pre{white-space:pre-wrap}</style><h1>Pre-TP1 and post-TP1 exit decisions</h1><p>Independent broker-only historical research. No VIP trade conclusions, model training or orders.</p><p>Decision features and future labels are separate files. Repeated rows are not independent trades. CLOSE/HOLD below is the hindsight gross proxy winner, not a prediction. Do not sum repeated decision advantages as portfolio profit.</p><table><tr><th>Partition / phase</th><th>Episodes</th><th>Resolved episodes</th><th>Rows</th><th>Resolved</th><th>Close better</th><th>Hold better</th><th>Tie</th></tr>'
        for k,g in groups.items():html+='<tr>'+''.join('<td>'+escape(str(v))+'</td>' for v in (k,g['episodes'],g['resolved_episodes'],g['rows'],g['resolved'],g['CLOSE'],g['HOLD'],g['TIE']))+'</tr>'
        html+='</table><p>No historical net labels or untouched final test. This dataset does not authorize trading.</p><pre>'+escape(json.dumps(report,indent=2))+'</pre></html>'
        temp=folder/'index.html.tmp';temp.write_text(html,encoding='utf-8');replace_with_retry(temp,folder/'index.html')
        return report

"""Exploratory independent setup labels; unknown paths never become losses."""
from collections import Counter, OrderedDict
from datetime import UTC, datetime, timedelta
import hashlib
from html import escape
import json
from pathlib import Path
import re

import numpy as np

from trading_app.p2.config import local_path
from trading_app.p2.market_features import load_array, NAMES
from trading_app.p2.ml_preparation import digest, read_metadata
from trading_app.p2.storage.journal import WriterLock, atomic_json, replace_with_retry

PROTOCOL='docs/p2_market_outcomes_protocol.json'
OUTPUT='data/p2/reports/market_outcomes'
BAR_ROOT='data/p2/market/exness_m1_extension_v1'
FEATURE_ROOT='data/p2/reports/market_features'
TICK_ROOT='data/p2/market/independent_v1'
TICK_DTYPE=np.dtype([('time_msc','<i8'),('bid','<f8'),('ask','<f8')])


def splits(start, end):
    start,end=datetime.fromisoformat(start),datetime.fromisoformat(end)
    days=(end-start).days
    points=[start,start+timedelta(days=days*3//5),start+timedelta(days=days*4//5),end]
    return {name:(int(points[i].timestamp()),int(points[i+1].timestamp()))
            for i,name in enumerate(('train','validation','evaluation'))}


def partition(warmup, decision, boundaries):
    for name,(start,end) in boundaries.items():
        if name!='train':start+=3600
        if warmup>=start and decision+7200<end:return name
    return 'PURGED'


def select_setups(bars, values, boundaries):
    counts=Counter(); selected=[]; next_allowed=0; segment=0
    for i,bar in enumerate(bars):
        if i and int(bar['time']-bars['time'][i-1])!=60:segment=i
        if i-segment<60 or not np.isfinite(values[i]).all():
            counts['MISSING_FEATURES_OR_WARMUP']+=1;continue
        prior=bars[i-20:i]
        side=1 if bar['close']>np.max(prior['high']) else (-1 if bar['close']<np.min(prior['low']) else 0)
        if not side:counts['NO_SETUP']+=1;continue
        decision=int(bar['time'])+60
        if decision<next_allowed:counts['OVERLAPPING_TRIGGER']+=1;continue
        # Reserve the entire research horizon BEFORE looking at outcomes; a
        # censored or early-winning path cannot admit more favorable setups.
        next_allowed=decision+7200
        selected.append(dict(episode=len(selected)+1,feature_row=i,side=side,
            decision_epoch=decision,warmup_epoch=int(bars['time'][segment]),
            split=partition(int(bars['time'][segment]),decision,boundaries),
            atr=float(values[i,0]),features=values[i].tolist()))
        counts['SELECTED']+=1
        if len(selected)>5000:raise ValueError('P2_OUTCOME_EPISODE_BOUND')
    return selected,dict(counts)


def price_labels(bars, row):
    i=row['feature_row'];result={}
    for horizon in (5,15,60):
        j=i+horizon
        if j>=len(bars) or np.any(np.diff(bars['time'][i:j+1])!=60):
            result[str(horizon)]=dict(status='CENSORED_MISSING_MINUTES',signed_move_atr=None,positive=None)
        else:
            movement=row['side']*float(bars['close'][j]-bars['close'][i])/row['atr']
            result[str(horizon)]=dict(status='PRICE_ONLY',signed_move_atr=movement,
                                     positive=int(movement>0),flat=movement==0)
    return result


def tick_path(ticks, row):
    missing=lambda reason:dict(status=reason,legs=[],runner=None,net_label=None)
    if not len(ticks):return missing('NO_TICK_COVERAGE')
    times=ticks['time_msc'];direction=row['side'];atr=row['atr']
    decision=row['decision_epoch']*1000;deadline=decision+7200000
    if np.any(np.diff(times)<0):return missing('CENSORED_TIMESTAMP_ORDER')
    entry_index=int(np.searchsorted(times,decision+1000))
    if entry_index>=len(times) or times[entry_index]>decision+3000:return missing('NO_ENTRY_QUOTE')
    # Equal-time quotes with different prices have no trustworthy within-time
    # order. Mark the first conflicting quote unsafe, including entry itself.
    valid=np.isfinite(ticks['bid'])&np.isfinite(ticks['ask'])&(ticks['bid']>0)&(ticks['ask']>=ticks['bid'])
    unsafe=np.flatnonzero(~valid).tolist()
    delta=np.diff(times)
    unsafe.extend((np.flatnonzero(delta>5000)+1).tolist())
    conflicts=(delta==0)&((np.diff(ticks['bid'])!=0)|(np.diff(ticks['ask'])!=0))
    unsafe.extend(np.flatnonzero(conflicts).tolist())
    if not valid[entry_index]:return missing('INVALID_ENTRY_QUOTE')
    same=(times==times[entry_index])
    if np.any(ticks['bid'][same]!=ticks['bid'][entry_index]) or np.any(ticks['ask'][same]!=ticks['ask'][entry_index]):
        return missing('AMBIGUOUS_ENTRY_QUOTE')
    first_unsafe=min((i for i in unsafe if i>=entry_index),default=len(ticks))
    entry=float(ticks['ask'][entry_index] if direction==1 else ticks['bid'][entry_index])+direction*.10
    executable=ticks['bid'] if direction==1 else ticks['ask']
    movement=direction*(executable-entry)
    indexes=np.arange(len(ticks));active=(indexes>=entry_index)&(times<=deadline)
    stop=np.flatnonzero(active&(movement<=-2*atr));stop_i=int(stop[0]) if len(stop) else len(ticks)
    legs=[]
    for target_atr in (1,2):
        hits=np.flatnonzero(active&(movement>=target_atr*atr))
        target_i=int(hits[0]) if len(hits) else len(ticks)
        event=min(stop_i,target_i)
        if event<len(ticks) and event<first_unsafe:
            kind='SL' if stop_i<=target_i else 'TP'
            price=(entry+direction*target_atr*atr if kind=='TP' else float(executable[event]))-direction*.10
            legs.append(dict(outcome=kind,at=int(times[event]),price=price))
        else:
            end_i=int(np.searchsorted(times,deadline))
            if event==len(ticks) and end_i<len(ticks) and end_i<first_unsafe and times[end_i]<=deadline+2000:
                legs.append(dict(outcome='HORIZON',at=int(times[end_i]),price=float(executable[end_i])-direction*.10))
            else:legs.append(dict(outcome='UNKNOWN',at=None,price=None))
    runner=None
    if legs[0]['outcome']=='TP' and legs[1]['at']!=legs[0]['at']:
        tp1=legs[0]['at'];close_i=int(np.searchsorted(times,tp1+1000))
        if (close_i<len(ticks) and times[close_i]<=tp1+3000 and close_i<first_unsafe
                and legs[1]['at'] is not None):
            if legs[1]['at']<=times[close_i]:
                runner=dict(status='SERVER_EXIT_BEFORE_REACTIVE_CLOSE',decision_at=tp1,gross_advantage_atr=0.)
            else:
                close_price=float(executable[close_i])-direction*.10
                runner=dict(status='GROSS_PRICE_COMPARISON_ONLY',decision_at=tp1,close_at=int(times[close_i]),
                            close_price=close_price,gross_advantage_atr=direction*(close_price-legs[1]['price'])/atr)
        else:runner=dict(status='UNKNOWN_RUNNER_BRANCH',decision_at=tp1,gross_advantage_atr=None)
    return dict(status='TICK_PRICE_PROXY' if all(l['outcome']!='UNKNOWN' for l in legs) else 'PARTIAL_OR_CENSORED',
                entry_at=int(times[entry_index]),entry_price=entry,legs=legs,runner=runner,net_label=None)


class TickStore:
    def __init__(self,root,metadata):
        self.root=root;self.cache=OrderedDict();self.verified=set()
        self.pages=[]
        for page in metadata['pages']:
            if page['rows']:
                self.pages.append((int(datetime.fromisoformat(page['requested_from_utc']).timestamp()*1000),
                    int(datetime.fromisoformat(page['requested_until_utc_exclusive']).timestamp()*1000),page))
        self.pages.sort(key=lambda p:p[0])
    def window(self,start,end):
        arrays=[]
        for lo,hi,page in self.pages:
            if hi<=start or lo>end:continue
            name=page['file']
            if not re.fullmatch(r'p[0-9]{4}\.npz',name):raise ValueError('P2_OUTCOME_PAGE_NAME')
            if name not in self.cache:
                a=load_array(local_path(self.root,TICK_ROOT+'/'+name),page['sha256'],'ticks')
                if a.dtype!=TICK_DTYPE or len(a)!=page['rows']:raise ValueError('P2_OUTCOME_TICK_SCHEMA')
                self.cache[name]=a;self.verified.add(name)
            self.cache.move_to_end(name)
            a=self.cache[name];arrays.append(a[(a['time_msc']>=start)&(a['time_msc']<=end)])
            while len(self.cache)>3:self.cache.popitem(last=False)
        return np.concatenate(arrays) if arrays else np.empty(0,dtype=TICK_DTYPE)


def render(report):
    rows=''.join('<tr>'+''.join('<td>'+escape(str(x))+'</td>' for x in
        (name,r['selected'],r['price15_resolved'],r['positive'],r['nonpositive'],r['tick_pairs_resolved']))+'</tr>'
        for name,r in report['splits'].items())
    return f'''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>P2 exploratory labeled dataset</title><style>body{{font:17px system-ui;max-width:1000px;margin:30px auto;padding:20px;line-height:1.6}}
td,th{{padding:9px;border:1px solid #ddd}}table{{border-collapse:collapse}}pre{{white-space:pre-wrap}}</style>
<h1>P2: independent setup-and-outcome dataset</h1>
<p>Historical research labels. No trained model, orders, VIP trade results or profit claim.</p>
<p>{report['selected_episodes']} setups selected before looking at outcomes. Each reserves120 minutes.
Missing paths stay unknown. Old inspected data is not called an untouched final test.</p>
<table><tr><th>Partition</th><th>Selected</th><th>15m labels</th><th>Positive</th><th>Zero/negative</th><th>Resolved tick pairs</th></tr>{rows}</table>
<p>Price labels describe movement from the trigger BID close. They do not include executable entry,
spread, commission or slippage. Tick paths separately use bid/ask and assumed0.10 adverse slippage;
net labels stay unavailable without verified charges and execution constraints.</p>
<p>The model question for the next bounded experiment is15-minute price continuation after an independent
breakout. It is not yet a model for selecting VIP trades or optimizing TP1 versus TP2.</p>
<details><summary>Full evidence and censoring counts</summary><pre>{escape(json.dumps(report,indent=2))}</pre></details>
<p><a href="report.json">Report JSON</a> · <a href="episodes.jsonl">Episode records</a></p></html>'''


def build(root):
    root=Path(root).resolve()
    protocol,_,_=read_metadata(local_path(root,PROTOCOL))
    if protocol['training_enabled'] or protocol['orders_enabled']:raise ValueError('P2_OUTCOME_RESEARCH_ONLY')
    bm,bm_sha,_=read_metadata(local_path(root,BAR_ROOT+'/manifest.json'))
    fm,fm_sha,_=read_metadata(local_path(root,FEATURE_ROOT+'/report.json'))
    fb,_,_=read_metadata(local_path(root,FEATURE_ROOT+'/binding.json'))
    tm,tm_sha,_=read_metadata(local_path(root,TICK_ROOT+'/manifest.json'))
    if (bm.get('source')!='Exness MT5 XAUUSD M1' or fb['bar_sha256']!=bm['sha256']
            or fb['tick_manifest_sha256']!=tm_sha or tm['current_specification_only']['broker']!='Exness'):
        raise ValueError('P2_OUTCOME_SOURCE_BINDING_MISMATCH')
    boundaries=splits(bm['requested_from'],bm['requested_until_exclusive'])
    binding=dict(protocol_digest=digest(protocol),bars=bm['sha256'],bar_manifest=bm_sha,
                 features=fm['feature_sha256'],feature_report=fm_sha,tick_manifest=tm_sha,partitions=boundaries)
    with WriterLock(local_path(root,'.secrets/p2/market_outcomes.lock')):
        target=local_path(root,OUTPUT+'/binding.json')
        if target.exists():
            existing,_,_=read_metadata(target)
            if existing!=json.loads(json.dumps(binding)):raise ValueError('P2_OUTCOME_BINDING_CHANGED')
        else:atomic_json(target,binding)
        bars=load_array(local_path(root,BAR_ROOT+'/bars.npz'),bm['sha256'],'bars')
        values=load_array(local_path(root,FEATURE_ROOT+'/features.npz'),fm['feature_sha256'],'values')
        times=load_array(local_path(root,FEATURE_ROOT+'/features.npz'),fm['feature_sha256'],'source_open_epoch')
        if values.shape!=(len(bars),len(NAMES)) or not np.array_equal(times,bars['time']):
            raise ValueError('P2_OUTCOME_FEATURE_ROWS_MISMATCH')
        selected,counts=select_setups(bars,values,boundaries);store=TickStore(root,tm)
        totals={name:dict(selected=0,price15_resolved=0,positive=0,nonpositive=0,tick_pairs_resolved=0)
                for name in ('train','validation','evaluation','PURGED')}
        tick_status=Counter();leg_status=Counter();runner_status=Counter();price_status=Counter()
        temporary=local_path(root,OUTPUT+'/episodes.jsonl.tmp');temporary.parent.mkdir(parents=True,exist_ok=True)
        with temporary.open('w',encoding='utf-8',newline='\n') as stream:
            for row in selected:
                part=totals[row['split']];part['selected']+=1
                if row['split']=='PURGED':
                    row.update(price_labels=None,tick_path=None)
                else:
                    row['price_labels']=price_labels(bars,row)
                    label=row['price_labels']['15'];price_status[label['status']]+=1
                    if label['positive'] is not None:
                        part['price15_resolved']+=1
                        part['positive' if label['positive'] else 'nonpositive']+=1
                    decision=row['decision_epoch']*1000
                    if fm['alignment']['status']=='SAMPLED_RELATIVE_ALIGNMENT' and fm['alignment']['best']['offset_minutes']==0:
                        path=tick_path(store.window(decision,decision+7203000),row)
                    else:path=dict(status='CLOCK_ALIGNMENT_UNRESOLVED',legs=[],runner=None,net_label=None)
                    row['tick_path']=path;tick_status[path['status']]+=1
                    for leg in path['legs']:leg_status[leg['outcome']]+=1
                    if path['status']=='TICK_PRICE_PROXY':part['tick_pairs_resolved']+=1
                    if path['runner']:
                        runner=path['runner'];runner_status[runner['status']]+=1
                        at=runner['decision_at'];i=int(np.searchsorted(times+60,at//1000,side='right'))-1
                        runner['features']=values[i].tolist() if (i>=0 and 0<=at-(int(times[i])+60)*1000<60000
                                                                  and np.isfinite(values[i]).all()) else None
                stream.write(json.dumps(row,allow_nan=False,separators=(',',':'))+'\n')
        output=local_path(root,OUTPUT+'/episodes.jsonl');replace_with_retry(temporary,output)
        report=dict(status='EXPLORATORY_LABELED_DATASET_BUILT',protocol_version=protocol['version'],
                    generated_at=datetime.now(UTC).isoformat(),selected_episodes=len(selected),selection_counts=counts,
                    splits=totals,boundaries_raw_epoch=boundaries,price15_status=dict(price_status),
                    tick_status=dict(tick_status),leg_status=dict(leg_status),runner_status=dict(runner_status),
                    tick_pages_verified=len(store.verified),episode_sha256=hashlib.sha256(output.read_bytes()).hexdigest(),
                    price_labels_are_net_returns=False,net_runner_labels_available=False,
                    source_receipt_at=bm['received_at'],original_live_receipts_known=False,
                    untouched_final_test=False,orders_sent=0,training_fits=0,limits=protocol['limits'])
        atomic_json(local_path(root,OUTPUT+'/report.json'),report)
        temporary=local_path(root,OUTPUT+'/index.html.tmp');temporary.write_text(render(report),encoding='utf-8')
        replace_with_retry(temporary,local_path(root,OUTPUT+'/index.html'))
    return report

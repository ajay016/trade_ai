"""Versioned sufficient-order-invariance study; never sort or pick a favorable tie."""
from collections import Counter
from datetime import datetime, UTC
from html import escape
import json
from pathlib import Path

import numpy as np

from trading_app.p2 import exit_activity, exit_capacity, market_features, prospective_dataset
from trading_app.p2.config import local_path
from trading_app.p2.ml_preparation import digest
from trading_app.p2.prospective_market import digest as byte_digest
from trading_app.p2.storage.journal import WriterLock, atomic_json, replace_with_retry

PROTOCOL = 'docs/p2_exit_ties_protocol.json'
OUTPUT = 'data/p2/reports/exit_ties'
NAMES = market_features.NAMES


def classify_ties(ticks, row):
    """A sufficient certificate, not a claim to resolve every harmless tie.

    All quotes remain: extrema are permutation invariant over complete groups.
    Selected prices, variable-price stops and activation/stop races are not.
    Future groups cannot influence certification of an earlier exposed prefix.
    """
    ts = ticks['time_msc']
    if not len(ts):
        return [], []
    starts = np.r_[0, np.flatnonzero(np.diff(ts) != 0)+1]
    ends = np.r_[starts[1:], len(ts)]
    conflicts = [(int(a), int(b)) for a,b in zip(starts, ends) if b-a > 1 and
                 (np.any(ticks['bid'][a:b] != ticks['bid'][a]) or
                  np.any(ticks['ask'][a:b] != ticks['ask'][a]))]
    if not conflicts:
        return [], []
    entry_i = int(np.searchsorted(ts, row['decision_epoch']*1000+1000))
    if entry_i >= len(ts):
        return [a for a,b in conflicts], []
    d, atr = row['side'], row['atr']
    entry = float(ticks['ask'][entry_i] if d == 1 else ticks['bid'][entry_i])+d*.1
    move = d*((ticks['bid'] if d == 1 else ticks['ask'])-entry)
    after = np.arange(len(ts)) >= entry_i
    tp = np.flatnonzero(after & (move >= atr))
    sl = np.flatnonzero(after & (move <= -2*atr))
    activation = None
    if len(tp) and (not len(sl) or ts[tp[0]] < ts[sl[0]]):
        positive = np.flatnonzero(after & (ts >= ts[tp[0]]+1000) & (move > 0))
        if len(positive):
            activation = int(ts[positive[0]])
    end = row['decision_epoch']*1000+7200000
    sampled = {entry_i, int(np.searchsorted(ts, end))}
    for at in range(int(ts[entry_i])+60000, end, 60000):
        sampled.add(int(np.searchsorted(ts, at, side='right'))-1)
        sampled.add(int(np.searchsorted(ts, at+1000)))
    blocked, details = [], []
    for a,b in conflicts:
        if b <= entry_i:
            continue
        valid = np.isfinite(ticks['bid'][a:b]) & np.isfinite(ticks['ask'][a:b])
        valid &= (ticks['bid'][a:b] > 0) & (ticks['ask'][a:b] >= ticks['bid'][a:b])
        reasons = []
        if not valid.all():
            reasons.append('INVALID_QUOTE')
        if any(a <= i < b for i in sampled):
            reasons.append('SAMPLED_PRICE')
        if np.any(move[a:b] <= -2*atr):
            reasons.append('ORIGINAL_STOP_PRICE_OR_EVENT_ORDER')
        if activation is not None and ts[a] >= activation and np.any(move[a:b] <= 0):
            reasons.append('RUNNER_STOP_PRICE_OR_ACTIVATION_ORDER')
        if reasons:
            blocked.append(a)
        details.append(dict(at_msc=int(ts[a]),quotes=b-a,certified=not reasons,reasons=reasons))
    return blocked, details


# Versioned v1 path math is retained here so immutable original dataset bindings
# and outcomes remain reproducible. Only the sufficient tie certificate differs.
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
    blocked_ties, tie_details = classify_ties(ticks, row)
    bad.extend(blocked_ties)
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


def render(report):
    table = ''.join('<tr>'+''.join('<td>'+escape(str(r.get(k,0)))+'</td>' for k in
        ('split','phase','resolved_episodes','minimum_resolved_episodes','shortfall'))+'</tr>'
        for r in report['stages'])
    return ('<!doctype html><meta charset="utf-8"><title>P2 tied-quote study</title>'
        '<style>body{font:17px system-ui;max-width:1100px;margin:32px auto}td,th{padding:10px;border:1px solid #ddd}'
        'pre{white-space:pre-wrap}</style><h1>Same-timestamp quotes: exit-data study</h1><p><b>'
        +escape(report['status'])+'</b></p><p>Broker-only setups, not channel signals or account profit. '
        'All quotes retained; no guessed sequence. Previously inspected gross-proxy development data. '
        'No model fits or orders.</p><table><tr><th>Split</th><th>Stage</th><th>Resolved setups</th>'
        '<th>Floor</th><th>Shortfall</th></tr>'+table+'</table><pre>'
        +escape(json.dumps(report,indent=2))+'</pre>')


def build(root):
    root = Path(root)
    raw_protocol = local_path(root,PROTOCOL).read_bytes()
    protocol = json.loads(raw_protocol)
    if (any(protocol[k] for k in ('training_enabled','orders_enabled','promotion_enabled'))
            or protocol['method'] != 'SUFFICIENT_ORDER_INVARIANCE'
            or protocol['gap_seconds'] != 5 or protocol['horizon_seconds'] != 7200
            or protocol['latency_seconds'] != 1 or protocol['slippage_price_units'] != .1):
        raise ValueError('P2_EXIT_TIES_PROTOCOL')
    key, source, raw, prefix, plan = exit_activity.read_source(root)
    activity = json.loads(local_path(root,exit_activity.OUTPUT+'/binding.json').read_bytes())
    bounds = exit_activity.partition(plan,prefix['pages'])
    if activity['snapshot'] != key or activity['plan'] != prefix['plan'] or activity['boundaries'] != bounds:
        raise ValueError('P2_EXIT_TIES_PARTITION_CHANGED')
    capacity_raw = local_path(root,exit_activity.PROTOCOL).read_bytes()
    if activity['protocol'] != byte_digest(capacity_raw):
        raise ValueError('P2_EXIT_TIES_CAPACITY_PROTOCOL_CHANGED')
    binding = dict(protocol=byte_digest(raw_protocol),source_snapshot=key,
        source_outputs=source['outputs'],activity=activity,
        code={Path(m.__file__).name:byte_digest(Path(m.__file__).read_bytes()) for m in
              (market_features,prospective_dataset,exit_capacity,exit_activity)},
        algorithm=byte_digest(Path(__file__).read_bytes()))
    folder = local_path(root,OUTPUT)
    with WriterLock(local_path(root,'.secrets/p2/exit_ties.lock')):
        p = folder/'binding.json'
        if p.exists() and json.loads(p.read_bytes()) != binding:
            raise ValueError('P2_EXIT_TIES_FROZEN_BINDING_CHANGED')
        atomic_json(p,binding)
        bars,ticks,receipts,_,_ = prospective_dataset.load_pages(root,dict(
            pages=prefix['pages'],rows=sum(p['tick_rows'] for p in prefix['pages'])))
        values,_ = market_features.compute_features(bars)
        originals = [json.loads(x) for x in raw['episodes.jsonl'].splitlines()]
        decisions, outcomes, episodes, details = [],[],[],[]
        reasons = Counter()
        for original in originals:
            row = {k:original[k] for k in ('episode','decision_epoch','warmup_epoch','side','atr')}
            record = dict(original)
            if original['status'] not in ('ASSEMBLED','NO_USABLE_DECISIONS'):
                episodes.append(record)
                continue
            at = row['decision_epoch']*1000
            window = ticks[(ticks['time_msc']>=at)&(ticks['time_msc']<=at+7203000)]
            a,b,quality = episode_rows(window,row,bars,values,'PROSPECTIVE_OBSERVATION')
            _,ties = classify_ties(window,row)
            for tie in ties:
                reasons.update(tie['reasons'])
                details.append(dict(episode=row['episode'],**tie))
            for f in a:
                f.update(provenance=source['provenance'],live_receipt_parity=False,
                         feature_bar_received_at=receipts[f['feature_bar_closed_epoch']-60])
            record.update(quality=quality,status='ASSEMBLED' if a else 'NO_USABLE_DECISIONS')
            decisions.extend(a);outcomes.extend(b);episodes.append(record)
        # Previously resolved evidence must remain unchanged, even though this
        # separate dataset can now continue through certified harmless groups.
        old_decisions = {r['decision_id']:r for r in
                         (json.loads(x) for x in raw['decisions.jsonl'].splitlines())}
        new = {(f['episode'],f['decision_at_msc']):(f,y) for f,y in zip(decisions,outcomes)}
        preserved = 0
        for old in (json.loads(x) for x in raw['outcomes.jsonl'].splitlines()):
            if old['status'] != 'GROSS_PROXY_RESOLVED':
                continue
            f = old_decisions[old['decision_id']]
            pair = new.get((f['episode'],f['decision_at_msc']))
            if pair is None or pair[0]['features'] != f['features'] or any(
                    pair[1][k] != old[k] for k in ('choice','close_minus_hold_atr','outcome_end_msc')):
                raise ValueError('P2_EXIT_TIES_ORIGINAL_RESOLVED_CHANGED')
            preserved += 1
        report = exit_capacity.audit(plan,dict(source,source_window_complete=True),
            episodes,decisions,outcomes,json.loads(capacity_raw),boundaries=bounds)
        report.update(protocol=protocol['version'],binding=binding,untouched_evaluation=False,
            resolved_labels=sum(y['status']=='GROSS_PROXY_RESOLVED' for y in outcomes),
            censored_labels=sum(y['status']=='CENSORED_BRANCH' for y in outcomes),
            previous_resolved_labels_preserved=preserved,
            tied_groups=dict(total=len(details),certified=sum(t['certified'] for t in details),
                             blocked=sum(not t['certified'] for t in details),block_reasons=dict(reasons)),
            source_order='Archive array order preserved; three-field schema has no independent sequence identifier',
            next_step='REGISTER_BOUNDED_EXPERIMENT' if report['status']=='EXPLORATORY_CAPACITY_AVAILABLE'
                      else 'DEFINE_ONE_BOUNDED_ADDITIONAL_DATA_BLOCK')
        rows = dict(episodes=episodes,decisions=decisions,outcomes=outcomes,ties=details)
        hashes = {}
        for name,data in rows.items():
            payload = ''.join(json.dumps(r,allow_nan=False)+'\n' for r in data).encode()
            temp = folder/(name+'.tmp');temp.write_bytes(payload)
            replace_with_retry(temp,folder/(name+'.jsonl'))
            hashes[name+'.jsonl'] = byte_digest(payload)
        report['outputs'] = hashes
        atomic_json(folder/'report.json',report)
        temp=folder/'index.tmp';temp.write_text(render(report),encoding='utf-8')
        replace_with_retry(temp,folder/'index.html')
    return report


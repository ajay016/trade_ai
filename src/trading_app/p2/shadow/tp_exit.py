"""Causal TP1 close/hold comparisons; original stops, no account depletion."""
from collections import Counter, defaultdict
from copy import deepcopy
from datetime import datetime
import numpy as np
from trading_app.p2.causal_inputs import minute_bars
from trading_app.p2.shadow.vip_opportunities import totals

RULES = ('CLOSE_ALL_AT_TP1','FAR_TP2','FAR_AND_WIDE','FAR_AND_WEAK')


class Context:
    """Completed bars only. Historical event time does not claim live receipt time."""
    def __init__(self,ticks):
        self.bars=list(minute_bars(ticks,'HISTORICAL_RECONSTRUCTION'))
        self.closes=np.array([b['close_msc'] for b in self.bars],dtype=np.float64)
    def at(self,ms,direction):
        end=int(np.searchsorted(self.closes,ms,side='right'))
        bars=self.bars[max(0,end-15):end]
        if (len(bars)!=15 or any(not b['valid'] for b in bars)
                or any(bars[i]['close_msc']-bars[i-1]['close_msc']!=60000 for i in range(1,15))
                or ms-bars[-1]['close_msc']>=60000):
            return {'atr14':None,'signed_return_5m':None,'context_status':'MISSING_OR_GAPPED_COMPLETED_BARS'}
        ranges=[max(bars[i]['bid_high']-bars[i]['bid_low'],abs(bars[i]['bid_high']-bars[i-1]['bid_close']),
                    abs(bars[i]['bid_low']-bars[i-1]['bid_close'])) for i in range(1,15)]
        atr=sum(ranges)/14
        if atr<=0:return {'atr14':None,'signed_return_5m':None,'context_status':'ZERO_ATR'}
        return {'atr14':atr,'signed_return_5m':direction*(bars[-1]['mid_close']/bars[-6]['mid_close']-1),
                'context_status':'AVAILABLE','last_bar_close_ms':bars[-1]['close_msc']}


def features(op,ticks,context):
    """Only entry-to-first-TP1 observations; no later SL/TP2 outcome enters rules."""
    first=op['legs'][0]
    if first['outcome']!='TP':return None
    i=first['exit_index'];q=ticks[i];direction=op['direction']
    distances=[abs(l['tp']-op['entry']) for l in op['legs']]
    history=ticks[op['fill_index']:i+1]
    executable=history['bid'] if direction==1 else history['ask']
    adverse=max(0.,float(np.max((op['entry']-executable)*direction))) if len(history) else 0.
    market=float(q['bid'] if direction==1 else q['ask'])
    out=dict(decision_ms=float(q['time_msc']),tp_ratio=distances[1]/distances[0],
             stop_distance=abs(op['entry']-op['sl']),pair_risk=op['risk'],
             remaining_tp2=max(0.,(op['legs'][1]['tp']-market)*direction),
             minutes_to_tp1=(float(q['time_msc'])-op['fill_ms'])/60000,
             mae_before_tp1=adverse,spread_at_tp1=float(q['ask']-q['bid']))
    out.update(context.at(out['decision_ms'],direction))
    out['remaining_tp2_atr']=out['remaining_tp2']/out['atr14'] if out['atr14'] else None
    return out


def choose(rule,feature,risk_cap=50.):
    if feature is None:return False
    if rule=='CLOSE_ALL_AT_TP1':return True
    if rule=='FAR_TP2':return feature['tp_ratio']>=4
    if rule=='FAR_AND_WIDE':return feature['tp_ratio']>=4 and feature['pair_risk']>risk_cap
    if rule=='FAR_AND_WEAK':
        return (feature.get('remaining_tp2_atr') is not None and feature['remaining_tp2_atr']>=4
                and feature.get('signed_return_5m') is not None and feature['signed_return_5m']<=0)
    raise ValueError('P2_TP_EXIT_RULE_UNKNOWN')


def both_at_tp1(op):
    result=deepcopy(op)
    if result['legs']:
        first=result['legs'][0];result['legs']=[first,dict(first,allocation=2)]
    return result


def reactive(op,feature,ticks,times,*,rule,reaction_seconds=1,unit=1.,slip=.1,risk_cap=50.):
    result=deepcopy(op);result['exit_decision']='NO_TP1_DECISION'
    if feature is None:return result
    result['exit_decision']='HOLD'
    if not choose(rule,feature,risk_cap):return result
    second=result['legs'][1];deadline=feature['decision_ms']+reaction_seconds*1000
    # Server-side protection can close the runner before the reaction, including
    # simultaneous TP1/TP2 ticks. Those are not opportunities for ML intervention.
    if second['exit_ms'] is not None and second['exit_ms']<=deadline:
        result['exit_decision']='SERVER_EXIT_BEFORE_REACTION';return result
    i=int(np.searchsorted(times,deadline,side='left'))
    if i>=len(ticks) or times[i]-deadline>2000:
        second.update(outcome='UNKNOWN_REACTION_QUOTE',exit_ms=None,pnl=None)
        result['exit_decision']='UNKNOWN_REACTION_QUOTE';return result
    ms=float(times[i])
    if second['exit_ms'] is not None and second['exit_ms']<=ms:
        result['exit_decision']='SERVER_EXIT_BEFORE_REACTION';return result
    q=ticks[i];price=float(q['bid'] if op['direction']==1 else q['ask'])-op['direction']*slip
    second.update(outcome='CLOSE_AFTER_TP1',exit_ms=ms,exit_index=i,exit_price=price,
                  pnl=(price-op['entry'])*op['direction']*unit)
    result['exit_decision']='CLOSE_AFTER_TP1'
    # Ambiguous execution ticks remain uncertain, rather than choose a convenient
    # quote order. Source-path coverage flags are conservatively inherited.
    a=np.searchsorted(times,ms,side='left');b=np.searchsorted(times,ms,side='right')
    result['coverage_uncertain']=bool(op.get('coverage_uncertain') or
        (b-a>1 and (np.ptp(ticks['bid'][a:b])>0 or np.ptp(ticks['ask'][a:b])>0)))
    return result


def paired_summary(original,alternative):
    if len(original)!=len(alternative):raise ValueError("P2_TP_EXIT_PAIR_MISMATCH")
    pairs=[]
    for a,b in zip(original,alternative):
        if a['signal']!=b['signal']:raise ValueError('P2_TP_EXIT_PAIR_MISMATCH')
        if not a['legs'] or not b['legs']:continue
        if any(l['pnl'] is None for o in (a,b) for l in o['legs']):continue
        baseline=sum(l['pnl'] for l in a['legs']);other=sum(l['pnl'] for l in b['legs'])
        pairs.append((baseline,other))
    return dict(paired_resolved=len(pairs),close_better=sum(b>a+1e-8 for a,b in pairs),
                hold_better=sum(a>b+1e-8 for a,b in pairs),ties=sum(abs(a-b)<=1e-8 for a,b in pairs),
                baseline_on_paired_net=round(sum(a for a,b in pairs),4),
                alternative_on_paired_net=round(sum(b for a,b in pairs),4),
                difference=round(sum(b-a for a,b in pairs),4))


def summarize(original,alternative,start_ms):
    summary=totals(alternative);summary['paired']=paired_summary(original,alternative)
    summary['decisions']=dict(Counter(o.get('exit_decision','PRECOMMITTED') for o in alternative))
    summary['monthly']={}
    groups=defaultdict(list)
    for i,o in enumerate(original):groups[o['published_at'][:7]].append(i)
    groups['EARLY_60_DAYS']=[i for i,o in enumerate(original) if datetime.fromisoformat(o['published_at']).timestamp()*1000<start_ms+60*86400000]
    groups['LATER_30_DAYS']=[i for i,o in enumerate(original) if datetime.fromisoformat(o['published_at']).timestamp()*1000>=start_ms+60*86400000]
    for name,idx in groups.items():summary['monthly'][name]=paired_summary([original[i] for i in idx],[alternative[i] for i in idx])
    clean=[i for i,(a,b) in enumerate(zip(original,alternative)) if not a.get('coverage_uncertain') and not b.get('coverage_uncertain')]
    summary['quality_filtered']=paired_summary([original[i] for i in clean],[alternative[i] for i in clean])
    summary['uncertain_filled_pairs']=sum(bool(o['legs']) and o.get('coverage_uncertain',False) for o in alternative)
    summary['net_after_extra_dollar_per_closed_pair']=round(summary['net']-summary['closed_pairs'],4)
    return summary


def bins(original,alternative,feature_rows):
    output={}
    for field,cuts in [('tp_ratio',(2,4)),('stop_distance',(25,50)),('remaining_tp2_atr',(2,4))]:
        groups=defaultdict(list)
        for i,f in enumerate(feature_rows):
            if f is None:continue
            value=f.get(field)
            label='MISSING' if value is None else f'<{cuts[0]}' if value<cuts[0] else f'{cuts[0]} to <{cuts[1]}' if value<cuts[1] else f'>={cuts[1]}'
            groups[label].append(i)
        output[field]={name:paired_summary([original[i] for i in idx],[alternative[i] for i in idx]) for name,idx in sorted(groups.items())}
    return output


def readiness(original,features_rows,alternative):
    candidates=[]
    for o,f,a in zip(original,features_rows,alternative):
        if f is None:continue
        second=o['legs'][1]
        if second['exit_ms'] is not None and second['exit_ms']<=f['decision_ms']:continue
        candidates.append((o,f,a))
    resolved=[(o,f,a) for o,f,a in candidates if all(l['pnl'] is not None for p in (o,a) for l in p['legs'])]
    complete=[(o,f,a) for o,f,a in resolved if f['context_status']=='AVAILABLE' and not o.get('coverage_uncertain') and not a.get('coverage_uncertain')]
    # Connected overlapping outcome intervals are one dependence cluster, not
    # hundreds of independent examples just because signals have different IDs.
    clusters=0;end=-float('inf')
    for o,f,a in sorted(complete,key=lambda row:row[1]['decision_ms']):
        if f['decision_ms']>end:clusters+=1
        end=max(end,max(l['exit_ms'] for p in (o,a) for l in p['legs']))
    return dict(tp1_decisions=len(candidates),resolved_pairs=len(resolved),quality_and_features_complete=len(complete),
        interval_clusters=clusters,close_better_complete=sum(sum(l['pnl'] for l in a['legs'])>sum(l['pnl'] for l in o['legs'])+1e-8 for o,f,a in complete),
        hold_better_complete=sum(sum(l['pnl'] for l in a['legs'])<sum(l['pnl'] for l in o['legs'])-1e-8 for o,f,a in complete),
        status='NOT_READY',training_fits=0,
        blockers=['NO_UNTOUCHED_EVALUATION_PERIOD','TRAINING_ELIGIBILITY_NOT_ESTABLISHED',
                  'NEW_EXIT_QUESTION_REQUIRES_FROZEN_SAMPLE_AND_COST_CRITERIA'],
        interpretation='Descriptive outcomes/causal features only; no trained exit selector or automatic promotion.')

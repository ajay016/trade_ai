"""Full-cohort TP1/TP2 decision report. Offline, no orders or model fitting."""
import argparse
from collections import Counter
from datetime import datetime, UTC, timedelta
from html import escape
import hashlib
import json
from pathlib import Path
import numpy as np
from trading_app.p2.config import load_retention_days
from trading_app.p2.shadow.inputs import fingerprint
from trading_app.p2.shadow.tp_exit import Context, features, reactive, both_at_tp1, summarize, bins, readiness, RULES
from trading_app.p2.shadow.vip_opportunities import classify
from trading_app.p2.storage.journal import atomic_json
from trading_app.services.p2_day_audit import snapshot
from trading_app.services.p2_demo_run import draft
from trading_app.services.p2_vip_study import select, load_quotes
from trading_app.services.p2_vip_funded import prepare


def timing(values):
    return dict(count=len(values),median_minutes=round(float(np.median(values)),3) if values else None,
                p90_minutes=round(float(np.quantile(values,.9)),3) if values else None)


def render(report):
    def table(headers,rows):
        return '<div class="scroll"><table><tr>'+''.join('<th>'+escape(str(h))+'</th>' for h in headers)+'</tr>'+''.join('<tr>'+''.join('<td>'+escape(str(v))+'</td>' for v in r)+'</tr>' for r in rows)+'</table></div>'
    out=['<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>TP1 or TP2: full-cohort comparison</title><style>body{font:16px system-ui;margin:28px;max-width:1450px;background:#f5f7fa;color:#152536}table{border-collapse:collapse;background:white}th,td{padding:9px;border-bottom:1px solid #ddd;text-align:left}.scroll{overflow:auto}.note{padding:16px;background:#fff0cb}h2{margin-top:32px}pre{white-space:pre-wrap}</style><h1>TP1 only or continue to TP2?</h1>',
         '<p class="note">Full eligible cohort; ORIGINAL provider SL; NO account-loss cutoff. Independent opportunities, not an executable account return. No trained ML or demo policy change.</p>',
         '<p>'+str(report['signals'])+' recognized snapshots / '+str(report['messages'])+' observations. '+escape(report['from_utc'])+' to '+escape(report['until_utc'])+' UTC.</p>',
         '<p>Both at TP1 = targets set in advance. Reactive CLOSE = observe TP1, then close the remaining allocation after the stated delay. If its SL/TP2 executes first, it wins the race. Missing reaction quotes stay unresolved.</p>']
    out.append('<p>Fixed hypotheses: FAR_TP2 closes when TP2/TP1 entry distance is at least 4; FAR_AND_WIDE also requires original pair risk above $50; FAR_AND_WEAK requires remaining TP2 at least 4 completed-bar ATRs away and nonpositive direction-signed 5-minute momentum. Missing volatility features default to HOLD. These thresholds were not optimized.</p>')
    for delay,data in report['delays'].items():
        out.append('<h2>Assumed entry delay: '+escape(delay)+' seconds</h2><p>All-signal exclusions: '+escape(str(data['rejections']))+'</p>')
        rows=[]
        for name,r in data['policies'].items():
            rows.append([name,r['closed_pairs'],r['profitable_pairs'],r['losing_pairs'],r['gross_profit'],r['gross_loss'],r['net'],r['unresolved_pairs'],r['paired']['difference'],r['paired']['paired_resolved']])
        out.append(table(['Rule','Closed pairs','Winning','Losing','Gains $','Losses $','Closed net $','Unresolved','Paired difference vs split $','Paired count'],rows))
        out.append('<p>When an alternative is unresolved, compare the paired totals on identical resolved cases, not its lower full-table count against all baseline cases.</p>')
        out.append('<details><summary>Months, later period, quality and cost sensitivities</summary><pre>'+escape(json.dumps(data['policies'],indent=2))+'</pre></details>')
    out.append('<h2>Entry-time groups: all filled signals, including SL before TP1</h2>')
    for field,groups in report.get('entry_groups',{}).items():
        out.append('<h3>'+escape(field)+'</h3>'+table(['Group','Resolved pairs','Both-at-TP1 better','Split better','Ties','TP1-only minus split $'],[[name,v['paired_resolved'],v['close_better'],v['hold_better'],v['ties'],v['difference']] for name,v in groups.items()]))
    out.append('<h2>Which situations favour closing? (10s entry, 1s reaction)</h2><p>Descriptive groups among TP1-reaching signals. Thresholds were fixed before this comparison, not fitted. These are not validated model predictions.</p>')
    for field,groups in report['groups'].items():
        out.append('<h3>'+escape(field)+'</h3>'+table(['Group','Resolved pairs','Close better','Hold better','Ties','Close minus hold $'],[[name,v['paired_resolved'],v['close_better'],v['hold_better'],v['ties'],v['difference']] for name,v in groups.items()]))
    out.append('<h2>Stop clipping and time-to-target diagnostics</h2><pre>'+escape(json.dumps(report['path_diagnostics'],indent=2))+'</pre>')
    out.append('<h2>ML readiness for this exit question</h2><pre>'+escape(json.dumps(report['ml_readiness'],indent=2))+'</pre>')
    out.append('<h2>Interpretation and limits</h2><ul>'+''.join('<li>'+escape(v)+'</li>' for v in report['limits'])+'</ul>')
    return ''.join(out)


def build(root):
    protocol=json.loads((root/'docs/p2_tp_exit_protocol.json').read_text())
    if protocol['training_enabled'] or protocol['orders_enabled']:raise ValueError('P2_TP_EXIT_RESEARCH_ONLY')
    history=json.loads((root/'data/p2/reports/vip_history.json').read_text())
    start=datetime.fromisoformat(history['from_utc']);end=datetime.fromisoformat(history['until_utc'])
    cutoff=datetime.now(UTC)-timedelta(days=load_retention_days(root))
    def cohort():
        rows,_=snapshot(root/'data/p2/raw/journal.jsonl')
        expired={r['key'] for r in rows.values() if datetime.fromisoformat(r['observation']['observed_at'])<cutoff}
        return select({k:r for k,r in rows.items() if r['key'] not in expired},start,end)
    signals,counts,messages=cohort();binding=fingerprint(signals)
    if not 1<=len(signals)<=2000:raise ValueError('P2_TP_EXIT_COHORT_BOUND')
    settings=draft(root);meta=json.loads((root/'data/p2/market/vip_recent/metadata.json').read_text())
    if meta['settings_digest']!=settings.digest:raise ValueError('P2_TP_EXIT_SETTINGS_CHANGED')
    facts=dict(meta['spec'],broker='Exness',server=settings.expected_server,symbol=settings.broker_symbol,
               currency='USD',demo=True,hedging=True,connected=True,trade_allowed=True)
    ticks=load_quotes(root,start,end)
    if not len(ticks) or not np.isfinite(ticks['ask']).all():raise ValueError('P2_TP_EXIT_BAD_QUOTES')
    times=np.ascontiguousarray(ticks['time_msc'],dtype=np.float64);context=Context(ticks)
    unit=float(facts['contract_size'])*float(settings.lots_per_allocation)
    report=dict(generated_at=datetime.now(UTC).isoformat(),from_utc=start.isoformat(),until_utc=end.isoformat(),
        signals=len(signals),messages=messages,parse_counts=counts,ticks=len(ticks),delays={},groups={},
        protocol_sha256=hashlib.sha256((root/'docs/p2_tp_exit_protocol.json').read_bytes()).hexdigest(),
        source_cohort_fingerprint=binding,orders_sent=0,training_fits=0,execution_changed=False)
    for delay in protocol['entry_delays_seconds']:
        paths=prepare(signals,ticks,settings,facts,delay);original=paths['original']
        feature_rows=[features(o,ticks,context) if o['legs'] else None for o in original]
        policies={'SPLIT_TP1_TP2':original,'BOTH_AT_TP1':[both_at_tp1(o) for o in original]}
        for reaction in protocol['reaction_delays_seconds']:
            for rule in RULES:
                policies[rule+'_'+str(reaction)+'s']=[reactive(o,f,ticks,times,rule=rule,reaction_seconds=reaction,
                    unit=unit,slip=float(settings.slippage_buffer),risk_cap=float(settings.max_combined_risk_usd)) for o,f in zip(original,feature_rows)]
        summaries={name:summarize(original,ops,start.timestamp()*1000) for name,ops in policies.items()}
        report['delays'][str(delay)]=dict(rejections=dict(Counter(o['reason'] for o in original if o['reason'])),
            evaluated=len(original),filled=sum(bool(o['legs']) for o in original),policies=summaries)
        if delay==10:
            close=policies['CLOSE_ALL_AT_TP1_1s'];report['groups']=bins(original,close,feature_rows)
            entry_features=[dict(tp_ratio=abs(o['legs'][1]['tp']-o['entry'])/abs(o['legs'][0]['tp']-o['entry']),
                stop_distance=abs(o['entry']-o['sl']),remaining_tp2_atr=None) if o['legs'] else None for o in original]
            report['entry_groups']={k:v for k,v in bins(original,policies['BOTH_AT_TP1'],entry_features).items() if k!='remaining_tp2_atr'}
            report['ml_readiness']=readiness(original,feature_rows,close)
            filled=[o for o in original if o['legs']]
            reentry=0
            for o in filled:
                a,b=o['legs']
                if a['outcome']=='TP' and b['outcome']=='TP' and b['exit_index']>a['exit_index']:
                    window=ticks[a['exit_index']:b['exit_index']+1]
                    px=window['bid'] if o['direction']==1 else window['ask']
                    reentry+=bool(np.any((px-o['entry'])*o['direction']<=0))
            report['path_diagnostics']=dict(original_outcomes=dict(Counter(classify(o['legs']) for o in filled)),
                original_tp2_winners_stopped_by_capped_sl=sum(bool(a['legs'] and b['legs']) and a['legs'][1]['outcome']=='TP' and b['legs'][1]['outcome']=='SL' for a,b in zip(original,paths['cap'])),
                original_both_tp_but_capped_sl_before_tp1=sum(bool(a['legs'] and b['legs']) and classify(a['legs'])=='TP1_AND_TP2' and classify(b['legs'])=='SL_BEFORE_TP1' for a,b in zip(original,paths['cap'])),
                tp2_winners_revisiting_entry_after_tp1=reentry,
                time_entry_to_tp1=timing([f['minutes_to_tp1'] for f in feature_rows if f]),
                time_tp1_to_tp2=timing([(o['legs'][1]['exit_ms']-o['legs'][0]['exit_ms'])/60000 for o in filled if classify(o['legs'])=='TP1_AND_TP2']),
                time_tp1_to_sl=timing([(o['legs'][1]['exit_ms']-o['legs'][0]['exit_ms'])/60000 for o in filled if classify(o['legs'])=='TP1_THEN_SL']))
        print(json.dumps({'entry_delay':delay,'evaluated':len(original),'filled':sum(bool(o['legs']) for o in original),
            'split_net':summaries['SPLIT_TP1_TP2']['net'],'both_tp1_net':summaries['BOTH_AT_TP1']['net'],
            'reactive_1s_paired_difference':summaries['CLOSE_ALL_AT_TP1_1s']['paired']['difference']}),flush=True)
    report['limits']=[
        'Every recognized signal is independently assessed without cumulative loss, funding or overlap rejection. Monetary totals are NOT an account portfolio or deposit recommendation.',
        'Original provider stops retained. Existing entry-distance/quote/geometry gates still produce explicit exclusions. Only recognized signals, not every message, enter this study.',
        'Both-at-TP1 precommits the second target; a model reacting after TP1 cannot assume that same fill. Reactive alternatives use first saved executable quote after 1/5 seconds, with server exits first.',
        'Full-trade losses before TP1 are included in totals. Feature/distance groups are conditional on reaching TP1 and must not be read as unconditional win rates.',
        '0.10 adverse slippage; commission/swap zero baseline plus extra $1 per closed pair sensitivity. Different holding duration may have unmeasured swap costs.',
        'Historical original receipt times/edits, partial fills, order rejection, margin and broker rules may be unavailable; quality flags do not repair missing ticks.',
        'Missing reaction quotes remain unresolved. Paired differences use identical resolved cases; full closed-only totals with different counts are not directly comparable.',
        'Feature calculations use only ticks up to TP1 and completed bars; no future path is allowed into a rule decision. Overlapping intervals remain dependent.',
        'Monthly and early/later slices are descriptive. This previously inspected history is NOT an untouched ML test set. No trained selector or autonomous exit decision is delivered.',
        'Provider-derived training eligibility is not established by possessing broker quotes. Existing data boundaries remain; no model fit, P1 join or hidden independent-data relabelling.',
        'A fixed rule can fail; no thresholds are tuned after this comparison. Running demo, SL cap, lot sizes and opposite-replacement implementation remain unchanged.'
    ]
    if fingerprint(cohort()[0])!=binding:raise ValueError('P2_TP_EXIT_COHORT_CHANGED_RETRY')
    directory=root/'data/p2/reports/tp_exit';directory.mkdir(parents=True,exist_ok=True)
    atomic_json(directory/'summary.json',report);(directory/'index.html').write_text(render(report),encoding='utf-8')
    print(json.dumps({'status':'COMPLETE','ml_status':report['ml_readiness']['status'],'training_fits':0,'orders_sent':0}),flush=True)
    return report


def main():
    argparse.ArgumentParser(description=__doc__).parse_args();build(Path.cwd())

if __name__=='__main__':
    try:main()
    except Exception as error:
        from trading_app.p2.storage.diagnostics import record_error
        from trading_app.services.p2_demo_shadow import safe_code
        record_error(Path.cwd()/'data/p2/logs','tp_exit',error)
        print(safe_code(error)+': TP exit report incomplete; inspect local diagnostics')
        raise SystemExit(2)

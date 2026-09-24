"""Offline, full-cohort VIP signal/overlap analysis; never connects or places orders."""
import argparse
from collections import Counter,defaultdict
from datetime import datetime,UTC,timedelta
import hashlib
from html import escape
import json
from pathlib import Path
import numpy as np
from trading_app.p2.config import load_retention_days
from trading_app.p2.shadow.inputs import fingerprint
from trading_app.p2.shadow.vip_opportunities import opportunity,portfolio,totals,POLICIES
from trading_app.p2.storage.journal import WriterLock,atomic_json
from trading_app.services.p2_day_audit import snapshot
from trading_app.services.p2_demo_run import draft
from trading_app.services.p2_vip_study import select,load_quotes


def summarize_pairs(pairs,start):
    result=totals(pairs);monthly=defaultdict(list);early=[];late=[]
    for p in pairs:
        at=datetime.fromisoformat(p['published_at']);monthly[at.strftime('%Y-%m')].append(p)
        (early if at<start+timedelta(days=60) else late).append(p)
    result['monthly']={m:totals(p) for m,p in sorted(monthly.items())}
    result['early_60_days']=totals(early);result['later_30_days']=totals(late)
    result['quality_filtered']=totals([p for p in pairs if not p.get('coverage_uncertain')])
    result['uncertain_pairs']=sum(p.get('coverage_uncertain',False) for p in pairs if p['legs'])
    return result


def week_delta(a,b,start):
    values=np.zeros(13)
    for sign,pairs in ((1,a),(-1,b)):
        for p in pairs:
            week=min(12,max(0,(datetime.fromisoformat(p['published_at'])-start).days//7))
            values[week]+=sign*sum(l['pnl'] or 0 for l in p['legs'])
    rng=np.random.default_rng(20260925)
    sample=values[rng.integers(0,13,size=(1000,13))].sum(axis=1)
    return dict(observed_delta=round(float(values.sum()),4),paired_week_interval_95=[round(float(v),4) for v in np.quantile(sample,[.025,.975])])


def render(report):
    def table(headers,rows):
        return '<table><tr>'+''.join('<th>'+escape(str(h))+'</th>' for h in headers)+'</tr>'+''.join('<tr>'+''.join('<td>'+escape(str(v))+'</td>' for v in row)+'</tr>' for row in rows)+'</table>'
    html=['<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>Complete VIP opportunity comparison</title><style>body{font:16px system-ui;margin:30px;max-width:1450px;background:#f5f7fa;color:#152536}table{border-collapse:collapse;background:white;margin:18px 0}td,th{padding:9px;border-bottom:1px solid #ddd;text-align:left}section{overflow:auto}.note{padding:16px;background:#fff0cb}</style><h1>Full-cohort VIP opportunity and overlap comparison</h1>',
      '<p class="note">All recognized signals are evaluated. These are capital-unconstrained research totals at fixed lots, NOT returns achievable on a $100 account. No demo settings changed.</p>',
      '<p>'+str(report['signals'])+' recognized snapshots / '+str(report['messages'])+' messages; '+escape(report['from_utc'])+' through '+escape(report['until_utc'])+' UTC.</p>']
    html.append('<p>Rule names: hold = one active pair; all = every qualified signal; two/three_shared_50 = bounded overlap within $50 total initial risk; opposite = replace on a qualified opposite market signal; opposite_if_losing = replace only while the existing position is losing. Winning/losing counts refer to the combined TP1/TP2 pair.</p>')
    html.append('<p>Negative lowest cumulative P&amp;L shows the starting capital consumed along the path, before margin requirements. A positive final total does not establish that a $100 account could fund it.</p>')
    html.append('<h2>Every-signal diagnostics, 10-second delay</h2>')
    rows=[]
    for name,r in report['independent'].items():rows.append([name,r['closed_pairs'],r['profitable_pairs'],r['losing_pairs'],r['gross_profit'],r['gross_loss'],r['net'],r['unresolved_pairs'],r['rejections']])
    html.append('<section>'+table(['Model','Closed','Winning','Losing','Gains $','Losses $','Net $','Open','Not filled/rejected'],rows)+'</section>')
    for delay,results in report['comparisons'].items():
        html.append('<h2>Entry delay '+delay+' seconds</h2>')
        rows=[]
        for name,r in results.items():rows.append([name,r['entered_pairs'],r['profitable_pairs'],r['losing_pairs'],r['gross_profit'],r['gross_loss'],r['net'],r['max_drawdown'],r['minimum_liquidation_pnl'],r['peak_simultaneous_pairs'],r['peak_initial_risk'],r['later_30_days']['net']])
        html.append('<section>'+table(['Rule','Entered','Winning','Losing','Gains $','Losses $','Closed-pair net $','Drawdown $','Lowest cumulative P&L $','Peak pairs','Peak SL risk $','Later 30-day net $'],rows)+'</section>')
    html.append('<h2>Temporal and cost checks at 10 seconds</h2>')
    for name,r in report['comparisons']['10'].items():
        html.append('<h3>'+escape(name)+'</h3><p>Decision counts: '+escape(str(r['decision_counts']))+'</p>')
        html.append(table(['Month','Closed','Winning','Losing','Net $'],[[m,x['closed_pairs'],x['profitable_pairs'],x['losing_pairs'],x['net']] for m,x in r['monthly'].items()]))
        html.append('<p>Additional $1 per entered pair: '+str(r['net_after_extra_dollar_per_pair'])+'; uncertain pairs: '+str(r['uncertain_pairs'])+'; quality-filtered closed net: '+str(r['quality_filtered']['net'])+'</p>')
    html.append('<h2>Opposite-signal exit audit</h2><pre>'+escape(json.dumps({n:r['replacement_audit'] for n,r in report['comparisons']['10'].items() if r['replacements']},indent=2))+'</pre>')
    html.append('<h2>Overlap admission checks</h2><pre>'+escape(json.dumps(report['candidate_checks'],indent=2))+'</pre>')
    html.append('<h2>Limits and interpretation</h2><ul>'+''.join('<li>'+escape(a)+'</li>' for a in report['limits'])+'</ul>')
    return ''.join(html)


def build(root):
    history=json.loads((root/'data/p2/reports/vip_history.json').read_text());start=datetime.fromisoformat(history['from_utc']);end=datetime.fromisoformat(history['until_utc'])
    rows,_=snapshot(root/'data/p2/raw/journal.jsonl');cutoff=datetime.now(UTC)-timedelta(days=load_retention_days(root))
    expired={r['key'] for r in rows.values() if datetime.fromisoformat(r['observation']['observed_at'])<cutoff}
    rows={k:r for k,r in rows.items() if r['key'] not in expired}
    signals,counts,messages=select(rows,start,end)
    if not 1<=len(signals)<=2000:raise ValueError('P2_VIP_COMPLETE_COHORT_BOUND')
    cohort_binding=fingerprint(signals);settings=draft(root)
    metadata=json.loads((root/'data/p2/market/vip_recent/metadata.json').read_text())
    if metadata['settings_digest']!=settings.digest:raise ValueError('P2_VIP_SETTINGS_CHANGED')
    ticks=load_quotes(root,start,end)
    times=np.ascontiguousarray(ticks['time_msc'],dtype=np.float64)
    if not np.isfinite(ticks['ask']).all():raise ValueError('P2_VIP_BAD_QUOTES')
    facts=dict(metadata['spec'],broker='Exness',server=settings.expected_server,symbol=settings.broker_symbol,
               currency='USD',demo=True,hedging=True,connected=True,trade_allowed=True)
    report=dict(from_utc=start.isoformat(),until_utc=end.isoformat(),generated_at=datetime.now(UTC).isoformat(),
                signals=len(signals),messages=messages,parse_counts=counts,ticks=len(ticks),independent={},comparisons={},
                candidate_checks={},orders_sent=0,model_fits=0,execution_changed=False,
                protocol_sha256=hashlib.sha256((root/'docs/p2_vip_complete_protocol.md').read_bytes()).hexdigest())
    detailed={};all_runs={}
    for delay in (10,60,120):
        ops=[opportunity(s,n,ticks,settings,facts,delay=delay,times=times) for n,s in enumerate(signals,1)]
        if delay==10:
            for name,capped,gate in [('capped_current_entry',True,True),('original_sl_current_entry',False,True),('original_sl_relaxed_entry_diagnostic',False,False)]:
                data=ops if capped else [opportunity(s,n,ticks,settings,facts,delay=10,capped=False,enforce_entry=gate,times=times) for n,s in enumerate(signals,1)]
                value=summarize_pairs(data,start);value['rejections']=dict(Counter(o['reason'] for o in data if o['reason']))
                value['evaluated']=len(data);value['filled_pairs']=sum(bool(o['legs']) for o in data)
                report['independent'][name]=value;detailed[name]=data
                print(json.dumps({'independent':name,**{k:value[k] for k in ('closed_pairs','profitable_pairs','losing_pairs','net','rejections')}}),flush=True)
        report['comparisons'][str(delay)]={};all_runs[delay]={}
        for policy in POLICIES:
            run=portfolio(ops,ticks,policy,unit=float(facts['contract_size'])*float(settings.lots_per_allocation))
            all_runs[delay][policy]=run
            value={k:v for k,v in run.items() if k not in {'decisions','pairs'}}
            value.update(summarize_pairs(run['pairs'],start))
            natural={o['signal']:o for o in ops};replaced=[p for p in run['pairs'] if any(l['outcome']=='REPLACED' for l in p['legs'])]
            comparisons=[(sum(l['pnl'] or 0 for l in p['legs']),sum(l['pnl'] or 0 for l in natural[p['signal']]['legs'])) for p in replaced]
            value['replacement_audit']=dict(replaced_pairs=len(replaced),original_eventual_winners=sum(b>0 for a,b in comparisons),original_eventual_losers=sum(b<0 for a,b in comparisons),closed_early_net=round(sum(a for a,b in comparisons),4),held_to_original_exit_net=round(sum(b for a,b in comparisons),4),exit_only_difference=round(sum(a-b for a,b in comparisons),4))
            if policy=='hold':
                skipped=[natural[e['signal']] for e in run['decisions'] if e['decision']=='OVERLAP_SKIPPED']
                value['skipped_overlap_opportunities']=totals(skipped)
            value['net_after_extra_dollar_per_pair']=round(run['realized_leg_net']-run['entered_pairs'],4)
            report['comparisons'][str(delay)][policy]=value
            print(json.dumps({'delay':delay,'rule':policy,**{k:value[k] for k in ('entered_pairs','profitable_pairs','losing_pairs','net','max_drawdown','peak_simultaneous_pairs')}}),flush=True)
    baseline=report['comparisons']['10']['hold']
    for policy in POLICIES[1:]:
        delta=week_delta(all_runs[10][policy]['pairs'],all_runs[10]['hold']['pairs'],start)
        r=report['comparisons']['10'][policy]
        checks=dict(later_cohort_improves=r['later_30_days']['net']>baseline['later_30_days']['net'],
                    all_delays_improve=all(report['comparisons'][str(d)][policy]['net']>report['comparisons'][str(d)]['hold']['net'] for d in (10,60,120)),
                    no_larger_drawdown=all(report['comparisons'][str(d)][policy]['max_drawdown']<=report['comparisons'][str(d)]['hold']['max_drawdown'] for d in (10,60,120)),
                    paired_week_interval_positive=delta['paired_week_interval_95'][0]>0)
        report['candidate_checks'][policy]=dict(**checks,**delta,candidate=all(checks.values()))
    report['limits']=[
      'Full-cohort opportunity analysis removes cumulative account depletion and margin funding gates. $100 is only the reference equity for SL clipping, not simulated investable capital.',
      'Actual demo still enforces its signed $50 pair-risk and $100 cumulative loss budget, margin, one-pair exposure and broker checks. No orders or policy changes were made.',
      'Original-SL diagnostic allows wide stops. Relaxed-entry diagnostic also removes the $2 distance gate; it is not an approved executable rule.',
      'Every recognized snapshot has an outcome or rejection reason. Unsupported/unparsed messages outside the 513 are not certified as non-signals. Informal management instructions are not applied.',
      'Historical edits and original delivery times may be missing. Delays 10/60/120s are assumptions. Near LIMIT expiry is one hour; partial/asymmetric fills and real broker rejects are not simulated.',
      'Exness bid/ask; current contract/stops assumptions; 0.10 adverse entry/exit slippage. Commission/swap assumed zero plus a separate $1 per pair cost sensitivity.',
      'Quality uncertainty: holding gaps over 60 seconds or conflicting quotes at an exit millisecond. Quality-filtered totals are descriptive, not repaired price paths.',
      'Monthly and early/later cohorts are exploratory checks, not an untouched validation dataset. Weekly resampling does not prove future profitability.',
      'All-policy is an unbounded exposure diagnostic, never an approval to take every signal. Peak risk and drawdown must be considered together with profits.',
      'A fixed candidate criterion can end with no qualifying rule. It does not justify inventing a best rule or repeatedly tuning until one passes.'
    ]
    # Store aggregate counts/returns only outside the source-managed detail cache.
    # Never interrupt a running recorder merely to publish private per-signal rows.
    latest,_=snapshot(root/'data/p2/raw/journal.jsonl');current,_,_=select(latest,start,end)
    if fingerprint(current)!=cohort_binding:raise ValueError('P2_VIP_COHORT_CHANGED_RETRY_OFFLINE')
    try:
        with WriterLock(root/'.secrets/p2/process.lock'):
            locked_rows,binding=snapshot(root/'data/p2/raw/journal.jsonl')
            locked_signals,_,_=select(locked_rows,start,end)
            if fingerprint(locked_signals)!=cohort_binding:raise ValueError('P2_VIP_COHORT_CHANGED_RETRY_OFFLINE')
            directory=root/'data/p2/reports/vip_study';directory.mkdir(parents=True,exist_ok=True)
            atomic_json(directory/'binding.json',{'source_fingerprint':binding})
            atomic_json(directory/'report.json',{'aggregate':report,'independent':detailed,'portfolios':all_runs})
            (directory/'index.html').write_text(render(report),encoding='utf-8')
        report['private_details_saved']=True
    except RuntimeError as error:
        if not str(error).startswith('P2_ALREADY_RUNNING'):raise
        report['private_details_saved']=False
    directory=root/'data/p2/reports/vip_complete';directory.mkdir(parents=True,exist_ok=True)
    atomic_json(directory/'summary.json',report);(directory/'index.html').write_text(render(report),encoding='utf-8')
    print(json.dumps({'candidate_checks':report['candidate_checks'],'private_details_saved':report['private_details_saved']}),flush=True)
    return report


def main():
    argparse.ArgumentParser(description=__doc__).parse_args();build(Path.cwd())

if __name__=='__main__':
    try:main()
    except Exception as error:
        from trading_app.p2.storage.diagnostics import record_error
        from trading_app.services.p2_demo_shadow import safe_code
        record_error(Path.cwd()/'data/p2/logs','vip_complete',error)
        print(safe_code(error)+': full VIP report incomplete; inspect local diagnostic log')
        raise SystemExit(2)

"""Fixed five-rule, saved-data overlap comparison. No broker connection or orders."""
from datetime import datetime, UTC, timedelta
from html import escape
import hashlib
import json
from pathlib import Path
import numpy as np

from trading_app.p2.config import load_retention_days
from trading_app.p2.shadow.inputs import fingerprint
from trading_app.p2.shadow.vip_opportunities import opportunity, portfolio
from trading_app.p2.storage.journal import WriterLock, atomic_json, replace_with_retry
from trading_app.services.p2_day_audit import snapshot
from trading_app.services.p2_demo_run import draft
from trading_app.services.p2_vip_study import select, load_quotes
from trading_app.services.p2_vip_complete import summarize_pairs

POLICIES=('hold','opposite','opposite_if_losing','one_hedge','one_addon')


def assess(results):
    candidates={}
    for policy in POLICIES[1:]:
        checks={}
        for delay,runs in results.items():
            base,r=runs['hold'],runs[policy]
            checks[delay]=dict(higher_net=r['realized_leg_net']>base['realized_leg_net'],
                lower_or_equal_drawdown=r['max_drawdown']<=base['max_drawdown'],
                no_more_entries=r['entered_pairs']<=base['entered_pairs'],
                later_segment_better=r['later_30_days']['net']>base['later_30_days']['net'],
                complete_quality=r['unresolved_pairs']==0 and r['uncertain_pairs']==0)
        candidates[policy]=dict(candidate=set(checks)=={'10','60','120'} and all(all(c.values()) for c in checks.values()),checks_by_delay=checks)
    return candidates


def render(report):
    def e(value):return escape(str(value))
    out=['<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width">',
         '<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; style-src \'unsafe-inline\'">',
         '<title>P2 controlled overlap scenarios</title><style>body{font:16px system-ui;margin:28px;color:#17364e;background:#f5f7fa}table{border-collapse:collapse;background:white}td,th{padding:9px;border-bottom:1px solid #ccc;text-align:left}.scroll{overflow:auto}pre{white-space:pre-wrap}.note{padding:16px;background:#fff0ca}</style>',
         '<h1>Five controlled overlap scenarios</h1><p class="note">Historical opportunity comparison, NOT actual account profit or a funded $100 return. No demo policy changed.</p>',
         '<p>'+e(report['signals'])+' recognized signals / '+e(report['messages'])+' messages. UTC window '+e(report['from_utc'])+' to '+e(report['until_utc'])+'.</p>',
         '<p>Two 0.01-lot allocations per signal; all five rules share $50 gross initial risk reserve. Hedge/add-on: at most one extra pair until fully flat. Opposite risks are never netted.</p>',
         '<p>hold = skip overlaps; opposite = replace on opposite market signal; opposite_if_losing = replace only while losing; one_hedge = keep original and add opposite only while losing; one_addon = add same direction only while winning.</p>',
         '<p class="note">Fixed TP1/TP2 and SL exits isolate the overlap question. This does NOT reproduce the new contextual close/SL-management controller. See limitations before selecting a policy.</p>']
    out.append('<p>Winners/losers count the combined two-allocation signal, not individual orders. Every recognized signal has a decision; rejected or unfilled signals are not losses or wins.</p>')
    out.append('<h2>Measured comparison</h2><ul>')
    for delay,runs in report['results'].items():
        best=max(runs,key=lambda p:runs[p]['realized_leg_net'])
        out.append('<li>'+e(delay)+' seconds: highest simulated net is '+e(best)+' ($'+e(runs[best]['realized_leg_net'])+'). This is a ranking, not deployment approval.</li>')
    out.append('</ul><p>No policy is automatically activated. The conservative label also requires no increase in entry frequency; failing that label does not mean a policy was unprofitable.</p>')
    for delay,runs in report['results'].items():
        out.append('<h2>Assumed delay: '+e(delay)+' seconds</h2><div class="scroll"><table><tr>')
        headers=['Rule','Entered','Win','Loss','Open','Gains $','Losses $','Realized net $','Drawdown $','Peak pairs','Risk reserve $','Margin estimate $','Extra entries','Replacements','Entries/day','Later30 net $','Uncertain pairs']
        out.append(''.join('<th>'+h+'</th>' for h in headers)+'</tr>')
        for policy,r in runs.items():
            values=[policy,r['entered_pairs'],r['profitable_pairs'],r['losing_pairs'],r['unresolved_pairs'],r['gross_profit'],r['gross_loss'],r['realized_leg_net'],r['max_drawdown'],r['peak_simultaneous_pairs'],r['peak_reserved_risk'],r['peak_margin_estimate'],r['extra_entries'],r['replacements'],r['entries_per_calendar_day'],r['later_30_days']['net'],r['uncertain_pairs']]
            out.append('<tr>'+''.join('<td>'+e(v)+'</td>' for v in values)+'</tr>')
        out.append('</table></div><details><summary>Decisions, months, funding/cost assumptions and every accepted allocation</summary><pre>'+e(json.dumps(runs,indent=2))+'</pre></details>')
    out.append('<h2>Conservative candidate checks</h2><p>Exploratory only. Highest profit alone does not qualify; all delays, later segment, drawdown, frequency and coverage checks must pass.</p><pre>'+e(json.dumps(report['candidate_checks'],indent=2))+'</pre>')
    out.append('<h2>Limits</h2><ul>'+''.join('<li>'+e(x)+'</li>' for x in report['limits'])+'</ul>')
    return ''.join(out)


def build(root):
    root=Path(root);directory=root/'data/p2/reports/controlled_scenarios'
    directory.mkdir(parents=True,exist_ok=True)
    with WriterLock(root/'.secrets/p2/controlled_scenarios.lock'):
        try:
            history=json.loads((root/'data/p2/reports/vip_history.json').read_text())
            start,end=[datetime.fromisoformat(history[k]) for k in ('from_utc','until_utc')]
            if start.tzinfo is None or end.tzinfo is None or end<=start:raise ValueError('P2_SCENARIO_WINDOW_INVALID')
            cutoff=datetime.now(UTC)-timedelta(days=load_retention_days(root))
            def cohort():
                rows,_=snapshot(root/'data/p2/raw/journal.jsonl')
                expired={r['key'] for r in rows.values() if datetime.fromisoformat(r['observation']['observed_at'])<cutoff}
                return select({k:r for k,r in rows.items() if r['key'] not in expired},start,end)
            signals,counts,messages=cohort();binding=fingerprint(signals)
            if not 1<=len(signals)<=2000:raise ValueError('P2_SCENARIO_COHORT_UNAVAILABLE')
            settings=draft(root);meta_path=root/'data/p2/market/vip_recent/metadata.json'
            meta_bytes=meta_path.read_bytes();meta=json.loads(meta_bytes)
            archive=json.loads((root/'data/p2/market/independent_v1/manifest.json').read_text())
            recent=[s for s in signals if datetime.fromisoformat(s['published_at'])>=datetime.fromisoformat(archive['requested_until_utc_exclusive'])]
            if (meta['settings_digest']!=settings.digest or meta['signal_revision_order']!=[s['source_revision'] for s in recent]
                    or len(meta['margin_per_leg'])!=len(recent) or not recent):
                raise ValueError('P2_SCENARIO_METADATA_MISMATCH')
            ratios=[float(m)/float(s['parsed']['entry_low']) for m,s in zip(meta['margin_per_leg'],recent)]
            if not all(np.isfinite(x) and x>0 for x in ratios):raise ValueError('P2_SCENARIO_MARGIN_INVALID')
            if float(settings.lots_per_allocation)!=.01:raise ValueError('P2_SCENARIO_LOTS_CHANGED')
            recent_hash=hashlib.sha256((root/'data/p2/market/vip_recent/ticks.npz').read_bytes()).hexdigest()
            ticks=load_quotes(root,start,end)
            if not len(ticks) or not np.isfinite(ticks['ask']).all():raise ValueError('P2_SCENARIO_QUOTES_INVALID')
            times=np.ascontiguousarray(ticks['time_msc'],dtype=np.float64)
            facts=dict(meta['spec'],broker='Exness',server=settings.expected_server,symbol=settings.broker_symbol,
                       currency='USD',demo=True,hedging=True,connected=True,trade_allowed=True)
            unit=float(facts['contract_size'])*float(settings.lots_per_allocation)
            report=dict(generated_at=datetime.now(UTC).isoformat(),from_utc=start.isoformat(),until_utc=end.isoformat(),
                signals=len(signals),messages=messages,ticks=len(ticks),parse_counts=counts,source_cohort_fingerprint=binding,
                protocol_sha256=hashlib.sha256((root/'docs/p2_controlled_scenarios_protocol.md').read_bytes()).hexdigest(),
                recent_quotes_sha256=recent_hash,margin_ratio=max(ratios),results={},orders_sent=0,training_fits=0,execution_changed=False)
            for delay in (10,60,120):
                ops=[opportunity(s,n,ticks,settings,facts,delay=delay,times=times) for n,s in enumerate(signals,1)]
                for s,op in zip(signals,ops):
                    expiry=s['parsed'].get('expires_at')
                    if expiry and datetime.fromisoformat(expiry).timestamp()*1000<=op['arrival_ms']:
                        op.update(status='REJECTED',reason='PROVIDER_EXPIRED',legs=[])
                runs={}
                for policy in POLICIES:
                    r=portfolio(ops,ticks,policy,unit=unit,slip=float(settings.slippage_buffer),aggregate_risk=50,margin_ratio=max(ratios))
                    r.update(summarize_pairs(r['pairs'],start))
                    r['entries_per_calendar_day']=round(r['entered_pairs']/((end-start).total_seconds()/86400),3)
                    r['net_after_extra_1_per_entered_pair']=round(r['realized_leg_net']-r['entered_pairs'],4)
                    r['peak_margin_times_5_estimate']=round(r['peak_margin_estimate']*5,4)
                    runs[policy]=r
                    print(json.dumps(dict(delay=delay,policy=policy,entered=r['entered_pairs'],net=r['realized_leg_net'],drawdown=r['max_drawdown'])),flush=True)
                report['results'][str(delay)]=runs
            report['candidate_checks']=assess(report['results'])
            report['limits']=[
                'Opportunity simulation omits balance, lifetime loss-budget depletion and broker stop-out; these totals are not investable account returns. Existing demo budgets remain unchanged.',
                'Fixed capped-SL/TP paths, not the new contextual-management/runner-entry-stop controller. No claim of selecting the best live hedge or add-on policy.',
                'Historical publication/edit snapshots and 10/60/120-second delay assumptions do not recover original live receipts or missing revisions.',
                'Both allocations assumed filled together. Actual rejects, asymmetric fills and historical stop/freeze rules are not measured. Entry qualification uses saved current specifications.',
                '0.10 adverse entry/exit slippage; commission/swap baseline assumed zero plus separate $1-per-entered-pair sensitivity. Costs remain assumptions.',
                'Hedges/add-ons are directional counterfactuals, not parsed provider hedge requests. Opposite sides retain gross risk and margin reservations.',
                'Unfilled pending instructions are replaced only after a new candidate qualifies; overlapping extra entries require market signals. All decisions are in the report.',
                'Margin uses saved broker estimates scaled by entry price, without a hedging discount; 5x stress is illustrative, not historical HMR or a deposit recommendation.',
                'Holding gaps over 60 seconds and conflicting exit-millisecond quotes retain uncertainty flags; unknown outcomes are not wins. No repairs are invented.',
                'Early/later and monthly splits reuse previously examined data. Candidate checks are exploratory, not untouched validation. No automatic promotion.',
                'Report JSON includes source-derived prices/paths: keep local, ignored and subject to the same retention/deletion policy as the saved input. No background cleanup added.'
            ]
            if (fingerprint(cohort()[0])!=binding or meta_path.read_bytes()!=meta_bytes or draft(root).digest!=settings.digest
                    or hashlib.sha256((root/'data/p2/market/vip_recent/ticks.npz').read_bytes()).hexdigest()!=recent_hash):
                raise ValueError('P2_SCENARIO_SOURCE_CHANGED')
            atomic_json(directory/'report.json',report)
            temp=directory/'index.tmp';temp.write_text(render(report),encoding='utf-8');replace_with_retry(temp,directory/'index.html')
            return report
        except Exception:
            atomic_json(directory/'report.json',dict(status='SOURCE_UNAVAILABLE',execution_eligible=False))
            (directory/'index.html').write_text('<h1>Scenario report unavailable; retained inputs must be checked.</h1>',encoding='utf-8')
            raise


def main():
    try:
        r=build(Path.cwd())
        print(json.dumps(dict(status='COMPLETE',signals=r['signals'],cases=15,candidates=[k for k,v in r['candidate_checks'].items() if v['candidate']],orders_sent=0)))
        print('Report: data/p2/reports/controlled_scenarios/index.html')
        return 0
    except Exception as error:
        from trading_app.p2.storage.diagnostics import record_error
        record_error(Path.cwd()/'data/p2/logs','controlled_scenarios',error)
        print('P2_SCENARIO_FAILED: see private diagnostics; no orders or settings changes')
        return 2


if __name__=='__main__':raise SystemExit(main())

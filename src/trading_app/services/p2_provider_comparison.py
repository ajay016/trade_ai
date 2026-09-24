"""Bounded saved-message comparison using read-only Exness quotes; never orders."""
import argparse
from collections import Counter, defaultdict
from dataclasses import replace
from datetime import datetime, UTC
from html import escape
import json
from pathlib import Path

import numpy as np

from trading_app.p2.config import local_path, load_retention_days
from trading_app.p2.shadow.day_audit import simulate
from trading_app.p2.shadow.inputs import timestamp
from trading_app.p2.signals.parser import parse_observation
from trading_app.p2.signals.pipeline import observation_from_row
from trading_app.p2.storage.journal import atomic_json, WriterLock
from trading_app.services.p2_day_audit import collect, snapshot, LOCAL
from trading_app.services.p2_demo_run import draft

PROVIDERS = ('fxtradingvision', 'fxtradingvision_vip')


def cohort(rows, start, end):
    groups = defaultdict(list)
    for row in rows.values():
        at = row['observation'].get('published_at')
        if row['provider_id'] in PROVIDERS and at and start <= timestamp(at) <= end:
            groups[row['key']].append(row)
    signals = []
    counts = Counter()
    for group in groups.values():
        row = min(group, key=lambda r: (not (r['observation']['capture_mode']=='LIVE_CAPTURE'
                      and r['observation']['kind']=='NEW'), r['observation']['observed_at']))
        event = observation_from_row(row)
        parsed = parse_observation(event,row['provider_id'],row['revision'])
        supported = parsed.status == 'PARSED'
        # Explicit report-only normalization of a reviewed sizing suffix. Keep
        # raw source, production parser and approved lots unchanged; disclose it.
        body = event.text or event.caption or ''
        normalization = None
        if row['provider_id']=='fxtradingvision' and body.rstrip().endswith('USE DOUBLE LOTSIZE'):
            normalized = body.rstrip()[:-len('USE DOUBLE LOTSIZE')]+'DOUBLE LOTSIZE'
            field = 'text' if event.text else 'caption'
            parsed = parse_observation(replace(event,**{field:normalized}),row['provider_id'],row['revision'])
            normalization = 'REPORT_ONLY_USE_DOUBLE_LOTSIZE_SUFFIX'
        counts[row['provider_id']+':'+parsed.status+':'+parsed.action] += 1
        if parsed.status != 'PARSED' or parsed.action != 'NEW_SIGNAL':
            continue
        signals.append({'source_revision':row['revision'],'published_at':event.published_at.isoformat(),
            'available_at':(event.edited_at or event.published_at).isoformat(), 'live_received_at':None,
            'original_live_receipt_known':event.capture_mode.value=='LIVE_CAPTURE' and event.kind.value=='NEW',
            'edited_snapshot':event.edited_at is not None,'live_parser_supported':supported,
            'normalization':normalization,'parsed':parsed.to_dict()})
    signals.sort(key=lambda s:(s['published_at'],s['parsed']['provider_id']))
    if not signals or len(signals)>64:
        raise ValueError('P2_COMPARISON_SIGNAL_BOUND')
    return signals,dict(counts)


def replay(signals,ticks,settings,facts):
    kwargs=dict(delay=10,use_receipts=False,pending_entry='near',pending_ttl_seconds=3600,
                cancel_pending_on_new=True,slip=float(settings.slippage_buffer),rehearsal=False)
    summaries = {}
    details = []
    for provider in PROVIDERS:
        selected=[s for s in signals if s['parsed']['provider_id']==provider]
        result=simulate(selected,ticks,settings,facts,**kwargs)
        gap_indexes=np.flatnonzero(np.diff(ticks['time_msc'])>5000)
        def annotate_gaps(legs):
            for leg in legs:
                enter=timestamp(leg['entry_at']).timestamp()*1000
                exit_ms=timestamp(leg['exit_at']).timestamp()*1000 if leg.get('exit_at') else ticks[-1]['time_msc']
                gaps=[int(ticks['time_msc'][i+1]-ticks['time_msc'][i]) for i in gap_indexes
                      if ticks['time_msc'][i+1]>enter and ticks['time_msc'][i]<exit_ms]
                leg['holding_quote_gaps_over_5s']=len(gaps)
                leg['largest_holding_gap_seconds']=max(gaps,default=0)/1000
        annotate_gaps(result['legs'])
        summaries[provider] = {k:result[k] for k in ('realized_pnl','floating_pnl','max_drawdown',
            'equity','open_legs','pending_legs_at_cutoff','capital_exhausted')}
        summaries[provider].update(signals=len(selected),
            entered_pairs=len({leg['signal'] for leg in result['legs']}),
            closed_tp_legs=sum(l.get('outcome')=='TP' for l in result['legs']),
            closed_sl_legs=sum(l.get('outcome')=='SL' for l in result['legs']),
            decision_counts=dict(Counter(e['decision'] for e in result['events'])),
            pairs_with_holding_quote_gaps=len({l['signal'] for l in result['legs'] if l['holding_quote_gaps_over_5s']}),
            live_parser_unsupported=sum(not s['live_parser_supported'] for s in selected))
        for n,signal in enumerate(selected,1):
            independent=simulate([signal],ticks,settings,facts,**kwargs)
            annotate_gaps(independent['legs'])
            legs=[l for l in result['legs'] if l['signal']==n]
            p=signal['parsed']
            details.append({'provider':provider,'published_at':signal['published_at'],
                'available_at':signal['available_at'],'side':p['side'],'entry_kind':p['entry_kind'],
                'entry':p['entry_low']+'–'+p['entry_high'],'sl':p['stop_loss'],
                'targets':p['targets'][:2], 'live_parser_supported':signal['live_parser_supported'],
                'edited_snapshot':signal['edited_snapshot'],
                'portfolio_decision':next((e['decision'] for e in result['events'] if e['signal']==n),'NO_DECISION'),
                'portfolio_realized_usd':round(sum(l.get('pnl',0) for l in legs),4),
                'portfolio_legs':legs,'independent_realized_usd':independent['realized_pnl'],
                'independent_floating_usd':independent['floating_pnl'],
                'independent_decisions':[e['decision'] for e in independent['events']],
                'independent_legs':independent['legs']})
    return summaries,sorted(details,key=lambda d:(d['published_at'],d['provider']))


def render(report):
    def text(value):return escape(str(value))
    def table(headers,rows):
        return '<table><tr>'+''.join('<th>'+text(h)+'</th>' for h in headers)+'</tr>'+''.join(
            '<tr>'+''.join('<td>'+text(v)+'</td>' for v in row)+'</tr>' for row in rows)+'</table>'
    def local(value):return timestamp(value).astimezone(LOCAL).strftime('%d %b %H:%M:%S')
    comparisons=[]
    for provider,r in report['providers'].items():
        comparisons.append([provider,r['signals'],r['entered_pairs'],r['closed_tp_legs'],r['closed_sl_legs'],
            r['realized_pnl'],r['floating_pnl'],r['max_drawdown'],r['open_legs'],r['pending_legs_at_cutoff']])
    details=[]
    for row in report['signals']:
        legs='; '.join('TP'+str(l['allocation'])+': '+l.get('outcome','OPEN')+
             (' at '+local(l['exit_at']) if l.get('exit_at') else '')+
             (' [quote gap '+str(l['largest_holding_gap_seconds'])+'s]' if l['holding_quote_gaps_over_5s'] else '')
             for l in row['independent_legs'])
        details.append([row['provider'],local(row['published_at']),row['side']+' '+row['entry_kind'],
            row['entry'],row['sl'],str(row['targets']),row['portfolio_decision'],row['portfolio_realized_usd'],
            row['independent_realized_usd'],row['independent_floating_usd'],
            legs or ', '.join(row['independent_decisions']),row['live_parser_supported']])
    return ("<!doctype html><html lang='en'><meta charset='utf-8'><meta name='viewport' content='width=device-width'>"
        "<title>VIP versus free: bounded comparison</title><style>body{font:16px system-ui;max-width:1400px;margin:30px auto;padding:20px;background:#f4f6fa;color:#182a40}"
        "table{border-collapse:collapse;background:white;width:100%;margin:20px 0}td,th{padding:9px;border-bottom:1px solid #ddd;text-align:left}"
        "section{overflow-x:auto}li{margin:9px 0}</style><h1>VIP versus free channel</h1>"
        '<p><b>Conditional historical replay — not actual account profit and not a reliable channel ranking.</b></p>'
        '<p>Signal window, Dhaka: '+local(report['signal_window_start'])+' to '+local(report['signal_window_end'])+
        '. Price cutoff: '+local(report['coverage']['end'])+'. Same $100 starting account and approved settings per channel.</p>'
        '<p><b>Largest quote gap: '+text(report['max_tick_gap_seconds'])+' seconds.</b> '
        'Outcomes crossing gaps are conditional; unseen stop/target touches cannot be ruled out. Gaps are not automatically outages.</p>'
        '<section>'+table(['Channel','Signals','Entered pairs','TP exits (legs)','SL exits (legs)',
            'Realized USD before commission/swap','Floating USD','Sampled tick drawdown USD','Open legs','Pending legs'],comparisons)+'</section>'
        '<h2>Each signal</h2><p>Portfolio applies overlap/risk limits. Independent columns replay each signal alone with a fresh $100 account; do not sum them as portfolio profit. '
        'Times are Dhaka. A TP touched after SL cannot become a winning exit.</p><section>'+table(
            ['Channel','Published','Instruction','Entry','SL','TPs','Portfolio decision','Portfolio realized USD',
             'Independent realized USD','Independent floating USD','Independent exits / rejection','Live parser supports'],details)+'</section>'
        '<h2>Assumptions and missing evidence</h2><ul>'+''.join('<li>'+text(v)+'</li>' for v in report['limits'])+'</ul></html>')


def build(root, *, download=False, terminal=r'C:\Program Files\MetaTrader 5\terminal64.exe'):
    root=Path(root)
    with WriterLock(local_path(root,'.secrets/p2/provider_comparison.lock')):
        meta=json.loads(local_path(root,'data/p2/reports/vip_onboarding_summary.json').read_text())
        start,end=timestamp(meta['published_from']),timestamp(meta['published_to'])
        from datetime import timedelta
        if start<datetime.now(UTC)-timedelta(days=load_retention_days(root)):
            raise ValueError('P2_COMPARISON_OUTSIDE_RETENTION')
        raw=local_path(root,'data/p2/raw/journal.jsonl');rows,binding=snapshot(raw)
        signals,counts=cohort(rows,start,end)
        settings=draft(root);directory=local_path(root,'data/p2/market/provider_comparison')
        if download:collect(root,end.astimezone(LOCAL).date(),signals,settings,directory,terminal)
        market=json.loads((directory/'metadata.json').read_text())
        if market['signal_revision_order']!=[s['source_revision'] for s in signals] or market['settings_digest']!=settings.digest:
            raise ValueError('P2_COMPARISON_INPUT_CHANGED')
        with np.load(directory/'ticks.npz',allow_pickle=False) as saved:ticks=saved['ticks'].copy()
        for signal,margin in zip(signals,market['margin_per_leg']):signal['margin_per_leg']=margin
        spec=market['spec'];facts=dict(spec,broker='Exness',server=settings.expected_server,symbol=settings.broker_symbol,
            currency='USD',demo=True,hedging=True,connected=True,trade_allowed=True,margin_free='100')
        providers,details=replay(signals,ticks,settings,facts)
        report={'generated_at':datetime.now(UTC).isoformat(),'signal_window_start':start.isoformat(),
            'signal_window_end':end.isoformat(),'coverage':{k:market[k] for k in ('start','end','tick_count')},
            'source_fingerprint':binding,'settings_digest':settings.digest,'providers':providers,'signals':details,
            'parse_counts':counts,'orders_sent':0,'execution_eligible':False,
            'max_tick_gap_seconds':float(np.max(np.diff(ticks['time_msc']))/1000) if len(ticks)>1 else None,
            'limits':['Small, incomplete window selected by the 100-message VIP onboarding sample; not three months or all channel history.',
                'Uniform assumed 10-second delivery after the saved edit/publication timestamp for BOTH channels. Original VIP receipts and missing revisions are unknown.',
                'Only retained complete text signals can be compared; absent/deleted or unsupported formats may be missing.',
                'Approved 0.01+0.01 lots, original SL, TP1/TP2, one pair at a time. Near-endpoint LIMIT orders expire after one hour; no new rehearsal.',
                'Same $100 starting equity per channel, not a forecast for the current $79.53 account.',
                'Exness historical bid/ask, current contract/stops/margin assumptions and approved slippage; zero commission/swap scenario. Realized here is simulated before unverified charges.',
                'Both limit allocations are assumed to fill together; broker rejects, cancellation latency and stop-out are not simulated.',
                'Provider management updates are not applied. Only qualified new entries replace an unfilled pending pair; filled positions keep original SL.',
                'Free-channel USE DOUBLE LOTSIZE suffix is normalized for this report only. Live parser limitations are shown; approved lots never increase.',
                'Open/pending/unresolved trades are not wins or losses. Missing ticks and short outcome coverage limit conclusions.',
                'No actual trades, ML, controller changes, source allowlist changes or channel profitability claim.']}
        # Serialize publication with source deletion/retention. If a controller
        # owns the source, refuse publication rather than interrupt its process.
        with WriterLock(local_path(root,'.secrets/p2/process.lock')):
            if snapshot(raw)[1]!=binding:raise ValueError('P2_COMPARISON_SOURCE_CHANGED')
            target=local_path(root,'data/p2/reports/provider_comparison');target.mkdir(parents=True,exist_ok=True)
            atomic_json(target/'binding.json',{'source_fingerprint':binding})
            atomic_json(target/'report.json',report)
            temporary=target/'index.html.tmp';temporary.write_text(render(report),encoding='utf-8');temporary.replace(target/'index.html')
        return report


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--download',action='store_true',help='Read-only bounded broker price download')
    parser.add_argument('--terminal-path',default=r'C:\Program Files\MetaTrader 5\terminal64.exe')
    args=parser.parse_args(argv)
    try:
        report=build(Path.cwd(),download=args.download,terminal=args.terminal_path)
        print(json.dumps({k:report[k] for k in ('signal_window_start','signal_window_end','coverage','providers','orders_sent')},indent=2))
        return 0
    except Exception as error:
        from trading_app.services.p2_demo_shadow import safe_code
        from trading_app.p2.storage.diagnostics import record_error
        record_error(Path.cwd()/'data/p2/logs','provider_comparison',error)
        print(safe_code(error)+': comparison unavailable; do not treat an old report as current')
        return 2


if __name__=='__main__':raise SystemExit(main())

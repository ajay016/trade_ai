"""Fixed VIP stop/overlap comparison from saved backfill and broker quotes; no orders."""
import argparse
from collections import Counter, defaultdict
from datetime import datetime, UTC, timedelta
from pathlib import Path
import hashlib
import json
from html import escape
import numpy as np
from trading_app.services.p2_day_audit import snapshot, collect, LOCAL
from trading_app.services.p2_demo_run import draft
from trading_app.p2.config import load_retention_days
from trading_app.p2.signals.pipeline import observation_from_row
from trading_app.p2.signals.parser import parse_observation
from trading_app.p2.shadow.day_audit import simulate
from trading_app.p2.storage.journal import WriterLock, atomic_json

CASES={
 'original_one_pair':dict(policy='hold',stop_cap=False),
 'capped_one_pair':dict(policy='hold',stop_cap=True),
 'capped_two_pairs':dict(policy='all',stop_cap=True,max_pairs=2,aggregate_risk=50),
 'capped_three_pairs':dict(policy='all',stop_cap=True,max_pairs=3,aggregate_risk=50),
 'capped_opposite_market':dict(policy='opposite',stop_cap=True,aggregate_risk=50),
}


def select(rows,start,end):
    groups=defaultdict(list); counts=Counter(); signals=[]
    for row in rows.values():
        obs=row['observation']
        if row['provider_id']=='fxtradingvision_vip' and obs.get('published_at') and start<=datetime.fromisoformat(obs['published_at'])<=end:
            groups[row['key']].append(row)
    for group in groups.values():
        row=min(group,key=lambda r:r['observation']['observed_at']);o=row['observation']
        p=parse_observation(observation_from_row(row),row['provider_id'],row['revision'])
        counts[p.status+':'+p.action]+=1
        if p.status=='PARSED' and p.action=='NEW_SIGNAL':
            signals.append(dict(source_revision=row['revision'],published_at=o['published_at'],
                available_at=o.get('edited_at') or o['published_at'],live_received_at=None,parsed=p.to_dict()))
    signals.sort(key=lambda s:(s['available_at'],s['source_revision']))
    return signals,dict(counts),len(groups)


def load_quotes(root,start,end):
    folder=root/'data/p2/market/independent_v1'
    manifest=json.loads((folder/'manifest.json').read_text()); chunks=[]
    for page in manifest['pages']:
        if not page['rows'] or datetime.fromisoformat(page['requested_until_utc_exclusive'])<=start or datetime.fromisoformat(page['requested_from_utc'])>=end: continue
        path=folder/page['file']
        if hashlib.sha256(path.read_bytes()).hexdigest()!=page['sha256']: raise ValueError('P2_VIP_TICK_HASH_MISMATCH')
        with np.load(path,allow_pickle=False) as data: chunks.append(data['ticks'].copy())
    recent=root/'data/p2/market/vip_recent/ticks.npz'
    if recent.exists():
        with np.load(recent,allow_pickle=False) as data: chunks.append(data['ticks'].copy())
    ticks=np.concatenate(chunks)
    ticks=ticks[(ticks['time_msc']>=start.timestamp()*1000)&(ticks['time_msc']<=end.timestamp()*1000)]
    if np.any(np.diff(ticks['time_msc'])<0) or np.any(~np.isfinite(ticks['bid'])) or np.any(ticks['bid']<=0) or np.any(ticks['ask']<ticks['bid']):
        raise ValueError('P2_VIP_BAD_TICKS')
    return ticks


def build(root,download_recent=False,terminal=r'C:\Program Files\MetaTrader 5\terminal64.exe'):
    history=json.loads((root/'data/p2/reports/vip_history.json').read_text())
    start=datetime.fromisoformat(history['from_utc']);end=datetime.fromisoformat(history['until_utc'])
    raw=root/'data/p2/raw/journal.jsonl';rows,binding=snapshot(raw)
    cutoff=datetime.now(UTC)-timedelta(days=load_retention_days(root))
    expired={r['key'] for r in rows.values() if datetime.fromisoformat(r['observation']['observed_at'])<cutoff}
    rows={k:r for k,r in rows.items() if r['key'] not in expired}
    signals,counts,message_count=select(rows,start,end)
    if not signals or len(signals)>2000: raise ValueError('P2_VIP_SIGNAL_BOUND')
    settings=draft(root)
    archive=json.loads((root/'data/p2/market/independent_v1/manifest.json').read_text())
    archive_end=datetime.fromisoformat(archive['requested_until_utc_exclusive'])
    recent=[s for s in signals if datetime.fromisoformat(s['published_at'])>=archive_end]
    directory=root/'data/p2/market/vip_recent'
    if download_recent: collect(root,end.astimezone(LOCAL).date(),recent,settings,directory,terminal)
    metadata=json.loads((directory/'metadata.json').read_text())
    if metadata['settings_digest']!=settings.digest or metadata['signal_revision_order']!=[s['source_revision'] for s in recent]:
        raise ValueError('P2_VIP_RECENT_INPUT_CHANGED')
    # Current broker margin scaled by entry is an explicit historical assumption.
    ratio=max(m/float(s['parsed']['entry_low']) for s,m in zip(recent,metadata['margin_per_leg']))
    for s in signals:s['margin_per_leg']=ratio*float(s['parsed']['entry_low'])
    ticks=load_quotes(root,start,end)
    facts=dict(metadata['spec'],broker='Exness',server=settings.expected_server,symbol=settings.broker_symbol,
               currency='USD',demo=True,hedging=True,connected=True,trade_allowed=True)
    results={};gap_indexes=np.flatnonzero(np.diff(ticks['time_msc'])>5000)
    for name,options in CASES.items():
        print('REPLAY '+name,flush=True)
        result=simulate(signals,ticks,settings,facts,delay=10,use_receipts=False,pending_entry='near',
                        cancel_pending_on_new=True,**options)
        for leg in result['legs']:
            lo=datetime.fromisoformat(leg['entry_at']).timestamp()*1000
            hi=datetime.fromisoformat(leg['exit_at']).timestamp()*1000 if leg.get('exit_at') else ticks[-1]['time_msc']
            holding=gap_indexes[(ticks['time_msc'][gap_indexes]<hi)&(ticks['time_msc'][gap_indexes+1]>lo)]
            leg['holding_gap_count']=len(holding)
            leg['max_holding_gap_seconds']=float(np.max(ticks['time_msc'][holding+1]-ticks['time_msc'][holding])/1000) if len(holding) else 0
        result['pairs_entered']=len({l['signal'] for l in result['legs']})
        result['pairs_with_gaps']=len({l['signal'] for l in result['legs'] if l['holding_gap_count']})
        result['decision_counts']=dict(Counter(e['decision'] for e in result['events']))
        results[name]=result
        print(json.dumps({k:result[k] for k in ('realized_pnl','floating_pnl','max_drawdown','pairs_entered','pairs_with_gaps','decision_counts')}),flush=True)
    report=dict(generated_at=datetime.now(UTC).isoformat(),history=history,messages=message_count,
                parsed_signals=len(signals),parse_counts=counts,ticks=len(ticks),
                first_quote=datetime.fromtimestamp(ticks[0]['time_msc']/1000,UTC).isoformat(),
                last_quote=datetime.fromtimestamp(ticks[-1]['time_msc']/1000,UTC).isoformat(),
                source_fingerprint=binding,settings_digest=settings.digest,results=results,
                signals=signals,orders_sent=0,training_fits=0,
                assumptions=['Each scenario starts at $100; 0.01 lots per allocation; persistent $100 loss budget, no daily reset.',
                 'Uniform 10-second delay after retained edit/publication. Missing revisions/deletions unknown; only parsed snapshots.',
                 'Two/three-pair policies share $50 initial stop-risk cap; conservative aggregate margin reservation. One unfilled pending pair at a time.',
                 'Opposite-market policy closes an existing pair only for a qualifying opposite MARKET signal. LIMIT does not close active positions.',
                 'Near-endpoint LIMIT expires after one hour; both legs assumed filled together; original TP1/TP2. Double-lot notes not applied.',
                 'Historical bid/ask with 0.10 adverse exit slippage; stop gaps can exceed estimated cap. Zero commission/swap assumption; broker rejects/stop-out not simulated.',
                 'Current contract/stops and price-scaled current margin assumptions; same-timestamp source order and quote gaps make outcomes conditional.',
                 'Exploratory comparison only: best historical total is not proof of a best future rule. No ML, no policy promotion.'])
    with WriterLock(root/'.secrets/p2/process.lock'):
        if snapshot(raw)[1]!=binding:raise ValueError('P2_VIP_SOURCE_CHANGED')
        directory=root/'data/p2/reports/vip_study';directory.mkdir(parents=True,exist_ok=True)
        atomic_json(directory/'binding.json',{'source_fingerprint':binding});atomic_json(directory/'report.json',report)
        write_html(directory,report)
    return report


def write_html(directory,report):
        results=report['results']; message_count=report['messages']; signals=report['signals']
        html=['<!doctype html><meta charset="utf-8"><title>VIP stop and overlap study</title><style>body{font:16px system-ui;margin:30px;max-width:1300px}td,th{padding:10px;border-bottom:1px solid #ccc}table{border-collapse:collapse}</style><h1>VIP stop and overlap study</h1>',
              '<p>Requested UTC window: '+escape(report['history']['from_utc'])+' to '+escape(report['history']['until_utc'])+'</p><p>'+str(message_count)+' messages; '+str(len(signals))+' parsed signals. Conditional historical simulation, not account profit.</p>',
              '<table><tr><th>Policy</th><th>Pairs</th><th>Realized $</th><th>Floating $</th><th>Drawdown $</th><th>Pairs with quote gaps</th></tr>']
        for name,r in results.items():
            html.append('<tr>'+''.join('<td>'+escape(str(v))+'</td>' for v in (name,r['pairs_entered'],r['realized_pnl'],r['floating_pnl'],r['max_drawdown'],r['pairs_with_gaps']))+'</tr>')
        html.append('</table><ul>'+''.join('<li>'+escape(a)+'</li>' for a in report['assumptions'])+'</ul>')
        for name,r in results.items():
            html.append('<h2>'+escape(name)+'</h2><p>'+escape(str(r['decision_counts']))+'</p><table><tr><th>Signal / allocation</th><th>Entry UTC</th><th>SL</th><th>Exit UTC</th><th>Outcome</th><th>P&amp;L $</th><th>Gaps</th></tr>')
            for l in r['legs']:
                html.append('<tr>'+''.join('<td>'+escape(str(v))+'</td>' for v in (str(l['signal'])+'/'+str(l['allocation']),l['entry_at'],l['sl'],l.get('exit_at','OPEN'),l.get('outcome','OPEN'),round(l.get('pnl',0),3),l['holding_gap_count']))+'</tr>')
            html.append('</table>')
        html.append('<details><summary>All signal decisions</summary><table><tr><th>#</th><th>Posted UTC</th><th>Side / kind</th><th>Provider SL</th>'+''.join('<th>'+escape(n)+'</th>' for n in results)+'</tr>')
        maps={name:{e['signal']:e['decision'] for e in r['events']} for name,r in results.items()}
        for i,s in enumerate(signals,1):
            values=[i,s['published_at'],s['parsed']['side']+' '+s['parsed']['entry_kind'],s['parsed']['stop_loss']]+[maps[n].get(i,'NO_DECISION') for n in results]
            html.append('<tr>'+''.join('<td>'+escape(str(v))+'</td>' for v in values)+'</tr>')
        html.append('</table></details>')
        (directory/'index.html').write_text(''.join(html),encoding='utf-8')


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--download-recent',action='store_true');args=p.parse_args()
    build(Path.cwd(),args.download_recent)

if __name__=='__main__':
    try: main()
    except Exception as error:
        from trading_app.services.p2_demo_shadow import safe_code
        from trading_app.p2.storage.diagnostics import record_error
        record_error(Path.cwd()/'data/p2/logs','vip_study',error)
        print(safe_code(error)+': VIP study unavailable; inspect local error log')
        raise SystemExit(2)

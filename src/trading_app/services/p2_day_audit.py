"""Read-only daily signal/portfolio comparison; never starts a controller."""
import argparse
from collections import defaultdict, Counter
from dataclasses import replace
from datetime import datetime, date, time, timedelta, timezone, UTC
import base64
import html
import io
import json
from pathlib import Path
import numpy as np

from trading_app.p2.demo.engine import Settings
from trading_app.p2.config import load_retention_days, local_path
from trading_app.p2.shadow.day_audit import simulate, pending_paths, iso
from trading_app.p2.shadow.pending_study import compare as compare_pending
from trading_app.p2.signals.parser import parse_observation
from trading_app.p2.signals.pipeline import observation_from_row
from trading_app.p2.shadow.inputs import fingerprint
from trading_app.p2.storage.journal import atomic_json, WriterLock

LOCAL = timezone(timedelta(hours=6))


def snapshot(path):
    """Read complete transactions without constructing a compacting Journal writer."""
    rows={}; suppressed=set(); bindings={}; blocked=set()
    with path.open(encoding='utf-8') as stream:
        for line in stream:
            if not line.endswith('\n'): break
            tx=json.loads(line); suppressed.update(tx.get('redact',[]))
            bindings.update(tx.get('bindings',{}));blocked.update(tx.get('blocked',[]))
            for row in tx.get('rows',[]): rows[row['revision']]=row
    rows={k:v for k,v in rows.items() if v['key'] not in suppressed}
    binding=fingerprint({'rows':rows,'suppressed':sorted(suppressed),'bindings':bindings,'blocked':sorted(blocked)})
    return {k:v for k,v in rows.items() if v['provider_id'] not in blocked}, binding


def select(rows, day):
    groups=defaultdict(list);counts=Counter();signals=[];updates=[]
    for row in rows.values():
        obs=row['observation'];stamp=obs.get('published_at')
        if stamp and datetime.fromisoformat(stamp).astimezone(LOCAL).date()==day:
            groups[row['key']].append(row)
    for group in sorted(groups.values(),key=lambda g:g[0]['observation']['published_at']):
        row=min(group,key=lambda r:(not(r['observation']['kind']=='NEW' and r['observation']['capture_mode']=='LIVE_CAPTURE'),r['observation']['observed_at']))
        obs=row['observation'];parsed=parse_observation(observation_from_row(row),row['provider_id'],row['revision']).to_dict()
        counts[parsed['status']+':'+parsed['action']]+=1
        if parsed['status']=='PARSED' and parsed['action']=='NEW_SIGNAL':
            signals.append({'source_revision':row['revision'],'published_at':obs['published_at'],
                'available_at':obs['edited_at'] or obs['published_at'],'parsed':parsed,
                'live_received_at':obs['observed_at'] if obs['kind']=='NEW' and obs['capture_mode']=='LIVE_CAPTURE' else None})
        elif parsed['action']!='NONE':
            updates.append({'published_at':obs['published_at'],'action':parsed['action'],
                            'parse_status':parsed['status'],'reason':parsed['reason'],
                            'operations':parsed['operations'],'native_reply_present':obs.get('reply_to_message_id') is not None,
                            'cancel_key':parsed.get('reply_target_key'),
                            'available_at':obs['observed_at'] if obs['kind']=='NEW' and obs['capture_mode']=='LIVE_CAPTURE' else
                                (datetime.fromisoformat(obs['edited_at'] or obs['published_at'])+timedelta(seconds=10)).isoformat()})
    if not 1<=len(signals)<=64: raise ValueError('P2_DAY_SIGNAL_COUNT')
    return signals,{'messages':len(groups),'parse_counts':dict(counts),'updates':updates}


def collect(root, day, signals, settings, directory, terminal):
    # This process opens only the read-only source API. Never acquires demo
    # locks, arms a permit, changes login, or invokes submission/recovery.
    from trading_app.config import load_settings, HistoryOffsetMode
    from trading_app.p2.shadow.quote_capture import LocalMT5Source
    configured=replace(load_settings(root/'.env'),broker_name='Exness',broker_server=settings.expected_server,
        broker_symbol=settings.broker_symbol,mt5_history_offset_mode=HistoryOffsetMode.FIXED,
        mt5_history_time_offset_hours=0,mt5_terminal_path=Path(terminal))
    source=LocalMT5Source(configured,source_clock='utc');source.initialize()
    try:
        spec=source.specification();m=source.module; chunks=[];pages=[]
        start=datetime.fromisoformat(signals[0]['published_at'])-timedelta(minutes=1)
        end=min(datetime.now(UTC),datetime.combine(day+timedelta(days=1),time(),LOCAL).astimezone(UTC))
        cursor=start
        # Re-download a short overlap, replacing it rather than duplicating it.
        # A newly discovered earlier signal or changed settings requires a full
        # bounded refresh. Original page receipt timestamps remain separate.
        old_path=directory/'metadata.json'
        if old_path.exists() and (directory/'ticks.npz').exists():
            old=json.loads(old_path.read_text())
            if old.get('settings_digest')==settings.digest and old.get('start')==start.isoformat():
                cursor=max(start,min(end,datetime.fromisoformat(old['end']))-timedelta(seconds=2))
                with np.load(directory/'ticks.npz',allow_pickle=False) as saved:
                    chunks.append(saved['ticks'][saved['ticks']['time_msc']<cursor.timestamp()*1000])
                pages=old.get('pages',[])
        while cursor<end:
            stop=min(cursor+timedelta(minutes=10),end)
            raw=m.copy_ticks_range(settings.broker_symbol,cursor,stop,m.COPY_TICKS_ALL)
            if raw is None or len(raw)>100000: raise ValueError('P2_DAY_TICK_DOWNLOAD_FAILED')
            received=datetime.now(UTC).isoformat()
            q=raw[(raw['time_msc']>=cursor.timestamp()*1000)&(raw['time_msc']<stop.timestamp()*1000)]
            chunks.append(q[['time_msc','bid','ask']].copy())
            pages.append({'start':cursor.isoformat(),'end':stop.isoformat(),'received_at':received,'rows':len(q)})
            cursor=stop
        source.check_identity()
        ticks=np.concatenate(chunks)
        if len(ticks)>1500000 or not len(ticks): raise ValueError('P2_DAY_TICK_LIMIT')
        if np.any(np.diff(ticks['time_msc'])<0) or np.any(ticks['bid']<=0) or np.any(ticks['ask']<ticks['bid']):
            raise ValueError('P2_DAY_BAD_TICKS')
        margins=[]
        for signal in signals:
            p=signal['parsed'];side=m.ORDER_TYPE_BUY if p['side']=='BUY' else m.ORDER_TYPE_SELL
            margin=m.order_calc_margin(side,settings.broker_symbol,float(settings.lots_per_allocation),float(p['entry_low']))
            if margin is None: raise ValueError('P2_DAY_MARGIN_UNAVAILABLE')
            margins.append(float(margin))
        # Store broker data separately; no Telegram bodies/levels in market files.
        directory.mkdir(parents=True,exist_ok=True)
        np.savez_compressed(directory/'ticks.tmp.npz',ticks=ticks)
        (directory/'ticks.tmp.npz').replace(directory/'ticks.npz')
        atomic_json(directory/'metadata.json',{'start':start.isoformat(),'end':end.isoformat(),'pages':pages,
            'spec':spec,'margin_per_leg':margins,'signal_revision_order':[s['source_revision'] for s in signals],
            'provenance':'HISTORICAL_BACKFILL','tick_count':len(ticks),'settings_digest':settings.digest})
    finally:source.close()


def render(report, ticks):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    import matplotlib.dates as md
    signals=report['signals'];fig,axes=plt.subplots(len(signals),1,figsize=(12,3.2*len(signals)),squeeze=False)
    independent=report['independent_signals']
    for n,(signal,outcome) in enumerate(zip(signals,independent),1):
        ax=axes[n-1,0];p=signal['parsed'];start=datetime.fromisoformat(signal['published_at'])
        end=min(datetime.fromisoformat(report['coverage']['end']),start+timedelta(hours=3))
        q=ticks[(ticks['time_msc']>=start.timestamp()*1000)&(ticks['time_msc']<=end.timestamp()*1000)]
        # Plot minute min/max preserves excursions; outcome evaluation uses ALL ticks.
        minutes=q['time_msc']//60000
        for values,label in [(q['bid'],'Bid'),(q['ask'],'Ask')]:
            unique,index=np.unique(minutes,return_index=True)
            dates=[datetime.fromtimestamp(int(v)*60,UTC).astimezone(LOCAL) for v in unique]
            lo=np.minimum.reduceat(values,index);hi=np.maximum.reduceat(values,index)
            ax.fill_between(dates,lo,hi,alpha=.20);ax.plot(dates,values[index],lw=.65,label=label)
        for level,label,color in [(float(p['stop_loss']),'SL','#bc3030'),(float(p['entry_low']),'Entry','#555555'),*[(float(v),'TP'+str(k),'#20854e') for k,v in p['targets'] if k<=2]]:
            ax.axhline(level,color=color,ls='--',lw=.8,label=label)
        for leg in outcome['legs']:
            if leg.get('exit_at'):
                when=datetime.fromisoformat(leg['exit_at']).astimezone(LOCAL)
                ax.scatter([when],[leg['exit_price']],marker='x',s=55,
                           color='#bc3030' if leg['outcome']=='SL' else '#20854e',zorder=5)
        ax.set_title(f"S{n} {p['side']} {start.astimezone(LOCAL):%H:%M:%S} — "+', '.join(l.get('outcome','OPEN') for l in outcome['legs'])+'; '+outcome['events'][0]['decision'])
        ax.xaxis.set_major_formatter(md.DateFormatter('%H:%M',tz=LOCAL));ax.set_ylabel('XAUUSD price');ax.grid(alpha=.2)
        ax.legend(ncol=5,fontsize=8,loc='upper left');ax.set_xlabel('Bangladesh time')
    fig.tight_layout();buffer=io.BytesIO();fig.savefig(buffer,format='png',dpi=105);plt.close(fig)
    table=''.join('<tr>'+''.join('<td>'+html.escape(str(v))+'</td>' for v in [x['label'],x['realized_pnl'],x['floating_pnl'],x['max_drawdown'],x['peak_legs'],x['peak_initial_sl_risk'],'CAPITAL EXHAUSTED' if x['capital_exhausted'] else 'Conditional'])+'</tr>' for x in report['scenarios'])
    details=''.join(f'<h3>{html.escape(x["label"])}</h3><pre>{html.escape(json.dumps(x["events"],indent=2))}</pre>' for x in report['scenarios'])
    study=report['pending_study']
    rows=''.join('<tr>'+''.join('<td>'+html.escape(str(v))+'</td>' for v in [
        x['label'],'Yes' if x['first_rehearsal_skipped'] else 'No',x['realized_pnl'],x['floating_pnl'],
        round(x['realized_pnl']+x['floating_pnl'],4),x.get('equity_difference_from_baseline',0),
        x['open_legs'],x['pending_legs_at_cutoff']])+'</tr>' for x in study['portfolios'])
    individual=''.join('<tr>'+''.join('<td>'+html.escape(str(v))+'</td>' for v in [
        x['cohort_signal'],x['label'],x['realized_pnl'],x['floating_pnl'],
        ', '.join(p['status'] for p in x['pending_records']) or x['events'][0]['decision']])+'</tr>' for x in study['independent_limits'])
    details='<h2>Pending-entry experiment — not enabled for trading</h2><p>Near uses the nearer range endpoint; far uses the other endpoint. 1H/4H are tested owner timeouts, not provider instructions. Pending pairs reserve the single pair slot. A qualifying new signal cancels an unfilled pair; it never closes an already filled position. Quote touches assume both limit legs fill; broker acceptance and cancellation latency are unverified. Floating profit is not booked profit.</p><table><tr><th>Rule</th><th>First rehearsal skipped</th><th>Closed $</th><th>Floating $</th><th>Combined $</th><th>Difference vs baseline $</th><th>Open legs</th><th>Pending legs</th></tr>'+rows+'</table><h3>Independent limit signals (overlap ignored)</h3><table><tr><th>Signal</th><th>Rule</th><th>Closed $</th><th>Floating $</th><th>Pending outcome</th></tr>'+individual+'</table>'+details
    def local(value):
        return datetime.fromisoformat(value).astimezone(LOCAL).strftime('%H:%M:%S') if value else 'Not touched'
    chronology=''
    for n,(s,outcome) in enumerate(zip(signals,independent),1):
        lines=[f"TP{l['allocation']} allocation: {l.get('outcome','OPEN')} at {local(l.get('exit_at'))}" for l in outcome['legs']]
        for path in report['pending_paths']:
            if path['signal']==n:
                lines.append(f"Entry {path['entry_level']} touched {local(path['entry_touch_at'])}; "+'; '.join(f'{k}: {local(v)}' for k,v in path['first_touches'].items()))
        chronology+='<tr>'+''.join('<td>'+html.escape(str(v))+'</td>' for v in [n,local(s['published_at']),s['parsed']['side'],s['parsed']['entry_kind'],'; '.join(lines)])+'</tr>'
    coverage=html.escape(json.dumps(report['coverage']))
    live=sum(s.get('live_received_at') is not None for s in signals)
    names={'both_targets':'Both targets reached','stop_before_both_targets':'Stop before both targets',
           'unresolved':'Unresolved','range_dependent':'Depends on entry within the range','not_entered':'No entry'}
    counts=' · '.join(html.escape(names[k])+': '+str(v) for k,v in report['signal_outcomes'].items())
    return '<!doctype html><meta charset="utf-8"><title>P2 daily audit</title><style>body{font:16px system-ui;max-width:1200px;margin:35px auto;padding:20px}td,th{padding:9px;border-bottom:1px solid #ddd}img{width:100%}pre{white-space:pre-wrap}</style><h1>P2 daily audit — '+report['date']+'</h1><p>Conditional reconstruction; no orders sent. Chart/table times are Bangladesh time; machine details use UTC. Starting equity $100. Current specs/margin, zero commission/swap scenario; observed spread, stated slippage. '+str(live)+' signals use recorded live receipts; '+str(len(signals)-live)+' backfilled snapshots use edit/publication time plus 10 seconds, with unknown original receipt/revision history. Broker acceptance and historical margin cannot be proven. Stops stay original; provider updates are not applied. Broker stop-out is not simulated; capital-exhausted paths are not viable account forecasts.</p><p>Independent signal outcomes (not actual account trades): '+counts+'</p><p>Coverage: '+coverage+'</p><table><tr><th>Scenario</th><th>Realized $</th><th>Floating $</th><th>Max drawdown $</th><th>Peak legs</th><th>Peak initial SL risk $</th><th>Validity</th></tr>'+table+'</table><h2>Individual signal chronology</h2><p>Pending-entry rows show quote touches only, through the data cutoff. They are unsupported by the controller and excluded from current-policy P&amp;L. A target touched after a stop is not a winning trade.</p><table><tr><th>Signal</th><th>Posted</th><th>Side</th><th>Instruction</th><th>Broker path</th></tr>'+chronology+'</table><p>Independent charts ignore overlap to show each signal’s path. Trade outcome calculations use every saved tick; charts show minute ranges.</p><img src="data:image/png;base64,'+base64.b64encode(buffer.getvalue()).decode()+'">'+details


def outcome_counts(independent,paths):
    counts=Counter()
    for n,result in enumerate(independent,1):
        pending=[p for p in paths if p['signal']==n]
        if pending:
            results=set()
            for p in pending:
                touches=p['first_touches'];sl=touches.get('SL');tp=touches.get('TP2')
                results.add('both_targets' if tp and (not sl or tp<sl) else
                            'stop_before_both_targets' if sl else 'unresolved')
            label=next(iter(results)) if len(results)==1 else 'range_dependent'
        else:
            legs=result['legs']
            label=('both_targets' if len(legs)==2 and all(l.get('outcome')=='TP' for l in legs) else
                   'stop_before_both_targets' if any(l.get('outcome')=='SL' for l in legs) else
                   'unresolved' if legs else 'not_entered')
        counts[label]+=1
    return dict(counts)


def build(root,day,download=False,terminal=r'C:\Program Files\MetaTrader 5\terminal64.exe'):
    # Separate report-only lock: never waits for or changes controller ownership.
    with WriterLock(local_path(root,'.secrets/p2/day_audit.lock')):
        return _build(root,day,download,terminal)


def _build(root, day, download=False, terminal=r'C:\Program Files\MetaTrader 5\terminal64.exe'):
    # Respect retention without opening a mutating Journal or purging a running
    # collector. Expired source days cannot create fresh derived reports.
    if datetime.combine(day,time(),LOCAL)<datetime.now(UTC)-timedelta(days=load_retention_days(root)):
        raise ValueError('P2_DAY_OUTSIDE_RETENTION')
    raw=local_path(root,'data/p2/raw/journal.jsonl');rows,binding=snapshot(raw);signals,summary=select(rows,day)
    settings=Settings(**json.loads((root/'data/p2/demo/settings.proposed.json').read_text())['proposal'])
    directory=local_path(root,'data/p2/market/day_audit/'+day.isoformat())
    if download:collect(root,day,signals,settings,directory,terminal)
    metadata=json.loads((directory/'metadata.json').read_text());ticks=np.load(directory/'ticks.npz',allow_pickle=False)['ticks']
    if metadata['signal_revision_order']!=[s['source_revision'] for s in signals]:raise ValueError('P2_DAY_SOURCE_SELECTION_CHANGED')
    for signal,margin in zip(signals,metadata['margin_per_leg']):signal['margin_per_leg']=margin
    spec=metadata['spec'];facts=dict(spec,broker='Exness',server=settings.expected_server,symbol=settings.broker_symbol,
        currency='USD',demo=True,hedging=True,connected=True,trade_allowed=True,margin_free='100')
    scenarios=[]
    for policy,rehearsal in [(p,r) for r in (False,True) for p in ('hold','opposite','replace','all')]:
        result=simulate(signals,ticks,settings,facts,policy=policy,rehearsal=rehearsal)
        result['label']=policy+(' / first rehearsal skipped' if rehearsal else ' / rehearsal already satisfied')
        scenarios.append(result)
    for delay in (0,60):
        result=simulate(signals,ticks,settings,facts,delay=delay,use_receipts=False)
        result['label']=f'hold / uniform {delay}s source delay';scenarios.append(result)
    for slip in (0,0.2):
        result=simulate(signals,ticks,settings,facts,slip=slip,rehearsal=True)
        result['label']=f'hold / first rehearsal skipped / slippage {slip}';scenarios.append(result)
    independent=[simulate([s],ticks,settings,facts) for s in signals]
    report={'date':day.isoformat(),'generated_at':datetime.now(UTC).isoformat(),'source_fingerprint':binding,
        'signals':signals,'messages':summary,'scenarios':scenarios,'independent_signals':independent,
        'pending_paths':pending_paths(signals,ticks),
        'coverage':{k:metadata[k] for k in ('start','end','tick_count')},
        'max_tick_gap_seconds':float(np.max(np.diff(ticks['time_msc']))/1000),
        'same_millisecond_pairs':int(np.sum(np.diff(ticks['time_msc'])==0)),
        'execution_eligible':False,'orders_sent':0,'ml_training_performed':False}
    report['signal_outcomes']=outcome_counts(independent,report['pending_paths'])
    report['settings_digest']=settings.digest
    cancellations=[u for u in summary['updates'] if u['action']=='CANCEL' and u['parse_status']=='PARSED' and u['cancel_key']]
    report['pending_study']=compare_pending(signals,ticks,settings,facts,cancellations)
    markup=render(report,ticks)
    if snapshot(raw)[1]!=binding:raise ValueError('P2_DAY_SOURCE_CHANGED')
    return report,markup


def run(root,day,download=False,terminal=r'C:\Program Files\MetaTrader 5\terminal64.exe'):
    report,markup=build(root,day,download,terminal)
    raw=local_path(root,'data/p2/raw/journal.jsonl');binding=report['source_fingerprint']
    # Brief lock only to publish a source-bound report. Never stop an active
    # controller to obtain it; if busy, the command fails and leaves it alone.
    with WriterLock(root/'.secrets/p2/process.lock'):
        if snapshot(raw)[1]!=binding:raise ValueError('P2_DAY_SOURCE_CHANGED')
        target=local_path(root,'data/p2/reports/day_audit');target.mkdir(parents=True,exist_ok=True)
        atomic_json(target/'report.json',report);atomic_json(target/'binding.json',{'source_fingerprint':binding})
        (target/'index.html').write_text(markup,encoding='utf-8')
    return {k:report[k] for k in ('date','coverage','max_tick_gap_seconds','same_millisecond_pairs','signal_outcomes')}|{'scenarios':[{k:x[k] for k in ('label','realized_pnl','floating_pnl','max_drawdown','peak_legs')} for x in report['scenarios']]}


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--date',required=True,type=date.fromisoformat)
    parser.add_argument('--collect',action='store_true');parser.add_argument('--terminal-path',default=r'C:\Program Files\MetaTrader 5\terminal64.exe')
    args=parser.parse_args()
    print(json.dumps(run(Path.cwd(),args.date,args.collect,args.terminal_path),indent=2))

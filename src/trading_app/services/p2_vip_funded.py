"""Saved-data funded VIP comparison; safe alongside demo, never connects or trades."""
import argparse
from datetime import datetime, UTC, timedelta
from html import escape
import hashlib
import json
from pathlib import Path
import numpy as np
from trading_app.p2.config import load_retention_days
from trading_app.p2.shadow.inputs import fingerprint
from trading_app.p2.shadow.vip_opportunities import opportunity
from trading_app.p2.shadow.vip_funded import replay, RULES
from trading_app.p2.storage.journal import atomic_json
from trading_app.services.p2_day_audit import snapshot
from trading_app.services.p2_demo_run import draft
from trading_app.services.p2_vip_study import select, load_quotes


def prepare(signals,ticks,settings,facts,delay):
    times=np.ascontiguousarray(ticks['time_msc'],dtype=np.float64)
    paths={}
    for name,capped in [('cap',True),('original',False)]:
        paths[name]=[opportunity(s,n,ticks,settings,facts,delay=delay,capped=capped,times=times) for n,s in enumerate(signals,1)]
        for signal,op in zip(signals,paths[name]):
            expiry=signal['parsed'].get('expires_at')
            if expiry and datetime.fromisoformat(expiry).timestamp()*1000<=op['arrival_ms']:
                op.update(status='REJECTED',reason='PROVIDER_EXPIRED',legs=[])
            for leg in op['legs']:leg['unit']=float(facts['contract_size'])*float(settings.lots_per_allocation)
    return paths


def compact(result):
    return {k:v for k,v in result.items() if k not in {'events','pairs'}}


def render(report):
    def table(headers,rows):
        return '<div class="scroll"><table><tr>'+''.join('<th>'+escape(str(h))+'</th>' for h in headers)+'</tr>'+''.join('<tr>'+''.join('<td>'+escape(str(v))+'</td>' for v in row)+'</tr>' for row in rows)+'</table></div>'
    out=['<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>VIP funded comparison</title><style>body{font:16px system-ui;margin:28px;background:#f5f7fa;color:#152536;max-width:1450px}.scroll{overflow:auto}table{border-collapse:collapse;background:white}th,td{padding:9px;border-bottom:1px solid #ddd;text-align:left}.note{background:#fff0cb;padding:16px}h2{margin-top:32px}</style><h1>VIP funded comparison: $100 / $400 / $500</h1>',
      '<p class="note">Conditional historical replay, NOT actual account returns or a minimum-deposit recommendation. No orders, settings changes or demo restart.</p>',
      '<p>'+str(report['signals'])+' recognized signals; '+escape(report['from_utc'])+' through '+escape(report['until_utc'])+'. Fixed 0.01 + 0.01 lots; $50 pair risk and $100 cumulative loss budget at EVERY balance.</p>',
      '<p>TP1-only means both allocations close at TP1. Original-stop policies skip unaffordable stops; minimum 0.01 lot prevents further downsizing. Cap policy switches on/off with CURRENT equity below/above $500.</p>']
    primary=report['results'].get('primary',[])
    if primary:
        switched=sum(r['replacements'] for r in primary)
        out.append('<p class="note">Primary scenario replacements: '+str(switched)+'. A larger balance does not increase the signed $100 cumulative loss budget. Profits do not replenish gross loss allowance. This report does not reproduce the capital-unconstrained +$390.06 result.</p>')
    for section,cases in report['results'].items():
        out.append('<h2>'+escape(section)+'</h2>')
        out.append(table(['Balance','Delay s','Rule','Pairs','Win','Loss','Net $','Final equity $','Min equity $','Drawdown $','Gross loss used $','Switches','Funding qualification'],
          [[r['starting_balance'],r['delay'],r['rule'],r['entered_pairs'],r['profitable_pairs'],r['losing_pairs'],r['realized_net'],r['final_equity'],r['minimum_equity'],r['max_drawdown'],r['gross_loss_used'],r['replacements'],r['fundability']] for r in cases]))
        out.append('<details><summary>Rejections and qualification details</summary><pre>'+escape(json.dumps(cases,indent=2))+'</pre></details>')
    out.append('<h2>Wide-stop signal supplied by owner</h2><pre>'+escape(json.dumps(report['wide_example'],indent=2))+'</pre>')
    out.append('<h2>Limits</h2><ul>'+''.join('<li>'+escape(x)+'</li>' for x in report['limits'])+'</ul>')
    return ''.join(out)


def build(root):
    history=json.loads((root/'data/p2/reports/vip_history.json').read_text())
    start=datetime.fromisoformat(history['from_utc']);end=datetime.fromisoformat(history['until_utc'])
    cutoff=datetime.now(UTC)-timedelta(days=load_retention_days(root))
    def cohort():
        rows,_=snapshot(root/'data/p2/raw/journal.jsonl')
        expired={r['key'] for r in rows.values() if datetime.fromisoformat(r['observation']['observed_at'])<cutoff}
        return select({k:r for k,r in rows.items() if r['key'] not in expired},start,end)
    signals,counts,messages=cohort();binding=fingerprint(signals)
    if not 1<=len(signals)<=2000:raise ValueError('P2_FUNDED_COHORT_BOUND')
    settings=draft(root)
    meta=json.loads((root/'data/p2/market/vip_recent/metadata.json').read_text())
    archive=json.loads((root/'data/p2/market/independent_v1/manifest.json').read_text())
    recent=[s for s in signals if datetime.fromisoformat(s['published_at'])>=datetime.fromisoformat(archive['requested_until_utc_exclusive'])]
    if meta['settings_digest']!=settings.digest or meta['signal_revision_order']!=[s['source_revision'] for s in recent]:
        raise ValueError('P2_FUNDED_INPUT_CHANGED')
    if len(meta['margin_per_leg'])!=len(recent) or not recent:raise ValueError('P2_FUNDED_MARGIN_MISSING')
    ratios=[float(m)/float(s['parsed']['entry_low']) for m,s in zip(meta['margin_per_leg'],recent)]
    if not all(np.isfinite(r) and r>0 for r in ratios):raise ValueError('P2_FUNDED_MARGIN_INVALID')
    facts=dict(meta['spec'],broker='Exness',server=settings.expected_server,symbol=settings.broker_symbol,
               currency='USD',demo=True,hedging=True,connected=True,trade_allowed=True)
    if float(settings.lots_per_allocation)!=.01 or float(facts['volume_min'])!=.01:
        raise ValueError('P2_FUNDED_FIXED_MIN_LOT_CHANGED')
    ticks=load_quotes(root,start,end)
    if not len(ticks) or not np.isfinite(ticks['ask']).all():raise ValueError('P2_FUNDED_BAD_QUOTES')
    report=dict(generated_at=datetime.now(UTC).isoformat(),from_utc=start.isoformat(),until_utc=end.isoformat(),
        signals=len(signals),messages=messages,ticks=len(ticks),parse_counts=counts,
        protocol_sha256=hashlib.sha256((root/'docs/p2_vip_funded_protocol.md').read_bytes()).hexdigest(),
        source_cohort_fingerprint=binding, recent_quotes_sha256=hashlib.sha256((root/'data/p2/market/vip_recent/ticks.npz').read_bytes()).hexdigest(),
        margin_ratio=max(ratios),results={'primary':[],'extra_cost_1':[],'margin_times_5':[]},
        orders_sent=0,training_fits=0,execution_changed=False)
    for delay in (10,60,120):
        paths=prepare(signals,ticks,settings,facts,delay)
        for balance in (100,400,500):
            for rule in RULES:
                experiments=[('primary',1.,0.)]
                if delay==10:experiments += [('extra_cost_1',1.,1.),('margin_times_5',5.,0.)]
                for section,margin,cost in experiments:
                    result=replay(paths,ticks,settings,starting_balance=balance,rule=rule,
                        margin_ratio=max(ratios),margin_multiplier=margin,extra_cost_per_pair=cost)
                    report['results'][section].append(compact(result)|{'delay':delay})
        print(json.dumps({'delay_completed':delay,'cases':sum(len(v) for v in report['results'].values())}),flush=True)
    matches=[s for s in signals if s['parsed']['side']=='SELL' and float(s['parsed']['entry_low'])==4257 and float(s['parsed']['stop_loss'])==4370]
    report['wide_example']=dict(entry=4257,provider_sl=4370,tp1=4253,tp2=4240,
        theoretical_loss_per_001_before_costs=113,theoretical_pair_loss_before_costs=226,
        original_sl_decision='REJECT_ORIGINAL_SL_UNAFFORDABLE_MIN_LOT_AT_ALL_THREE_BALANCES',
        matched_in_frozen_cohort=len(matches),quote_path_evaluated=bool(matches),
        note='Fixed three-month cohort only; no claim about a newer signal path if outside this saved window.')
    report['limits']=[
        'Fresh hypothetical accounts. No real-account ledger reset; present balance and prior losses can make real eligibility different.',
        'Loss budget stays $100 cumulative at all starting balances; profits do not restore gross loss budget. No daily reset.',
        'Margin uses saved current broker estimates scaled by entry price, with a separate 5x stress. Historical HMR/stop-out levels and actual rejects are unknown.',
        'Margin/equity breach invalidates fundability; natural SL/TP path is retained for diagnosis, not invented liquidation fills.',
        'Both legs assumed filled together. Existing source publication/edit snapshots and assumed delays cannot establish original live delivery chronology.',
        '0.10 adverse entry/exit slippage; baseline commission/swap zero scenario, separate extra-$1/pair stress. Risk buffer is a reserve, not a deducted charge.',
        'Holding gaps >60 seconds and conflicting exit-millisecond quotes retain uncertainty flags. Saved broker rules may differ from historical rules.',
        'TP1-only changes exits, not initial risk. Original SL sizing cannot fall below the recorded minimum 0.01 lot; DOUBLE LOTSIZE is ignored.',
        'Research code alone: no ML, native close/replacement functionality, deposits, policy promotion or demo restart.'
    ]
    if fingerprint(cohort()[0])!=binding:raise ValueError('P2_FUNDED_COHORT_CHANGED_RETRY')
    directory=root/'data/p2/reports/vip_funded';directory.mkdir(parents=True,exist_ok=True)
    atomic_json(directory/'summary.json',report);(directory/'index.html').write_text(render(report),encoding='utf-8')
    print(json.dumps({'status':'COMPLETE','cases':sum(len(v) for v in report['results'].values()),'orders_sent':0}),flush=True)
    return report


def main():
    argparse.ArgumentParser(description=__doc__).parse_args();build(Path.cwd())

if __name__=='__main__':
    try:main()
    except Exception as error:
        from trading_app.p2.storage.diagnostics import record_error
        from trading_app.services.p2_demo_shadow import safe_code
        record_error(Path.cwd()/'data/p2/logs','vip_funded',error)
        print(safe_code(error)+': funded report incomplete; inspect local diagnostics')
        raise SystemExit(2)

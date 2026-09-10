"""Offline PNG charts and escaped HTML; no remote resources or message bodies."""

from datetime import timedelta, timezone
from html import escape
import os

from trading_app.p2.shadow.inputs import timestamp


def chart(case,path):
    try:
        import matplotlib
        matplotlib.use('Agg')
        import matplotlib.pyplot as plt
    except ImportError:
        raise ValueError('P2_REPORT_DEPENDENCY_MISSING') from None
    points=case['points']; xs=[]; bids=[]; asks=[]; prior=None
    for minute,bid,ask in points:
        if prior is not None and minute-prior>10/60:
            xs.append(float('nan'));bids.append(float('nan'));asks.append(float('nan'))
        xs.append(minute);bids.append(bid);asks.append(ask);prior=minute
    fig,ax=plt.subplots(figsize=(12,4.8),layout='constrained')
    try:
        ax.plot(xs,bids,color='#2864a4',lw=.65,label='Broker bid')
        ax.plot(xs,asks,color='#82aed0',lw=.45,label='Broker ask')
        ax.axhline(float(case['initial_sl']),color='#bd4b48',ls=':',label='Initial SL')
        ax.axhline(float(case['entry_low']),color='#78619a',ls=':',label='Provider entry')
        for target,price in case['targets'].items():
            ax.axhline(float(price),color='#24834f',ls='--',lw=.8,label='TP'+target)
        simulated=[e for e in case['events'] if e['kind'].startswith('SIM_')]
        entries=[e for e in simulated if e['kind']=='SIM_ENTRY']
        exits=[e for e in simulated if e.get('allocation')]
        stop_changes=[e for e in simulated if e['kind']=='SIM_SL_CHANGE']
        final_exit=max((e['seconds_after_publication']/60 for e in exits),default=None)
        end=(timestamp(case['window_end'])-timestamp(case['published_at'])).total_seconds()/60
        closed=case['replay_status']=='CLOSED'
        if entries:
            stop_x=[entries[0]['seconds_after_publication']/60]+[e['seconds_after_publication']/60 for e in stop_changes]+[final_exit if closed else end]
            stop_y=[float(case['initial_sl'])]+[float(e['price']) for e in stop_changes]
            ax.step(stop_x,stop_y+[stop_y[-1]],where='post',color='#e09225',lw=1.8,label='Active scenario SL')
        for kind,marker,color in [('SIM_ENTRY','o','#684391'),('SIM_TP1','^','#258348'),
                                  ('SIM_TP2','*','#075930'),('SIM_STOP','x','#c12b2b'),('SIM_PROVIDER_CLOSE','s','#885d25')]:
            events=[e for e in simulated if e['kind']==kind]
            if events:
                ax.scatter([e['seconds_after_publication']/60 for e in events],[float(e['price']) for e in events],
                           marker=marker,c=color,s=35,zorder=5,label=kind.removeprefix('SIM_'))
        if closed and final_exit is not None:
            ax.axvspan(final_exit,end,color='#e8ecef',alpha=.5,label='After all allocations closed')
        ax.axvline(0,color='#666666',lw=.7,ls='--');ax.grid(alpha=.15)
        ax.set_xlim(min(-5,xs[0]) if xs else -5,end)
        ax.set_xlabel('Minutes after publication');ax.set_ylabel('XAUUSD price')
        ax.set_title(f"Case {case['case']} | {case['side']} | {case['outcome']}\nPublished {case['published_at']} | gaps >10s broken; 5s extrema for display",fontsize=10)
        ax.legend(loc='upper center',bbox_to_anchor=(.5,-.15),ncol=5,fontsize=7,frameon=False)
        temporary=path.with_name(path.name+'.tmp')
        fig.savefig(temporary,format='png',dpi=130)
        os.replace(temporary,path)
    finally:
        plt.close(fig)


def html_report(report):
    esc=lambda value:escape('unknown' if value is None else str(value))
    content=['<!doctype html><html lang="en"><meta charset="utf-8">',
        '<meta name="viewport" content="width=device-width,initial-scale=1">',
        '<title>P2 signal chronology</title><style>body{font:16px system-ui;margin:32px auto;max-width:1250px;padding:0 20px;color:#182b3a}table{border-collapse:collapse;width:100%;font-size:13px}td,th{padding:8px;text-align:left;border-bottom:1px solid #dce4eb}section{margin:36px 0;border-top:2px solid #dce4eb}img{width:100%;height:auto}code{overflow-wrap:anywhere}.note{background:#eef3f7;padding:16px}h2{font-size:23px}</style>',
        '<h1>P2 signal chronology</h1>',
        '<p class="note">Conditional historical reconstruction, not actual trades. Fees may be unknown. '
        'Later target touches do not change allocations already closed. Gray chart regions begin after final exit. '
        'This report is a snapshot; use the check command before relying on a saved copy.</p>',
        '<p>Run: <code>'+esc(report['run_id'])+'</code><br>Generated UTC: '+esc(report['generated_at'])+'</p>',
        '<p>Scenario: <code>'+esc(report['scenario'])+'</code></p>']
    for case in report['cases']:
        dhaka=timestamp(case['published_at']).astimezone(timezone(timedelta(hours=6)))
        content.extend([f"<section id='case-{case['case']}'><h2>Case {case['case']} — {esc(case['side'])}: {esc(case['outcome'])}</h2>",
            '<p>Publication: '+esc(case['published_at'])+' UTC / '+esc(dhaka.isoformat())+' Dhaka<br>',
            'Actual local receipt: '+esc(case['received_at'])+' · '+esc(case['capture_mode'])+'<br>',
            'Replay reason: '+esc(case['replay_reason'])+'<br>',
            'Gross price units: '+esc(case['gross_price_units'])+' · Net price units: '+esc(case['net_price_units'])+' · Account USD: unknown</p>',
            '<p>Coverage issues (full window): '+esc(case['coverage']['issues'])+'. Maximum observed quote gap: '+esc(case['coverage']['max_observed_gap_seconds'])+' seconds. Historical completeness is unverified.</p>',
            f"<img src='case_{case['case']:02d}.png' alt='Case {case['case']} broker prices and scenario exits'>",
            '<table><tr><th>Event</th><th>Allocation</th><th>Source/scenario time UTC</th><th>Seconds after publication</th><th>Actual receipt UTC</th><th>Price</th></tr>'])
        for event in case['events']:
            content.append('<tr>'+''.join('<td>'+esc(v)+'</td>' for v in
                (event['kind'],event.get('allocation','—'),event['at'],event['seconds_after_publication'],event.get('received_at','Not an actual fill receipt'),event.get('price','—')))+'</tr>')
        content.append('</table>')
        for event in case['later_target_touches']:
            content.append('<p>Later raw archive TP'+esc(event['target'])+' touch at '+esc(event['at'])+' — NOT credited as an exit; allocation already closed.</p>')
        if case['alternatives']:
            content.append('<p>Uncertain path alternatives: '+esc(case['alternatives'])+'</p>')
        content.append('</section>')
    content.append('<p>No orders or ML. Reports follow source invalidation when project commands run; already opened or externally copied files cannot be recalled.</p></html>')
    return '\n'.join(content)

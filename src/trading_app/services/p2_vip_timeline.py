"""Full saved-data VIP chronology and joint policy report; no broker connection."""
import argparse
from collections import Counter, defaultdict
from datetime import datetime, UTC, timedelta
from html import escape
import hashlib
import json
from pathlib import Path
import numpy as np
from trading_app.p2.config import load_retention_days
from trading_app.p2.shadow.vip_opportunities import portfolio, classify
from trading_app.p2.shadow.vip_timeline import updates_for, managed_path, chronology
from trading_app.p2.shadow.tp_exit import both_at_tp1, reactive
from trading_app.p2.storage.journal import WriterLock, atomic_json
from trading_app.services.p2_day_audit import snapshot
from trading_app.services.p2_demo_run import draft
from trading_app.services.p2_vip_study import select, load_quotes
from trading_app.services.p2_vip_funded import prepare


def compact(result, opportunities=()):
    out={k:v for k,v in result.items() if k not in ('pairs','decisions')}
    months=defaultdict(lambda:dict(pairs=0,net=0.))
    for pair in result['pairs']:
        if pair['legs'] and all(l['pnl'] is not None for l in pair['legs']):
            month=pair['published_at'][:7];months[month]['pairs']+=1
            months[month]['net']+=sum(l['pnl'] for l in pair['legs'])
    out['signal_months']={k:dict(pairs=v['pairs'],net=round(v['net'],4)) for k,v in sorted(months.items())}
    out['net_extra_1_per_closed_pair']=round(result['net']-result['closed_pairs'],4)
    out['uncertain_entered_pairs']=sum(bool(p['legs']) and p['coverage_uncertain'] for p in result['pairs'])
    # A later replacement cannot cure an earlier unknowable management action.
    # Conversely, a policy exit before that action makes the missing quote irrelevant.
    byid={o['signal']:o for o in opportunities};unknown=set()
    for pair in result['pairs']:
        for audit in byid.get(pair['signal'],{}).get('management_audit',[]):
            if audit['status'] not in ('UNKNOWN_QUOTE','PENDING_MANAGEMENT_NOT_MODELLED'):continue
            for leg in pair['legs']:
                if audit.get('allocation',leg['allocation'])==leg['allocation'] and (leg['exit_ms'] is None or leg['exit_ms']>=audit['requested_ms']):
                    unknown.add(pair['signal'])
    out['unknown_management_pairs']=len(unknown)
    out['result_status']='INCOMPLETE_DO_NOT_RANK' if unknown or result['unresolved_pairs'] else 'RESOLVED_CONDITIONAL'
    return out


def details(signals, original, managed, rows, ticks):
    revision_rows={r['revision']:r for r in rows.values()};out=[]
    for s,o,m in zip(signals,original,managed):
        obs=revision_rows[s['source_revision']]['observation'];links=chronology(o,original)
        record=dict(signal=o['signal'],published_at=s['published_at'],available_at=s['available_at'],
                    observed_at=obs['observed_at'],capture_mode=obs['capture_mode'],
                    historical_original_receipt_known=False,side=o['side'],entry_kind=o['entry_kind'],
                    source_entry=[s['parsed']['entry_low'],s['parsed']['entry_high']],
                    provider_sl=s['parsed']['stop_loss'],targets=s['parsed']['targets'],
                    original=o,managed=m,**links)
        record['path']=[]
        if o['legs']:
            ends=[l['exit_index'] if l['exit_index'] is not None else len(ticks)-1 for l in o['legs']+m['legs']]
            a=max(0,o['fill_index']-1);b=max(ends)
            # Decimation is display-only. Barrier calculations above use every tick.
            indexes=np.unique(np.r_[np.linspace(a,b,min(400,b-a+1),dtype=int),ends])
            record['path']=[[float(ticks[i]['time_msc']),float(ticks[i]['bid']),float(ticks[i]['ask'])] for i in indexes]
        out.append(record)
    return out


def audit_claims(events,ops,delay):
    counts=Counter();byid={o['signal']:o for o in ops}
    for e in events:
        if e['status']!='LINKED':continue
        for action,value in e['operations']:
            if action!='TP_CLAIM' or int(value) not in (1,2):continue
            op=byid[e['signal']]
            if not op['legs']:counts['SIGNAL_NOT_FILLED_BY_ENTRY_RULE']+=1;continue
            leg=op['legs'][int(value)-1];at=e['source_ms']+delay*1000
            if leg['outcome']=='TP' and leg['exit_ms']<=at:counts['QUOTE_TP_BEFORE_CLAIM_AVAILABILITY']+=1
            elif leg['outcome']=='TP':counts['QUOTE_TP_ONLY_LATER']+=1
            elif leg['outcome']=='SL' and leg['exit_ms']<=at:counts['OUR_LEG_STOPPED_BEFORE_CLAIM']+=1
            else:counts['NO_MATCHING_TP_IN_SIMULATED_PATH']+=1
    return dict(counts)


def render(report):
    # Only JSON produced by us enters script; escape HTML end-tags explicitly.
    payload=json.dumps(report,ensure_ascii=True).replace('<','\\u003c').replace('>','\\u003e').replace('&','\\u0026')
    return '''<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>VIP complete chronology</title><style>
body{font:15px system-ui;margin:25px;background:#f4f6fa;color:#152536}h1,h2{color:#163f65}.note{background:#fff0c8;padding:15px;border-radius:8px}.scroll{overflow:auto;max-height:620px}table{border-collapse:collapse;background:white;width:100%}td,th{padding:8px;border-bottom:1px solid #dce3eb;text-align:left;white-space:nowrap}th{position:sticky;top:0;background:#e3edf7}button,select,input{font:inherit;padding:7px;margin:5px}pre{white-space:pre-wrap}canvas{background:white;width:100%;height:320px}a{color:#175eab}.grid{display:grid;grid-template-columns:1fr 1fr;gap:20px}details{margin:12px 0} .small{font-size:13px}
</style><h1>VIP: signal-by-signal chronology and combined policies</h1>
<p class="note">Historical simulations, not actual trades or a funded account return. All recognized signals considered. No orders, ML training or controller changes. An eventual TP2 counts only while that allocation remains open under the chosen policy.</p>
<p id="scope"></p><div class="note" id="finding"></div><h2>1. Joint results</h2><p>all = independent overlapping pairs; hold = one pair until exit; opposite = replace on a qualified opposite market signal; opposite_if_losing = replace only while remaining open allocations have negative floating P&amp;L. LIMIT does not reverse active positions.</p>
<p>original = provider stop; cap = fixed below-$500 cap diagnostic. linked_updates applies supported explicitly linked SL/close updates. both_tp1 sets both targets in advance; reactive_tp1_1s closes the runner at the first available quote after TP1 + 1 second, unless its server stop/target executes first.</p>
<label>Assumed source-to-arrival delay <select id="delay"></select></label><div class="scroll" id="results"></div>
<h2>2. Policy decisions and P&amp;L for every signal (10s arrival)</h2>
<select id="policy"></select><p id="policyinfo"></p><canvas id="equity" width="1300" height="320"></canvas><p class="small">Cumulative realized simulated P&amp;L by exit time, starting at $0; this is not account equity. Exact within-trade drawdown is in the table above.</p>
<input id="filter" placeholder="Filter date, side, reason or #"><div id="rows" class="scroll"></div>
<h2>3. Inspect one signal</h2><select id="signal"></select><div id="info"></div><canvas id="path" width="1300" height="320"></canvas>
<p class="small">Sampled broker quote plot (up to 400 points plus exits); the calculation uses all ticks. Dashed levels = entry, original SL, TP1, TP2. Green markers = independent original exits; orange = selected policy exits. Dates below are UTC and Bangladesh UTC+6.</p><div id="legs"></div><details><summary>Full record, overlapping signal numbers and linked management actions</summary><pre id="detail"></pre></details>
<h2>4. Coverage, provider claims and holding time</h2><pre id="diagnostics"></pre>
<h2>5. Assumptions and unresolved limitations</h2><ul id="limits"></ul>
<script>const R='''+payload+''';
const el=id=>document.getElementById(id),esc=v=>String(v??'—').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const money=v=>v==null?'—':Number(v).toFixed(2),stamp=ms=>ms==null?'—':new Date(ms).toISOString().replace('T',' ').replace('Z',' UTC');
const local=ms=>ms==null?'—':new Date(ms+21600000).toISOString().replace('T',' ').replace('Z',' UTC+6');
function table(head,rows){return '<table><thead><tr>'+head.map(x=>'<th>'+esc(x)+'</th>').join('')+'</tr></thead><tbody>'+rows.map(r=>'<tr>'+r.map(x=>'<td>'+esc(x)+'</td>').join('')+'</tr>').join('')+'</tbody></table>'}
el('scope').textContent=`${R.signals} signals; ${R.messages} messages; ${R.ticks.toLocaleString()} quotes. UTC ${R.from_utc} through ${R.until_utc}. ${R.comparisons} joint comparisons.`;
const candidate=R.delays['10']['original/fixed/split/opposite_if_losing'],hold=R.delays['10']['original/fixed/split/hold'];
el('finding').textContent=`At 10s, original SL + split TP1/TP2 + losing-only opposite replacement: $${money(candidate.net)}, ${candidate.profitable_pairs} winning / ${candidate.losing_pairs} losing pairs, versus $${money(hold.net)} for one-pair HOLD. Highest resolved total at 10s; the leading policy changes at other delays. ${R.diagnostics.tp2_after_later_opposite} independent TP2 winners finish after a later opposite signal; ${R.diagnostics.tp2_after_24h} take over 24 hours. Supported source management changes ${R.diagnostics.management_changed_pairs} paths. INCOMPLETE rows must not be ranked. These capital-unconstrained results are not a $100 account forecast or a live policy change.`;
for(const d of Object.keys(R.delays))el('delay').add(new Option(d+' seconds',d));
for(const p of Object.keys(R.cases))el('policy').add(new Option(p,p));
el('policy').value='original/fixed/split/hold';
for(const s of R.details)el('signal').add(new Option('#'+s.signal+' '+s.published_at.slice(0,16)+' '+s.side,s.signal));
function results(){el('results').innerHTML=table(['Stop / management / exit / overlap','Validity','Entered','W','L','Gains $','Losses $','Closed net $','Drawdown $','Switches','Unresolved','Uncertain','Net extra $1/pair'],Object.entries(R.delays[el('delay').value]).map(([n,r])=>[n,r.result_status,r.entered_pairs,r.profitable_pairs,r.losing_pairs,money(r.gross_profit),money(r.gross_loss),money(r.net),money(r.max_drawdown),r.replacements,r.unresolved_pairs,r.uncertain_entered_pairs,money(r.net_extra_1_per_closed_pair)]))}
function chart(id,series,levels=[],markers=[]){let c=el(id),g=c.getContext('2d');g.clearRect(0,0,c.width,c.height);let pts=series.flatMap(s=>s.points);if(!pts.length){g.fillText('No filled quote path',30,40);return}let xs=pts.map(p=>p[0]),ys=pts.map(p=>p[1]).concat(levels.map(l=>l.value));let xmin=Math.min(...xs),xmax=Math.max(...xs),ymin=Math.min(...ys),ymax=Math.max(...ys);let pad=Math.max(.5,(ymax-ymin)*.08);ymin-=pad;ymax+=pad;let X=x=>75+(x-xmin)/Math.max(1,xmax-xmin)*(c.width-180),Y=y=>c.height-40-(y-ymin)/(ymax-ymin)*(c.height-70);g.font='13px system-ui';for(let k=0;k<5;k++){let y=ymin+(ymax-ymin)*k/4;g.strokeStyle='#e5e9ef';g.beginPath();g.moveTo(75,Y(y));g.lineTo(c.width-100,Y(y));g.stroke();g.fillStyle='#334';g.fillText(y.toFixed(2),4,Y(y))}for(const l of levels){g.strokeStyle=l.color;g.setLineDash([5,5]);g.beginPath();g.moveTo(75,Y(l.value));g.lineTo(c.width-100,Y(l.value));g.stroke();g.fillStyle=l.color;g.fillText(l.name,c.width-98,Y(l.value))}g.setLineDash([]);series.forEach((s,i)=>{g.strokeStyle=s.color;g.beginPath();s.points.forEach((p,j)=>j?g.lineTo(X(p[0]),Y(p[1])):g.moveTo(X(p[0]),Y(p[1])));g.stroke();g.fillStyle=s.color;g.fillText(s.name,80+i*150,15)});for(const m of markers){g.fillStyle=m.color;g.beginPath();g.arc(X(m.x),Y(m.y),5,0,7);g.fill();g.fillText(m.name,X(m.x)+5,Y(m.y)-8)}g.fillStyle='#334';g.fillText(stamp(xmin),75,c.height-12);g.fillText(stamp(xmax),c.width-330,c.height-12)}
function selected(){return R.cases[el('policy').value]}
function listing(){let r=selected(),dec=new Map(r.decisions.map(d=>[d.signal,d])),pairs=new Map(r.pairs.map(p=>[p.signal,p]));let filter=el('filter').value.toLowerCase();let rows=R.details.map(s=>{let d=dec.get(s.signal),p=pairs.get(s.signal),legs=p?.legs||[],closed=legs.length&&legs.every(l=>l.pnl!=null);return [s.signal,s.published_at.slice(0,19),s.side,d?.decision,p?.pending_outcome||'',closed?money(legs.reduce((a,l)=>a+l.pnl,0)):'—',legs.map(l=>l.outcome).join(' / '),s.opposite.join(', '),s.original.reason||'',s.original.coverage_uncertain?'UNCERTAIN':'']}).filter(r=>r.join(' ').toLowerCase().includes(filter));el('rows').innerHTML=table(['#','Posted UTC','Side','Decision','Pending','Pair P&L $','Leg results','Later opposite #','Independent exclusion','Quote quality'],rows);el('policyinfo').textContent=JSON.stringify(R.delays['10'][el('policy').value].signal_months);let exits=r.pairs.flatMap(p=>p.legs).filter(l=>l.pnl!=null).sort((a,b)=>a.exit_ms-b.exit_ms),bal=0,points=exits.map(l=>[l.exit_ms,bal+=l.pnl]);if(points.length)points.unshift([Date.parse(R.from_utc),0]);chart('equity',[{name:'Realized P&L $',color:'#176ac0',points}]);inspect()}
function inspect(){let s=R.details.find(s=>s.signal==el('signal').value),o=s.original,p=selected().pairs.find(p=>p.signal===s.signal),legs=p?.legs||[];el('info').textContent=`#${s.signal}: ${s.side} ${s.entry_kind}; published ${s.published_at}; saved locally ${s.observed_at} (${s.capture_mode}). These are different clocks. Original path: ${o.reason||o.legs.map(l=>l.outcome).join(' / ')}. Later overlapping signals: ${s.overlapping.length}; opposite: ${s.opposite.length}.`;
let levels=o.legs.length?[{name:'entry',value:o.entry,color:'#555'},{name:'SL',value:o.sl,color:'#bb3344'},...o.legs.map((l,i)=>({name:'TP'+(i+1),value:l.tp,color:'#25884d'}))]:[];let markers=[...o.legs.filter(l=>l.exit_ms!=null).map(l=>({x:l.exit_ms,y:l.exit_price,name:'original '+l.allocation+' '+l.outcome,color:'#24834c'})),...legs.filter(l=>l.exit_ms!=null).map(l=>({x:l.exit_ms,y:l.exit_price,name:'policy '+l.allocation+' '+l.outcome,color:'#dc7918'}))];chart('path',[{name:'Bid',color:'#176ac0',points:s.path.map(p=>[p[0],p[1]])},{name:'Ask',color:'#909aa5',points:s.path.map(p=>[p[0],p[2]])}],levels,markers);
el('legs').innerHTML=table(['Path','Leg','Entry UTC','Exit UTC','Exit Bangladesh','Result','Minutes after signal','P&L $'],[['Original',o.legs],['Managed',s.managed.legs],['Selected policy',legs]].flatMap(([name,ls])=>ls.map(l=>[name,l.allocation,stamp(l.entry_ms),stamp(l.exit_ms),local(l.exit_ms),l.outcome,l.exit_ms==null?'—':((l.exit_ms-Date.parse(s.published_at))/60000).toFixed(2),money(l.pnl)])));el('detail').textContent=JSON.stringify({signal:s.signal,overlapping:s.overlapping,opposite:s.opposite,qualified_opposite:s.qualified_opposite,source_updates:s.managed.linked_source_updates,management:s.managed.management_audit,decision:selected().decisions.find(d=>d.signal===s.signal),original:o,selected:p},null,2)}
el('diagnostics').textContent=JSON.stringify(R.diagnostics,null,2);el('limits').innerHTML=R.limits.map(x=>'<li>'+esc(x)+'</li>').join('');el('delay').onchange=results;el('policy').onchange=listing;el('filter').oninput=listing;el('signal').onchange=inspect;results();listing();
</script>'''


def build(root):
    protocol_path=root/'docs/p2_vip_timeline_protocol.json';protocol=json.loads(protocol_path.read_text())
    if protocol['orders_enabled'] or protocol['training_enabled']:raise ValueError('P2_TIMELINE_RESEARCH_ONLY')
    history=json.loads((root/'data/p2/reports/vip_history.json').read_text())
    start=datetime.fromisoformat(history['from_utc']);end=datetime.fromisoformat(history['until_utc'])
    raw=root/'data/p2/raw/journal.jsonl';rows,binding=snapshot(raw)
    cutoff=datetime.now(UTC)-timedelta(days=load_retention_days(root))
    expired={r['key'] for r in rows.values() if datetime.fromisoformat(r['observation']['observed_at'])<cutoff}
    rows={k:r for k,r in rows.items() if r['key'] not in expired}
    signals,counts,messages=select(rows,start,end)
    if not 1<=len(signals)<=2000:raise ValueError('P2_TIMELINE_COHORT_BOUND')
    events,event_counts=updates_for(rows,signals,start,end)
    settings=draft(root);meta=json.loads((root/'data/p2/market/vip_recent/metadata.json').read_text())
    if meta['settings_digest']!=settings.digest:raise ValueError('P2_TIMELINE_SETTINGS_CHANGED')
    facts=dict(meta['spec'],broker='Exness',server=settings.expected_server,symbol=settings.broker_symbol,
               currency='USD',demo=True,hedging=True,connected=True,trade_allowed=True)
    ticks=load_quotes(root,start,end);times=np.ascontiguousarray(ticks['time_msc'],dtype=np.float64)
    unit=float(facts['contract_size'])*float(settings.lots_per_allocation);slip=float(settings.slippage_buffer)
    report=dict(generated_at=datetime.now(UTC).isoformat(),from_utc=start.isoformat(),until_utc=end.isoformat(),
                signals=len(signals),messages=messages,ticks=len(ticks),parse_counts=counts,delays={},cases={},details=[],
                source_fingerprint=binding,protocol_sha256=hashlib.sha256(protocol_path.read_bytes()).hexdigest(),
                comparisons=0,orders_sent=0,training_fits=0)
    for delay in protocol['entry_delays_seconds']:
        paths=prepare(signals,ticks,settings,facts,delay);report['delays'][str(delay)]={}
        for stop in protocol['stops']:
            fixed=paths[stop]
            managed=[managed_path(o,events,ticks,times,facts,delay,slip,unit) for o in fixed]
            for management,ops in [('fixed',fixed),('linked_updates',managed)]:
                for exit_rule in protocol['exits']:
                    alternatives=ops if exit_rule=='split' else [both_at_tp1(o) for o in ops] if exit_rule=='both_tp1' else [
                        reactive(o,dict(decision_ms=o['legs'][0]['exit_ms']) if o['legs'] and o['legs'][0]['outcome']=='TP' else None,
                                 ticks,times,rule='CLOSE_ALL_AT_TP1',reaction_seconds=1,unit=unit,slip=slip) for o in ops]
                    for overlap in protocol['overlap']:
                        name='/'.join((stop,management,exit_rule,overlap));r=portfolio(alternatives,ticks,overlap,unit=unit,slip=slip)
                        if len(r['decisions'])!=len(signals):raise ValueError('P2_TIMELINE_MISSING_DECISION')
                        report['delays'][str(delay)][name]=compact(r,alternatives);report['comparisons']+=1
                        if delay==10:report['cases'][name]=dict(decisions=r['decisions'],pairs=r['pairs'])
                print(json.dumps(dict(delay=delay,stop=stop,management=management,comparisons=report['comparisons'])),flush=True)
            if delay==10 and stop=='original':
                report['details']=details(signals,fixed,managed,rows,ticks)
                for record in report['details']:
                    record['managed']['linked_source_updates']=[e for e in events if e['signal']==record['signal']]
                filled=[o for o in fixed if o['legs']];winners=[o for o in filled if o['legs'][1]['outcome']=='TP']
                durations=[(o['legs'][1]['exit_ms']-o['fill_ms'])/60000 for o in winners]
                report['diagnostics']=dict(update_link_counts=event_counts,update_actions=dict(Counter(e['action'] for e in events)),
                    linked_operations=dict(Counter(a for e in events if e['status']=='LINKED' for a,_ in e['operations'])),
                    claim_comparison=audit_claims(events,fixed,delay),
                    original_independent_outcomes=dict(Counter(classify(o['legs']) for o in filled)),
                    managed_independent_outcomes=dict(Counter(classify(o['legs']) for o in managed if o['legs'])),
                    original_tp2_winners=len(winners),tp2_after_later_opposite=sum(chronology(o,fixed)['tp2_after_later_opposite'] for o in winners),
                    tp2_later_utc_date=sum(datetime.fromtimestamp(o['legs'][1]['exit_ms']/1000,UTC).date()>datetime.fromtimestamp(o['fill_ms']/1000,UTC).date() for o in winners),
                    tp2_after_1h=sum(x>60 for x in durations),tp2_after_4h=sum(x>240 for x in durations),tp2_after_24h=sum(x>1440 for x in durations),
                    tp2_minutes_median=float(np.median(durations)) if durations else None,tp2_minutes_max=max(durations,default=None),
                    management_statuses=dict(Counter(a['status'] for o in managed for a in o.get('management_audit',[]))),
                    management_changed_pairs=sum([(l['outcome'],l['exit_ms'],l['pnl']) for l in a['legs']]!=[(l['outcome'],l['exit_ms'],l['pnl']) for l in b['legs']] for a,b in zip(fixed,managed)),
                    entry_exclusions=dict(Counter(o['reason'] for o in fixed if o['reason'])))
    report['limits']=[
        'Every one of the recognized snapshots is classified. Unrecognized messages and missing historical versions can still contain instructions; this is not a complete reconstruction of the provider account.',
        'Publication, retained edit time and local backfill receipt are separate. Entry assumes source/edit + 10/60/120 seconds, not observed live latency. Nothing in this report can submit orders.',
        'No lifetime-loss depletion, balance, margin or stop-out gate: monetary totals are strategy opportunity comparisons, NOT results attainable by a $100/$400/$500 account.',
        'Two fixed 0.01-lot allocations. DOUBLE LOTSIZE and equity-based sizing tiers are not applied. Original provider stops or the explicitly labelled fixed-reference cap are used.',
        'Existing $2 entry-distance, spread, quote-age and geometry restrictions remain. LIMIT uses near endpoint, one-hour expiry and hypothetical simultaneous pair fill. Rejected signals remain in the decision table.',
        'Source management applies ONLY explicitly linked parsed updates. Unlinked prose, unsupported formats, missing parents, ambiguous edits and pending modifications are not guessed. TP claims do not become fills.',
        'Server exits precede simultaneous source arrivals/management. Opposite replacement uses the current quote and current remaining-leg floating P&L, never the later outcome; no delay for closing/reopening is modelled beyond signal arrival.',
        'Market trades have no forced daily deadline: the per-signal table shows exactly when a later TP2 was reached. Each policy stops counting a leg after its actual simulated exit.',
        'Saved bid/ask, 0.10 adverse slippage; base commission/swap zero is an assumption, not a verified bill. Extra $1/closed pair stress is shown. Current symbol stop/freeze constraints are historical assumptions; native rejection and partial fills are not simulated.',
        'Quote gaps over 60 seconds or ambiguous exit milliseconds flag uncertainty. Supported-management quote failures remain unresolved. Quality counts are conditional paths, not repaired history.',
        'INCOMPLETE_DO_NOT_RANK means a missing management quote or unresolved leg affects the simulated path; closed-only P&L and later blocked entries are not a fair strategy score. A later replacement cannot repair that unknown interval.',
        'Monthly attribution groups trades by signal publication; realized P&L chart uses exit time. The previously inspected period is descriptive, not an untouched test or proof of a best future policy.',
        'Detailed local files follow source-cache invalidation on privacy/retention maintenance. Close old browser tabs after deletion; a browser already displaying a report may retain its rendered copy.'
    ]
    # Private source-derived rows publish only under the existing recorder lock.
    # Never stop a controller or race its deletion/retention transactions.
    with WriterLock(root/'.secrets/p2/process.lock'):
        if snapshot(raw)[1]!=binding:raise ValueError('P2_TIMELINE_SOURCE_CHANGED_RETRY')
        directory=root/'data/p2/reports/vip_timeline';directory.mkdir(parents=True,exist_ok=True)
        atomic_json(directory/'binding.json',dict(source_fingerprint=binding))
        atomic_json(directory/'report.json',report)
        (directory/'index.html').write_text(render(report),encoding='utf-8')
    print(json.dumps(dict(status='COMPLETE',signals=len(signals),comparisons=report['comparisons'],orders_sent=0,training_fits=0)),flush=True)
    return report


def main():
    argparse.ArgumentParser(description=__doc__).parse_args();build(Path.cwd())


if __name__=='__main__':
    try:main()
    except Exception as error:
        from trading_app.p2.storage.diagnostics import record_error
        from trading_app.services.p2_demo_shadow import safe_code
        record_error(Path.cwd()/'data/p2/logs','vip_timeline',error)
        print(safe_code(error)+': chronology report incomplete; inspect local diagnostics')
        raise SystemExit(2)

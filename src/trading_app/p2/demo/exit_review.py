"""Descriptive daily review, never a trade gate or policy promotion."""
from collections import Counter, defaultdict
from datetime import timedelta, timezone
from decimal import Decimal
from html import escape
from trading_app.p2.shadow.inputs import timestamp


def cohort(r):
    # Each retained signal gets one bucket, including closed losses whose shadow
    # data is missing. This prevents silently hiding unfavorable unmatched trades.
    if r['matched']: return 'MATCHED_CLOSED_PAIR'
    if r['actual'] is not None: return 'ACTUAL_CLOSED_NO_COMPARISON'
    states=r['native_states']
    if not states: return 'NO_NATIVE_ATTEMPT'
    if len(states)==2 and all(s=='PENDING' for s in states): return 'PENDING_PAIR'
    if len(states)==2 and all(s in ('FILLED','CLOSED') for s in states) and 'FILLED' in states: return 'OPEN_PAIR'
    return 'PARTIAL_OR_OTHER_NATIVE_STATE'


def statistics(rows):
    paired=[r for r in rows if r['matched']]
    closed=[r for r in rows if r['actual'] is not None]
    def total(values):
        return str(sum((Decimal(v) for v in values),Decimal(0))) if values else None
    def outcomes(values):
        return dict(wins=sum(Decimal(v)>0 for v in values),losses=sum(Decimal(v)<0 for v in values),flat=sum(Decimal(v)==0 for v in values))
    diffs=[Decimal(r['shadow_gross_usd'])-Decimal(r['actual']['profit']) for r in paired]
    delta=total(diffs)
    reasons=Counter(reason for r in rows for reason in
        {l.get('reason','UNKNOWN') for l in r['legs'] if l['outcome']=='UNKNOWN'})
    return dict(signals=len(rows),cohorts=dict(Counter(cohort(r) for r in rows)),
        decisions=dict(Counter(r['decision'] for r in rows)),unknown_reasons=dict(reasons),
        actual_closed_pairs=len(closed),matched_pairs=len(paired),
        comparison_coverage_pct=round(100*len(paired)/len(closed),2) if closed else None,
        all_closed_actual_net_usd=total([r['actual']['net'] for r in closed]),
        all_closed_actual_net_outcomes=outcomes([r['actual']['net'] for r in closed]),
        unmatched_closed_actual_net_usd=total([r['actual']['net'] for r in closed if not r['matched']]),
        matched_actual_gross_usd=total([r['actual']['profit'] for r in paired]),
        matched_shadow_gross_usd=total([r['shadow_gross_usd'] for r in paired]),
        gross_difference_usd=delta,tp1_improved_pairs=sum(d>0 for d in diffs),
        tp1_worse_pairs=sum(d<0 for d in diffs),tied_pairs=sum(d==0 for d in diffs),
        observed_gross_leader='NO_MATCHED_RESULTS' if delta is None else 'TP1_ONLY_SIMULATION' if Decimal(delta)>0
            else 'ACTUAL_TP1_TP2' if Decimal(delta)<0 else 'TIED')


def review(rows):
    days=defaultdict(list)
    for r in rows:
        # An overnight outcome belongs to the signal receipt date, explicitly
        # distinct from a broker cash-book date or a claimed full day of uptime.
        days[timestamp(r['observed_at']).astimezone(timezone(timedelta(hours=6))).date().isoformat()].append(r)
    return dict(timezone='Asia/Dhaka',day_basis='SIGNAL_LOCAL_RECEIPT_DATE',total=statistics(rows),
        days=[dict(day=d,**statistics(items)) for d,items in sorted(days.items())],
        interpretation='DESCRIPTIVE_MATCHED_GROSS_NOT_A_STRATEGY_PROMOTION',
        settings_changed=False,additional_acceptance_gate=False)


def controller_health(controller, now):
    if not controller: return dict(state='NOT_RECORDED',heartbeat_age_seconds=None,monitor_verified=False)
    try: age=(now-timestamp(controller['heartbeat_at'])).total_seconds()
    except (KeyError,ValueError,TypeError):
        return dict(state='INVALID_HEARTBEAT',heartbeat_age_seconds=None,monitor_verified=False)
    state=controller.get('state','UNKNOWN')
    if age < -5: state='CLOCK_REGRESSION'
    elif age > 60: state='STALE_STATUS'
    return dict(state=state,heartbeat_age_seconds=round(age,1),
        monitor_verified=bool(0<=age<=60 and state in ('CONNECTED_IDLE','RECORDING') and controller.get('exit_comparison_state')=='MONITORING'),
        comparison_state=controller.get('exit_comparison_state','NOT_RECORDED'))


def render_review(report):
    def esc(v): return escape(str(v))
    def money(v): return 'Unavailable' if v is None else f'{Decimal(v):,.2f}'
    value=report.get('review') or review(report['rows']);total=value['total'];health=report.get('controller_health',{})
    html=[]
    for d in value['days']:
        w=d['all_closed_actual_net_outcomes']
        vals=(d['day'],d['signals'],d['actual_closed_pairs'],f"{w['wins']} / {w['losses']} / {w['flat']}",
            money(d['all_closed_actual_net_usd']),d['matched_pairs'],d['comparison_coverage_pct'],
            money(d['matched_actual_gross_usd']),money(d['matched_shadow_gross_usd']),
            money(d['gross_difference_usd']),d['observed_gross_leader'])
        html.append('<tr>'+''.join('<td>'+esc(v)+'</td>' for v in vals)+'</tr>')
    headings=('Receipt date Bangladesh','Signals','Closed pairs','Actual net W / L / flat','All closed actual net $',
        'Matched pairs','Closed-pair coverage %','Matched actual gross $','Matched TP1-only gross $','Difference $','Observed gross leader')
    return ('<section><h2>Automatic daily review</h2><p>Saved controller: '+esc(health.get('state','NOT_RECORDED'))+
        '; heartbeat age seconds: '+esc(health.get('heartbeat_age_seconds'))+
        '; comparison monitoring verified from fresh status: '+esc(health.get('monitor_verified',False))+
        '.</p><p>All retained complete closed pairs: '+esc(total['actual_closed_pairs'])+
        '; actual net $'+esc(money(total['all_closed_actual_net_usd']))+'. Matched pairs: '+esc(total['matched_pairs'])+
        '. Unmatched closed-pair actual net $'+esc(money(total['unmatched_closed_actual_net_usd']))+
        '.</p><p>Observed matched gross leader: '+esc(total['observed_gross_leader'])+
        '. TP1-only better / worse / tied pairs: '+esc(f"{total['tp1_improved_pairs']} / {total['tp1_worse_pairs']} / {total['tied_pairs']}")+
        '.</p><p>This describes the sample, not a validated strategy winner. No matched data means no conclusion; '
        'missing evidence is not zero profit. No settings or acceptance gates change.</p><p>Signal accounting: '+esc(total['cohorts'])+
        '</p><p>Unscorable reasons (signals): '+esc(total['unknown_reasons'])+'</p><p>Saved decisions: '+esc(total['decisions'])+
        '</p><div style="overflow:auto"><table><tr>'+''.join('<th>'+esc(v)+'</th>' for v in headings)+'</tr>'+''.join(html)+
        '</table></div><p>Dates use signal receipt in Bangladesh, including overnight outcomes; this is not a daily broker cash statement. '
        'Counts cover retained live signals, not unseen posts or full-day uptime. Expiry/deletion can reduce totals. '
        'Existing operational acceptance criteria remain unchanged.</p></section>')

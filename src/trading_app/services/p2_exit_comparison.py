"""Read-only prospective TP1 comparison page from retained demo evidence."""
import argparse
from datetime import UTC, datetime
from decimal import Decimal
from html import escape
import json
from pathlib import Path

from trading_app.p2.config import local_path, load_retention_days
from trading_app.p2.demo.exit_comparison import START, PROVIDER, VERSION
from trading_app.p2.demo.signal_audit import realized
from trading_app.p2.demo.exit_review import review, controller_health, render_review
from trading_app.p2.shadow.inputs import fingerprint, timestamp
from trading_app.p2.storage.journal import WriterLock, atomic_json, replace_with_retry
from trading_app.services.p2_day_audit import snapshot


def summarize(rows, native, now, retention_days):
    items = []
    for row in sorted(rows.values(), key=lambda r: r['observation']['observed_at']):
        obs = row['observation']; parsed = row.get('signal_parse', {})
        if (row['provider_id'] != PROVIDER or obs['capture_mode'] != 'LIVE_CAPTURE' or obs['kind'] != 'NEW' or
                timestamp(obs['observed_at']) < timestamp(START) or
                not 0 <= (now-timestamp(obs['observed_at'])).total_seconds() <= retention_days*86400 or
                parsed.get('status') != 'PARSED' or parsed.get('action') != 'NEW_SIGNAL'):
            continue
        key = fingerprint(row['key'])
        attempts = {k:a for k,a in native.get('attempts', {}).items() if a['request']['signal_key'] == key}
        amounts = [realized(a,k) for k,a in attempts.items()]
        actual_complete = (len(attempts) == 2 and {a['request']['allocation'] for a in attempts.values()} == {1,2}
                           and all(a is not None for a in amounts))
        actual = {field: str(sum(Decimal(a[field]) for a in amounts)) for field in
                  ('profit','commission','swap','fee','net')} if actual_complete else None
        shadow = row.get('demo_exit_comparison', {})
        legs = shadow.get('legs', [])
        known = (shadow.get('version') == VERSION and len(legs) == 2 and
                 all(l['outcome'] not in ('OPEN','UNKNOWN') and l.get('gross_usd') is not None for l in legs))
        shadow_gross = str(sum(Decimal(l['gross_usd']) for l in legs)) if known else None
        items.append(dict(number=len(items)+1, published_at=obs['published_at'], observed_at=obs['observed_at'],
            side=parsed.get('side'), decision=row.get('demo_decision',{}).get('outcome','NO_SAVED_DECISION'),
            native_states=[a['status'] for a in attempts.values()], actual=actual, shadow_gross_usd=shadow_gross,
            shadow_state='COMPLETE_GROSS_ONLY' if known else 'UNKNOWN' if any(l['outcome']=='UNKNOWN' for l in legs)
                else 'OPEN' if legs else 'NOT_ENROLLED_NO_COMPLETE_CONFIRMED_PAIR',
            legs=legs, actual_fills=[a.get('evidence',{}).get('fill') for a in attempts.values()],
            matched=bool(actual and known)))
    matched=[r for r in items if r['matched']]
    def total(field):
        return str(sum((Decimal(r['shadow_gross_usd'] if field=='shadow' else r['actual'][field]) for r in matched),Decimal(0)))
    return dict(version=VERSION, generated_at=now.isoformat(), start_at=START, provider=PROVIDER,
        status='SCHEDULED' if now<timestamp(START) else 'MATCHED_RESULTS_AVAILABLE' if matched else 'WAITING_FOR_COMPLETE_COMPARISONS',
        observed_signals=len(items), matched_pairs=len(matched), actual_gross_usd=total('profit'),
        actual_net_usd=total('net'), shadow_gross_usd=total('shadow'),
        gross_difference_usd=str(Decimal(total('shadow'))-Decimal(total('profit'))),
        unknown_pairs=sum(r['shadow_state']=='UNKNOWN' for r in items), rows=items,
        actual_profitable_pairs=sum(Decimal(r['actual']['profit'])>0 for r in matched),
        actual_losing_pairs=sum(Decimal(r['actual']['profit'])<0 for r in matched),
        shadow_profitable_pairs=sum(Decimal(r['shadow_gross_usd'])>0 for r in matched),
        shadow_losing_pairs=sum(Decimal(r['shadow_gross_usd'])<0 for r in matched),
        orders_sent=0, training_fits=0, shadow_net_usd=None,review=review(items))


def _render_details(report):
    def esc(v): return escape(str(v))
    table=[]
    for r in report['rows']:
        a=r['actual'] or {}
        def describe(l):
            elapsed=round((timestamp(l['exit_at'])-timestamp(l['entry_at'])).total_seconds()/60,3) if l.get('exit_at') else None
            return f"Leg {l['allocation']}: {l['outcome']} {l.get('reason','')}; fill {l['entry_at']}; exit {l.get('exit_at')}; elapsed minutes {elapsed}; gross {l.get('gross_usd')}"
        detail='; '.join(describe(l) for l in r['legs'])
        table.append('<tr>'+''.join('<td>'+esc(v)+'</td>' for v in (r['number'],r['published_at'],r['observed_at'],r['side'],
            r['decision'],', '.join(r['native_states']),a.get('profit','Unavailable'),a.get('commission','Unavailable'),
            a.get('swap','Unavailable'),a.get('fee','Unavailable'),a.get('net','Unavailable'),
            r['shadow_gross_usd'] or 'Unavailable',r['shadow_state'],detail))+'</tr>')
    return """<!doctype html><meta charset="utf-8"><meta http-equiv="refresh" content="15">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'">
<title>Live demo exit comparison</title><style>body{font:16px system-ui;margin:30px;color:#18304b;background:#f5f7fa}table{border-collapse:collapse;background:white}td,th{padding:10px;border:1px solid #ddd;vertical-align:top}section{background:white;padding:18px;margin:20px 0}h1{font-size:28px}</style>
<h1>VIP live demo: TP1/TP2 versus TP1 only</h1><p>"""+esc(report['status'])+"</p><p>Generated UTC: "+esc(report['generated_at'])+"</p>"+"""
<section><b>Actual orders remain TP1/TP2.</b> TP1-only is a simulation of the same confirmed fills, with both allocations targeting TP1. It sends no orders and does not take additional signals after an earlier simulated exit.
<p>Starts Monday 28 September 2026, 00:00 Bangladesh time. Collection needs the updated demo controller running, an awake PC, internet and MT5. Page refresh alone does not collect data. Check generated time and controller status.</p>
<p>Stops and confirmed actual early closures still apply. Bid is used to exit BUY, ask to exit SELL, with the saved adverse slippage assumption for simulated SL/TP. Shadow commission/swap/fees are unknown: compare gross with gross, never simulated gross with actual net. Quotes are short bounded broker tick reads, not proof of an alternative broker fill.</p>
<p>A restart or missing/ambiguous quote coverage can make a result UNKNOWN. Known earlier exits are preserved. Missed signals and late history are not replayed as fresh trades. Partial/unconfirmed pairs are not scored as successful comparisons.</p></section>
<section><b>Same completed pairs only:</b> """+esc(report['matched_pairs'])+" matched; actual gross $"+esc(report['actual_gross_usd'])+", actual net $"+esc(report['actual_net_usd'])+", simulated TP1-only gross $"+esc(report['shadow_gross_usd'])+", gross difference (TP1-only minus actual) $"+esc(report['gross_difference_usd'])+". Unknown pairs: "+esc(report['unknown_pairs'])+".<p>Matched gross wins/losses: actual "+esc(report['actual_profitable_pairs'])+" / "+esc(report['actual_losing_pairs'])+"; TP1-only simulated "+esc(report['shadow_profitable_pairs'])+" / "+esc(report['shadow_losing_pairs'])+".</p></section><div style='overflow:auto'><table><tr>"+''.join('<th>'+esc(v)+'</th>' for v in ('#','Published UTC','Receipt UTC','Side','Decision','Native states','Actual gross','Commission','Swap','Fee','Actual net','TP1-only simulated gross','Comparison status','Per-leg timing/results'))+'</tr>'+''.join(table)+"</table></div><p>No rows means no retained eligible Monday-onward VIP signals yet. Retention/deletion removes derived rows too. No profitability conclusion without a prospective sample.</p>"


def render(report):
    anchor='<section><b>Actual orders'
    return _render_details(report).replace(anchor,render_review(report)+anchor,1)


def build(root, now=None):
    root=Path(root);now=now or datetime.now(UTC)
    raw=local_path(root,'data/p2/raw/journal.jsonl')
    ledger=local_path(root,'data/p2/demo/owner_demo/native.json')
    folder=local_path(root,'data/p2/reports/exit_comparison')
    with WriterLock(local_path(root,'.secrets/p2/exit_comparison_report.lock')):
        from trading_app.p2.storage.cache_cleanup import MARKER, clear
        if local_path(folder,MARKER).exists() and not clear(folder):
            raise ValueError('P2_REPORT_CLEANUP_PENDING')
        rows,binding=snapshot(raw)
        native=json.loads(ledger.read_text()) if ledger.exists() else {}
        report=summarize(rows,native,now,load_retention_days(root))
        status=local_path(root,'data/p2/reports/demo_controller.json')
        report['controller_health']=controller_health(json.loads(status.read_text()) if status.exists() else {},now)
        if snapshot(raw)[1]!=binding: raise ValueError('P2_EXIT_COMPARISON_SOURCE_CHANGING')
        atomic_json(folder/'binding.json',dict(source_fingerprint=binding))
        atomic_json(folder/'report.json',report)
        target=folder/'index.html';tmp=folder/'index.html.tmp'
        tmp.write_text(render(report),encoding='utf-8');replace_with_retry(tmp,target)
        # A concurrent privacy change must not leave a resurrected source cache.
        if snapshot(raw)[1]!=binding:
            from trading_app.p2.storage.live_report_cache import _invalidate
            _invalidate(raw,'exit_comparison')
            raise ValueError('P2_EXIT_COMPARISON_SOURCE_CHANGING')
        return report,target


def main():
    argparse.ArgumentParser(description=__doc__).parse_args()
    result,path=build(Path.cwd())
    print(json.dumps({k:result[k] for k in ('status','observed_signals','matched_pairs','unknown_pairs','orders_sent')} | {'report':str(path)}))


if __name__ == '__main__': main()

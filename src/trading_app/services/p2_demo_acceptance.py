"""Observe saved demo evidence and publish a private acceptance page; no broker calls."""
import argparse
from datetime import UTC,datetime
from html import escape
import json
from pathlib import Path
import time

from trading_app.p2.config import local_path,load_retention_days
from trading_app.p2.demo.acceptance import add_sample,summarize
from trading_app.p2.demo.controller import unseal
from trading_app.p2.shadow.inputs import fingerprint
from trading_app.p2.storage.journal import WriterLock,atomic_json
from trading_app.services.p2_day_audit import snapshot
from trading_app.services.p2_demo_run import draft,paths,pending_approved


def read_json(path):
    if not path.exists(): return {}
    if path.stat().st_size>20_000_000: raise ValueError('P2_ACCEPTANCE_INPUT_TOO_LARGE')
    return json.loads(path.read_text(encoding='utf-8'))


def render(report):
    def text(value): return escape(str(value))
    def table(items):
        return '<table>'+''.join('<tr><th>'+text(k)+'</th><td>'+text(v)+'</td></tr>' for k,v in items)+'</table>'
    pairs=report['pairs'];counts=report['counts']
    return ("<!doctype html><html lang='en'><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'>"
        "<meta http-equiv='refresh' content='60'><meta http-equiv='Content-Security-Policy' content=\"default-src 'none'; style-src 'unsafe-inline'\">"
        "<title>P2 demo acceptance</title><style>body{font:17px system-ui;max-width:1000px;margin:36px auto;padding:0 20px;background:#f3f6fa;color:#15243b}"
        "section{background:white;padding:20px;margin:20px 0;border-radius:12px}table{width:100%;border-collapse:collapse}th,td{text-align:left;padding:10px;border-bottom:1px solid #ddd}"
        "h1{font-size:30px}small{color:#52647c}</style><h1>P2 demo observation</h1><p><b>"+text(report['status'])+"</b></p>"
        "<p>Generated UTC: "+text(report['generated_at'])+"<br>Observation phase started UTC: "+text(report['phase_started_at'])+"</p>"
        "<p>This page does not start or stop trading. Automatic updates require the separate acceptance watcher to stay running. Check the generated time.</p>"
        "<section><h2>Progress toward operational review</h2>"+table([
            ('Observed market dates (samples, not full-day coverage)',str(report['observed_market_dates'])+' / 10'),
            ('Complete closed two-allocation pairs',str(pairs.get('complete_closed_pairs',0))+' / 10'),
            ('Complete market / pending pairs',str(pairs.get('market_closed_pairs',0))+' / '+str(pairs.get('pending_closed_pairs',0))),
            ('Minutes between adjacent healthy samples',report['sampled_connected_minutes']),
            ('Controller state at generation',report['controller_state']),
            ('Controller healthy at generation',report['controller_healthy_now']),
            ('Review due',report['review_due'])])+"</section><section><h2>Recorded signal coverage</h2>"+table([
            ('Retained initial signals',counts.get('initial_signals_in_retained_window',0)),
            ('Initial signals received live',counts.get('live_initials',0)),
            ('History-only initial signals',counts.get('history_only_initials',0)),
            ('Live signals with recorded decisions',counts.get('recorded_decisions',0)),
            ('Live signals missing decisions',counts.get('missing_decisions',0)),
            ('Decisions still in flight',counts.get('decisions_in_flight',0))])+table(sorted(report['outcomes'].items()))+
        "<p>History-only messages cannot establish whether an eligible trade was missed. Missing decisions need investigation; they do not prove eligibility.</p></section>"
        "<section><h2>Actual saved broker results</h2>"+table([
            ('Phase 2 net realized USD (including known broker costs)',report['phase_realized_net_usd']),
            ('Earlier net realized USD (separate)',report['legacy_realized_net_usd']),
            ('Phase 2 / earlier native attempts',str(report['phase_native_attempts'])+' / '+str(report['legacy_native_attempts'])),
            ('Active pairs',pairs.get('active_pairs',0)),
            ('Partial or unresolved pairs',pairs.get('partial_or_unresolved_pairs',0)),
            ('Drawdown between saved equity samples only, USD',report['sampled_equity_drawdown_usd'])])+"</section>"
        "<section><h2>What still needs attention</h2>"+table([('Integrity issues',', '.join(report['issues']) or 'None detected in these saved files'),
            ('Missing evidence',', '.join(report['missing_evidence']) or 'Proceed to final acceptance review')])+
        '<ul>'+''.join('<li>'+text(v)+'</li>' for v in report['limits'])+'</ul></section></html>')


def build_once(root,*,now=None):
    root=Path(root);now=now or datetime.now(UTC);p=paths(root);settings=draft(root)
    secret=p['key'].read_bytes()
    if not pending_approved(p,settings,secret): raise ValueError('P2_ACCEPTANCE_PENDING_POLICY_NOT_ADOPTED')
    policy=unseal(p['pending_approval'],secret)
    phase_start=policy['approved_at']; phase_id=fingerprint([settings.digest,phase_start,policy['policy']])
    folder=local_path(root,'data/p2/reports/acceptance')
    with WriterLock(local_path(root,'.secrets/p2/acceptance_report.lock')):
        # Execution writes remain independent. If a transaction races this read,
        # retry on the next refresh rather than manufacture a mapping failure.
        source_paths=[p['engine'],p['ledger']]
        def versions(): return [(v.stat().st_mtime_ns,v.stat().st_size) if v.exists() else None for v in source_paths]
        before=versions()
        engine,native=[read_json(v) for v in source_paths]
        controller=read_json(p['report'])
        rows,binding=snapshot(local_path(root,'data/p2/raw/journal.jsonl'))
        if before!=versions(): raise ValueError('P2_ACCEPTANCE_SOURCE_CHANGING')
        if native and engine and engine.get('account_key')!=fingerprint([native['binding'],native['epoch']]):
            raise ValueError('P2_ACCEPTANCE_ACCOUNT_BINDING_MISMATCH')
        samples=read_json(folder/'observations.json')
        if samples and samples.get('phase_id')!=phase_id:
            raise ValueError('P2_ACCEPTANCE_PHASE_CHANGED_REVIEW_REQUIRED')
        points=add_sample(samples.get('samples',[]),controller,now,phase_start)
        result=summarize(rows,engine,native,controller,points,phase_start=phase_start,
            settings_digest=settings.digest,now=now,retention_days=load_retention_days(root),
            halt_marker=p['engine'].with_suffix('.stop').exists())
        if before!=versions() or snapshot(local_path(root,'data/p2/raw/journal.jsonl'))[1]!=binding:
            raise ValueError('P2_ACCEPTANCE_SOURCE_CHANGING')
        result['source_fingerprint']=binding
        atomic_json(folder/'observations.json',{'phase_id':phase_id,'samples':points})
        atomic_json(folder/'report.json',result)
        target=folder/'index.html';temporary=target.with_suffix('.tmp')
        temporary.write_text(render(result),encoding='utf-8');temporary.replace(target)
        return result,target


def build(root,*,now=None):
    for attempt in range(3):
        try:
            return build_once(root,now=now)
        except ValueError as error:
            if str(error)!='P2_ACCEPTANCE_SOURCE_CHANGING' or attempt==2:
                raise
            time.sleep(0.1)


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--watch',action='store_true')
    args=parser.parse_args(argv);root=Path.cwd()
    try:
        # Singleton watcher only; one-shot builds use the brief report lock.
        with WriterLock(local_path(root,'.secrets/p2/acceptance_watch.lock')):
            while True:
                try:
                    result,target=build(root)
                    print(json.dumps({'status':result['status'],'observed_market_dates':result['observed_market_dates'],
                        'complete_closed_pairs':result['pairs'].get('complete_closed_pairs',0),
                        'phase_native_attempts':result['phase_native_attempts'],'phase_realized_net_usd':result['phase_realized_net_usd'],
                        'legacy_realized_net_usd':result['legacy_realized_net_usd'],'issues':result['issues'],
                        'missing_evidence':result['missing_evidence'],'orders_sent':0,'report':str(target)}),flush=True)
                except Exception as error:
                    from trading_app.services.p2_demo_shadow import safe_code
                    from trading_app.p2.storage.diagnostics import record_error
                    record_error(root/'data/p2/logs','demo_acceptance',error)
                    print(safe_code(error)+': acceptance refresh unavailable; previous page may be stale',flush=True)
                    if not args.watch:return 2
                if not args.watch:return 0
                time.sleep(60)
    except KeyboardInterrupt:
        print('P2_ACCEPTANCE_WATCH_STOPPED: demo controller unaffected');return 0
    except Exception:
        print('P2_ACCEPTANCE_WATCH_UNAVAILABLE: check whether another watcher is running');return 2


if __name__=='__main__':
    raise SystemExit(main())

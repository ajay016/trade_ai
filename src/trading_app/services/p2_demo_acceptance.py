"""Observe saved demo evidence and publish a private acceptance page; no broker calls."""
import argparse
from datetime import UTC,datetime,timedelta,timezone
from html import escape
import json
from pathlib import Path
import time

from trading_app.p2.config import local_path,load_retention_days
from trading_app.p2.demo.acceptance import add_sample,summarize,healthy_sample
from trading_app.p2.demo.health_timeline import add_observation,summarize_health
from trading_app.p2.demo.controller import unseal,seal
from trading_app.p2.shadow.inputs import fingerprint,timestamp
from trading_app.p2.storage.journal import WriterLock,atomic_json
from trading_app.services.p2_day_audit import snapshot
from trading_app.services.p2_demo_run import draft,paths,pending_approved,management_approved


def read_json(path):
    if not path.exists(): return {}
    if path.stat().st_size>20_000_000: raise ValueError('P2_ACCEPTANCE_INPUT_TOO_LARGE')
    return json.loads(path.read_text(encoding='utf-8'))


def observation_policy(p,settings,secret):
    # Old fixed-exit observations must not certify a newly adopted lifecycle.
    dynamic=management_approved(p,settings,secret)
    return unseal(p['management_approval' if dynamic else 'pending_approval'],secret), (
        'acceptance_dynamic' if dynamic else 'acceptance')


def window_path(root):
    return local_path(root,'data/p2/reports/acceptance_current/window.json')


def checked_window(root,p,settings,policy,secret):
    path=window_path(root)
    if not path.exists():raise ValueError('P2_ACCEPTANCE_WINDOW_NOT_STARTED')
    window=unseal(path,secret)
    if (window.get('version')!=1 or window.get('settings_digest')!=settings.digest
            or window.get('policy_digest')!=fingerprint(policy)):
        raise ValueError('P2_ACCEPTANCE_WINDOW_CONFIGURATION_CHANGED')
    return window


def begin_window_once(root,*,now=None):
    """Start prospective reporting only; repeated calls never reset its clock."""
    root=Path(root); now=now or datetime.now(UTC); p=paths(root); settings=draft(root)
    secret=p['key'].read_bytes()
    if not pending_approved(p,settings,secret):
        raise ValueError('P2_ACCEPTANCE_PENDING_POLICY_NOT_ADOPTED')
    policy,_=observation_policy(p,settings,secret)
    with WriterLock(local_path(root,'.secrets/p2/acceptance_report.lock')):
        if window_path(root).exists():
            return checked_window(root,p,settings,policy,secret)
        sources=[p['engine'],p['ledger'],p['report']]
        before=[v.read_bytes() for v in sources]
        engine,native,controller=[json.loads(v) for v in before]
        account=fingerprint([native['binding'],native['epoch']])
        if engine.get('account_key')!=account:
            raise ValueError('P2_ACCEPTANCE_ACCOUNT_BINDING_MISMATCH')
        if (controller.get('controller_version')!='signal-risk-5'
                or controller.get('settings_digest')!=settings.digest
                or controller.get('owner_approved') is not True
                or not healthy_sample(controller,now)
                or engine.get('halted') or p['engine'].with_suffix('.stop').exists()
                or (policy['policy']=='CHANNEL_MANAGEMENT_V1'
                    and controller.get('management_policy')!=policy['policy'])):
            raise ValueError('P2_ACCEPTANCE_WINDOW_CONTROLLER_NOT_READY')
        # Pin the release/settings/account, not the process lifetime: normal
        # restarts must not reset the observation clock or erase failures.
        from trading_app.services.p2_workflow_acceptance import source_digest
        window={'version':1,'started_at':now.isoformat(),'settings_digest':settings.digest,
                'policy_digest':fingerprint(policy),'controller_version':controller['controller_version'],
                'account_key':account,'source_digest_at_start':source_digest(root)}
        if before!=[v.read_bytes() for v in sources]:
            raise ValueError('P2_ACCEPTANCE_SOURCE_CHANGING')
        atomic_json(window_path(root),seal(window,secret))
        return window


def begin_window(root,*,now=None):
    for attempt in range(3):
        try:
            return begin_window_once(root,now=now)
        except ValueError as error:
            if str(error)!='P2_ACCEPTANCE_SOURCE_CHANGING' or attempt==2:raise
            time.sleep(0.1)


def render(report):
    def text(value): return escape(str(value))
    def table(items):
        return '<table>'+''.join('<tr><th>'+text(k)+'</th><td>'+text(v)+'</td></tr>' for k,v in items)+'</table>'
    pairs=report['pairs'];counts=report['counts']
    def local_stamp(value):
        if not value:return 'Unavailable'
        try:return datetime.fromisoformat(value).astimezone(timezone(timedelta(hours=6))).strftime('%Y-%m-%d %H:%M:%S')
        except (ValueError,TypeError):return 'Invalid timestamp'
    health=report.get('health_observations',{})
    scope_note=(
        "<p><strong>Current release: observations begin at the window start shown below.</strong> "
        "No earlier days or trades count toward this trial. "
        "<a href='../acceptance_dynamic/index.html'>Earlier policy-window report</a> "
        "retains its previous findings. A new window does not resolve earlier faults.</p>"
        if report.get('observation_scope')=='CURRENT_RELEASE_PROSPECTIVE' else '')
    health_rows=[]
    for row in health.get('timeline',[])[-100:]:
        health_rows.append('<tr>'+''.join('<td>'+text(v)+'</td>' for v in (
            local_stamp(row['first_observed_at']),local_stamp(row['last_observed_at']),
            row['status'],row['reason'],row['observations']))+'</tr>')
    health_section=("<section><h2>Controller health history</h2><p>Times: Asia/Dhaka (UTC+6). "
        "READY means eligible to evaluate a signal, not a promise to place it. "
        "READY_FOR_SIGNAL_VALIDATION means the current controller is listening: the first eligible signal "
        "can validate and execute in the same cycle. Orders are not yet enabled; validation can reject it. "
        "WAITING_FOR_MT5 means collection is running with entries paused. "
        "STALE_STATUS cannot tell whether the process stopped or stopped reporting.</p>"
        +table([('Saved health observations',health.get('observation_count',0)),
                ('Intervals without report observations',health.get('unobserved_intervals',0))])+
        '<table><tr>'+''.join('<th>'+text(v)+'</th>' for v in (
            'First observation / gap start','Last observation / gap end','State','Reason','Samples'))+
        '</tr>'+''.join(health_rows)+'</table>'+
        "<p>Latest 100 state groups/gaps shown; full history is in report.json. "
        "UNOBSERVED means this detailed health history has no samples: it does not prove demo downtime. "
        "Older healthy-only samples remain counted above; this new history begins when the updated reporter runs. "
        "Adjacent observations do not prove uninterrupted uptime. No old faults are reconstructed. "
        "This timeline does not establish why a particular signal was skipped; use its saved decision below.</p></section>")
    timeline=[]
    for row in report.get('signal_timeline',[]):
        legs=row['legs']
        leg_text='; '.join('TP'+str(l['allocation'])+': '+l['state'] for l in legs) if legs else 'No recorded attempt'
        delay=row['receipt_delay_seconds']
        net=row['verified_closed_net_usd']
        timeline.append('<tr>'+''.join('<td>'+text(v)+'</td>' for v in (
            row['provider']+' / '+str(row['side']),local_stamp(row['published_at']),
            local_stamp(row['observed_at']),row['capture_mode'],
            str(delay)+' s'+(' (clock warning)' if row['receipt_clock_warning'] else '') if delay is not None else 'Not an original live receipt',
            row['outcome']+' — '+row['explanation']+(' Replacement: '+str(row['replacement']) if row.get('replacement') else '')+
            (' Candidate: '+str(row['replacement_diagnostics']) if row.get('replacement_diagnostics') else ''),local_stamp(row['decided_at']),leg_text,
            net if net is not None else 'Unavailable / not fully closed'))+'</tr>')
    detail=("<section><h2>Signal decisions and recorded execution</h2><p>Times below: Asia/Dhaka (UTC+6). "
        "Publication, local observation and decision are separate. Only retained, parsed initial signals in this phase appear. "
        "These are saved-file results, not a fresh MT5 inquiry. No attempt means none in these saved ledgers.</p>"
        "<div style='overflow-x:auto'><table><tr>"+''.join('<th>'+text(h)+'</th>' for h in (
        'Provider / side','Published','Observed locally','Capture','Receipt delay','Decision / explanation',
        'Decision time','Allocations','Verified closed net USD'))+'</tr>'+''.join(timeline)+"</table></div>"
        +('' if timeline else '<p>No retained initial signals in this observation phase.</p>')+
        "<p>Pending or requested orders are not confirmed fills. Unknown costs remain unavailable. "
        "History receipts cannot measure original delivery latency. Deletions/retention apply on the next successful refresh.</p></section>")
    return ("<!doctype html><html lang='en'><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'>"
        "<meta http-equiv='refresh' content='60'><meta http-equiv='Content-Security-Policy' content=\"default-src 'none'; style-src 'unsafe-inline'\">"
        "<title>P2 demo acceptance</title><style>body{font:17px system-ui;max-width:1000px;margin:36px auto;padding:0 20px;background:#f3f6fa;color:#15243b}"
        "section{background:white;padding:20px;margin:20px 0;border-radius:12px}table{width:100%;border-collapse:collapse}th,td{text-align:left;padding:10px;border-bottom:1px solid #ddd}"
        "h1{font-size:30px}small{color:#52647c}</style><h1>P2 demo observation</h1><p><b>"+text(report['status'])+"</b></p>"
        "<p>Generated UTC: "+text(report['generated_at'])+"<br>Observation phase started UTC: "+text(report['phase_started_at'])+"</p>"
        "<p>This page does not start or stop trading. Automatic updates require the separate acceptance watcher to stay running. Check the generated time.</p>"
        "<p><a href='../management_audit/index.html'>Dynamic instruction/action audit</a> — generated separately by p2_management_audit.</p>"
        "<section><h2>Progress toward operational review</h2>"+table([
            ('Observed market dates (samples, not full-day coverage)',str(report['observed_market_dates'])+' / 10'),
            ('Complete closed two-allocation pairs',str(pairs.get('complete_closed_pairs',0))+' / 10'),
            ('Complete market / pending pairs',str(pairs.get('market_closed_pairs',0))+' / '+str(pairs.get('pending_closed_pairs',0))),
            ('Minutes between adjacent healthy samples',report['sampled_connected_minutes']),
            ('Controller state at generation',report['controller_state']),
            ('Controller healthy at generation',report['controller_healthy_now']),
            ('Observation scope',report.get('observation_scope','LEGACY_POLICY_WINDOW')),
            ('Window start (Dhaka)',local_stamp(report['phase_started_at'])),
            ('Ready for first-signal inline validation',report.get('controller_inline_validation_ready',False)),
            ('Orders enabled in saved status',report.get('controller_orders_enabled',False)),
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
        +scope_note+health_section+detail+"<section><h2>What still needs attention</h2>"+table([('Integrity issues',', '.join(report['issues']) or 'None detected in these saved files'),
            ('Missing evidence',', '.join(report['missing_evidence']) or 'Proceed to final acceptance review')])+
        '<ul>'+''.join('<li>'+text(v)+'</li>' for v in report['limits'])+'</ul></section></html>')


def build_once(root,*,now=None,current=False):
    root=Path(root);now=now or datetime.now(UTC);p=paths(root);settings=draft(root)
    secret=p['key'].read_bytes()
    if not pending_approved(p,settings,secret): raise ValueError('P2_ACCEPTANCE_PENDING_POLICY_NOT_ADOPTED')
    policy,report_name=observation_policy(p,settings,secret)
    dynamic=report_name=='acceptance_dynamic'
    phase_start=policy['approved_at']; phase_id=fingerprint([settings.digest,phase_start,policy['policy']])
    window=checked_window(root,p,settings,policy,secret) if current else None
    if window:
        phase_start=window['started_at']; phase_id=fingerprint(window); report_name='acceptance_current'
    folder=local_path(root,'data/p2/reports/'+report_name)
    with WriterLock(local_path(root,'.secrets/p2/acceptance_report.lock')):
        # Execution writes remain independent. If a transaction races this read,
        # retry on the next refresh rather than manufacture a mapping failure.
        source_paths=[p['engine'],p['ledger']]
        def versions(): return [(v.stat().st_mtime_ns,v.stat().st_size) if v.exists() else None for v in source_paths]
        before=versions()
        engine,native=[read_json(v) for v in source_paths]
        controller=read_json(p['report'])
        if window:
            if engine.get('account_key')!=window['account_key']:
                raise ValueError('P2_ACCEPTANCE_WINDOW_ACCOUNT_CHANGED')
            if controller.get('controller_version')!=window['controller_version']:
                controller=dict(controller,state='RELEASE_NOT_RUNNING',orders_enabled=False)
        if controller.get('settings_digest') != settings.digest:
            # A fresh heartbeat from a different configuration must not certify
            # this policy's observation window.
            controller=dict(controller,state='SETTINGS_NOT_RUNNING',orders_enabled=False)
        if dynamic and controller.get('management_policy')!=policy['policy']:
            # A still-running old process cannot contribute healthy samples.
            controller=dict(controller,state='POLICY_NOT_RUNNING',orders_enabled=False)
        rows,binding=snapshot(local_path(root,'data/p2/raw/journal.jsonl'))
        if before!=versions(): raise ValueError('P2_ACCEPTANCE_SOURCE_CHANGING')
        if native and engine and engine.get('account_key')!=fingerprint([native['binding'],native['epoch']]):
            raise ValueError('P2_ACCEPTANCE_ACCOUNT_BINDING_MISMATCH')
        samples=read_json(folder/'observations.json')
        if samples and samples.get('phase_id')!=phase_id:
            raise ValueError('P2_ACCEPTANCE_PHASE_CHANGED_REVIEW_REQUIRED')
        points=add_sample(samples.get('samples',[]),controller,now,phase_start)
        health_points=add_observation(samples.get('health_observations',[]),controller,now,phase_start)
        result=summarize(rows,engine,native,controller,points,phase_start=phase_start,
            settings_digest=settings.digest,now=now,retention_days=load_retention_days(root),
            halt_marker=p['engine'].with_suffix('.stop').exists(),receipt_window=current)
        if before!=versions() or snapshot(local_path(root,'data/p2/raw/journal.jsonl'))[1]!=binding:
            raise ValueError('P2_ACCEPTANCE_SOURCE_CHANGING')
        result['source_fingerprint']=binding
        result['management_policy']=policy['policy']
        result['observation_scope']='CURRENT_RELEASE_PROSPECTIVE' if current else 'LEGACY_POLICY_WINDOW'
        if window:
            result['controller_version_at_start']=window['controller_version']
            result['source_digest_at_start']=window['source_digest_at_start']
            result['limits'].append('Earlier decisions/results remain in acceptance_dynamic; this window does not erase or resolve them.')
        if dynamic:
            result['missing_evidence'].append('DYNAMIC_MANAGEMENT_LIFECYCLE_REVIEW_REQUIRED')
            if result['status']=='READY_FOR_ACCEPTANCE_REVIEW':result['status']='INSUFFICIENT_OBSERVATIONS'
        result['health_observations']=summarize_health(health_points,phase_start)
        atomic_json(folder/'observations.json',{'phase_id':phase_id,'samples':points,
                                              'health_observations':health_points})
        atomic_json(folder/'report.json',result)
        target=folder/'index.html';temporary=target.with_suffix('.tmp')
        temporary.write_text(render(result),encoding='utf-8');temporary.replace(target)
        return result,target


def build(root,*,now=None,current=False):
    for attempt in range(3):
        try:
            return build_once(root,now=now,current=current)
        except ValueError as error:
            if str(error)!='P2_ACCEPTANCE_SOURCE_CHANGING' or attempt==2:
                raise
            time.sleep(0.1)


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--watch',action='store_true')
    parser.add_argument('--current',action='store_true',help='Report the pinned prospective release window')
    parser.add_argument('--begin-window',action='store_true',help='Begin current observation now, or reuse it without resetting')
    args=parser.parse_args(argv);root=Path.cwd()
    if args.begin_window:args.current=True
    try:
        # Singleton watcher only; one-shot builds use the brief report lock.
        with WriterLock(local_path(root,'.secrets/p2/acceptance_watch.lock')):
            if args.begin_window:
                try:
                    window=begin_window(root)
                except Exception as error:
                    from trading_app.services.p2_demo_shadow import safe_code
                    print(safe_code(error)+': observation window not started; trading unchanged')
                    return 2
                print(json.dumps({'status':'P2_ACCEPTANCE_WINDOW_PINNED','started_at':window['started_at'],
                                  'orders_sent':0}),flush=True)
            while True:
                try:
                    result,target=build(root,current=args.current)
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

"""Publish a saved-evidence management timeline; no broker or Telegram connection."""
import argparse
from datetime import UTC, datetime, timedelta, timezone
from html import escape
from pathlib import Path
import json
import time

from trading_app.p2.config import load_retention_days, local_path
from trading_app.p2.demo.management_audit import summarize
from trading_app.p2.demo.controller import unseal
from trading_app.p2.storage.journal import WriterLock, atomic_json, replace_with_retry
from trading_app.services.p2_day_audit import snapshot
from trading_app.services.p2_demo_acceptance import read_json
from trading_app.services.p2_demo_run import paths,draft,management_approved


def render(report):
    def cell(value):return escape(str(value if value is not None else 'Unavailable'))
    def stamp(value):
        return datetime.fromisoformat(value).astimezone(timezone(timedelta(hours=6))).isoformat() if value else None
    def table(headers,rows):
        return '<div class="scroll"><table><tr>'+''.join('<th>'+cell(x)+'</th>' for x in headers)+'</tr>'+''.join(
            '<tr>'+''.join('<td>'+cell(x)+'</td>' for x in row)+'</tr>' for row in rows)+'</table></div>'
    instructions=table(['Provider','Published (Dhaka)','Received locally (Dhaka)','Capture','Operations','Saved decision','Decision time','Management link','Actions','Per-allocation outcomes'],[
        [r['provider'],stamp(r['published_at']),stamp(r['observed_at']),r['capture_mode'],json.dumps(r['operations']),
         r['decision'],stamp(r['decided_at']),r['link_status'],', '.join(x[:12] for x in r['action_ids']) or 'None recorded',
         json.dumps(r.get('workflow_outcomes',[]))] for r in report['instructions']])
    actions=table(['Action / trade','Allocation','Trigger','Operation','Intent created','Confirmed locally','Broker close time',
                   'Journal result','Broker code','Current saved evidence corroborates'],[
        [r['action_id'][:12]+' / '+r['trade'][:12],r['allocation'],r['trigger'],json.dumps(r['operation']),stamp(r['intent_created_at']),
         stamp(r['confirmed_at']),stamp(r['broker_close_at']),r['journal_status'],r['broker_retcode'],r['corroborated_in_saved_broker_snapshot']] for r in report['actions']])
    lifecycles=table(['Trade','First allocation','Runner','First closed','Runner closed','Lifecycle evidence'],[
        [r['trade'][:12],r['first_status'],r['runner_status'],stamp(r['first_close_at']),stamp(r['runner_close_at']),r['status']] for r in report['lifecycles']])
    return ('<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
        '<meta http-equiv="refresh" content="60"><meta http-equiv="Content-Security-Policy" content="default-src \'none\'; style-src \'unsafe-inline\'">'
        '<title>P2 management execution audit</title><style>body{font:16px system-ui;background:#f3f6fa;color:#142a40;max-width:1400px;margin:30px auto;padding:18px}'
        'section{background:white;padding:20px;margin:18px 0;border-radius:10px}.scroll{overflow:auto}table{border-collapse:collapse;width:100%}'
        'th,td{padding:10px;border-bottom:1px solid #ddd;text-align:left;vertical-align:top}th{background:#eef4f8}</style>'
        '<h1>Channel instructions → recorded actions</h1><p><b>'+cell(report['status'])+'</b></p><p>Generated: '+cell(stamp(report['generated_at']))+
        ' · Last saved controller heartbeat: '+cell(stamp(report['controller_snapshot_at']))+'</p>'
        '<p>This page does not trade. Automatic refresh needs the report watcher running. These are saved snapshots, not a current MT5 check.</p>'
        '<section><h2>Evidence available</h2>'+table(['Measure','Count'],list(report['counts'].items()))+
        '<p>Missing: '+cell(', '.join(report['missing_evidence']) or 'None for manual lifecycle review')+'</p><p>Issues: '+cell(', '.join(report['issues']) or 'None detected')+'</p></section>'
        '<section><h2>Instructions and decisions</h2><p>Only retained supported interpretations appear. Unknown wording is outside this table; historical interpretation is not proof of execution eligibility.</p>'+instructions+'</section>'
        '<section><h2>Action attempts and confirmations</h2>'+actions+('' if report['actions'] else '<p>No retained dynamic management actions are recorded.</p>')+'</section>'
        '<section><h2>TP1 and runner lifecycle</h2>'+lifecycles+'</section><section><h2>Interpretation limits</h2><ul>'+
        ''.join('<li>'+cell(x)+'</li>' for x in report['limits'])+'</ul></section></html>')


def build(root,*,now=None):
    root=Path(root);now=now or datetime.now(UTC);p=paths(root)
    directory=local_path(root,'data/p2/reports/management_audit')
    inputs=[p['ledger'],p['engine'],p['ledger'].with_suffix('.management.json'),p['report'],p['management_approval'],
            p['approval'],p['key'],local_path(root,'data/p2/raw/journal.jsonl')]
    def versions():return [(v.stat().st_mtime_ns,v.stat().st_size) if v.exists() else None for v in inputs]
    with WriterLock(local_path(root,'.secrets/p2/management_audit.lock')):
        for attempt in range(3):
            before=versions()
            native,engine,management,controller=[read_json(v) for v in inputs[:4]]
            active=False;phase=None
            if p['management_approval'].exists():
                secret=p['key'].read_bytes();active=management_approved(p,draft(root),secret)
                phase=unseal(p['management_approval'],secret)['approved_at']
            rows,binding=snapshot(inputs[-1]) if inputs[-1].exists() else ({},None)
            if before!=versions():
                if attempt==2:raise ValueError('P2_MANAGEMENT_AUDIT_SOURCE_CHANGING')
                time.sleep(.1);continue
            result=summarize(rows,native,engine,management,controller,now=now,
                retention_days=load_retention_days(root),policy_active=active,phase_start=phase)
            if before!=versions():raise ValueError('P2_MANAGEMENT_AUDIT_SOURCE_CHANGING')
            result['source_fingerprint']=binding
            atomic_json(directory/'report.json',result)
            target=directory/'index.html';temp=target.with_suffix('.tmp')
            temp.write_text(render(result),encoding='utf-8');replace_with_retry(temp,target)
            atomic_json(directory/'binding.json',{'source_fingerprint':binding})
            if before!=versions():
                from trading_app.p2.storage.live_report_cache import _invalidate
                _invalidate(inputs[-1],'management_audit')
                raise ValueError('P2_MANAGEMENT_AUDIT_SOURCE_CHANGING')
            return result,target


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--watch',action='store_true')
    args=parser.parse_args();root=Path.cwd()
    try:
        with WriterLock(local_path(root,'.secrets/p2/management_audit_watch.lock')):
            while True:
                try:
                    report,target=build(root)
                    print(json.dumps({k:report[k] for k in ('status','counts','issues','missing_evidence','orders_sent','training_fits')}),flush=True)
                    print('Report: '+str(target),flush=True)
                except Exception as error:
                    from trading_app.services.p2_demo_shadow import safe_code
                    from trading_app.p2.storage.diagnostics import record_error
                    record_error(root/'data/p2/logs','management_audit',error)
                    print(safe_code(error)+': refresh failed; previous report may be stale',flush=True)
                    if not args.watch:return 2
                if not args.watch:return 0
                time.sleep(60)
    except KeyboardInterrupt:
        print('P2_MANAGEMENT_AUDIT_STOPPED: trading controller unaffected');return 0
    except Exception:
        print('P2_MANAGEMENT_AUDIT_UNAVAILABLE: check whether another watcher is running');return 2


if __name__=='__main__':raise SystemExit(main())

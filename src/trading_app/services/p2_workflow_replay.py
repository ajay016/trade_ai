"""Replay saved channel context without Telegram, MT5, orders or model access."""
import argparse
import hashlib
from collections import Counter
from dataclasses import fields
from datetime import datetime, timezone, timedelta
from html import escape
import json
from pathlib import Path

from trading_app.p2.config import local_path, load_retention_days
from trading_app.p2.schemas import MessageObservation, MessageEventKind, CaptureMode
from trading_app.p2.signals.workflow import GRAMMAR_VERSION, WorkflowLedger
from trading_app.p2.storage.journal import WriterLock, atomic_json, replace_with_retry


def observation(row):
    data={f.name:row[f.name] for f in fields(MessageObservation) if f.name in row}
    for key in ('observed_at','published_at','edited_at'):
        if data.get(key):data[key]=datetime.fromisoformat(data[key])
    data['kind']=MessageEventKind(data['kind']);data['capture_mode']=CaptureMode(data['capture_mode'])
    return MessageObservation(**data)


def compare(rows, expected):
    """Human-reviewed expectations are separate inputs, never inferred from predictions."""
    actual={str(r['message_id']):r for r in rows};checks=[]
    for key,want in expected.items():
        row=actual.get(key);fail=[]
        actions=[o['action'] for o in row['intent']['operations']] if row else []
        if row is None:fail.append('MISSING_MESSAGE')
        elif actions!=want['actions']:fail.append('ACTIONS')
        for index,expect in enumerate(want.get('links',[])):
            got=row['links'][index] if row and len(row['links'])>index else {}
            if any((any(got.get('operation',{}).get(field)!=value for field,value in v.items())
                    if k=='operation_fields' else got.get(k)!=v) for k,v in expect.items()):fail.append('LINK_'+str(index))
        checks.append(dict(message_id=int(key),expected=want,actual_actions=actions,passed=not fail,failures=fail))
    return checks


def render(report):
    def e(x):return escape(str(x))
    table=''.join('<tr><td>'+e(r['message_id'])+'<br>'+e(r['source_at'])+'</td><td>'+e(r['intent']['status'])+
                  '</td><td><pre>'+e(json.dumps(r['links'],indent=2))+'</pre>'+
                  ('<h3>Correction proposal (no entry)</h3><pre>'+e(json.dumps(r['correction_proposal'],indent=2))+'</pre>'
                   if r.get('correction_proposal') else '')+'</td></tr>' for r in report['rows'])
    checks=''.join('<tr><td>'+e(c['message_id'])+'</td><td>'+e(c['passed'])+'</td><td>'+e(c['failures'])+'</td></tr>' for c in report['checks'])
    return ('''<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'">
<title>P2 contextual workflow replay</title><style>body{font:16px system-ui;margin:28px;color:#19344d}table{border-collapse:collapse;width:100%}td,th{padding:10px;border-bottom:1px solid #ccc;vertical-align:top;text-align:left}pre{white-space:pre-wrap;max-width:850px}h1{color:#176178}</style>
<h1>Contextual instruction replay — no orders</h1><p>Historical source-time reconstruction, NOT original live-receipt replay.
Edits fetched later may hide prior wording. Channel idea links are NOT broker position links.
All execution eligibility is false. Basket members require fresh owned-position evidence.</p>
<p>Runtime correction support: an exact-reply SL fix can now pass through ordinary demo entry checks
when both sources are fresh in the current session. Original signal age, identity and risk limits remain.
The historical correction proposals below stay review-only; this report sends no orders.</p>
<p>Entry exits: an explicit "at entry" instruction now uses each owned allocation's actual fill:
BUY closes when bid reaches or exceeds it; SELL when ask reaches or falls below it.
Waiting ends at the existing instruction deadline. "Around entry" has no inferred tolerance
and remains blocked. These counts describe message conditions, not executed trades or profits.</p><pre>'''+e(json.dumps(report['summary'],indent=2))+
        '</pre><h2>Reviewed expectations</h2><p>Known-case checks, not unseen-language accuracy. Unlabelled rows are not passes.</p><table><tr><th>Message</th><th>Passed</th><th>Mismatch</th></tr>'+checks+
        '</table><h2>Every message and decision</h2><table><tr><th>Source / time (UTC)</th><th>Interpretation</th><th>Operations, references and unresolved reasons</th></tr>'+table+'</table>')


def build(root,source,expectations=None,*,now=None,retention_days=None):
    root=Path(root);directory=local_path(root,'data/p2/reports/workflow_replay')
    directory.mkdir(parents=True,exist_ok=True)
    def input_path(name):
        p=local_path(root,name)
        if not p.is_relative_to(local_path(root,'data/p2')) or p.suffix!='.json' or p.stat().st_size>5_000_000:
            raise ValueError('P2_WORKFLOW_INPUT_PATH_OR_SIZE')
        return p
    with WriterLock(local_path(root,'.secrets/p2/workflow_replay.lock')):
        try:
            path=input_path(source);raw=path.read_bytes();payload=json.loads(raw)
            events=[observation(x) for x in payload['messages']]
            if not events or len(events)>1000 or len({e.chat_id for e in events})!=1:
                raise ValueError('P2_WORKFLOW_INPUT_SCOPE')
            now=now or datetime.now(timezone.utc)
            days=load_retention_days(root) if retention_days is None else retention_days
            if any(e.observed_at<now-timedelta(days=days) or e.observed_at>now for e in events):
                raise ValueError('P2_WORKFLOW_INPUT_OUTSIDE_RETENTION')
            # Fetched revisions cannot be backdated to original publication.
            # Stable ID tie-break is recorded, never called original receipt order.
            if any(e.published_at is None for e in events):raise ValueError('P2_WORKFLOW_SOURCE_TIME_MISSING')
            def effective(e):return max(e.published_at,e.edited_at or e.published_at)
            events.sort(key=lambda e:(effective(e),e.message_id,e.observed_at))
            ledger=WorkflowLedger('fxtradingvision_vip',events[0].chat_id)
            for event in events:ledger.apply(event,effective(event))
            labels={};label_path=None;label_raw=None
            if expectations:
                label_path=input_path(expectations);label_raw=label_path.read_bytes();manifest=json.loads(label_raw)
                if manifest['source_sha256']!=hashlib.sha256(raw).hexdigest():raise ValueError('P2_WORKFLOW_LABEL_SOURCE_CHANGED')
                labels=manifest['expected']
            rows=ledger.state['events'];checks=compare(rows,labels)
            if labels and (not set(labels)<= {str(r['message_id']) for r in rows}
                           or len({r['message_id'] for r in rows})!=len(rows)):
                raise ValueError('P2_WORKFLOW_LABEL_MESSAGE_SCOPE')
            summary=dict(messages=len(rows),ideas=len(ledger.state['ideas']),
                         exit_conditions=dict(Counter(o['condition'] for r in rows for o in r['intent']['operations']
                                                      if o['action']=='CLOSE' and o.get('condition'))),
                         correction_proposals=dict(Counter(r['correction_proposal']['status'] for r in rows if r.get('correction_proposal'))),
                         interpretations=dict(Counter(r['intent']['status'] for r in rows)),
                         link_reasons=dict(Counter(l['reason'] for r in rows for l in r['links'])),
                         labelled_messages=len(checks),passed=sum(c['passed'] for c in checks),
                         failed=sum(not c['passed'] for c in checks),unlabelled=len(rows)-len(checks),
                         orders_sent=0,training_fits=0,broker_position_links=0)
            report=dict(version=ledger.state['version'],grammar_version=GRAMMAR_VERSION,summary=summary,rows=rows,checks=checks,
                        source_sha256=hashlib.sha256(raw).hexdigest(),
                        source=str(path.relative_to(root)),generated_at=now.isoformat(),
                        reconstruction='LATEST_KNOWN_EDIT_TIME_ID_TIEBREAK_NOT_LIVE_RECEIPTS',expires_at=(min(e.observed_at for e in events)+timedelta(days=days)).isoformat())
            if path.read_bytes()!=raw or label_path and label_path.read_bytes()!=label_raw:raise ValueError('P2_WORKFLOW_INPUT_CHANGED')
            ledger.save(directory/'ledger.json');atomic_json(directory/'report.json',report)
            temp=directory/'index.tmp';temp.write_text(render(report),encoding='utf-8');replace_with_retry(temp,directory/'index.html')
            return report
        except Exception:
            # A missing/expired/changed source cannot leave an apparently fresh
            # cached recommendation. Only our own three fixed outputs are cleared.
            for name in ('ledger.json','report.json'):atomic_json(directory/name,{'status':'SOURCE_UNAVAILABLE','execution_eligible':False})
            (directory/'index.html').write_text('<h1>Source unavailable. Rebuild from permitted retained data.</h1>',encoding='utf-8')
            raise


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--input',required=True);p.add_argument('--expectations')
    args=p.parse_args()
    try:r=build(Path.cwd(),args.input,args.expectations)
    except Exception:
        print('P2_WORKFLOW_REPLAY_FAILED: input, scope, retention or labels invalid; no orders');return 2
    print(json.dumps(r['summary'],indent=2));print('Report: data/p2/reports/workflow_replay/index.html')
    return 1 if r['summary']['failed'] else 0


if __name__=='__main__':raise SystemExit(main())

"""Full retained-week messages through fake execution; not market/P&L simulation."""
import argparse
from collections import Counter
from dataclasses import replace
from datetime import timedelta
from html import escape
import json
from pathlib import Path
import sys

from trading_app.p2.schemas import CaptureMode
from trading_app.p2.signals.parser import parse_observation
from trading_app.p2.storage.journal import atomic_json
from trading_app.services.p2_workflow_acceptance import OfflineOnly,deny_network,source_digest
from trading_app.services.p2_workflow_replay import build,observation


def replay(root,source,expectations):
    # Native clients/network are forbidden before importing fixtures. Production
    # journals are never loaded by the fixture; original messages stay unchanged.
    sys.meta_path.insert(0,OfflineOnly());sys.addaudithook(deny_network)
    before_digest=source_digest(root)
    report=build(root,source,expectations)
    if report['summary']['failed']:raise ValueError('P2_WEEK_REVIEWED_EXPECTATION_FAILED')
    sys.path.insert(0,str(root/'tests'))
    import test_p2_linked_entries as fixtures
    fixture=fixtures.LinkedTests();fixture.setUp()
    try:
        c=fixture.c;b=fixture.b;native=fixture.f.f.f.f
        # Retire invented setup pair using fake deal evidence; keep its rehearsal.
        native.close(0,0);native.close(0,0);c.reconcile()
        c.expires_at=None
        payload=json.loads((root/source).read_text())
        events=sorted([observation(x) for x in payload['messages']],
                      key=lambda e:(max(e.published_at,e.edited_at or e.published_at),e.message_id,e.observed_at))
        c.started_at=min(e.published_at for e in events)-timedelta(seconds=1)
        c.journal.providers[events[0].chat_id]='fxtradingvision_vip'
        rows=[];baseline_sends=len(native.sends);baseline_management=len(fixture.f.f.calls)
        native.m.order_calc_profit=lambda side,symbol,volume,start,sl:(sl-start)*100*volume*(1 if side==0 else -1)
        for event in events:
            at=max(event.published_at,event.edited_at or event.published_at)+timedelta(milliseconds=100)
            native.clock.sleep((at-native.clock.now()).total_seconds())
            # Hypothetical immediate receipt, only inside temporary fake execution.
            # Never claim these reconstructed times or quotes were observed live.
            fake=replace(event,observed_at=at,capture_mode=CaptureMode.LIVE)
            parsed=parse_observation(fake,'fxtradingvision_vip','0'*64)
            if parsed.status=='PARSED' and parsed.action=='NEW_SIGNAL':
                middle=(float(parsed.entry_low)+float(parsed.entry_high))/2
                native.m.raw.bid=middle-.1;native.m.raw.ask=middle+.1
            native.m.raw.time_msc=int(at.timestamp()*1000)
            before=len(native.sends);managed=len(fixture.f.f.calls)
            c.persist([fake])
            saved=[r for r in c.journal.rows.values() if r['observation']['chat_id']==fake.chat_id
                   and r['observation']['message_id']==fake.message_id]
            if not saved:raise ValueError('P2_WEEK_MESSAGE_NOT_RECORDED')
            decision=saved[-1].get('demo_decision',{})
            if not decision:raise ValueError('P2_WEEK_DECISION_MISSING')
            # Repeated delivery must not create any new fake native side effect.
            counts=len(native.sends),len(fixture.f.f.calls)
            c.persist([fake])
            if counts!=(len(native.sends),len(fixture.f.f.calls)):raise ValueError('P2_WEEK_DUPLICATE_EFFECT')
            rows.append(dict(message_id=event.message_id,source_at=event.published_at.isoformat(),
                outcome=decision['outcome'],parse_reason=decision.get('parse_reason'),
                fake_entry_calls=counts[0]-before,fake_management_calls=counts[1]-managed,
                open_fake_positions=len(native.positions),halted=c.engine.read()['halted']))
        if source_digest(root)!=before_digest:raise ValueError('P2_WEEK_CODE_CHANGED')
        result=dict(status='WEEK_SEQUENCE_CHECK_PASSED',source_sha256=report['source_sha256'],
            source_digest=before_digest,messages=len(rows),reviewed=report['summary']['labelled_messages'],
            reviewed_passed=report['summary']['passed'],unlabelled=report['summary']['unlabelled'],
            fake_entry_calls=len(native.sends)-baseline_sends,
            fake_management_calls=len(fixture.f.f.calls)-baseline_management,
            halted_rows=sum(r['halted'] for r in rows),outcomes=dict(Counter(r['outcome'] for r in rows)),rows=rows,
            actual_orders_sent=0,profitability_evidence=False,expires_at=report['expires_at'],
            assumptions=['Historical latest-known wording and effective-time order, not original receipts',
                         'Invented immediate receipt and entry-midpoint quotes, carried between entries',
                         'No inferred intramessage TP/SL hits or market path; this is execution plumbing only',
                         'Existing fixture risk/size, two groups; incomplete/ambiguous instructions stay blocked',
                         'Unlabelled messages have decisions but no human accuracy verdict'])
        if result['halted_rows']:result['status']='WEEK_SEQUENCE_CHECK_REQUIRES_REVIEW'
        return result
    finally:fixture.doCleanups()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input',required=True);parser.add_argument('--expectations',required=True)
    args=parser.parse_args();root=Path.cwd();directory=root/'data/p2/reports/workflow_week_acceptance'
    atomic_json(directory/'report.json',dict(status='RUNNING',actual_orders_sent=0))
    (directory/'index.html').write_text('<h1>Running offline week sequence check</h1>',encoding='utf-8')
    try:
        report=replay(root,args.input,args.expectations)
        atomic_json(directory/'report.json',report)
        table=''.join('<tr>'+''.join('<td>'+escape(str(r[k]))+'</td>' for k in
            ('message_id','source_at','outcome','parse_reason','fake_entry_calls','fake_management_calls','open_fake_positions'))+'</tr>' for r in report['rows'])
        summary={k:v for k,v in report.items() if k!='rows'}
        (directory/'index.html').write_text('<!doctype html><meta charset="utf-8"><title>P2 full-week execution check</title>'
            '<h1>Full-week messages through fake execution</h1><p>NO ACTUAL ORDERS. No market path or profit calculation.</p><pre>'+
            escape(json.dumps(summary,indent=2))+'</pre><table border="1"><tr><th>Message</th><th>UTC</th><th>Decision</th><th>Parse</th><th>Fake entries</th><th>Fake management</th><th>Open fake positions</th></tr>'+table+'</table>',encoding='utf-8')
        print(json.dumps(summary,indent=2));return 0 if report['status']=='WEEK_SEQUENCE_CHECK_PASSED' else 2
    except Exception:
        atomic_json(directory/'report.json',dict(status='FAILED',actual_orders_sent=0))
        (directory/'index.html').write_text('<h1>Week check failed; previous success is invalid</h1>',encoding='utf-8')
        raise


if __name__=='__main__':raise SystemExit(main())

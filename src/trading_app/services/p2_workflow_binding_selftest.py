"""Invented allocation-binding examples; never connects to Telegram or MT5."""
from copy import deepcopy
from datetime import timedelta
from html import escape
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from trading_app.p2.demo.engine import Settings
from trading_app.p2.demo.workflow_binding import bind, freeze
from trading_app.p2.signals.synthetic import CHAT, PROVIDER
from trading_app.p2.signals.workflow import WorkflowLedger
from trading_app.p2.shadow.synthetic import message, NOW
from trading_app.p2.storage.journal import atomic_json, WriterLock, replace_with_retry


def run(root):
    settings=Settings('Exness-MT5Trial','XAUUSDm','0.01','50','100','.5','2','.1','1','300','2')
    w=WorkflowLedger(PROVIDER,CHAT);w.apply(message(),NOW)
    now=NOW+timedelta(seconds=1)
    records=[]
    for mid,body,reply in [(2,'Close TP1',1),(3,'Close this here',1),
                           (4,'Close TP1\nMove SL to entry',1),(5,'Close TP2',999)]:
        records.append(w.apply(message(mid,seconds=1,body=body,reply=reply),now))
    snapshot=dict(account_key='INVENTED_ACCOUNT',provider=PROVIDER,chat_id=CHAT,
                  settings_digest=settings.digest,captured_at=now.isoformat(),allocations=[
        dict(idea_id='1',client_key='INVENTED_'+str(i),allocation=i,side='BUY',symbol='XAUUSDm',
             state='OPEN',request_digest='INVENTED',position_id=100+i,ticket=200+i,
             volume='.01',entry='3000.2',sl='2990',tp=str(3000+10*i),opened_at=NOW.isoformat()) for i in (1,2)])
    scenarios=[]
    def add(name,record,snap,expected):
        result=bind(w,record,snap,settings,now)
        actual=[[t['allocation'] for t in op['targets']] for op in result['operations']]
        scenarios.append(dict(name=name,passed=actual==expected,expected=expected,actual=actual,result=result))
    add('Close TP1 selects allocation 1 only',records[0],snapshot,[[1]])
    add('Whole-trade close selects both owned allocations',records[1],snapshot,[[1,2]])
    add('TP1 close plus entry-stop retains runner dependency',records[2],snapshot,[[1],[2]])
    add('Wrong reply never selects a nearby trade',records[3],snapshot,[[]])
    closed=deepcopy(snapshot);closed['allocations'][0]['state']='CLOSED'
    add('Already closed TP1 does not close TP2 instead',records[0],closed,[[]])
    with TemporaryDirectory() as tmp:
        p=Path(tmp)/'bindings.json';first=freeze(p,w,records[1],snapshot,settings,now)
        empty=deepcopy(snapshot);empty['allocations']=[]
        again=freeze(p,w,records[1],empty,settings,now+timedelta(seconds=30))
        scenarios.append(dict(name='Restart preserves frozen targets and original deadline',passed=again==first,
                              expected='unchanged',actual='unchanged' if again==first else 'changed',result=again))
    report=dict(evidence='SYNTHETIC_ONLY_NOT_ACCOUNT_RESULTS',passed=sum(s['passed'] for s in scenarios),
                failed=sum(not s['passed'] for s in scenarios),orders_sent=0,scenarios=scenarios)
    directory=Path(root)/'data/p2/reports/workflow_binding';directory.mkdir(parents=True,exist_ok=True)
    with WriterLock(directory/'report.lock'):
        atomic_json(directory/'report.json',report)
        rows=''.join('<tr><td>'+escape(s['name'])+'</td><td>'+str(s['passed'])+'</td><td>'+escape(str(s['actual']))+'</td></tr>' for s in scenarios)
        html='''<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'">
<title>P2 owned-allocation binding checks</title><style>body{font:17px system-ui;margin:32px;color:#19344d}td,th{padding:12px;border-bottom:1px solid #ccc;text-align:left}table{border-collapse:collapse}</style>
<h1>Owned-allocation binding checks</h1><p>Invented examples only. No account inspection, trading, profit measurement or controller activation.</p>
<p>Allocation 1 = TP1; allocation 2 = TP2. Empty lists mean no target. Binding is not permission to send.</p>
<table><tr><th>Scenario</th><th>Passed</th><th>Selected allocations per operation</th></tr>'''+rows+'</table>'
        temp=directory/'index.tmp';temp.write_text(html,encoding='utf-8');replace_with_retry(temp,directory/'index.html')
    return report


def main():
    report=run(Path.cwd())
    print(json.dumps({k:v for k,v in report.items() if k!='scenarios'},indent=2))
    print('Report: data/p2/reports/workflow_binding/index.html')
    return 1 if report['failed'] else 0


if __name__=='__main__':raise SystemExit(main())

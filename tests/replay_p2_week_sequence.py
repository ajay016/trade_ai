"""Saved-week controller verification. Fake broker only; no network or orders."""
import argparse,hashlib,json,sys
from contextlib import nullcontext
from unittest.mock import patch
from datetime import datetime, UTC
from pathlib import Path
from io import BytesIO
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
from replay_p2_channel_sequence import replay,render


def prepare(root):
    source=root/'data/p2/reports/week_messages_20261012_16.json'
    payload=json.loads(source.read_bytes())
    rows=[{'provider_id':'fxtradingvision_vip','observation':m} for m in payload['messages']]
    start=min(datetime.fromisoformat(r['observation']['published_at']).timestamp() for r in rows)-2
    end=max(datetime.fromisoformat(r['observation']['published_at']).timestamp() for r in rows)+2
    ticks=[];proof=[]
    for folder in [root/'data/p2/market/prospective_exit_v1',
                   root/'data/p2/research/exit_extension_v1/data/p2/market/prospective_exit_v1']:
        manifest=json.loads((folder/'manifest.json').read_bytes())
        for p in manifest['pages']:
            if datetime.fromisoformat(p['end']).timestamp()<=start or datetime.fromisoformat(p['start']).timestamp()>end:
                continue
            raw=(folder/p['file']).read_bytes()
            if hashlib.sha256(raw).hexdigest()!=p['sha256']:raise ValueError('PAGE_HASH_CHANGED')
            with np.load(BytesIO(raw),allow_pickle=False) as archive:t=archive['ticks'].copy()
            ticks.append(t);proof.append(dict(file=str(folder/p['file']),sha256=p['sha256']))
    t=np.concatenate(ticks)
    if np.any(np.diff(t['time_msc'])<0):raise ValueError('NONCHRONOLOGICAL_TICKS')
    t=t[(t['time_msc']>=start*1000)&(t['time_msc']<=end*1000)]
    return rows,t,dict(source_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),pages=proof,
                      tick_rows=len(t),messages=len(rows),start_utc=datetime.fromtimestamp(start,UTC).isoformat(),
                      end_utc=datetime.fromtimestamp(end,UTC).isoformat())


def run(rows, ticks, inject=False, monitor_idle=True, monitor_events=False, pending=False, diagnostics=False):
    """Exercise native pre-send proof without ever invoking a real broker API."""
    from trading_app.p2.demo.native_broker import NativeBroker
    submit,check=NativeBroker.submit,NativeBroker.check
    inside=set();injected=set()
    def submitting(broker,request):
        inside.add(id(broker))
        try:return submit(broker,request)
        finally:inside.discard(id(broker))
    def checking(broker,request):
        result=check(broker,request)
        if inject and id(broker) in inside and request['allocation']==1 and request['client_key'] not in injected:
            # Simulate final quote rejection only AFTER normal checks/admission.
            # NativeBroker turns this into its typed proof before any send intent.
            injected.add(request['client_key'])
            raise ValueError('P2_DEMO_PRICE_MOVED_RECHECK_REQUIRED')
        return result
    with patch.object(NativeBroker,'submit',submitting),patch.object(NativeBroker,'check',checking):
        result=replay(rows,ticks,monitor_idle=monitor_idle,monitor_events=monitor_events,pending=pending,diagnostics=diagnostics)
    result['injected_no_send_checks']=len(injected)
    return result


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--fast-storage',action='store_true',help='Event-driven bulk replay; omit healthy no-op polls and fsync in disposable fixtures (not a durability/heartbeat test)')
    parser.add_argument('--incident',action='store_true',help='Use saved October 20 incident instead of full week')
    parser.add_argument('--inject-no-send',action='store_true',help='Inject one final no-send quote rejection per first allocation')
    parser.add_argument('--pending',action='store_true',help='Model resting limit orders, activation and expiry in the fake broker')
    parser.add_argument('--diagnostics',action='store_true',help='Record per-message trade state, binding and quote checks')
    args=parser.parse_args()
    root=Path.cwd()
    name='quote_retry_incident' if args.incident else 'quote_retry_week'
    if args.inject_no_send:name+='_stress'
    if args.pending:name+='_pending'
    if args.diagnostics:name+='_diagnostic'
    out=root/'data/p2/reports'/name;out.mkdir(parents=True,exist_ok=True)
    if args.incident:
        messages=root/'data/p2/incident_sequence_20261020.json'
        source=root/'data/p2/incident_ticks_20261020.npz'
        rows=json.loads(messages.read_bytes())
        with np.load(source,allow_pickle=False) as data:
            ticks={key:data[key].copy() for key in data.files}
        count=len(ticks['time_msc'])
        provenance=dict(messages_sha256=hashlib.sha256(messages.read_bytes()).hexdigest(),
                        ticks_sha256=hashlib.sha256(source.read_bytes()).hexdigest())
    else:
        rows,ticks,provenance=prepare(root);count=len(ticks)
    (out/'provenance.json').write_text(json.dumps(provenance,indent=2))
    print('REPLAY_BEGIN',len(rows),'messages',count,'ticks',flush=True)
    # All writable fixtures are temporary. This changes only flush-to-disk
    # durability in this test process; atomic writes and execution checks remain.
    with patch('os.fsync',lambda fd:None) if args.fast_storage else nullcontext():
        result=run(rows,ticks,args.inject_no_send,monitor_idle=not args.fast_storage,monitor_events=args.fast_storage,pending=args.pending,diagnostics=args.diagnostics)
    result['assumptions']['test_fsync_disabled']=args.fast_storage
    (out/'report.json').write_text(json.dumps(result,indent=2))
    title='October 20 incident replay' if args.incident else 'October 12-16 complete saved-message replay'
    if args.inject_no_send:title+=' with injected first-order quote rejection'
    html=render(result,rows).replace('October 20 message-sequence regression',title)
    html=html.replace('<table><tr>',f'<p>Injected no-send rechecks: {result["injected_no_send_checks"]}</p><table><tr>',1)
    (out/'index.html').write_text(html,encoding='utf-8')
    from collections import Counter
    print(json.dumps(dict(messages=len(result['decisions']),allocations=result['simulated_allocations'],
        halted=result['halted'],management_calls=sum(r['management_calls'] for r in result['decisions']),
        injected_no_send_checks=result['injected_no_send_checks'],
        outcomes=dict(Counter(r['outcome'] for r in result['decisions']))),indent=2),flush=True)

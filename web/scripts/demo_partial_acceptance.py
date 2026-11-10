"""Opt-in partial manual reduction through an isolated demo product worker."""
from decimal import Decimal as D
import json
from pathlib import Path
import subprocess
import sys
from uuid import uuid4


def remainder_matches(initial, current, position, amount):
    before={p['identifier']:p for p in initial.get('position_details',[])}
    after={p['identifier']:p for p in current.get('position_details',[])}
    if (position not in before or len(before)!=2 or len(after)!=2
            or len(current.get('position_details',[]))!=2 or current.get('positions')!=2
            or current.get('pending')!=0 or set(before)!=set(after)):
        return False
    for key,old in before.items():
        new=after[key]
        expected=D(str(old['volume']))-(D(str(amount)) if key==position else D(0))
        if expected<=0 or D(str(new['volume']))!=expected:return False
        if any(new.get(k)!=old.get(k) for k in ('ticket','symbol','type','price_open','sl','tp')):return False
    return True


def exercise(*,accounts,send,attempts,record,wait_for,supervisor,mid,snapshot):
    from django.conf import settings
    from django.utils import timezone
    from operations.models import AccountLease
    if len(accounts)!=1:raise ValueError('Select one owner demo broker for bounded partial acceptance')
    a=accounts[0];root=Path(__file__).resolve().parents[2]
    initial=snapshot(a)
    if initial.get('status')!='FRESH_DEMO_QUOTE' or initial['positions'] or initial['pending']:
        raise RuntimeError('Fresh flat demo account required')
    started=False;finished=False
    try:
        started=True;send(mid,'OPEN NEW GOLD SELLS')
        rows=attempts(a)
        if len(rows)!=2 or any(r['status']!='FILLED' for r in rows):raise RuntimeError('Expected one filled pair')
        target=next(r for r in rows if r['request']['allocation']==1)
        position=target['position_id'];amount='.01';original_keys={r['request']['client_key'] for r in rows}
        if D(target['request']['volume'])<=D(amount):raise RuntimeError('Configured lot size is too small for a partial test')
        initial=snapshot(a)
        command=[sys.executable,str(root/'web/scripts/demo_manual_reduction.py'),'--run-demo',
                 '--account',str(a.pk),'--position',str(position),'--reduce-lots',amount,'--request-id',str(uuid4())]
        result=subprocess.run(command,capture_output=True,text=True,cwd=root,timeout=50,
                              creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        if result.returncode:raise RuntimeError('Manual reduction failed: '+result.stderr[-1800:])
        evidence=json.loads(result.stdout)
        if evidence['status']!='CONFIRMED_REDUCTION':raise RuntimeError('Reduction not confirmed')
        record('manual reduction confirmed',broker=a.broker,evidence=evidence)
        replay=subprocess.run(command,capture_output=True,text=True,cwd=root,timeout=50,
                              creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        if replay.returncode==0 or 'Existing attempt: inspect evidence' not in replay.stderr:
            raise RuntimeError('Duplicate manual-close request was not rejected')
        def reduced():
            rows=attempts(a)
            selected=[r for r in rows if r.get('position_id')==position]
            return (len(rows)==2 and len(selected)==1 and selected[0]['status']=='FILLED'
                and D(str(selected[0]['evidence'].get('volume','0')))==D(evidence['remaining_volume']))
        wait_for(reduced,30)
        if not remainder_matches(initial,snapshot(a),position,amount):raise RuntimeError('Partial close changed another contract')
        old=AccountLease.objects.get(pk=a.pk).epoch
        child=supervisor.children[a.pk];child.terminate();child.wait(timeout=10)
        def recovered():
            try:r=json.loads((Path(settings.ACCOUNT_RUNTIME_ROOT)/'workspaces'/str(a.pk)/'runtime.json').read_text())
            except (OSError,ValueError):return False
            return (r.get('state')=='RUNNING' and not r.get('last_error') and r.get('epoch',0)>old
                and AccountLease.objects.filter(pk=a.pk,epoch=r['epoch'],expires_at__gt=timezone.now()).exists())
        wait_for(recovered,150)
        if ({r['request']['client_key'] for r in attempts(a)}!=original_keys or not reduced()
                or not remainder_matches(initial,snapshot(a),position,amount)):
            raise RuntimeError('Restart did not preserve exact remainder and original entries')
        record('partial remainder recovered without duplicate',broker=a.broker,remaining=evidence['remaining_volume'])
        send(mid+1,'Close TP1 here',mid+999999)
        if not remainder_matches(initial,snapshot(a),position,amount):raise RuntimeError('Wrong target changed exposure')
        send(mid+2,'Close TP1 here',mid)
        wait_for(lambda:next(r for r in attempts(a) if r['position_id']==position)['status']=='CLOSED',30)
        send(mid+3,'Close TP2 here',mid)
        wait_for(lambda:all(r['status']=='CLOSED' for r in attempts(a)),30)
        send(mid+4,'OPEN NEW GOLD BUYS')
        if len(attempts(a))!=4 or sum(r['status']=='FILLED' for r in attempts(a))!=2:
            raise RuntimeError('Consecutive new signal did not open its one pair')
        send(mid+5,'Close this here',mid+4)
        wait_for(lambda:len(attempts(a))==4 and all(r['status']=='CLOSED' for r in attempts(a)),30)
        final=snapshot(a)
        if final['positions'] or final['pending']:raise RuntimeError('Test exposure remains')
        record('partial reduction sequence settled',broker=a.broker,entries=4,positions=0,pending=0)
        finished=True
        return {a.pk:4}
    finally:
        if started and not finished:
            for offset,target in ((100,mid),(101,mid+4)):
                send(mid+offset,'Close this here',target)

"""Opt-in MT5 network outage on one already-running owner demo worker; sends no orders."""
import argparse
from datetime import datetime,timezone
import json
import os
from pathlib import Path
import subprocess
import sys
import time
from uuid import uuid4
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'web'))
os.environ.setdefault('DJANGO_SETTINGS_MODULE','config.settings')


def unchanged_exposure(before,after):
    def positions(s):return sorted(s['position_details'],key=lambda p:p['identifier'])
    return positions(before)==positions(after) and sorted(before['pending_tickets'])==sorted(after['pending_tickets'])


def recovered_sample(state,quote,restored):
    heartbeat=state.get('heartbeat')
    return (state.get('state')=='Listening for signals' and heartbeat is not None
            and datetime.fromisoformat(str(heartbeat))>=restored
            and quote.get('quote_status')=='FRESH_DEMO_QUOTE')


def wait_recovered(state,probe,restored,pump,seconds=240):
    # A fresh web heartbeat can precede completion of MT5's own synchronization.
    # Require two fresh broker observations rather than accepting that UI state alone.
    end=time.monotonic()+seconds;good=0
    while time.monotonic()<end:
        s=state();q=probe()
        if q.get('status')=='DEMO_IDENTITY_MISMATCH':raise RuntimeError('Demo identity changed')
        good=good+1 if recovered_sample(s,q,restored) else 0
        if good>=2:return s,q
        pump();time.sleep(1)
    raise RuntimeError('Worker and fresh broker connection did not recover within the bounded window')


def read_history(manifest,started):
    from django.conf import settings
    from operations.account_supervisor import private_env
    code="""import json,sys
from datetime import datetime,timezone
from types import SimpleNamespace
import MetaTrader5 as m
from demo_acceptance_probe import probe
from trading_app.p2.demo.account_history import history_window
v=json.load(sys.stdin);c=v['manifest'];assert probe(m,c,v['identity'],inspect_exposure=True).get('quote_status')=='FRESH_DEMO_QUOTE'
assert m.initialize(c['binding']['terminal_path'],timeout=5000)
try:
 from trading_app.p2.demo.account_adapter import identity_fingerprint
 import hmac
 a=m.account_info();assert a and a.trade_mode==m.ACCOUNT_TRADE_MODE_DEMO and a.server==c['settings']['expected_server']
 assert hmac.compare_digest(identity_fingerprint(SimpleNamespace(**c['settings']),a.login,v['identity'].encode()),c['binding']['identity_fingerprint'])
 deals=history_window(SimpleNamespace(module=m,source_clock=c['source_clock']),'history_deals_get',datetime.fromisoformat(v['started']),datetime.now(timezone.utc))
 assert deals is not None
 openings=[d for d in deals if d.entry in (0,2) and d.type in (0,1)]
 print(json.dumps({'opening_deals':len(openings),'total_deals':len(deals)}))
finally:m.shutdown()
"""
    env=private_env();env['PYTHONPATH']=str(ROOT/'src')+';'+str(ROOT/'web/scripts')
    p=subprocess.run([str(ROOT/'venv/Scripts/python.exe'),'-c',code],input=json.dumps(dict(manifest=manifest,identity=settings.ACCOUNT_FINGERPRINT_KEY,started=started)),capture_output=True,text=True,env=env,timeout=30,creationflags=subprocess.CREATE_NO_WINDOW)
    if p.returncode:raise RuntimeError('Independent broker-history read failed: '+p.stderr[-800:])
    history=json.loads(p.stdout)
    return history


def main(owner,account_id):
    import django;django.setup()
    from django.conf import settings
    from django.test import override_settings
    from operations.models import AccountConfiguration
    from operations.account_activity import activities
    from operations.account_supervisor import private_env
    from demo_pair_acceptance import read_demo
    from demo_network_outage import NetworkOutage
    cfg=AccountConfiguration.objects.select_related('account__owner').get(account_id=account_id,state='APPROVED',account__owner__username=owner,account__environment='demo')
    a=cfg.account
    if not a.owner.is_superuser:raise RuntimeError('Owner demo account required')
    state=lambda:activities([a])[str(a.pk)]
    if state()['state']!='Listening for signals':raise RuntimeError('Worker must already be listening')
    before=read_demo(cfg.manifest,inspect_exposure=True)
    if before.get('quote_status')!='FRESH_DEMO_QUOTE':raise RuntimeError('Fresh verified demo connection required')
    journal=Path(settings.ACCOUNT_RUNTIME_ROOT)/'workspaces'/str(a.pk)/'native.json'
    attempts=lambda:json.loads(journal.read_text())['attempts']
    before_keys=set(attempts())
    policy=json.dumps(cfg.manifest['settings'],sort_keys=True)
    lots=(a.lot_overrides,a.lot_revision)
    work=ROOT/'data/product_platform/acceptance'/('acceptance_demo_'+datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')+'_'+uuid4().hex[:6])
    work.mkdir()
    result=dict(broker=a.broker,scenario='existing positions, actual network outage, no test order sender',before=before,steps=[])
    def record(stage,**kwargs):
        result['steps'].append(dict(stage=stage,**kwargs));(work/'result.json').write_text(json.dumps(result,indent=2,default=str));print(stage,kwargs,flush=True)
    def pump():time.sleep(.5) # The installed host, not this test, owns recovery and leases.
    with override_settings(ACCOUNT_RUNTIME_ROOT=work/'runtime'):
        outage=NetworkOutage(a,cfg.manifest,pump,record)
    started=datetime.now(timezone.utc).isoformat()
    result.update(started=started,attempt_keys=sorted(before_keys))
    record('existing demo preflight',positions=before['positions'],pending=before['pending'],test_orders_sent=0)
    try:
        outage.prepare();outage.disconnect(a)
        restored=datetime.now(timezone.utc)
        s,after=wait_recovered(state,lambda:read_demo(cfg.manifest,inspect_exposure=True),restored,pump)
        result['after']=after;result['activity']=s
        if set(attempts())!=before_keys:raise RuntimeError('A channel entry arrived during the test; duplicate audit needs separate attribution')
        if not unchanged_exposure(before,after):raise RuntimeError('Exposure changed during outage; inspect broker history before concluding')
        history=read_history(cfg.manifest,started)
        if history['opening_deals']:raise RuntimeError('Unexpected opening deal in network-only window')
        cfg.refresh_from_db();a.refresh_from_db()
        if json.dumps(cfg.manifest['settings'],sort_keys=True)!=policy or (a.lot_overrides,a.lot_revision)!=lots:raise RuntimeError('Policy changed during test')
        record('existing worker recovered automatically',same_positions_and_protection=True,new_attempts=0,broker_history=history,risk_and_lots_unchanged=True)
    except Exception as error:
        record('verification incomplete',error=str(error));raise
    finally:
        outage.close();print('Evidence:',work,flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--run-demo',action='store_true',required=True);p.add_argument('--owner',required=True);p.add_argument('--account',required=True)
    args=p.parse_args();main(args.owner,args.account)

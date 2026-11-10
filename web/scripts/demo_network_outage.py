"""Bounded real per-terminal Windows firewall outage for isolated demo acceptance."""
import base64
from datetime import datetime, timezone
import json
from pathlib import Path
import subprocess
import sys
import time
from uuid import uuid4


class OfflineProof:
    def __init__(self):
        self.since=None;self.last=None;self.longest=0
    def observe(self,at,connected):
        if connected is not False:
            self.since=None;self.last=at;return
        if self.since is None or self.last is None or at-self.last>15:self.since=at
        self.last=at;self.longest=max(self.longest,at-self.since)


def observe_stream(data,folder):
    """Keep IPC open before the block: initialize itself requires broker access."""
    import hmac
    from types import SimpleNamespace
    import MetaTrader5 as m
    from reporting.mt5_source import running_terminal
    from trading_app.p2.demo.account_adapter import identity_fingerprint
    c=data['manifest'];path=Path(c['binding']['terminal_path']).resolve()
    if c['binding']['environment']!='demo':raise RuntimeError('Demo only')
    if not running_terminal(path) or not m.initialize(str(path),timeout=5000):
        raise RuntimeError('Observer needs a connected running demo terminal before outage')
    try:
        a=m.account_info();t=m.terminal_info()
        if (not a or not t or not t.connected or Path(t.path).resolve()!=path.parent
            or a.trade_mode!=m.ACCOUNT_TRADE_MODE_DEMO or a.server!=c['settings']['expected_server']
            or not hmac.compare_digest(identity_fingerprint(SimpleNamespace(**c['settings']),a.login,data['identity'].encode()),c['binding']['identity_fingerprint'])):
            raise RuntimeError('Observer demo identity verification failed')
        end=time.monotonic()+600
        while time.monotonic()<end and not (folder/'observer-stop').exists():
            t=m.terminal_info()
            if t and Path(t.path).resolve()!=path.parent:raise RuntimeError('Terminal identity changed')
            row=dict(at=datetime.now(timezone.utc).isoformat(),connected=bool(t.connected) if t else None)
            with (folder/'observations.jsonl').open('a',encoding='utf8') as out:out.write(json.dumps(row)+'\n')
            time.sleep(2)
    finally:m.shutdown()


class NetworkOutage:
    def __init__(self,account,manifest,pump,record):
        from django.conf import settings
        self.account=account;self.manifest=manifest;self.pump=pump;self.record=record
        self.root=Path(__file__).resolve().parents[2]
        self.folder=Path(settings.ACCOUNT_RUNTIME_ROOT).parent/'network'
        if not self.folder.parent.name.startswith('acceptance_demo_') or manifest['binding']['environment']!='demo':
            raise RuntimeError('Isolated demo acceptance required')
        self.folder.mkdir(exist_ok=False)
        self.request=self.folder/'request.json'
        self.request.write_text(json.dumps(dict(id=str(uuid4()),terminal=manifest['binding']['terminal_path'],
            install_root=str(settings.MT5_INSTALL_ROOT),environment='demo',seconds=240)),encoding='utf8')
        self.prepared=False
    def state(self):
        try:return json.loads((self.folder/'network-result.json').read_text(encoding='utf-8-sig'))
        except (OSError,ValueError):return {}
    def prepare(self):
        script=str(self.root/'web/scripts/demo_network_block.ps1').replace("'","''")
        request=str(self.request).replace("'","''")
        command=f"& '{script}' -RequestFile '{request}'"
        encoded=base64.b64encode(command.encode('utf-16le')).decode()
        launch=f"$ErrorActionPreference='Stop'; $p=Start-Process powershell.exe -Verb RunAs -WindowStyle Hidden -PassThru -ArgumentList @('-NoProfile','-WindowStyle','Hidden','-EncodedCommand','{encoded}'); $p.Id"
        print('Windows administrator approval needed for a 240-second block of this demo MT5 only.',flush=True)
        p=subprocess.Popen(['powershell.exe','-NoProfile','-Command',launch],stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,
                           creationflags=subprocess.CREATE_NO_WINDOW)
        end=time.monotonic()+180
        while p.poll() is None and time.monotonic()<end:self.pump()
        if p.poll() is None:
            (self.folder/'network-abort').write_text('Approval timed out')
            p.terminate()
            p.communicate(timeout=10)
            raise RuntimeError('Windows approval timed out; no test orders sent')
        _,error=p.communicate()
        if p.returncode:raise RuntimeError('Windows elevation was not granted: '+error[-1000:])
        self.prepared=True
        end=time.monotonic()+45
        while time.monotonic()<end:
            s=self.state()
            if s.get('state')=='ARMED':return
            if s.get('state') in ('ERROR','CLEANUP_REQUIRED','RESTORED'):raise RuntimeError('Network helper could not arm: '+str(s))
            self.pump()
        raise RuntimeError('Elevated network helper did not arm; no test order should be sent')
    def start_observer(self):
        from django.conf import settings
        from operations.account_supervisor import private_env
        env=private_env();env['PYTHONPATH']=str(self.root/'src')+';'+str(self.root/'web')
        self.observer=subprocess.Popen([str(self.root/'venv/Scripts/python.exe'),__file__,'--observe-stream',str(self.folder)],
            stdin=subprocess.PIPE,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE,text=True,env=env,creationflags=subprocess.CREATE_NO_WINDOW)
        self.observer.stdin.write(json.dumps(dict(manifest=self.manifest,identity=settings.ACCOUNT_FINGERPRINT_KEY)))
        self.observer.stdin.close()
        end=time.monotonic()+15
        while time.monotonic()<end:
            if self.observer.poll() is not None:raise RuntimeError('Observer failed: '+self.observer.stderr.read()[-800:])
            rows=self.observations()
            if rows and rows[-1]['connected'] is True:return
            self.pump()
        raise RuntimeError('Observer did not confirm initial connection')
    def observations(self):
        try:lines=(self.folder/'observations.jsonl').read_text(encoding='utf8').splitlines()
        except OSError:return []
        rows=[]
        for line in lines:
            try:rows.append(json.loads(line))
            except ValueError:pass # Last append may still be in progress.
        return rows
    def disconnect(self,account):
        if account.pk!=self.account.pk:raise RuntimeError('Wrong network-test account')
        self.start_observer()
        (self.folder/'network-go').write_text('start')
        proof=OfflineProof();end=time.monotonic()+285;seen=False;consumed=0
        while time.monotonic()<end:
            state=self.state().get('state')
            if state=='BLOCKING':seen=True
            if state=='RESTORED':break
            if state in ('ERROR','CLEANUP_REQUIRED'):raise RuntimeError('Network helper failure: '+str(self.state()))
            rows=self.observations()
            for row in rows[consumed:]:proof.observe(datetime.fromisoformat(row['at']).timestamp(),row.get('connected'))
            consumed=len(rows)
            if self.observer.poll() is not None:raise RuntimeError('Network observer ended unexpectedly')
            self.pump()
        else:raise RuntimeError('Network helper did not restore in bounded time')
        if not seen or proof.longest<180:raise RuntimeError('Fewer than 180 seconds of confirmed broker network disconnection')
        self.record('actual broker network outage verified',broker=account.broker,observed_offline_seconds=round(proof.longest,1),firewall_removed=True)
    def close(self):
        # Restore networking before waiting on observer shutdown, even if IPC is stuck.
        (self.folder/'network-abort').write_text('restore')
        (self.folder/'observer-stop').write_text('stop')
        if getattr(self,'observer',None) is not None:
            try:self.observer.wait(timeout=10)
            except subprocess.TimeoutExpired:
                self.observer.terminate();self.observer.wait(timeout=10)
        if not self.prepared:return
        end=time.monotonic()+30
        while time.monotonic()<end:
            if self.state().get('state')=='RESTORED':return
            if self.state().get('state')=='CLEANUP_REQUIRED':break
            self.pump()
        raise RuntimeError('Verify firewall cleanup; independent cleanup task remains scheduled')


if __name__=='__main__':
    if len(sys.argv)!=3 or sys.argv[1]!='--observe-stream':raise SystemExit('Read-only child mode required')
    observe_stream(json.load(sys.stdin),Path(sys.argv[2]))

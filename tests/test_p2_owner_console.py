from datetime import UTC, datetime, timedelta
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest import TestCase, mock
from uuid import uuid4

from trading_app.services import p2_owner_console as console
from trading_app.p2.storage.journal import atomic_json
from trading_app.p2.storage.journal import WriterLock


# A separate process exercises real Windows OS locks, heartbeat publication and
# graceful exit. It has no MT5 imports, credentials, Telegram client or order API.
STAND_IN = '''
from datetime import UTC, datetime
from pathlib import Path
import sys, time
from trading_app.p2.storage.journal import WriterLock, atomic_json
root, command = Path(sys.argv[1]), sys.argv[2]
report = root/'data/p2/reports/demo_controller.json'
def stamp():return datetime.now(UTC).isoformat()
start=stamp()
def publish(state):
    atomic_json(report,dict(state=state,heartbeat_at=stamp(),started_at=start,telegram_connected_once=True))
with WriterLock(root/'.secrets/p2/demo.lock'):
    stop=root/'data/p2/demo/owner_demo/stop_request.json'
    if command=='resume':
        if (root/'refuse').exists():print('P2_TEST_RECOVERY_FAILED: synthetic',flush=True);sys.exit(2)
        (root/'data/p2/demo/owner_demo/engine.stop').unlink(missing_ok=True)
        atomic_json(root/'data/p2/reports/demo_restart.json',dict(status='P2_DEMO_RESTART_CHECK_PASSED',checked_at=stamp()))
        publish('STOPPED')
    else:
        stop.unlink(missing_ok=True)
        while not stop.exists():
            publish('CONNECTED_IDLE');time.sleep(.1)
        publish('STOPPED')
'''


class OwnerConsoleTests(TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))

    def test_complete_lifecycle_with_external_process(self):
        root=self.root
        terminal=root/'terminal64.exe'
        terminal.touch()
        children=[]
        def launch(root, verb, terminal, log):
            with log.open('wb') as stream:
                child=subprocess.Popen([sys.executable,'-c',STAND_IN,str(root),verb],stdout=stream,stderr=subprocess.STDOUT)
            children.append(child)
            return child
        self.enterContext(mock.patch.object(console,'cli',launch))
        def send(action, key=None):
            return console.submit(root,action,terminal,key or str(uuid4()),'owner')['result']
        try:
            token=str(uuid4())
            assert send('start',token)=='START_ACCEPTED_CHECK_HEARTBEAT'
            assert send('start',token)=='START_ACCEPTED_CHECK_HEARTBEAT'
            assert send('start')=='CONTROLLER_OR_CHECK_ACTIVE'
            assert send('resume')=='STOP_AND_CONFIRM_EXIT_FIRST'
            first=console.snapshot(root)
            assert first['exclusive_lock'] and first['state']=='CONNECTED_IDLE'
            assert send('restart')=='START_ACCEPTED_CHECK_HEARTBEAT'
            assert children[0].wait(3)==0 and len(children)==2
            assert console.snapshot(root)['started']!=first['started']
            assert send('stop')=='STOP_REQUESTED_CHECK_EXIT'
            children[-1].wait(3)
            assert not console.snapshot(root)['exclusive_lock']
            halt=console.paths(root)['engine'].with_suffix('.stop')
            atomic_json(halt,{'stopped':True})
            assert send('start')=='SAVED_HALT_CHECK_RECOVERY'
            (root/'refuse').touch()
            assert send('resume')=='P2_TEST_RECOVERY_FAILED'
            assert halt.exists()
            (root/'refuse').unlink()
            assert send('resume')=='P2_DEMO_RESTART_CHECK_PASSED'
            assert console.snapshot(root)['state']=='STOPPED'
            assert [p.poll() for p in children]==[0,0,2,0]
        finally:
            console.request_stop(root)
            for child in children:
                if child.poll() is None:
                    child.terminate();child.wait()


    def test_stale_status_recovery_and_lock_are_distinct(self):
        root=self.root
        old=(datetime.now(UTC)-timedelta(minutes=20)).isoformat()
        atomic_json(console.paths(root)['report'],{'state':'CONNECTED_IDLE','heartbeat_at':old})
        assert console.snapshot(root)['state']=='STALE_PROCESS'
        terminal=root/'terminal64.exe';terminal.touch()
        with WriterLock(root/'.secrets/p2/demo.lock'):
            assert console.snapshot(root)['exclusive_lock']
            assert console.submit(root,'start',terminal,str(uuid4()),'owner')['result']=='CONTROLLER_OR_CHECK_ACTIVE'
        assert console.submit(root,'start',terminal,str(uuid4()),'owner')['result']=='CHECK_RECOVERY_BEFORE_START'


    def test_readonly_messages_filter_deleted_blocked_and_expired(self):
        from trading_app.services import p2_owner_evidence as history
        current=datetime.now(UTC)
        def row(i, observed, alias='vip'):
            return dict(key=f'source:{i}',revision=str(i), provider_id=alias,
                        observation=dict(message_id=i,observed_at=observed.isoformat(),published_at=observed.isoformat(),
                                         text='synthetic message',kind='NEW',capture_mode='LIVE_CAPTURE'))
        journal=self.root/'data/p2/raw/journal.jsonl'
        rows=[row(1,current),row(2,current),row(3,current-timedelta(days=30)),row(4,current,'blocked')]
        atomic_json(journal,dict(version=1,rows=rows,redact=['source:2'],blocked=['blocked']))
        self.enterContext(mock.patch.object(history,'load_retention_days',lambda root:10))
        self.enterContext(mock.patch.object(history,'observation_from_row',lambda row:row))
        from types import SimpleNamespace
        self.enterContext(mock.patch.object(history,'parse_observation',lambda *_:SimpleNamespace(side=None,action='NONE')))
        before=journal.read_bytes()
        result=history.evidence(self.root,'',1)
        assert result['total']==1 and result['items'][0]['id']==1
        day=history.evidence(self.root,'',1,coverage=True)['days'][0]
        self.assertEqual((day['messages'],day['live'],day['entry_evidence']),(1,1,0))
        assert history.evidence(self.root,'2',1)['total']==0 and journal.read_bytes()==before


    def test_delayed_web_start_cannot_erase_newer_stop(self):
        from trading_app.services.p2_demo_run import clear_start_stop_request
        token=str(uuid4())
        folder=self.root/'.secrets/p2/panel'
        marker=console.paths(self.root)['stop_request']
        row=dict(at=(datetime.now(UTC)-timedelta(minutes=1)).isoformat(),request_id=token,stop_epoch=None)
        atomic_json(folder/(token+'.json'),row);atomic_json(folder/'last.json',row)
        console.request_stop(self.root)
        with mock.patch.dict('os.environ',P2_PANEL_RUN_REQUEST=token):
            with self.assertRaisesRegex(ValueError,'P2_DEMO_PANEL_START_CANCELLED'):
                clear_start_stop_request(self.root,marker)
        self.assertTrue(marker.exists())


    def test_terminal_exclusion_is_per_installation(self):
        from trading_app.p2.demo.account_session import terminal_session_lock
        base=self.root/'account-workspaces'
        with terminal_session_lock(base,self.root/'exness'/'terminal64.exe'):
            with self.assertRaisesRegex(RuntimeError,'P2_ALREADY_RUNNING'):
                with terminal_session_lock(base,self.root/'exness'/'terminal64.exe'):
                    self.fail('second execution session entered')
            with terminal_session_lock(base,self.root/'icmarkets'/'terminal64.exe'):
                pass

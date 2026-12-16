from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from django.test import SimpleTestCase
from .account_activity import activity, activities


class ActivityClockTests(SimpleTestCase):
    def test_remote_observation_redacts_private_data_and_rejects_stale_or_wrong_identity(self):
        import json
        from tempfile import TemporaryDirectory
        from uuid import uuid4
        from .runtime_observation import observation
        key=str(uuid4())
        now=datetime.now(timezone.utc)
        data=dict(account_id=key,state='RUNNING',epoch=3,heartbeat_at=now.isoformat())
        with TemporaryDirectory() as temp:
            root=Path(temp).resolve()
            path=root/'workspaces'/key/'runtime.json'
            path.parent.mkdir(parents=True)
            self.assertIsNone(observation(root,key,now))
            path.write_text(json.dumps(dict(data,last_error='private')))
            self.assertEqual(observation(root,key,now),data)
            self.assertIsNone(observation(root,key,now+timedelta(seconds=45)))
            self.assertIsNone(observation(root,key,now-timedelta(seconds=1)))
            path.write_text(json.dumps(dict(data,account_id=str(uuid4()))))
            self.assertIsNone(observation(root,key,now))
            path.write_text('{')
            self.assertIsNone(observation(root,key,now))

    def test_collector_integer_routes_match_reviewed_streams_only_when_fresh(self):
        now=datetime(2026,11,8,16,tzinfo=timezone.utc)
        account=SimpleNamespace(pk='fixture')
        cases=[(1,0,'COLLECTING','Listening for signals'),
               (2,0,'COLLECTING','Waiting for Telegram publisher'),
               ('1',0,'COLLECTING','Waiting for Telegram publisher'),
               (True,0,'COLLECTING','Waiting for Telegram publisher'),
               (1,46,'COLLECTING','Waiting for Telegram publisher'),
               (1,-1,'COLLECTING','Waiting for Telegram publisher'),
               (1,0,'FAILED','Waiting for Telegram publisher'),
               (1,0,'WAITING_FOR_GATEWAY','Waiting for Telegram publisher')]
        for stream,age,state,expected in cases:
            with self.subTest(stream=stream,age=age,state=state), \
                 patch('operations.account_activity.AccountRuntimeControl.objects') as controls, \
                 patch('operations.account_activity.AccountLease.objects') as leases, \
                 patch('operations.account_activity.AccountProcess.objects') as processes, \
                 patch('operations.account_activity.LiveSignalDelivery.objects') as deliveries, \
                 patch('operations.publisher_setup.reviewed_routes',return_value=({}, {'fixture':{1}},set(),[])), \
                 patch('operations.account_activity.timezone.now',return_value=now), \
                 patch('operations.account_activity.runtime_root',return_value=Path('fixture')), \
                 patch('operations.account_activity.read_private',side_effect=[
                     {'heartbeat_at':(now-timedelta(seconds=age)).isoformat(),'state':state,'routes':{'-123':stream},'pending':215},
                     {'heartbeat_at':now.isoformat(),'state':'RUNNING','account_id':'fixture','epoch':2},
                     {'execution_paused':False}]):
                controls.filter.return_value.annotate.return_value.values_list.return_value=[('fixture','running',8,True)]
                leases.filter.return_value.values_list.return_value=[('fixture',2,None,None)]
                processes.filter.return_value=[SimpleNamespace(account_id='fixture',state='RUNNING',revision=8,code='PROCESS_ALIVE_READINESS_SEPARATE')]
                deliveries.filter.return_value.values_list.return_value.annotate.return_value=[]
                result=activities([account],include_access=False)['fixture']
                self.assertEqual(result['state'],expected)
                self.assertEqual(result['execution_connected'],expected=='Listening for signals')
                self.assertFalse(result['resume_pending'])
                if state=='WAITING_FOR_GATEWAY':
                    self.assertIn('Messages queued: 215',result['message'])

    def status(self, heartbeat, *, paused=False, lease=True):
        started=datetime(2026,11,8,16,tzinfo=timezone.utc)
        finished=started+timedelta(milliseconds=200)
        with patch('operations.account_activity.runtime_root',return_value=Path('fixture')), \
             patch('operations.account_activity.read_private',side_effect=[
                 {'state':'RUNNING','heartbeat_at':heartbeat.isoformat()},
                 {'execution_paused':paused}]), \
             patch('operations.account_activity.timezone.now',return_value=finished):
            return activity(SimpleNamespace(pk='test'),started,True,lease,None,0,{'channel'},{'channel'})['state']

    def test_heartbeat_published_during_request_remains_fresh(self):
        self.assertEqual(self.status(datetime(2026,11,8,16,tzinfo=timezone.utc)+timedelta(milliseconds=100)),
                         'Listening for signals')

    def test_future_and_stale_heartbeats_are_not_listening(self):
        now=datetime(2026,11,8,16,tzinfo=timezone.utc)
        for heartbeat in (now+timedelta(seconds=1),now-timedelta(seconds=45)):
            with self.subTest(heartbeat=heartbeat):
                self.assertEqual(self.status(heartbeat),'Waiting for worker')

    def test_pause_and_missing_lease_still_prevent_listening(self):
        now=datetime(2026,11,8,16,tzinfo=timezone.utc)
        self.assertEqual(self.status(now,paused=True),'Execution paused')
        self.assertEqual(self.status(now,lease=False),'Waiting for worker')

    def test_account_epoch_pause_routes_and_blockers_share_one_contract(self):
        now=datetime(2026,11,8,16,tzinfo=timezone.utc)
        account=SimpleNamespace(pk='fixture')
        base={'state':'RUNNING','heartbeat_at':now.isoformat(),'account_id':'fixture','epoch':2}
        cases=[({},False,True,None,{}, {'channel'},{'channel'},'Disabled'),
               ({},True,True,None,{}, {'channel'},{'channel'},'Listening for signals'),
               ({'epoch':1},True,True,None,{}, {'channel'},{'channel'},'Waiting for worker'),
               ({'state':'WAITING_FOR_MT5'},True,True,None,{}, {'channel'},{'channel'},'Waiting for MT5'),
               ({'state':'WAITING_FOR_GATEWAY'},True,True,None,{}, {'channel'},{'channel'},'Waiting for gateway'),
               ({},True,True,SimpleNamespace(state='RECOVER_WAIT',code='WAITING_FOR_MT5_OBSERVATION'),{}, {'channel'},{'channel'},'Waiting for MT5'),
               ({'account_id':'other'},True,True,None,{}, {'channel'},{'channel'},'Waiting for worker'),
               ({'heartbeat_at':'broken'},True,True,None,{}, {'channel'},{'channel'},'Waiting for worker'),
               ({},True,True,None,{'execution_paused':True},{'channel'},{'channel'},'Execution paused'),
               ({},True,True,None,{'mode':'WAITING_FOR_MT5','last_error':'ACCOUNT_INFO_UNAVAILABLE'},{'channel'},{'channel'},'Waiting for MT5'),
               ({},True,True,None,{},set(),set(),'No signal route'),
               ({},True,True,None,{}, {'channel'},set(),'Waiting for Telegram publisher'),
               ({},True,True,SimpleNamespace(state='RECOVERING',code='READ_ONLY_RECOVERY_STARTED'),{}, {'channel'},{'channel'},'Recovering connection'),
               ({},True,True,SimpleNamespace(state='RECOVER_WAIT',code='WAITING_FOR_READ_ONLY_RECOVERY'),{}, {'channel'},{'channel'},'Waiting for recovery'),
               ({},True,True,SimpleNamespace(state='RECOVER_WAIT',code='WAITING_FOR_GATEWAY_RECOVERY'),{}, {'channel'},{'channel'},'Waiting for gateway'),
               ({},True,True,SimpleNamespace(state='RECOVER_WAIT',code='WAITING_FOR_BROKER_RECOVERY'),{}, {'channel'},{'channel'},'Waiting for MT5'),
               ({},True,True,SimpleNamespace(state='BLOCKED',code='ACCOUNT_UNCERTAIN'),{}, {'channel'},{'channel'},'Needs attention')]
        for changes,desired,lease,proc,report,routes,published,expected in cases:
            with self.subTest(expected=expected,changes=changes),patch('operations.account_activity.runtime_root',return_value=Path('fixture')),patch('operations.account_activity.read_private',side_effect=[{**base,**changes},report]),patch('operations.account_activity.timezone.now',return_value=now):
                result=activity(account,now,desired,lease,proc,0,routes,published,expected_epoch=2)
                self.assertEqual(result['state'],expected)
                self.assertEqual(result['execution_connected'],expected=='Listening for signals')
                self.assertEqual(result['requested_state'],'running' if desired else 'stopped')

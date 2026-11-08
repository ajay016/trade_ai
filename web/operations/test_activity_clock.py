from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from django.test import SimpleTestCase
from .account_activity import activity


class ActivityClockTests(SimpleTestCase):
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

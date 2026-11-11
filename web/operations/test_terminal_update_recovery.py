from datetime import datetime,timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock
from .terminal_update_recovery import expired_update_marker,recover_expired_update_launch


class UpdateRecoveryTests(TestCase):
    def setUp(self):
        self.temp=TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name);self.path=self.root/'terminal64.exe'
        self.now=datetime(2026,11,12,1,50)
        self.cfg=self.root/('signaldesk-'+'a'*32+'.ini')
        self.log=self.root/'logs'/'20261112.log';self.log.parent.mkdir()
        self.update=f'X\t0\t01:41:00.000\tLiveUpdate\tstart /update /path:"{self.root}" /config:"{self.cfg.name}"'
        self.missing=f'X\t2\t01:41:30.000\tTerminal\tcannot load config "{self.cfg}" at start'
        self.write(self.update,self.missing)
    def write(self,*rows):self.log.write_text('\n'.join(rows),encoding='utf-16')

    def test_exact_missing_update_config_is_recycled_once(self):
        self.assertIsNotNone(expired_update_marker(self.path,now=self.now))
        recycle=Mock()
        for expected in (True,False):
            self.assertEqual(recover_expired_update_launch(self.path,self.root/'workspace',now=self.now,recycle=recycle),expected)
        recycle.assert_called_once_with(self.path)

    def test_no_generic_disconnect_or_authenticated_session_restart(self):
        for rows in ((self.missing,), (self.update,), (self.update,self.missing,'authorized on Fixture'),
                     (self.update,self.missing,'trading has been enabled')):
            self.write(*rows)
            self.assertIsNone(expired_update_marker(self.path,now=self.now))

    def test_existing_config_old_event_future_event_and_other_path_are_rejected(self):
        self.cfg.write_text('fixture')
        self.assertIsNone(expired_update_marker(self.path,now=self.now));self.cfg.unlink()
        self.assertIsNone(expired_update_marker(self.path,now=self.now+timedelta(hours=2)))
        self.assertIsNone(expired_update_marker(self.path,now=self.now-timedelta(hours=2)))
        self.write(self.update,self.missing.replace(str(self.cfg),str(self.root/'other' /self.cfg.name)))
        self.assertIsNone(expired_update_marker(self.path,now=self.now))

    def test_uncertain_restart_is_not_repeated(self):
        recycle=Mock(side_effect=RuntimeError('fixture'))
        with self.assertRaises(RuntimeError):
            recover_expired_update_launch(self.path,self.root/'workspace',now=self.now,recycle=recycle)
        self.assertFalse(recover_expired_update_launch(self.path,self.root/'workspace',now=self.now,recycle=recycle))
        recycle.assert_called_once()

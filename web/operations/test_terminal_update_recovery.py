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

    def test_update_crossing_midnight_recovers_from_two_journals_once(self):
        self.log.with_name('20261111.log').write_text(
            self.update.replace('01:41:00.000','23:59:50.000'),encoding='utf-16')
        self.write(self.missing.replace('01:41:30.000','00:00:10.000'))
        recycle=Mock()
        for expected in (True,False):
            self.assertEqual(recover_expired_update_launch(self.path,self.root/'workspace',
                now=datetime(2026,11,12,0,1),recycle=recycle),expected)
        recycle.assert_called_once_with(self.path)

    def test_invalid_or_incomplete_timestamp_never_crashes_or_recycles(self):
        for stamp in ('25:61:90.000','01:41:30.1234567','incomplete'):
            with self.subTest(stamp=stamp):
                self.write(self.update,self.missing.replace('01:41:30.000',stamp))
                recycle=Mock()
                self.assertFalse(recover_expired_update_launch(self.path,self.root/'workspace',
                    now=self.now,recycle=recycle))
                recycle.assert_not_called()

    def test_old_update_does_not_authorize_a_new_missing_config(self):
        self.write(self.update.replace('01:41:00.000','00:01:00.000'),self.missing)
        self.assertIsNone(expired_update_marker(self.path,now=self.now))

    def test_new_day_authorization_prevents_recycling_previous_day_failure(self):
        self.log.with_name('20261111.log').write_text('\n'.join((
            self.update.replace('01:41:00.000','23:59:00.000'),
            self.missing.replace('01:41:30.000','23:59:30.000'))),encoding='utf-16')
        self.write('X\t0\t00:00:01.000\tNetwork\tauthorized on Fixture')
        recycle=Mock()
        self.assertFalse(recover_expired_update_launch(self.path,self.root/'workspace',
            now=datetime(2026,11,12,0,1),recycle=recycle))
        recycle.assert_not_called()

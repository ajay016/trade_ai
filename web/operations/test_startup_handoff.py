from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import Mock, patch
from django.test import SimpleTestCase
from .enrollment_probe import wait_config


class StartupHandoffTests(SimpleTestCase):
    def exercise(self, *, handoff=True, launch_at=24, wrong_marker=False):
        with TemporaryDirectory() as folder:
            root=Path(folder);(root/'logs').mkdir()
            terminal=root/'terminal64.exe';cfg=root/'signaldesk-unique.ini'
            log=root/'logs'/'20261111.log';clock=[0.0]
            marker='other.ini' if wrong_marker else cfg.name
            def write():
                lines=[f'Startup successfully initialized from start config {cfg}']
                if handoff:lines.append(f'LiveUpdate start /update /path:"{root}" /config:"{marker}"')
                if launch_at is not None and clock[0]>=launch_at:lines.append(f'Terminal launched with {cfg}')
                log.write_text('\n'.join(lines),encoding='utf-16')
                (root/'logs'/'metaeditor.log').write_text('not terminal readiness',encoding='utf-16')
            def sleep(seconds):clock[0]+=seconds;write()
            write()
            process=SimpleNamespace(poll=Mock(side_effect=lambda:0 if handoff else None))
            with patch('operations.enrollment_probe.time.monotonic',side_effect=lambda:clock[0]),patch('operations.enrollment_probe.time.sleep',side_effect=sleep):
                wait_config(terminal,process,cfg)
            return clock[0]

    def test_update_successor_can_launch_after_original_twenty_two_second_window(self):
        self.assertGreaterEqual(self.exercise(),24)

    def test_parsed_config_without_terminal_launch_never_confirms_readiness(self):
        with self.assertRaisesRegex(ValueError,'PORTABLE_START_NOT_CONFIRMED'):
            self.exercise(launch_at=None)

    def test_plain_startup_still_has_short_bound(self):
        with self.assertRaisesRegex(ValueError,'PORTABLE_START_NOT_CONFIRMED'):
            self.exercise(handoff=False,launch_at=24)

    def test_another_config_handoff_does_not_authorize_exited_process(self):
        with self.assertRaisesRegex(ValueError,'PORTABLE_START_EXITED'):
            self.exercise(wrong_marker=True)

    def test_quick_startup_remains_supported(self):
        self.assertLess(self.exercise(handoff=False,launch_at=2),5)

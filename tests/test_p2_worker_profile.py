from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from trading_app.services import p2_account_worker_profile as runner


class WorkerProfileTests(TestCase):
    def test_profiles_preserve_success_failure_and_interrupt_status(self):
        with TemporaryDirectory() as folder:
            output=Path(folder)/'worker.prof'
            for code in (0,1,130):
                with patch.object(runner,'worker_main',return_value=code) as main:
                    self.assertEqual(runner.main(['--profile-output',str(output),'run','--secrets-stdin']),code)
                    main.assert_called_once_with(['run','--secrets-stdin'])
                    self.assertGreater(output.stat().st_size,0)

    def test_system_exit_is_not_swallowed(self):
        with TemporaryDirectory() as folder,patch.object(runner,'worker_main',side_effect=SystemExit(2)):
            output=Path(folder)/'worker.prof'
            with self.assertRaises(SystemExit) as error:runner.main(['--profile-output',str(output),'run'])
            self.assertEqual(error.exception.code,2);self.assertTrue(output.exists())

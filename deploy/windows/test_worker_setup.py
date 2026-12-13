"""Exercise the bootstrap's actual PowerShell to Python handoff without installing anything."""
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest


@unittest.skipUnless(os.name == 'nt', 'Windows PowerShell bootstrap')
class WorkerSetupTests(unittest.TestCase):
    def run_setup(self, *, update, installed):
        temp = TemporaryDirectory(prefix='tradehum setup ')
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        state = root / 'state' / 'host.dpapi'
        if installed:
            state.parent.mkdir()
            state.write_bytes(b'fixture')
        source = Path(__file__).resolve().parents[2] / 'web/operations/Setup.ps1'
        body = source.read_text().replace('#Requires -RunAsAdministrator', '')
        # Isolate the file system and all-users Python lookup. Fail the test
        # rather than invoking any dependency installer.
        body = body.replace(r"'C:\ProgramData\TradeHum\worker'", '$PSScriptRoot')
        body = body.replace(r'"$worker\env\Scripts\python.exe"', '$env:TEST_PYTHON')
        body = body.replace("(Get-ItemProperty -LiteralPath $key -ErrorAction SilentlyContinue).ExecutablePath",
                            '$env:TEST_PYTHON')
        body = body.replace("        curl.exe ", "        throw 'Unexpected installer download'\n        curl.exe ")
        (root/'Setup.ps1').write_text(body)
        (root/'worker_download.py').write_text(
            "import sys\nassert sys.flags.isolated\n"
            "if len(sys.argv)>1:\n"
            "    assert sys.argv[1:]==['--update'] and sys.stdin.readline().strip()=='worker.fixture'\n"
            "    print('Update handoff')\n"
            "else:print('Pairing handoff')\n")
        line = r'''& "$env:SystemRoot\System32\WindowsPowerShell\v1.0\powershell.exe" -NoProfile -ExecutionPolicy RemoteSigned -File "$env:TEST_DIR\Setup.ps1"'''
        if update:
            line = "'worker.fixture' | " + line + ' -Update'
        return subprocess.run(['powershell.exe', '-NoProfile', '-Command', line + '; exit $LASTEXITCODE'],
            capture_output=True, text=True, timeout=30, env={**os.environ, 'TEST_DIR':str(root), 'TEST_PYTHON':sys.executable})

    def test_existing_worker_receives_grant_over_stdin(self):
        result = self.run_setup(update=True, installed=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('Update handoff',result.stdout)

    def test_new_worker_uses_registered_interpreter(self):
        result = self.run_setup(update=False, installed=False)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('Pairing handoff', result.stdout)

    def test_cannot_cross_install_or_update_paths(self):
        self.assertIn('already enrolled', self.run_setup(update=False, installed=True).stderr)
        self.assertIn('requires an enrolled', self.run_setup(update=True, installed=False).stderr)

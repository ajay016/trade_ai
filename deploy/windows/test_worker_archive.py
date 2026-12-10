"""Exercise the installer archive step against actual Windows directory locks."""
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest


@unittest.skipUnless(os.name == "nt", "Windows directory sharing semantics required")
class WorkerArchiveTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.source = Path(temp.name, "worker")
        self.source.mkdir()
        (self.source / "marker").write_text("original")
        self.backup = self.source.with_name("worker-retired")

    def archive(self, seconds):
        script = """
$ErrorActionPreference = 'Stop'
$ast = [Management.Automation.Language.Parser]::ParseFile($env:INSTALLER, [ref]$null, [ref]$null)
$fn = $ast.Find({param($n) $n -is [Management.Automation.Language.FunctionDefinitionAst] -and $n.Name -eq 'Move-RetiredWorkerFolder'}, $true)
. ([scriptblock]::Create($fn.Extent.Text))
Move-RetiredWorkerFolder $env:SOURCE_DIR $env:BACKUP_DIR ([int]$env:WAIT_SECONDS)
"""
        return subprocess.run(["powershell.exe", "-NoProfile", "-Command", script],
                              env={**os.environ, "INSTALLER": str(Path(__file__).with_name("Install-Worker.ps1").resolve()),
                                   "SOURCE_DIR": str(self.source), "BACKUP_DIR": str(self.backup),
                                   "WAIT_SECONDS": str(seconds)}, capture_output=True, text=True, timeout=20)

    def hold_folder(self, seconds):
        proc = subprocess.Popen([getattr(sys, '_base_executable', sys.executable), "-c", f"import time; print('ready', flush=True); time.sleep({seconds})"],
                                cwd=self.source, stdout=subprocess.PIPE, text=True)
        self.addCleanup(proc.stdout.close)
        self.addCleanup(proc.wait)
        self.addCleanup(proc.terminate)
        self.assertEqual(proc.stdout.readline().strip(), "ready")

    def test_lock_released_during_install(self):
        self.hold_folder(3)
        result = self.archive(10)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual((self.backup / "marker").read_text(), "original")
        self.assertFalse(self.source.exists())

    def test_persistent_lock_preserves_source_for_retry(self):
        self.hold_folder(30)
        result = self.archive(1)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("restart this worker PC", result.stderr)
        self.assertTrue((self.source / "marker").exists())
        self.assertFalse(self.backup.exists())

    def test_existing_archive_is_preserved(self):
        self.backup.mkdir()
        result = self.archive(1)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("already has a backup", result.stderr)
        self.assertTrue((self.source / "marker").exists())
        self.assertFalse((self.backup / "marker").exists())


if __name__ == "__main__":
    unittest.main()

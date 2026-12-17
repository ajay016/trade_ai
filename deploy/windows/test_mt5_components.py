"""Run the maintenance script on disposable folders only. No broker login or MT5 launch."""
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
import unittest
from uuid import uuid4


@unittest.skipUnless(os.name == "nt", "Windows PowerShell required")
class ComponentRepairTests(unittest.TestCase):
    def setUp(self):
        self.base = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.target = self.base / "terminals" / uuid4().hex
        self.source = self.target.with_name(uuid4().hex)
        self.key = hashlib.md5(str(self.target).upper().encode("utf-16-le"), usedforsecurity=False).hexdigest().upper()
        self.folder = self.base / "profiles" / self.key
        self.previous = self.folder / "liveupdate.interrupted"
        self.reviewed = self.folder / "liveupdate.reviewed"
        for path in (self.previous, self.folder / "liveupdate", self.target, self.source):
            path.mkdir(parents=True)
        self.marker = self.folder / "origin.txt"
        self.marker.write_text(str(self.target), encoding="utf-16")
        (self.previous / "kept").write_text("prior")
        (self.folder / "liveupdate" / "terminal64.exe").write_bytes(b"current")
        self.script = self.base / "inspect.ps1"
        text = Path(__file__).with_name("Repair-MT5Components.ps1").read_text()
        for assignment, directory in [("$root = ", "terminals"), ("$roaming = ", "profiles")]:
            line, = [row for row in text.splitlines() if row.startswith(assignment)]
            text = text.replace(line, assignment + "'" + str(self.base / directory).replace("'", "''") + "'")
        self.script.write_text(text, encoding="utf-8-sig")

    def invoke(self, apply=True, minimum=6230):
        # Windows PowerShell must resolve its own signature module even if the
        # developer ran Python from a PowerShell 7 host.
        env = {k: v for k, v in os.environ.items() if k.upper() != "PSMODULEPATH"}
        return subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-File", str(self.script),
                               "-TargetId", self.target.name, "-SourceId", self.source.name,
                               "-RequiredBuild", str(minimum), *(["-Apply"] if apply else [])],
                              capture_output=True, text=True, timeout=100, env=env, creationflags=subprocess.CREATE_NO_WINDOW)

    def test_foreign_profile(self):
        self.marker.write_text(str(self.source), encoding="utf-16")
        result = self.invoke()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("another installation", result.stderr)
        self.assertTrue(self.previous.is_dir())

    def test_invalid_terminal(self):
        (self.target / "terminal64.exe").write_bytes(b"unsigned")
        result = self.invoke()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Unverified MetaQuotes", result.stderr)
        self.assertTrue(self.previous.is_dir())

    @unittest.skipUnless(os.getenv("TRADEHUM_TEST_MT5_COMPONENTS"), "Signed MT5 reference required")
    def test_signed_components_and_preserved_backups(self):
        installed = Path(os.environ["TRADEHUM_TEST_MT5_COMPONENTS"])
        pair = ("MetaEditor64.exe", "metatester64.exe")
        for name in ("terminal64.exe", *pair):
            shutil.copyfile(installed / name, self.source / name)
        shutil.copyfile(self.source / "terminal64.exe", self.target / "terminal64.exe")
        result = self.invoke(apply=False)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse((self.target / pair[0]).exists())
        self.assertTrue(self.previous.is_dir())
        result = self.invoke(minimum=65535)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Insufficient build", result.stderr)
        conflict = self.target / pair[1]
        conflict.write_bytes(b"keep")
        result = self.invoke()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("differs", result.stderr)
        self.assertFalse((self.target / pair[0]).exists())
        self.assertEqual(conflict.read_bytes(), b"keep")
        conflict.unlink()
        result = self.invoke()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual((self.reviewed / "kept").read_text(), "prior")
        self.assertEqual((self.folder / "liveupdate" / "terminal64.exe").read_bytes(), b"current")
        for name in pair:
            with (self.target / name).open("rb") as a, (self.source / name).open("rb") as b:
                self.assertEqual(hashlib.file_digest(a, "sha256").digest(), hashlib.file_digest(b, "sha256").digest())
        result = self.invoke()
        self.assertNotEqual(result.returncode, 0)
        self.assertTrue(self.reviewed.is_dir())

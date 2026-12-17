"""Offline smoke test of a private, already reviewed Windows release. No MT5 login."""
from hashlib import file_digest
import os
from pathlib import Path
from subprocess import run
import sys
from tempfile import TemporaryDirectory
from unittest import TestCase, skipUnless
from zipfile import ZipFile


@skipUnless(os.name == 'nt' and os.getenv('TRADEHUM_TEST_WORKER_RELEASE'), 'requires a Windows release')
class PublishedWorkerTest(TestCase):
    def test_new_hosts_repair_and_integrity(self):
        archive = Path(os.environ['TRADEHUM_TEST_WORKER_RELEASE']).resolve()
        with archive.open('rb') as stream:
            self.assertEqual(file_digest(stream, 'sha256').hexdigest(), archive.stem)
        with TemporaryDirectory(dir=archive.parent) as temp, ZipFile(archive) as outer:
            root = Path(temp)
            for name in ('windows-worker.zip', 'broker/terminal64.exe', 'terminal.sha256'):
                outer.extract(name, root)
            with ZipFile(root / 'windows-worker.zip') as worker:
                worker.extractall(root)
            (root / 'worker-release.txt').write_text(archive.stem, encoding='ascii')
            result = run([sys.executable, '-E', '-s', '-B', '-c', CHECK], cwd=root,
                         capture_output=True, text=True, timeout=150)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn('two clean installs, interrupted install, isolated repair and tamper checks passed', result.stdout)


CHECK = r"""
from hashlib import file_digest
from pathlib import Path
from uuid import uuid4
from operations import mt5_components as bundle, remote_agent

root = Path.cwd()
assert bundle.BUNDLE == root / 'operations/mt5_support'
template = root / 'broker/terminal64.exe'
digest = (root / 'terminal.sha256').read_text().strip()
manifest = bundle.bundle_manifest()
assert set(p.name for p in bundle.BUNDLE.iterdir()) == {*bundle.PRODUCTS, bundle.MANIFEST}
assert manifest['terminal'] == digest
for name, expected in manifest['files'].items():
    assert bundle._build(bundle.BUNDLE / name, expected, name) == manifest['build']

def hashed(path):
    with path.open('rb') as stream:
        return file_digest(stream, 'sha256').hexdigest()

def check(path):
    actual = {p.relative_to(path.parent).as_posix(): hashed(p)
              for p in path.parent.rglob('*') if p.is_file()}
    directory = root / 'operations/directories' / digest / 'servers.dat'
    assert actual == {'terminal64.exe': digest, 'Config/servers.dat': hashed(directory), **manifest['files']}
    assert not bundle.plan_for(path).missing

def provision():
    target = root / uuid4().hex / 'terminals' / uuid4().hex / 'terminal64.exe'
    remote_agent.prepare_file(target, template, digest)
    check(target)
    return target

first = provision()
second = provision()
editor = first.parent / 'MetaEditor64.exe'
editor.unlink()
check(second)
bundle.plan_for(first).install(first)
check(first)
first.unlink()
editor.unlink()
remote_agent.prepare_file(first, template, digest)
check(first)
editor.unlink()
with (bundle.BUNDLE / editor.name).open('ab') as stream:
    stream.write(b'bad')
for attempt in (lambda: bundle.check_bundle(template), lambda: bundle.plan_for(first)):
    try:
        attempt()
    except ValueError as error:
        assert str(error) == 'INVALID_TERMINAL_FILE'
    else:
        raise AssertionError('tampering accepted')
assert not editor.exists()
check(second)
print('two clean installs, interrupted install, isolated repair and tamper checks passed')
"""

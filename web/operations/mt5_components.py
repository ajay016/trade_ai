"""Only publisher-verified MT5 programs belong in the machine-wide worker package."""
from dataclasses import dataclass
from hashlib import file_digest
import json
import os
from pathlib import Path
import re
import shutil
from tempfile import NamedTemporaryFile

from .provisioning_files import launch_digest, signed_release
from .terminal_profile import _check_entry

PRODUCTS = {'MetaEditor64.exe': 'MetaQuotes Language 5 Editor', 'metatester64.exe': 'MetaTester'}
BUNDLE = Path(__file__).resolve().parent / 'mt5_support'
MANIFEST = 'components.json'


def _file(path):
    for parent in path.parents:
        _check_entry(parent.lstat(), directory=True)
    info = path.lstat()
    _check_entry(info, directory=False)
    if info.st_nlink != 1 or not 0 < info.st_size <= 256 * 1024 * 1024:
        raise ValueError('INVALID_TERMINAL_FILE')
    return info


def _digest(path):
    _file(path)
    with path.open('rb') as stream:
        return file_digest(stream, 'sha256').hexdigest()


def _build(path, digest, name):
    _, version = signed_release(path, digest, original=name, product=PRODUCTS[name])
    if version[:3] != (5, 0, 0) or version[3] <= 0:
        raise ValueError('UNTRUSTED_TERMINAL_SIGNATURE')
    return version[3]


def describe(folder, terminal_hash):
    """Publisher input is one approved installation, never a search through account folders."""
    if launch_digest(folder / 'terminal64.exe') != terminal_hash:
        raise ValueError('MT5 component source does not match the approved terminal')
    hashes = {name: _digest(folder / name) for name in PRODUCTS}
    versions = {_build(folder / name, digest, name) for name, digest in hashes.items()}
    if len(versions) != 1:
        raise ValueError('MT5 editor and tester builds differ')
    return dict(terminal=terminal_hash, build=versions.pop(), files=hashes)


def bundle_manifest():
    marker = BUNDLE / MANIFEST
    # The standalone source checkout also supports unmanaged development
    # terminals. Every published worker carries a release marker and this pair.
    if not os.path.lexists(BUNDLE) and not os.path.lexists(BUNDLE.parents[1] / 'worker-release.txt'):
        return None
    if _file(marker).st_size > 2048:
        raise ValueError('INVALID_TERMINAL_FILE')
    value = json.loads(marker.read_text(encoding='ascii'))
    if (not isinstance(value, dict) or set(value) != {'terminal', 'build', 'files'}
            or type(value['build']) is not int or value['build'] <= 0
            or not isinstance(value['files'], dict) or set(value['files']) != set(PRODUCTS)
            or not all(isinstance(h, str) and re.fullmatch('[0-9a-f]{64}', h)
                       for h in [value['terminal'], *value['files'].values()])):
        raise ValueError('INVALID_TERMINAL_FILE')
    return value


def check_bundle(template):
    """Check the release against this machine's pin before enrollment or update selection."""
    manifest = bundle_manifest()
    if manifest is None:
        return
    if launch_digest(template) != manifest['terminal']:
        raise ValueError('TERMINAL_BUILD_CHANGED')
    for name, expected in manifest['files'].items():
        if _digest(BUNDLE / name) != expected:
            raise ValueError('INVALID_TERMINAL_FILE')


@dataclass(frozen=True)
class ComponentPlan:
    build: int
    missing: tuple

    def install(self, path):
        # Publish each complete file without replacement. An interrupted pair
        # can resume on the next check without touching the completed file.
        if not self.missing:
            return
        for folder in path.parents:
            _check_entry(folder.lstat(), directory=True)
        for name, expected in self.missing:
            source = BUNDLE / name
            _file(source)
            output = NamedTemporaryFile(dir=path.parent, delete=False)
            temporary = Path(output.name)
            try:
                with output, source.open('rb') as stream:
                    shutil.copyfileobj(stream, output, 1024 * 1024)
                if _digest(temporary) != expected:
                    raise ValueError('INVALID_TERMINAL_FILE')
                # On Windows rename is atomic and refuses to overwrite.
                publish = os.rename if os.name == 'nt' else os.link
                publish(temporary, path.parent / name)
            finally:
                temporary.unlink(missing_ok=True)


def plan_for(path):
    """Inspect only this private, stopped terminal and the read-only release directory."""
    manifest = bundle_manifest()
    if manifest is None:
        return ComponentPlan(0, ())
    missing = []
    for name, expected in manifest['files'].items():
        target = path.parent / name
        if not os.path.lexists(target):
            if _digest(BUNDLE / name) != expected:
                raise ValueError('INVALID_TERMINAL_FILE')
            missing.append((name, expected))
        else:
            actual = _digest(target)
            # Never downgrade or replace a legitimate subsequent vendor update.
            if actual != expected and _build(target, actual, name) < manifest['build']:
                raise ValueError('TERMINAL_BUILD_CHANGED')
    return ComponentPlan(manifest['build'], tuple(missing))

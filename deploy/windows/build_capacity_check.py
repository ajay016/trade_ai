"""Build an offline measurement kit from the local approved Windows release."""
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
import hashlib
import shutil
import sys

PROJECT = Path(__file__).resolve().parents[2]
PLATFORM = PROJECT / 'data/product_platform'
OUT = PLATFORM / 'capacity-test'
RUNTIME = OUT / 'build/runtime'
PYTHON = Path(sys.base_prefix)


def copy(path, rel):
    dest = RUNTIME / rel
    dest.parent.mkdir(exist_ok=True, parents=True)
    shutil.copyfile(path, dest)


def build():
    if sys.version_info[:2] != (3, 13) or sys.platform != 'win32' or not sys.flags.isolated or not sys.flags.no_site:
        raise RuntimeError('Build with Windows Python 3.13 -I -S')
    source = PLATFORM / 'windows-releases'
    digest = (source / 'current.sha256').read_text().strip()
    if len(digest) != 64 or not all(ch in '0123456789abcdef' for ch in digest):
        raise ValueError('Invalid release digest')
    release = source / (digest + '.zip')
    with release.open('rb') as stream:
        if hashlib.file_digest(stream, 'sha256').hexdigest() != digest:
            raise ValueError('Release digest mismatch')
        with ZipFile(stream) as z:
            terminal = z.read('broker/terminal64.exe')
            checksum = hashlib.sha256(terminal).hexdigest()
            if z.read('terminal.sha256').decode().strip() != checksum:
                raise ValueError('MT5 digest mismatch')
    if RUNTIME.exists():
        raise RuntimeError('Use a clean build directory')
    (RUNTIME / 'base').mkdir(parents=True)
    (RUNTIME / 'base/terminal64.exe').write_bytes(terminal)
    (RUNTIME / 'base/terminal.sha256').write_text(checksum)
    print('Terminal SHA-256', checksum)
    for name in ('python.exe', 'pythonw.exe', 'python313.dll', 'python3.dll', 'LICENSE.txt',
                 'vcruntime140.dll', 'vcruntime140_1.dll'):
        copy(PYTHON/name, name)
    for path in (PYTHON/'DLLs').iterdir():
        if path.suffix in ('.pyd', '.dll') and not path.stem.endswith('_d') and 'test' not in path.stem:
            copy(path, path.relative_to(PYTHON))
    for name in ('tcl8', 'tcl8.6', 'tk8.6'):
        shutil.copytree(PYTHON/'tcl'/name, RUNTIME/'tcl'/name)
    with ZipFile(RUNTIME/'python313.zip', 'w') as z:
        for path in (PYTHON/'Lib').rglob('*.py'):
            rel = path.relative_to(PYTHON/'Lib')
            if not set(rel.parts).intersection({'site-packages', 'test', 'tests', 'venv', 'ensurepip', 'idlelib'}):
                z.write(path, rel)
    (RUNTIME/'python313._pth').write_text('python313.zip\n.\nDLLs\nfixture\n')
    copy(PROJECT/'web/operations/terminal_profile.py', 'terminal_profile.py')
    copy(Path(__file__).with_name('capacity_check.py'), 'capacity_check.py')
    # Copy only dependencies exercised by a synthetic entry. No .env, user
    # profiles, broker files, native MT5 API, repos or local data directories.
    sys.path[0:0] = [str(PROJECT/'src'), str(PROJECT/'tests')]
    from benchmark_p2_entry_latency import sample
    sample(0)
    for module in list(sys.modules.values()):
        path = Path(getattr(module, '__file__', '') or '').resolve()
        if path.suffix != '.py':
            continue
        if path.is_relative_to(PROJECT/'src/trading_app'):
            copy(path, Path('fixture') / path.relative_to(PROJECT/'src'))
        elif path.parent == PROJECT/'tests' and path.name.startswith('test_p2_'):
            copy(path, Path('fixture') / path.name)
    rules = 'trading_app/p2/demo/equity_tiers.json'
    copy(PROJECT/'src'/rules, Path('fixture')/rules)
    (RUNTIME.parent/'Start capacity check.cmd').write_text(
        '@echo off\n"%~dp0runtime\\pythonw.exe" -I "%~dp0runtime\\capacity_check.py"\n'
        'if errorlevel 1 pause\n', encoding='ascii')


def bundle():
    # Always package a clean build. Measurement output stays on its host.
    (OUT/'transfer').mkdir(exist_ok=True)
    target = OUT/'transfer/TradeHum VPS Check.zip'
    with ZipFile(target, 'x', compression=ZIP_DEFLATED, compresslevel=3) as z:
        for path in RUNTIME.parent.rglob('*'):
            if path.is_file():
                z.write(path, path.relative_to(RUNTIME.parent))
    print(target)


if __name__ == '__main__':
    build()
    bundle()

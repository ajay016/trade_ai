"""Publish one immutable Windows installer. Promote the resulting files intact to Linux."""
import argparse
from hashlib import file_digest
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile
from uuid import UUID

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / 'deploy/phase2'), str(ROOT / 'web')]
from package_worker import main as package_worker
from operations.provisioning_files import verify_launch_file
from operations.mt5_components import describe


def publish(terminal, wheel_dir, destination, retired_host=None, *, components=None):
    with terminal.open('rb') as stream:
        build = file_digest(stream, 'sha256').hexdigest()
    verify_launch_file(terminal, build)
    support = Path(components) if components is not None else terminal.parent
    manifest = describe(support, build)
    wheels = sorted(wheel_dir.glob('*.whl'))
    if not wheels:
        raise ValueError('Windows Python 3.13 wheels are required.')
    destination.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=destination) as temp:
        payload = Path(temp) / 'windows-worker.zip'
        package_worker((build, terminal.parent / 'config/servers.dat'), output=payload,
                       support=(support, manifest))
        with ZipFile(payload) as inner:
            for name, expected in manifest['files'].items():
                with inner.open('operations/mt5_support/' + name) as stream:
                    if file_digest(stream, 'sha256').hexdigest() != expected:
                        raise ValueError('MT5 support file changed during publication')
        path = Path(temp) / 'worker.zip'
        with ZipFile(path, 'w', ZIP_DEFLATED) as archive:
            archive.write(Path(__file__).with_name('Install-Worker.ps1'), 'Install-Worker.ps1')
            for helper in ('Update-Worker.ps1', 'worker_boot.py'):
                archive.write(Path(__file__).with_name(helper), helper)
            if retired_host:
                archive.writestr('retired-host.txt', str(UUID(str(retired_host))))
            archive.write(payload, 'windows-worker.zip')
            archive.write(terminal, 'broker/terminal64.exe')
            archive.write(terminal.parent / 'config/servers.dat', 'broker/config/servers.dat')
            archive.writestr('terminal.sha256', build)
            for wheel in wheels:
                archive.write(wheel, 'wheels/' + wheel.name)
        with ZipFile(path) as outer, outer.open('broker/terminal64.exe') as stream:
            if file_digest(stream, 'sha256').hexdigest() != build:
                raise ValueError('MT5 terminal changed during publication')
        with path.open('rb') as stream:
            digest = file_digest(stream, 'sha256').hexdigest()
        path.replace(destination / (digest + '.zip'))
        manifest = Path(temp) / 'current.sha256'
        manifest.write_text(digest + '\n', encoding='ascii')
        manifest.replace(destination / manifest.name)
    return digest


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('terminal', 'wheels', 'output'):
        parser.add_argument('--' + name, required=True, type=Path)
    parser.add_argument('--retired-host',type=UUID,help='Permit replacement of this previously retired empty Windows worker only.')
    parser.add_argument('--components',type=Path,help='Approved MT5 installation with the identical terminal, editor and tester. Defaults to the terminal directory.')
    args = parser.parse_args()
    print(publish(args.terminal, args.wheels, args.output, args.retired_host, components=args.components))

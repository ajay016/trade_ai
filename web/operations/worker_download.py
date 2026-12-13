"""Standalone Python 3.13 downloader included in the owner-provided PowerShell command."""
from base64 import b32encode, b64decode
from getpass import getpass
from hashlib import sha256
from http.client import HTTPSConnection
import json
import os
from pathlib import Path
import secrets
import ssl
import struct
import subprocess
import sys
from tempfile import TemporaryDirectory
import time
from urllib.parse import urlsplit
from uuid import UUID
from zipfile import ZipFile


def pairing_code(device_secret):
    return b32encode(sha256(bytes.fromhex(device_secret)).digest()).decode('ascii')[:12]


def wait_for_approval(origin, ca):
    device_secret = secrets.token_hex(32)
    code = pairing_code(device_secret)
    print('In Windows hosting, select this machine and approve this code:', flush=True)
    print('-'.join(code[i:i + 4] for i in range(0, 12, 4)), flush=True)
    deadline = time.monotonic() + 600
    url = urlsplit(origin)
    context = ssl.create_default_context(cadata=ca or None)
    while time.monotonic() < deadline:
        conn = HTTPSConnection(url.hostname, url.port, context=context, timeout=8)
        try:
            conn.request('POST', '/v1/setup/approval/', json.dumps({'device_secret': device_secret}),
                         headers={'Content-Type': 'application/json'})
            response = conn.getresponse()
            if response.status == 200:
                result = json.loads(response.read(1024))
                if 'invitation' in result:
                    return result['invitation']
                if result.get('status') != 'waiting':
                    raise ValueError('Unexpected approval response.')
            elif response.status not in (429, 502, 503, 504):
                raise ValueError(f'Gateway refused setup (HTTP {response.status}).')
        except ssl.SSLError:
            raise
        except (TimeoutError, ConnectionError):
            pass
        finally:
            conn.close()
        time.sleep(4)
    raise ValueError('Approval expired. Run the installer again to get a new code.')


def download(origin, digest, ca, invitation, destination, *, updating=False):
    url = urlsplit(origin)
    host, token = invitation.split('.', 1)
    context = ssl.create_default_context(cadata=ca or None)
    conn = HTTPSConnection(url.hostname, url.port, context=context, timeout=90)
    try:
        route = 'update' if updating else 'installer'
        conn.request('GET', f'/v1/hosts/{UUID(host)}/{route}/{digest}/',
                     headers={'Authorization': 'Bearer ' + token})
        response = conn.getresponse()
        if response.status != 200:
            if updating and response.status == 403:
                raise ValueError('Update expired or server is no longer paused and empty. Get a new update command.')
            if response.status == 409:
                raise ValueError('The published release changed. Download a fresh Windows installer and run setup again.')
            raise ValueError(f'Download refused (HTTP {response.status}). Check that approval is still valid.')
        checksum = sha256()
        with destination.open('xb') as output:
            while chunk := response.read(1024 * 1024):
                output.write(chunk)
                checksum.update(chunk)
        if checksum.hexdigest() != digest:
            raise ValueError('Installer checksum mismatch. Generate a fresh installation command.')
    finally:
        conn.close()


def main():
    import ctypes
    pairing = len(sys.argv) == 1
    updating = sys.argv[1:] == ['--update']
    if not ctypes.windll.shell32.IsUserAnAdmin():
        raise ValueError('Right-click Start TradeHum.cmd and choose Run as administrator.'
                         if pairing else 'Open PowerShell as administrator.')
    if sys.version_info[:2] != (3, 13) or struct.calcsize('P') != 8 or '\\users\\' in sys.executable.lower():
        raise ValueError('Install Python 3.13 x64 for all users.')
    config = (Path(__file__).with_name('deployment.json').read_text(encoding='utf-8')
              if pairing or updating else b64decode(sys.argv[1]))
    origin, digest, encoded_ca = json.loads(config)
    ca = b64decode(encoded_ca).decode('ascii')
    invitation = (sys.stdin.readline().strip() if updating else
                  wait_for_approval(origin, ca) if pairing else
                  getpass('Paste the one-time worker invitation and press Enter: ').strip())
    with TemporaryDirectory(prefix='TradeHum-') as staging:
        folder = Path(staging)
        archive = folder / 'worker.zip'
        download(origin, digest, ca, invitation, archive, updating=updating)
        with ZipFile(archive) as release:
            release.extractall(folder)
        powershell = Path(os.environ['SystemRoot']) / 'System32/WindowsPowerShell/v1.0/powershell.exe'
        if updating:
            host = str(UUID(invitation.split('.', 1)[0]))
            payload = sha256((folder / 'windows-worker.zip').read_bytes()).hexdigest()
            (folder / 'update.json').write_text(json.dumps(dict(host=host, digest=digest, payload=payload)), encoding='ascii')
            print('Verified release. Checking the installed worker before updating.', flush=True)
            subprocess.run([str(powershell), '-NoProfile', '-ExecutionPolicy', 'RemoteSigned',
                            '-File', str(folder / 'Update-Worker.ps1'), '-ActivateIdle'], check=True)
            return
        (folder / 'worker-release.txt').write_text(digest, encoding='ascii')
        (folder / 'origin.txt').write_text(origin, encoding='ascii')
        if ca:
            (folder / 'gateway-ca.pem').write_text(ca, encoding='ascii')
        print('Worker release verified. Starting installation.', flush=True)
        # Pass the invitation only through an anonymous pipe, never the process command line.
        subprocess.run([str(powershell), '-NoProfile', '-ExecutionPolicy', 'RemoteSigned',
                        '-File', str(folder / 'Install-Worker.ps1'), '-Python', sys.executable,
                        '-InvitationFromStdin'], input=invitation + '\n', text=True, check=True)


if __name__ == '__main__':
    try:
        main()
    except (ValueError, OSError, subprocess.CalledProcessError) as error:
        sys.exit(str(error))

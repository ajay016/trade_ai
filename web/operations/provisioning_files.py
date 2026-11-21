"""Launch-file guard usable in the isolated worker without Django settings."""
import hashlib
import json
import os
from pathlib import Path
import subprocess


def verify_launch_file(path, expected):
    path = Path(path)
    for item in [path, *path.parents]:
        if item.is_symlink() or getattr(item.stat(), 'st_file_attributes', 0) & 0x400:
            raise ValueError('REDIRECTED_TERMINAL_PATH')
    if not path.is_file() or path.name.casefold() != 'terminal64.exe' or path.stat().st_size > 256*1024*1024:
        raise ValueError('INVALID_TERMINAL_FILE')
    with path.open('rb') as stream:
        actual = hashlib.file_digest(stream, 'sha256').hexdigest()
    if actual != expected:
        raise ValueError('TERMINAL_BUILD_CHANGED')
    env = {k:v for k,v in os.environ.items() if k.upper() in {'SYSTEMROOT','WINDIR','PATH','TEMP','TMP'}}
    env['SIGNALDESK_EXECUTABLE'] = str(path)
    result = subprocess.run(['powershell.exe','-NoProfile','-NonInteractive','-Command',
        '$s=Get-AuthenticodeSignature -LiteralPath $env:SIGNALDESK_EXECUTABLE; '
        '@{status=[string]$s.Status;subject=[string]$s.SignerCertificate.Subject}|ConvertTo-Json -Compress'],
        env=env, capture_output=True, timeout=15, creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    value = json.loads(result.stdout.decode('utf-8-sig'))
    if result.returncode or value.get('status') != 'Valid' or 'CN=MetaQuotes Ltd.' not in value.get('subject',''):
        raise ValueError('UNTRUSTED_TERMINAL_SIGNATURE')


CLOSE_TERMINAL = """
$ErrorActionPreference = 'Stop'
$p = @(Get-Process -Name terminal64 -ErrorAction SilentlyContinue | Where-Object { $_.Path -eq $env:SIGNALDESK_TERMINAL })
if ($p.Count -ne 1) { exit 2 }
if (-not $p[0].CloseMainWindow() -or -not $p[0].WaitForExit(15000)) { exit 3 }
"""


def close_terminal_window(path):
    result = subprocess.run(['powershell.exe', '-NoProfile', '-NonInteractive', '-Command', CLOSE_TERMINAL],
                            env={**os.environ, 'SIGNALDESK_TERMINAL':str(path)}, capture_output=True,
                            timeout=22, creationflags=subprocess.CREATE_NO_WINDOW)
    if result.returncode:
        raise ValueError('ACCOUNT_TERMINAL_GRACEFUL_EXIT_UNCONFIRMED')

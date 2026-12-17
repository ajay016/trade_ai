"""Launch-file guard usable in the isolated worker without Django settings."""
import hashlib
import json
import os
from pathlib import Path
import subprocess


def launch_digest(path):
    path = Path(path)
    for item in [path, *path.parents]:
        if item.is_symlink() or getattr(item.stat(), 'st_file_attributes', 0) & 0x400:
            raise ValueError('REDIRECTED_TERMINAL_PATH')
    if not path.is_file() or path.name.casefold() != 'terminal64.exe' or path.stat().st_size > 256*1024*1024:
        raise ValueError('INVALID_TERMINAL_FILE')
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def verify_launch_file(path, expected):
    if launch_digest(path) != expected:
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


_RELEASE_INFO = r"""
$ErrorActionPreference = 'Stop'
$file = [IO.File]::Open($env:SIGNALDESK_EXECUTABLE, 'Open', 'Read', 'Read')
try {
if ((Get-FileHash -InputStream $file -Algorithm SHA256).Hash -ne $env:SIGNALDESK_EXPECTED) { exit 2 }
$s = Get-AuthenticodeSignature -LiteralPath $env:SIGNALDESK_EXECUTABLE
$v = (Get-Item -LiteralPath $env:SIGNALDESK_EXECUTABLE).VersionInfo
@{status=[string]$s.Status; signer=$s.SignerCertificate.GetNameInfo('SimpleName',$false);
  certificate=$s.SignerCertificate.Thumbprint; product=$v.ProductName; original=$v.OriginalFilename;
  version=@($v.FileMajorPart,$v.FileMinorPart,$v.FileBuildPart,$v.FilePrivatePart)} | ConvertTo-Json -Compress
} finally { $file.Dispose() }
"""


def signed_release(path, digest, *, original, product):
    result = subprocess.run(['powershell.exe','-NoProfile','-NonInteractive','-Command',_RELEASE_INFO],
        env={**{k:v for k,v in os.environ.items() if k.upper() in {'SYSTEMROOT','WINDIR','PATH','TEMP','TMP'}},
             'SIGNALDESK_EXECUTABLE':str(path),'SIGNALDESK_EXPECTED':digest}, capture_output=True, timeout=15,
        creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    if result.returncode:
        raise ValueError('UNTRUSTED_TERMINAL_SIGNATURE')
    info = json.loads(result.stdout.decode('utf-8-sig'))
    version = info.get('version')
    if (info.get('status') != 'Valid' or info.get('signer') != 'MetaQuotes Ltd.'
            or info.get('product') != product or str(info.get('original')).casefold() != original.casefold()
            or not info.get('certificate') or not isinstance(version,list) or len(version) != 4
            or any(type(part) is not int or part < 0 for part in version)):
        raise ValueError('UNTRUSTED_TERMINAL_SIGNATURE')
    return info['certificate'], tuple(version)


def _terminal_release(path, digest):
    return signed_release(path, digest, original='terminal64.exe', product='MetaTrader 5 Client Terminal')


def verify_managed_release(path, expected, template):
    """Allow a newer vendor terminal only against a byte-pinned reference installation."""
    try:
        verify_launch_file(path, expected)
        return
    except ValueError as error:
        if str(error) != 'TERMINAL_BUILD_CHANGED' or not template:
            raise
    updated = launch_digest(path)
    if launch_digest(template) != expected:
        raise ValueError('TERMINAL_BUILD_CHANGED')
    signer, baseline = _terminal_release(template, expected)
    updated_signer, version = _terminal_release(path, updated)
    if signer != updated_signer or version <= baseline or launch_digest(template) != expected:
        raise ValueError('TERMINAL_BUILD_CHANGED')
    # Verify the exact bytes inspected above again at the ordinary launch boundary.
    verify_launch_file(path, updated)


CLOSE_TERMINAL = """
$ErrorActionPreference = 'Stop'
$p = @(Get-Process -Name terminal64 -ErrorAction SilentlyContinue | Where-Object { $_.Path -eq $env:SIGNALDESK_TERMINAL })
if ($p.Count -ne 1) { exit 2 }
if (-not $p[0].CloseMainWindow() -or -not $p[0].WaitForExit(15000)) { exit 3 }
"""


def close_terminal_window(path):
    from operations.terminal_desktop import join, name_for
    # Enrolled terminals from an older installation can still run hidden on
    # the default service desktop. CloseMainWindow ignores hidden windows.
    # Pin the exact image and window on either service desktop.
    if name_for(path):
        join(path)
        from operations.mt5_directory import attached_process
        import ctypes
        from ctypes import wintypes
        user = ctypes.WinDLL('user32', use_last_error=True)
        user.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
        user.GetClassNameW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
        user.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
        kernel = ctypes.WinDLL('kernel32', use_last_error=True)
        kernel.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
        with attached_process(path) as process:
            callback = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
            def close(hwnd, _):
                pid = wintypes.DWORD()
                user.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
                name = ctypes.create_unicode_buffer(128)
                user.GetClassNameW(hwnd, name, 128)
                if pid.value == process.pid and name.value == 'MetaQuotes::MetaTrader::5.00' and process.poll() is None:
                    user.PostMessageW(hwnd, 0x0010, 0, 0)
                return True
            user.EnumWindows(callback(close), 0)
            if kernel.WaitForSingleObject(process.handle, 15000) != 0:
                raise ValueError('ACCOUNT_TERMINAL_GRACEFUL_EXIT_UNCONFIRMED')
        return
    result = subprocess.run(['powershell.exe', '-NoProfile', '-NonInteractive', '-Command', CLOSE_TERMINAL],
                            env={**os.environ, 'SIGNALDESK_TERMINAL':str(path)}, capture_output=True,
                            timeout=22, creationflags=subprocess.CREATE_NO_WINDOW)
    if result.returncode:
        raise ValueError('ACCOUNT_TERMINAL_GRACEFUL_EXIT_UNCONFIRMED')

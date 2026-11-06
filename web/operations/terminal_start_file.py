"""MT5 startup authentication: write only after Windows confirms per-user EFS encryption."""
from contextlib import contextmanager
import ctypes
from ctypes import wintypes
from pathlib import Path
from uuid import uuid4


@contextmanager
def login_config(terminal, credentials, server, expert_options):
    login,password=credentials['login'],credentials['password']
    if (not login.isascii() or not login.isdigit() or not password or
            any(c in server+password for c in ('\n','\r','\0'))):
        raise ValueError('INVALID_CONFIG_PATH')
    path=Path(terminal).parent/('signaldesk-'+uuid4().hex+'.ini')
    with path.open('xb'):
        pass
    try:
        advapi=ctypes.WinDLL('advapi32',use_last_error=True)
        advapi.EncryptFileW.argtypes=[wintypes.LPCWSTR]
        if not advapi.EncryptFileW(str(path)) or not path.stat().st_file_attributes & 0x4000:
            raise ValueError('PORTABLE_ENCRYPTED_CONFIG_REQUIRED')
        # Close the file before MT5 opens it. Keep it EFS-encrypted until removal.
        header=f'[Common]\nLogin={login}\nServer={server}\nPassword={password}\nKeepPrivate=0\n'
        path.write_text(header+expert_options,encoding='utf-16')
        yield path
    finally:
        path.unlink(missing_ok=True)

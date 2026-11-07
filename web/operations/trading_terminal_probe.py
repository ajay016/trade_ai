"""Prepare only a pinned demo terminal. This process has no order submission path."""
import base64
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import time

from operations.enrollment_probe import identity_matches, wait_config
from operations.provisioning_files import verify_launch_file
from operations.windows_secrets import unseal
from trading_app.p2.demo.account_session import terminal_session_lock

PROFILE = 'SignalDesk-Execution'
CLOSE_TERMINAL = """
$ErrorActionPreference = 'Stop'
$p = @(Get-Process -Name terminal64 -ErrorAction SilentlyContinue | Where-Object { $_.Path -eq $env:SIGNALDESK_TERMINAL })
if ($p.Count -ne 1) { exit 2 }
if (-not $p[0].CloseMainWindow() -or -not $p[0].WaitForExit(15000)) { exit 3 }
"""


def close_flat_terminal(path):
    result = subprocess.run(['powershell.exe', '-NoProfile', '-NonInteractive', '-Command', CLOSE_TERMINAL],
                            env={**os.environ, 'SIGNALDESK_TERMINAL':str(path)}, capture_output=True,
                            timeout=22, creationflags=subprocess.CREATE_NO_WINDOW)
    if result.returncode:
        raise ValueError('ACCOUNT_TERMINAL_GRACEFUL_EXIT_UNCONFIRMED')


def start_terminal(path, portable, config, profile=None):
    args = [str(path), '/config:' + str(config.relative_to(path.parent))]
    if portable:
        args.append('/portable')
    if profile:
        args.append('/profile:' + profile)
    startup = subprocess.STARTUPINFO()
    startup.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    startup.wShowWindow = 0
    return subprocess.Popen(args, cwd=path.parent, startupinfo=startup, stdin=subprocess.DEVNULL,
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, close_fds=True)


def inspect(mt5, path, job, *, portable):
    if not mt5.initialize(str(path), portable=portable, timeout=8000):
        raise ValueError('ACCOUNT_TERMINAL_IPC_UNAVAILABLE')
    try:
        info, account = mt5.terminal_info(), mt5.account_info()
        if not info or Path(info.path).resolve() != path.parent or portable and Path(info.data_path).resolve() != path.parent:
            raise ValueError('ACCOUNT_TERMINAL_PATH_MISMATCH')
        if account and not identity_matches(account, job):
            raise ValueError('ACCOUNT_TERMINAL_IDENTITY_MISMATCH')
        if not account or not info.connected:
            credential = unseal(base64.b64decode(job['protected_secret']),job['account'],job['host'],job['version'])
            if not mt5.login(int(credential['login']), password=credential['password'], server=job['server'], timeout=8000):
                raise ValueError('ACCOUNT_TERMINAL_LOGIN_FAILED')
            account, info = mt5.account_info(), mt5.terminal_info()
        if not info or not info.connected or not identity_matches(account, job) or job.get('environment','demo') not in ('demo','live') or account.trade_mode != (2 if job.get('environment','demo')=='live' else 0):
            raise ValueError('ACCOUNT_TERMINAL_IDENTITY_MISMATCH')
        if not account.trade_allowed or not account.trade_expert:
            raise ValueError('ACCOUNT_BROKER_TRADING_DISABLED')
        positions, orders = mt5.positions_get(), mt5.orders_get()
        final = mt5.account_info()
        if (positions is None or orders is None or not identity_matches(final, job)
                or final.trade_mode != (2 if job.get('environment','demo')=='live' else 0)):
            raise ValueError('ACCOUNT_EXPOSURE_UNKNOWN')
        return info, bool(positions or orders)
    finally:
        mt5.shutdown()


def enable_stopped_terminal(data_folder):
    """Edit just the MT5 Experts/Enabled flag while its validated process is down."""
    import re
    from tempfile import NamedTemporaryFile
    common = Path(data_folder)/'config'/'common.ini'
    for part in (common,*common.parents):
        if part.is_symlink() or part.is_junction():
            raise ValueError('ACCOUNT_PROFILE_PATH_REDIRECTED')
    raw = common.read_bytes()
    encoding = 'utf-16' if raw.startswith((b'\xff\xfe', b'\xfe\xff')) else 'utf-8-sig'
    value = raw.decode(encoding)
    eol = '\r\n' if '\r\n' in value else '\n'
    section = re.compile(r'(?ims)^\[Experts\][^\r\n]*(?:\r?\n)(.*?)(?=^\[|\Z)')
    matches = list(section.finditer(value))
    if len(matches)>1:
        raise ValueError('ACCOUNT_TERMINAL_CONFIG_AMBIGUOUS')
    if matches:
        start,end = matches[0].span(1)
        body=value[start:end]
        flag=re.compile(r'(?im)^Enabled[ \t]*=[^\r\n]*')
        if len(flag.findall(body))>1:
            raise ValueError('ACCOUNT_TERMINAL_CONFIG_AMBIGUOUS')
        body=flag.sub('Enabled=1',body) if flag.search(body) else 'Enabled=1'+eol+body
        value=value[:start]+body+value[end:]
    else:
        value+=eol+'[Experts]'+eol+'Enabled=1'+eol
    with NamedTemporaryFile(dir=common.parent,delete=False) as out:
        temporary=Path(out.name)
    try:
        temporary.write_bytes(value.encode(encoding))
        os.replace(temporary,common)
    finally:
        temporary.unlink(missing_ok=True)


def prepare_terminal(job, mt5, running, *, close=close_flat_terminal, start=start_terminal):
    path = Path(job['terminal_path']).resolve()
    portable = not job['existing_observer']
    verify_launch_file(path, job['sha256'])
    with terminal_session_lock(job['workspace'], path), TemporaryDirectory(dir=path.parent,prefix='signaldesk-') as folder:
        config = Path(folder)/'start.ini'
        # A cold terminal first opens in observation mode to establish the bound demo identity.
        if not running(path):
            config.write_text('[Experts]\nEnabled=0\nAllowLiveTrading=0\nAllowDllImport=0\n',encoding='utf-16')
            process = start(path,portable,config)
            await_start(process,path,running)
        info, has_exposure = inspect(mt5,path,job,portable=portable)
        if info.trade_allowed and not info.tradeapi_disabled:
            return 'ACCOUNT_TERMINAL_TRADING_READY'
        if has_exposure:
            raise ValueError('ACCOUNT_TERMINAL_HAS_OPEN_EXPOSURE')
        if info.tradeapi_disabled:
            raise ValueError('ACCOUNT_TERMINAL_EXTERNAL_PYTHON_DISABLED')
        # A new empty chart profile avoids enabling EAs attached in a user's desktop profile.
        # Never reuse a chart profile that might have been modified by hand.
        from uuid import uuid4
        profile = PROFILE + '-' + uuid4().hex
        charts = Path(info.data_path)/'MQL5'/'Profiles'/'Charts'
        for part in (charts,*charts.parents):
            if part.is_symlink() or part.is_junction():
                raise ValueError('ACCOUNT_PROFILE_PATH_REDIRECTED')
        charts.mkdir(parents=True,exist_ok=True)
        (charts/profile).mkdir()
        close(path)
        if running(path):
            raise ValueError('ACCOUNT_TERMINAL_GRACEFUL_EXIT_UNCONFIRMED')
        enable_stopped_terminal(info.data_path)
        config.write_text(f'[Charts]\nProfileLast={profile}\n[Experts]\nEnabled=1\nAllowLiveTrading=1\nAllowDllImport=0\nAccount=1\nProfile=0\n',encoding='utf-16')
        from operations.terminal_start_file import login_config
        credentials=unseal(base64.b64decode(job['protected_secret']),job['account'],job['host'],job['version'])
        with login_config(path,credentials,job['server'],config.read_text(encoding='utf-16')) as secured:
            process=start(path,portable,secured,profile)
            wait_config(path,process,secured,log_root=info.data_path)
            info,_=inspect(mt5,path,job,portable=portable)
        if not info.trade_allowed or info.tradeapi_disabled:
            raise ValueError('ACCOUNT_TERMINAL_PERMISSION_UNCONFIRMED')
        return 'ACCOUNT_TERMINAL_TRADING_READY'


def await_start(process,path,running):
    for _ in range(10):
        if process.poll() is not None:
            raise ValueError('ACCOUNT_TERMINAL_START_FAILED')
        if running(path):
            return
        time.sleep(.3)
    raise ValueError('ACCOUNT_TERMINAL_START_UNCONFIRMED')


if __name__=='__main__':
    try:
        from reporting.mt5_source import running_terminal
        import MetaTrader5
        result=prepare_terminal(json.load(sys.stdin),MetaTrader5,running_terminal)
    except Exception as error:
        result=str(error)
        if not result.startswith('ACCOUNT_') or not result.replace('_','').isalnum() or len(result)>64:
            result='ACCOUNT_TRADING_TERMINAL_UNAVAILABLE'
    print(json.dumps({'code':result,'orders_sent':0}))

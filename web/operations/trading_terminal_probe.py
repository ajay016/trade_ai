"""Prepare a pinned account terminal. This process has no order submission path."""
import base64
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import time

from operations.enrollment_probe import identity_matches, wait_config, deferred_startup_update
from operations.provisioning_files import verify_launch_file, close_terminal_window as close_flat_terminal
from operations.provisioning_files import verify_managed_release
from operations.windows_secrets import unseal
from trading_app.p2.demo.account_session import terminal_session_lock

PROFILE = 'SignalDesk-Execution'


def start_terminal(path, portable, config, profile=None):
    args = [str(path), '/config:' + str(config.relative_to(path.parent))]
    if portable:
        args.append('/portable')
    if profile:
        args.append('/profile:' + profile)
    from operations.terminal_desktop import start
    return start(args)


def inspect(mt5, path, job, *, portable, startup_credentials=None):
    options=dict(portable=portable,timeout=8000)
    if startup_credentials is not None:
        # Only our own cold launch/restart reaches this branch. MT5 can replace
        # its process during first-run updates; initialize must carry the same
        # pinned login if it has to launch the successor. Never do this when
        # inspecting an already-running terminal with an unverified identity.
        options.update(login=int(startup_credentials['login']),password=startup_credentials['password'],
                       server=job['server'],timeout=20000)
    if not mt5.initialize(str(path), **options):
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
        from operations.mt5_permissions import permission_error, permission_facts
        restriction = permission_error(permission_facts(account))
        if restriction:
            raise ValueError(restriction)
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


def verify_account_executable(path, job):
    reference = job.get('update_reference')
    if reference and not job['existing_observer']:
        verify_managed_release(path, job['sha256'], reference)
    else:
        verify_launch_file(path, job['sha256'])


def prepare_terminal(job, mt5, running, *, close=close_flat_terminal, start=start_terminal):
    path = Path(job['terminal_path'])
    portable = not job['existing_observer']
    verify_account_executable(path, job)
    path = path.resolve()
    with terminal_session_lock(job['workspace'], path), TemporaryDirectory(dir=path.parent,prefix='signaldesk-') as folder:
        config = Path(folder)/'start.ini'
        from operations.terminal_start_file import login_config
        # A cold terminal first opens in observation mode to establish the bound account identity.
        active = running(path)
        if active:
            try:
                info, has_exposure = inspect(mt5,path,job,portable=portable)
            except ValueError as error:
                if not (portable and job.get('recovery') and str(error)=='ACCOUNT_TERMINAL_IPC_UNAVAILABLE'):
                    raise
                from operations.terminal_update_recovery import recover_expired_update_launch
                if not recover_expired_update_launch(path,job['workspace']):
                    raise
                active = False
        if not active:
            # Passwords are deliberately not retained by MT5. A restart must use
            # the approved account's temporary encrypted login config again.
            credentials=unseal(base64.b64decode(job['protected_secret']),job['account'],job['host'],job['version'])
            profile=None
            protection='[Experts]\nEnabled=0\nAllowLiveTrading=0\nAllowDllImport=0\n'
            if job.get('recovery'):
                if not portable:
                    raise ValueError('ACCOUNT_COLD_RECOVERY_REQUIRES_MANAGED_TERMINAL')
                # Restore a previously approved terminal with an empty profile,
                # including when positions exist. No EA or order is executed by
                # this probe; reconciliation still precedes worker activation.
                profile=empty_profile(path.parent)
                protection=f'[Charts]\nProfileLast={profile}\n[Experts]\nEnabled=1\nAllowLiveTrading=1\nAllowDllImport=0\nAccount=1\nProfile=0\n'
            with login_config(path,credentials,job['server'],protection) as secured:
                process = start(path,portable,secured,profile) if profile else start(path,portable,secured)
                with deferred_startup_update(process):
                    if portable:
                        # A vendor update can exit the original process before
                        # our first poll. The journal-aware wait owns the whole
                        # handover; a PID-only precheck would delete the encrypted
                        # login file before the replacement terminal reads it.
                        wait_config(path,process,secured)
                    else:
                        await_start(process,path,running)
                    verify_account_executable(path, job)
                    info, has_exposure = inspect(mt5,path,job,portable=portable,startup_credentials=credentials)
        if info.trade_allowed and not info.tradeapi_disabled:
            return 'ACCOUNT_TERMINAL_TRADING_READY'
        if has_exposure:
            raise ValueError('ACCOUNT_TERMINAL_HAS_OPEN_EXPOSURE')
        if info.tradeapi_disabled:
            raise ValueError('ACCOUNT_TERMINAL_EXTERNAL_PYTHON_DISABLED')
        # A new empty chart profile avoids enabling EAs attached in a user's desktop profile.
        # Never reuse a chart profile that might have been modified by hand.
        profile=empty_profile(info.data_path)
        close(path)
        if running(path):
            raise ValueError('ACCOUNT_TERMINAL_GRACEFUL_EXIT_UNCONFIRMED')
        enable_stopped_terminal(info.data_path)
        config.write_text(f'[Charts]\nProfileLast={profile}\n[Experts]\nEnabled=1\nAllowLiveTrading=1\nAllowDllImport=0\nAccount=1\nProfile=0\n',encoding='utf-16')
        credentials=unseal(base64.b64decode(job['protected_secret']),job['account'],job['host'],job['version'])
        with login_config(path,credentials,job['server'],config.read_text(encoding='utf-16')) as secured:
            process=start(path,portable,secured,profile)
            # First-run IDE/tester updates may otherwise restart MT5 here and
            # discard the temporary login config, leaving a blocking login dialog.
            with deferred_startup_update(process):
                wait_config(path,process,secured,log_root=info.data_path)
                verify_account_executable(path, job)
                info,_=inspect(mt5,path,job,portable=portable,startup_credentials=credentials)
        if not info.trade_allowed or info.tradeapi_disabled:
            raise ValueError('ACCOUNT_TERMINAL_PERMISSION_UNCONFIRMED')
        return 'ACCOUNT_TERMINAL_TRADING_READY'


def empty_profile(data_path):
    from uuid import uuid4
    profile=PROFILE+'-'+uuid4().hex
    charts=Path(data_path)/'MQL5'/'Profiles'/'Charts'
    for part in (charts,*charts.parents):
        if part.is_symlink() or part.is_junction():
            raise ValueError('ACCOUNT_PROFILE_PATH_REDIRECTED')
    charts.mkdir(parents=True,exist_ok=True)
    (charts/profile).mkdir()
    return profile


def await_start(process,path,running):
    for _ in range(10):
        if process.poll() is not None:
            raise ValueError('ACCOUNT_TERMINAL_START_FAILED')
        if running(path):
            return
        time.sleep(.3)
    raise ValueError('ACCOUNT_TERMINAL_START_UNCONFIRMED')


def failure_code(error):
    if isinstance(error,subprocess.TimeoutExpired):
        return 'ACCOUNT_TERMINAL_PROBE_TIMEOUT'
    code=str(error)
    # A still-exiting worker owns the terminal lock. No MT5 call/order happened;
    # keep the lock intact and let the supervisor retry reconciliation later.
    if isinstance(error, RuntimeError) and code == 'P2_ALREADY_RUNNING: stop the other P2 command first':
        return 'ACCOUNT_TERMINAL_SESSION_BUSY'
    # Preserve our finite startup diagnostics without exposing raw OS/broker
    # exceptions or credentials. The host API accepts ACCOUNT_ codes only.
    if code in {'PORTABLE_START_EXITED','PORTABLE_START_NOT_CONFIRMED','PORTABLE_ENCRYPTED_CONFIG_REQUIRED',
                'TERMINAL_BUILD_CHANGED','UNTRUSTED_TERMINAL_SIGNATURE','REDIRECTED_TERMINAL_PATH',
                'INVALID_TERMINAL_FILE','INVALID_CONFIG_PATH'}:
        code='ACCOUNT_'+code
    if not code.startswith('ACCOUNT_') or not code.replace('_','').isalnum() or len(code)>64:
        return 'ACCOUNT_TRADING_TERMINAL_UNAVAILABLE'
    return code


if __name__=='__main__':
    diagnostic={}
    try:
        from reporting.mt5_source import running_terminal
        from operations.terminal_desktop import join, start_probe
        target = None
        if '--account' in sys.argv:
            from uuid import UUID
            from operations.remote_agent import assigned_path, TERMINALS
            account = UUID(sys.argv[sys.argv.index('--account')+1])
            target = assigned_path(str(account), TERMINALS/account.hex/'terminal64.exe')
            try:
                start_probe(target, 'activate', child='--desktop-child' in sys.argv)
            except OSError:
                raise ValueError('ACCOUNT_DESKTOP_UNAVAILABLE') from None
        job = json.load(sys.stdin)
        if target and (target != Path(job['terminal_path']) or str(account) != job['account']):
            raise ValueError('ACCOUNT_TERMINAL_PATH_MISMATCH')
        join(job['terminal_path'])
        import MetaTrader5
        result=prepare_terminal(job,MetaTrader5,running_terminal)
    except Exception as error:
        result=failure_code(error)
        # Type and source line help diagnose setup failures without retaining
        # exception messages, local variables, broker credentials or file paths.
        import traceback
        frames=traceback.extract_tb(error.__traceback__)
        diagnostic={'failure_type':type(error).__name__,
                    'failure_location':f'{Path(frames[-1].filename).name}:{frames[-1].lineno}' if frames else ''}
    print(json.dumps({'code':result,'orders_sent':0,**diagnostic}))

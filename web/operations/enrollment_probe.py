"""Isolated managed-demo login check. Deliberately contains no order methods."""
import base64
import hashlib
import hmac
import json
import os
from pathlib import Path
import subprocess
import sys
import time
from contextlib import contextmanager

CONFIG = '[Common]\nKeepPrivate=0\n[Experts]\nEnabled=0\nAllowLiveTrading=0\nAllowDllImport=0\n'


def identity_matches(info, job):
    if info is None:
        return False
    identity = json.dumps([job['broker'].strip().casefold(), info.server.strip().casefold(), str(int(info.login))])
    fingerprint = hmac.new(job['key'].encode(), identity.encode(), hashlib.sha256).hexdigest()
    return info.server.casefold() == job['server'].casefold() and hmac.compare_digest(fingerprint, job['fingerprint'])


def connect(mt5, job, credentials, start, process_check):
    terminal = Path(job['terminal_path']).resolve()
    existing=job.get('existing_observer',False)
    if not process_check(terminal):
        if existing:return {'status':'MT5_CONNECTION_FAILED','orders_sent':0}
        fresh=not (terminal.parent/'Config'/'accounts.dat').exists()
        if start is start_terminal:
            from operations.terminal_start_file import login_config
            # A stopped, verified portable installation retains accounts.dat
            # but no password. Reopen it with the same protected, scoped login.
            restore = job.get('restore_verified_login') is True
            if restore:
                from operations.remote_agent import assigned_path
                from types import SimpleNamespace
                assigned_path(job['account'],terminal)
                if not identity_matches(SimpleNamespace(server=job['server'],login=credentials['login']),job):
                    raise ValueError('PORTABLE_LOGIN_TARGET_MISMATCH')
            if fresh or restore:
                with login_config(terminal,credentials,job['server'],'[Experts]'+CONFIG.split('[Experts]',1)[1]) as cfg:
                    process=start(terminal,dict(job,config=cfg.name))
                    with deferred_startup_update(process):
                        wait_config(terminal,process,cfg)
                        # The supplied directory may already know this server.
                        # A background task must not depend on an interactive
                        # wizard just to prove a valid, exact broker login.
                        result=attach(mt5,terminal,job,credentials,existing,True)
                        if result['status'] in ('MT5_CONNECTION_FAILED','MT5_DISCONNECTED') and process_check(terminal):
                            # The first IPC timeout can precede broker directory
                            # synchronization. Retry the same running executable
                            # once, without blind startup credentials. attach()
                            # rechecks path, identity and account mode first.
                            mt5.shutdown()
                            if job.get('discover_server'):
                                from operations.mt5_directory import discover, attached_process
                                if process.poll() is None:
                                    discover(process,terminal,job['server'])
                                else:
                                    with attached_process(terminal) as successor:
                                        discover(successor,terminal,job['server'])
                            result=attach(mt5,terminal,job,credentials,existing,False)
                        return result
        process = start(terminal,job)
        if start is start_terminal and getattr(process, 'desktop', None):
            # initialize() may otherwise spawn another terminal on the default
            # service desktop while the dedicated process is still starting.
            for _ in range(10):
                if process.poll() is not None:
                    return {'status':'PORTABLE_START_EXITED','orders_sent':0}
                if process_check(terminal):
                    break
                time.sleep(.2)
            else:
                return {'status':'PORTABLE_START_NOT_CONFIRMED','orders_sent':0}
        result=attach(mt5,terminal,job,credentials,existing,fresh)
    else:
        result=attach(mt5,terminal,job,credentials,existing,False)
    if start is start_terminal and job.get('discover_server') and not existing and result['status'] in (
            'MT5_CONNECTION_FAILED','MT5_DISCONNECTED'):
        from operations.mt5_directory import attached_process,discover
        with attached_process(terminal) as process:
            defer_startup_update(process)
            discover(process,terminal,job['server'])
            return attach(mt5,terminal,job,credentials,existing,False)
    return result


@contextmanager
def deferred_startup_update(process):
    """Keep a newly spawned terminal from replacing itself before IPC is ready.

    Deferral applies only to the recognized vendor update dialog on this child;
    it never confirms login dialogs, enables password storage or changes updates.
    Permission-setup restarts need the same guard as first-time enrollment.
    """
    from threading import Event, Thread
    done=Event()
    def watch():
        if isinstance(getattr(process, 'desktop', None), Path):
            from operations.terminal_desktop import join
            join(process.desktop)
        while not done.wait(.25) and process.poll() is None:
            defer_startup_update(process)
    watcher=Thread(target=watch,daemon=True)
    watcher.start()
    try:
        yield
    finally:
        done.set()
        watcher.join(timeout=2)


def defer_startup_update(process):
    """Defer only the recognized MT5 update dialog on our newly spawned child."""
    import ctypes
    from ctypes import wintypes
    user=ctypes.WinDLL('user32',use_last_error=True)
    callback=ctypes.WINFUNCTYPE(wintypes.BOOL,wintypes.HWND,wintypes.LPARAM)
    user.GetDlgItem.restype=wintypes.HWND
    user.GetDlgItem.argtypes=[wintypes.HWND,ctypes.c_int]
    def title(hwnd):
        buf=ctypes.create_unicode_buffer(256)
        user.GetWindowTextW(hwnd,buf,256)
        return buf.value
    def visit(hwnd,_):
        pid=wintypes.DWORD()
        user.GetWindowThreadProcessId(hwnd,ctypes.byref(pid))
        if pid.value==process.pid and user.IsWindowVisible(hwnd) and title(hwnd)=='Welcome to LiveUpdate':
            later=user.GetDlgItem(hwnd,2)
            restart=user.GetDlgItem(hwnd,1)
            if later and restart and title(later)=='Later' and title(restart)=='Restart':
                user.PostMessageW(later,0x00F5,0,0)  # BM_CLICK, without moving mouse or focus
        return True
    if process.poll() is None:user.EnumWindows(callback(visit),0)


def wait_config(terminal,process,cfg,log_root=None):
    """Do not allow initialize() to spawn a competing unconfigured terminal."""
    started=time.monotonic()
    end=started+22
    marker=cfg.name.casefold()
    handed_over=False
    while time.monotonic()<end:
        # MetaEditor creates metaeditor.log in this same directory after first
        # run; alphabetic selection would read that instead of MT5's journal.
        files=sorted((f for f in ((Path(log_root) if log_root else terminal.parent)/'logs').glob('*.log')
                      if len(f.stem)==8 and f.stem.isascii() and f.stem.isdigit()),key=lambda f:f.name,reverse=True)
        if files:
            try:
                with files[0].open('rb') as log:
                    log.seek(max(0,files[0].stat().st_size-65536)//2*2)
                    tail=log.read().decode('utf-16-le',errors='replace').casefold()
                rows=tail.splitlines()
                handed_over=handed_over or any(marker in row and 'liveupdate' in row and '/update' in row
                    and str(terminal.parent).casefold() in row for row in rows)
                # A verified update handoff can outlive the original process.
                # Keep its encrypted config available for the successor, within
                # the outer probe timeout. Config parsing alone is not readiness.
                if handed_over:end=started+45
                if any(marker in row and 'launched with' in row for row in rows):
                    # Parsing config happens BEFORE LiveUpdate may hand off to a
                    # replacement process. Wait for the actual terminal launch;
                    # otherwise initialize spawns a competing unauthenticated app.
                    time.sleep(1)
                    if process.poll() is not None and not handed_over:
                        from reporting.mt5_source import running_terminal
                        if not running_terminal(terminal):
                            raise ValueError('PORTABLE_START_EXITED')
                    return
            except OSError:pass
        if process.poll() is not None and not handed_over:
            raise ValueError('PORTABLE_START_EXITED')
        time.sleep(.2)
    raise ValueError('PORTABLE_START_NOT_CONFIRMED')


def capabilities(mt5, account):
    symbols=mt5.symbols_get()
    gold=sorted({symbol.name for symbol in symbols or () if
        getattr(symbol,'currency_base',None)=='XAU' and getattr(symbol,'currency_profit',None)=='USD'
        and getattr(symbol,'trade_mode',None)==getattr(mt5,'SYMBOL_TRADE_MODE_FULL',4)})
    return dict(currency=account.currency,hedging=account.margin_mode==getattr(mt5,'ACCOUNT_MARGIN_MODE_RETAIL_HEDGING',2),
                tradable_gold_symbols=gold[:100],directory_complete=symbols is not None and len(gold)<=100)


def attach(mt5,terminal,job,credentials,existing,first_install):
    # All IPC calls name the dedicated executable. No discovery/default login.
    init_options={'timeout':20000 if first_install else 10000,'portable':not existing}
    if first_install:
        # Only a newly provisioned account-specific terminal has no identity to resume.
        init_options.update(login=int(credentials['login']),password=credentials['password'],server=job['server'])
    real=job.get('environment','demo')=='live'
    expected_mode=mt5.ACCOUNT_TRADE_MODE_REAL if real else mt5.ACCOUNT_TRADE_MODE_DEMO
    mismatch='NOT_REAL' if real else 'NOT_DEMO'
    attached = mt5.initialize(str(terminal), **init_options)
    submitted = first_install
    if not attached and not first_install and not existing and job.get('initial_login'):
        error = mt5.last_error()
        if error and error[0] == mt5.RES_E_AUTH_FAILED:
            # A rejected cached session never reaches login() below. Retry once
            # on the exact unused portable reservation with the supplied login.
            mt5.shutdown()
            attached = mt5.initialize(str(terminal), **init_options, login=int(credentials['login']),
                                      password=credentials['password'], server=job['server'])
            submitted = True
    if not attached:
        error=mt5.last_error()
        if error and error[0] == mt5.RES_E_AUTH_FAILED:
            # A running terminal first attaches using its own saved session.
            # If that fails, login() never receives the customer's replacement password.
            return {'status':'BROKER_LOGIN_REJECTED' if submitted else 'MT5_SESSION_LOGIN_REQUIRED','orders_sent':0}
        return {'status':'MT5_CONNECTION_FAILED','orders_sent':0}
    try:
        info = mt5.terminal_info()
        location=getattr(info,'path' if existing else 'data_path','') if info else ''
        if not location or os.path.normcase(os.path.abspath(location)) != os.path.normcase(str(terminal.parent)):
            return {'status':'PORTABLE_PATH_MISMATCH', 'orders_sent':0}
        before = mt5.account_info()
        if existing and before is None:return {'status':'MT5_READ_FAILED','orders_sent':0}
        if before and not identity_matches(before, job):
            return {'status':'IDENTITY_MISMATCH', 'orders_sent':0}
        if before and before.trade_mode != expected_mode:
            return {'status':mismatch, 'orders_sent':0}
        if not mt5.login(int(credentials['login']), password=credentials['password'], server=job['server'], timeout=10000):
            error = mt5.last_error()
            code = 'BROKER_LOGIN_REJECTED' if error and error[0] == mt5.RES_E_AUTH_FAILED else 'BROKER_LOGIN_FAILED'
            return {'status':code, 'orders_sent':0}
        after = mt5.account_info()
        if not identity_matches(after, job):
            return {'status':'IDENTITY_MISMATCH', 'orders_sent':0}
        if after.trade_mode != expected_mode:
            return {'status':mismatch, 'orders_sent':0}
        terminal_info = mt5.terminal_info()
        if terminal_info is None or not terminal_info.connected:
            return {'status':'MT5_DISCONNECTED', 'orders_sent':0}
        # Verify again after broker requests: a concurrent external login cannot
        # turn a successful snapshot into ownership proof for a different account.
        positions, orders = mt5.positions_get(), mt5.orders_get()
        if positions is None or orders is None:
            return {'status':'MT5_READ_FAILED', 'orders_sent':0}
        final = mt5.account_info()
        if not identity_matches(final, job) or final.trade_mode != expected_mode:
            return {'status':'ACCOUNT_CHANGED', 'orders_sent':0}
        facts = capabilities(mt5, final)
        from operations.mt5_permissions import permission_facts
        facts.update(permission_facts(final))
        return {'status':'LIVE_LOGIN_VERIFIED' if real else 'DEMO_LOGIN_VERIFIED', 'orders_sent':0,
                'snapshot':{'positions':len(positions), 'pending':len(orders)},
                'capabilities':facts}
    finally:
        mt5.shutdown()


def start_terminal(path, job):
    # Revalidate the pinned executable and every ancestor before execution. The
    # private node directory must also be protected from untrusted local writers.
    config = path.parent/'observer-start.ini'
    if config.is_symlink() or config.exists() and getattr(config.stat(), 'st_file_attributes', 0) & 0x400:
        raise ValueError('INVALID_CONFIG_PATH')
    if 'config' in job:
        config=path.parent/job['config']
    else:
        config.write_text(CONFIG,encoding='utf-16')
    from operations.terminal_desktop import start
    return start([str(path), '/portable', '/config:'+config.name])


def main():
    from operations.windows_secrets import unseal, SecretUnavailable
    try:
        target = None
        if '--account' in sys.argv:
            from operations.remote_agent import TERMINALS, assigned_path
            from operations.terminal_desktop import start_probe
            from uuid import UUID
            account = UUID(sys.argv[sys.argv.index('--account') + 1])
            target = assigned_path(str(account), str(TERMINALS / account.hex / 'terminal64.exe'))
            try:
                start_probe(target, 'verify', child='--desktop-child' in sys.argv)
            except OSError:
                raise SystemExit(51) from None
        job = json.loads(sys.stdin.read(16384))
        if target and (target != Path(job['terminal_path']) or UUID(job['account']) != account):
            raise ValueError('Terminal mismatch')
        from operations.provisioning_files import verify_managed_release
        from reporting.mt5_source import running_terminal
        from operations.terminal_desktop import join
        join(job['terminal_path'])
        import MetaTrader5 as mt5
        verify_managed_release(Path(job['terminal_path']), job['sha256'], job.get('update_reference'))
        credentials = unseal(base64.b64decode(job['protected_secret'], validate=True), job['account'], job['host'], job['version'])
        result = connect(mt5, job, credentials, start_terminal, running_terminal)
        if (not job.get('existing_observer') and result['status'] == 'MT5_CONNECTION_FAILED'
                and not running_terminal(Path(job['terminal_path']))):
            result['status'] = 'PORTABLE_START_EXITED'
    except SecretUnavailable:
        result = {'status':'WINDOWS_SECRET_UNAVAILABLE','orders_sent':0}
    except ValueError as exc:
        from operations.mt5_directory import DIRECTORY_ERRORS
        code = str(exc)
        allowed = {'TERMINAL_BUILD_CHANGED','UNTRUSTED_TERMINAL_SIGNATURE','REDIRECTED_TERMINAL_PATH',
                   'INVALID_TERMINAL_FILE','INVALID_CONFIG_PATH','PORTABLE_INTERACTIVE_AUTH_REQUIRED',
                   'PORTABLE_DIRECTORY_UNAVAILABLE','PORTABLE_DIALOG_UNAVAILABLE','PORTABLE_LOGIN_TARGET_MISMATCH','PORTABLE_PASSWORD_STORAGE_ENABLED','PORTABLE_ENCRYPTED_CONFIG_REQUIRED','PORTABLE_START_EXITED','PORTABLE_START_NOT_CONFIRMED'}
        result = {'status':code if code in allowed or code in DIRECTORY_ERRORS else 'ENROLLMENT_CHECK_FAILED','orders_sent':0}
    except Exception:
        # Never print raw exceptions from the broker, OS or credential decoder.
        result = {'status':'ENROLLMENT_CHECK_FAILED', 'orders_sent':0}
    print(json.dumps(result))


if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    main()

"""Windows agent. This process needs no access to PostgreSQL or the central .env."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
import base64
import getpass
import hashlib
import http.client
import json
import logging
import os
from pathlib import Path
import shutil
import ssl
import subprocess
import sys
import time
from urllib.parse import urlsplit
from uuid import UUID, uuid4

from operations.windows_secrets import crypt, seal

ROOT = Path(r'C:\ProgramData\TradeHum\worker')
TERMINALS = ROOT.parent / 'terminals'


def health_snapshot(template):
    import platform
    from reporting.mt5_source import CaptureError, terminal_paths
    digest = None
    try:
        with Path(template).open('rb') as stream:
            digest = hashlib.file_digest(stream,'sha256').hexdigest()
    except (ValueError, OSError, TypeError):
        pass
    opened = None
    try:
        paths, complete = terminal_paths()
        found = set()
        for name in paths:
            path = Path(name.strip())
            if path.parent.parent == TERMINALS and path.name.lower() == 'terminal64.exe':
                key = UUID(path.parent.name)
                if path == assigned_path(str(key), str(path)):
                    found.add(str(key))
        opened = sorted(found) if complete and len(found)<=300 else None
    except (OSError, ValueError, CaptureError):
        pass
    return {'agent':'1.8', 'python':platform.python_version(), 'template_sha256':digest, 'open_accounts':opened}


def trusted_origin(origin):
    url = urlsplit(origin)
    if (url.scheme != 'https' or not url.hostname or url.username or url.password or
            url.query or url.fragment or url.path not in ('','/')):
        raise ValueError('A verified HTTPS gateway origin is required')
    return url


def grant_client(data):
    # The control plane imports URL validation without loading the Windows worker runtime.
    from trading_app.p2.demo.account_authorization_client import GrantClient
    return GrantClient(data['origin'], data['key_id'], data['secret'], 1)


def enroll(origin, invitation, ca):
    url = trusted_origin(origin)
    host, token = invitation.split('.',1)
    host = str(UUID(host))
    context = ssl.create_default_context(cafile=ca or None)
    conn = http.client.HTTPSConnection(url.hostname,url.port or 443,timeout=10,context=context)
    try:
        conn.request('POST',f'/v1/hosts/{host}/enroll/',json.dumps({'token':token}),
                     {'Content-Type':'application/json'})
        response = conn.getresponse()
        if response.status != 200:
            raise ValueError('Enrollment rejected. Check the invitation and its expiry.')
        data = json.loads(response.read(4097))
        if data['host'] != host:
            raise ValueError('Enrollment host mismatch')
        grant_client({**data, 'origin': origin})
        return {'host':host,'origin':origin,'ca':ca,**data}
    finally:
        conn.close()


def save_state(path, data):
    temporary=path.with_name(str(uuid4())+'.tmp')
    try:
        temporary.write_bytes(crypt(json.dumps(data).encode(),'tradehum-host-v1'))
        os.replace(temporary,path)
    finally:
        temporary.unlink(missing_ok=True)


def assigned_path(account, terminal):
    expected = TERMINALS / UUID(account).hex / 'terminal64.exe'
    if (Path(terminal) != expected or expected.resolve()!=expected
            or any(p.is_junction() or p.is_symlink() for p in [expected,*expected.parents])):
        raise ValueError('Terminal is outside this account installation')
    return expected


def prepare_file(target, template, digest, *, accept_update=False):
    from operations.provisioning_files import verify_launch_file, verify_managed_release
    from operations.mt5_components import check_bundle, plan_for
    if not target.exists():
        verify_launch_file(template,digest)
        check_bundle(template)
        target.parent.mkdir(parents=True,exist_ok=True)
        plan_for(target).install(target)
        temporary=target.with_name(str(uuid4())+'.tmp')
        try:
            shutil.copyfile(template,temporary)
            os.link(temporary,target)
        finally:
            temporary.unlink(missing_ok=True)
        directory=Path(__file__).resolve().parent/'directories'/digest/'servers.dat'
        if not directory.is_file():
            directory=template.parent/'config'/'servers.dat'
        if directory.is_file():
            (target.parent/'Config').mkdir(exist_ok=True)
            shutil.copyfile(directory,target.parent/'Config'/'servers.dat')
    verify_managed_release(target,digest,template if accept_update else None)


def probe(job,template):
    from operations.enrollment_probe import __file__ as script
    target=assigned_path(job['account'],job['terminal_path'])
    accept_update = job.pop('accept_vendor_update',False) is True
    prepare_file(target,template,job['sha256'],accept_update=accept_update)
    if accept_update:
        job['update_reference'] = str(template)
    credentials=job.pop('credentials')
    job['protected_secret']=base64.b64encode(seal(credentials,job['account'],job['host'],job['version'])).decode()
    result=subprocess.run([sys.executable,script,'--account',job['account']],input=json.dumps(job),text=True,capture_output=True,
                          timeout=115,creationflags=subprocess.CREATE_NO_WINDOW)
    if result.returncode:
        raise ValueError('Broker verification failed')
    return json.loads(result.stdout)


def native_snapshot(target, *, detailed=False):
    def unavailable(code):
        if detailed:
            raise SystemExit(code)
        return None
    import MetaTrader5 as mt5
    from reporting.mt5_source import running_terminal
    if not running_terminal(target):
        return unavailable(52)
    try:
        if not mt5.initialize(str(target),portable=True,timeout=10000):
            error = mt5.last_error()
            return unavailable(54 if error and error[0] == -10005 else 53)
        info=mt5.terminal_info()
        account=mt5.account_info()
        if not info or not info.connected or not account:
            return unavailable(55)
        if Path(info.path)!=target.parent or Path(info.data_path)!=target.parent:
            return unavailable(56)
        positions=mt5.positions_get()
        orders=mt5.orders_get()
        again=mt5.account_info()
        if positions is None or orders is None or not again or (again.login,again.server)!=(account.login,account.server):
            return unavailable(57)
        return dict(login=str(account.login),server=account.server,mode=account.trade_mode,
                    terminal=str(target).casefold(),positions=len(positions),pending=len(orders))
    finally:
        mt5.shutdown()


def snapshot(target, *, diagnostics=None):
    # The MT5 Python module owns one IPC session per process.
    proc=subprocess.run([sys.executable,'-m','operations.remote_agent','observe','--account',target.parent.name],
        stdin=subprocess.DEVNULL,capture_output=True,text=True,timeout=21,creationflags=subprocess.CREATE_NO_WINDOW)
    if proc.returncode and diagnostics is not None:
        diagnostics[str(UUID(target.parent.name))] = {
            51:'desktop', 52:'process', 53:'attach', 54:'timeout', 55:'connection',
            56:'path', 57:'account', 58:'access', 59:'busy'
        }.get(proc.returncode, 'probe')
    return json.loads(proc.stdout) if proc.returncode==0 else None


def report_page(mt5, target, job):
    from reporting.mt5_source import capture, CaptureError
    start, end, cursor = (datetime.fromisoformat(job[key]) for key in ('start','end','cursor'))
    for _ in range(16):
        try:
            data = capture(mt5, target, start, end, source_clock=job['clock'], portable=True)
            if len(json.dumps(data, separators=(',', ':'), allow_nan=False)) <= 63000:
                return data
        except CaptureError as error:
            if str(error) != 'CAPTURE_TOO_LARGE_USE_SHORTER_WINDOW':
                return str(error)
        # Discard overlap first, then shorten the requested range without
        # skipping a single millisecond of previously uncovered history.
        if start < cursor:
            start = cursor
        else:
            end = start + (end-start)/2
            if end <= start:
                break
    return 'CAPTURE_TOO_LARGE_USE_SHORTER_WINDOW'


class Agent:
    def __init__(self,data,state=None):
        self.state=state
        self.data=data
        if data['ca']:
            os.environ['PRODUCT_WORKER_CA_FILE']=data['ca']
        self.client=grant_client(data)
        self.target='/v1/hosts/'+str(UUID(data['host']))+'/sync/'
        self.children={}
        self.next_start={}
        self.next_observe={}
        self.checks={}
        self.observation_issues = {}
        self.pool=ThreadPoolExecutor(max_workers=4)
        self.health_task = None
        self.releases = {}
        self.release_pool = ThreadPoolExecutor(max_workers=2)

    def post(self,action,**fields):
        return self.client.post(self.target,dict(action=action,**fields),limit=262144)

    def check_login(self,account,job):
        try:
            result=probe(job,Path(self.data['template']))
        except subprocess.TimeoutExpired:
            result={'status':'ENROLLMENT_TIMEOUT','orders_sent':0}
        except Exception:
            result={'status':'ENROLLMENT_CHECK_FAILED','orders_sent':0}
        self.post('observation',account=account,version=job['version'],token=job['token'],result=result)

    def launch(self,account,job):
        from operations.provisioning_files import verify_managed_release
        from operations.worker_diagnostics import read_check, terminal_failure
        manifest=job['manifest']
        if (manifest['binding']['account_id']!=account or manifest['origin'].rstrip('/')!=self.data['origin'].rstrip('/')
                or Path(manifest['workspace'])!=ROOT/'workspaces'):
            raise ValueError('Native worker binding changed')
        target=assigned_path(account,manifest['binding']['terminal_path'])
        reference = self.data['template'] if job.get('accept_vendor_update') is True else None
        try:
            verify_managed_release(target,job['sha256'],reference)
        except (OSError,ValueError,subprocess.TimeoutExpired) as exc:
            if 'job' not in job:
                raise
            from operations.trading_terminal_probe import failure_code
            from operations.worker_diagnostics import TERMINAL_FAILURES
            code = failure_code(exc)
            self.post('result',account=account,job=job['job'],result={
                'status':code if code in TERMINAL_FAILURES else 'ACCOUNT_TERMINAL_UNAVAILABLE'})
            return
        folder=ROOT/'configs'
        folder.mkdir(exist_ok=True)
        path=folder/(account+'.json')
        temp=folder/(str(uuid4())+'.tmp')
        try:
            temp.write_text(json.dumps(manifest),encoding='utf-8')
            os.replace(temp,path)
        finally:
            temp.unlink(missing_ok=True)
        if 'activation' in job:
            details=job.pop('activation')
            if reference:
                details['update_reference'] = reference
            creds=details.pop('credentials')
            details['protected_secret']=base64.b64encode(seal(creds,account,details['host'],details['version'])).decode()
            details.update(recovery=job['action']!='activate',key=job['secrets']['identity'],fingerprint=job['secrets']['identity_proof'],
                           terminal_path=str(target),workspace=manifest['workspace'],sha256=job['sha256'])
            try:
                r=subprocess.run([sys.executable,'-m','operations.trading_terminal_probe','--account',account],
                    input=json.dumps(details),text=True,capture_output=True,timeout=95,creationflags=subprocess.CREATE_NO_WINDOW)
                failure=terminal_failure(r)
            except subprocess.TimeoutExpired:
                failure='ACCOUNT_TERMINAL_PROBE_TIMEOUT'
            except (ValueError, OSError):
                failure='ACCOUNT_TERMINAL_UNAVAILABLE'
            if failure:
                if 'job' in job:
                    self.post('result',account=account,job=job['job'],result={'status':failure})
                    return
                raise ValueError(failure)
            if job['action']=='activate':
                job['action']='reconcile'
        cmd=[sys.executable,'-m','operations.terminal_worker',job['action'],'--account',account]
        if job['action']=='close-all':
            cmd.extend(['--close-command',str(UUID(job['close_command']))])
        if job['action'] in ('prepare','reconcile'):
            result=read_check(cmd,job['secrets'],subprocess.CREATE_NO_WINDOW)
            self.post('result',account=account,job=job['job'],result=result)
        else:
            # A native session must reconcile durable exposure after service or host loss.
            check=[*cmd[:3],'reconcile',*cmd[4:]]
            if '--close-command' in check:
                check=check[:check.index('--close-command')]
            report=read_check(check,job['secrets'],subprocess.CREATE_NO_WINDOW)
            if (report.get('status')!='ACCOUNT_RECONCILED_START_SEPARATELY'
                    or type(report.get('orders_sent')) is not int or report['orders_sent']!=0
                    or type(report.get('close_unresolved')) is not int or report['close_unresolved']!=0
                    or not isinstance(report.get('close_evidence'),list)
                    or report.get('account_key')!=job['account_key'] or report.get('account_id')!=account
                    or report.get('settings_digest')!=manifest['settings_digest']):
                raise ValueError('Remote worker restart requires reconciliation')
            facts=snapshot(target)
            if not facts:
                raise ValueError('Broker observer unavailable')
            self.post('heartbeat',account=account,observation=facts)
            proc=subprocess.Popen(cmd,stdin=subprocess.PIPE,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,
                                  text=True,creationflags=subprocess.CREATE_NO_WINDOW)
            self.children[account]=(job['revision'],proc)
            try:
                proc.stdin.write(json.dumps(job['secrets']))
            finally:
                proc.stdin.close()

    def cycle(self):
        if self.state and datetime.fromisoformat(self.data['expires_at'])<=datetime.now(timezone.utc)+timedelta(days=13):
            replacement=self.post('rotate')
            updated={**self.data,**replacement}
            client=grant_client(updated)
            save_state(self.state,updated)
            self.data,self.client=updated,client
        listing = self.post('list')
        if not getattr(self, 'release_reported', False):
            marker = Path(__file__).resolve().parents[1] / 'worker-release.txt'
            if marker.is_file():
                active = marker.read_text(encoding='ascii').strip()
                target = os.environ.get('TRADEHUM_BOOT_TARGET', active)
                try:
                    self.post('release_status', target=target, active=active, transfer_protocol=1,
                              outcome='running' if target == active else 'rollback')
                except Exception as exc:
                    logging.warning('Worker release report deferred: %s', type(exc).__name__)
                else:
                    self.release_reported = True
        accounts = listing['accounts']
        for previous in list(getattr(self, 'observation_issues', {})):
            if previous not in accounts:
                self.observation_issues.pop(previous, None)
        challenge = listing.get('health_check')
        if self.health_task and self.health_task[1].done():
            original, future = self.health_task
            self.health_task = None
            if challenge == original:
                try:
                    facts = future.result()
                    issues = getattr(self, 'observation_issues', {}).copy()
                    failed = {key: issues[key] for key in accounts[:300] if key in issues}
                    if failed:
                        facts['observation_issues'] = failed
                    self.post('health_report', challenge=challenge, facts=facts)
                    challenge = None
                except Exception as exc:
                    logging.warning('Server health report deferred: %s', type(exc).__name__)
        if challenge and not self.health_task:
            self.health_task = (challenge, self.pool.submit(health_snapshot, self.data.get('template')))
        # Windows shutdown may take seconds. Keep polling unaffected accounts while
        # at most two private terminals close, and never dispatch the same account twice.
        for account, future in list(self.releases.items()):
            if future.done():
                del self.releases[account]
                try:
                    future.result()
                except Exception as exc:
                    logging.warning('Terminal maintenance deferred: %s', type(exc).__name__)
        for item in listing.get('cleanups', []) + listing.get('runtime_cleanups', []):
            if len(self.releases) >= 2:
                break
            account = str(UUID(item['account']))
            future = self.checks.get(account)
            if account not in accounts and account not in self.releases and (not future or future.done()):
                self.releases[account] = self.release_pool.submit(self.cleanup, account, item)
        for release in listing.get('trial_releases', []):
            if len(self.releases) >= 2:
                break
            account = str(UUID(release['account']))
            if account not in self.releases:
                revision = str(UUID(release['revision']))
                self.releases[account] = self.release_pool.submit(self.release_trial, account, revision)
        for release in listing.get('downgrade_releases', []):
            if len(self.releases) >= 2:
                break
            account = str(UUID(release['account']))
            if account not in self.releases:
                self.releases[account] = self.release_pool.submit(self.release_trial, account,
                    str(UUID(release['revision'])), 'downgrade', not (release['claimed'] or release.get('unstarted') is True))
        imports = listing.get('imported_releases', [])
        # A still-running shared installation must not starve the next customer.
        previous = getattr(self, 'last_import_probe', {})
        self.last_import_probe = {item['account']:previous.get(item['account'], 0) for item in imports}
        for item in sorted(imports, key=lambda row:self.last_import_probe[row['account']]):
            if len(self.releases) >= 2:
                break
            account = str(UUID(item['account']))
            if account not in self.releases and time.monotonic() >= self.last_import_probe[account]:
                self.last_import_probe[account] = time.monotonic() + 30
                self.releases[account] = self.release_pool.submit(self.release_import, account,
                    str(UUID(item['revision'])), item['reason'], item['path'])
        transfers = listing.get('transfers', [])
        previous = getattr(self,'transfer_retry',{})
        self.transfer_retry = {(item['id'],item['phase']):previous.get((item['id'],item['phase']),0)
                               for item in transfers}
        for move in transfers:
            if len(self.releases)>=2:
                break
            account = str(UUID(move['account']))
            key = (move['id'],move['phase'])
            if account not in self.releases and time.monotonic() >= self.transfer_retry[key]:
                self.transfer_retry[key] = time.monotonic() + 30
                from .transfer_agent import run_job
                self.releases[account] = self.release_pool.submit(run_job,self,move)
        for account in accounts:
            if account in self.releases:
                continue
            try:
                self.process(str(UUID(account)))
            except Exception as exc:
                logging.warning('Account %s: %s',account,type(exc).__name__)

    def cleanup(self, account, item):
        from .terminal_process import stop_terminal, remove_private_files
        request = dict(account=account, slot=str(UUID(item['slot'])))
        claim = self.post('claim_cleanup', **request)
        if claim.get('status') != 'CLEANUP_AUTHORIZED':
            return
        request['claim'] = claim['claim']
        try:
            target = None if claim.get('runtime_only') else assigned_path(
                account, str(TERMINALS / UUID(account).hex / 'terminal64.exe'))
            child = self.children.get(account)
            if child and child[1].poll() is None:
                child[1].terminate()
                child[1].wait(timeout=10)
            if target is not None:
                stop_terminal(target)
            remove_private_files(ROOT, account, target)
            for cache in (self.children, self.checks, self.next_start, self.next_observe):
                cache.pop(account, None)
        except Exception:
            self.post('cleanup_failed', **request)
            raise
        self.post('confirm_cleanup', **request)

    def release_import(self, account, revision, reason, path):
        from operations.terminal_process import imported_terminal_absent
        if reason not in ('trial','downgrade'):
            return
        check = self.checks.get(account)
        if check and not check.done():
            return
        if not imported_terminal_absent(path):
            return
        proof = dict(account=account,revision=revision,path=path)
        if self.post('claim_'+reason+'_import', **proof).get('status') != 'RELEASE_AUTHORIZED':
            return
        # Fence and stop our own child; the imported MT5 process is externally owned.
        child = self.children.get(account)
        if child and child[1].poll() is None:
            child[1].terminate()
            child[1].wait(timeout=10)
        if imported_terminal_absent(path):
            self.post('confirm_'+reason+'_import', **proof)
            self.children.pop(account, None)
            self.checks.pop(account, None)

    def release_trial(self, account, revision, reason="trial", needs_observation=True):
        from operations.terminal_process import stop_terminal
        future = self.checks.get(account)
        if future and not future.done():
            return
        if reason == 'downgrade' and needs_observation:
            target = assigned_path(account, str(TERMINALS / UUID(account).hex / 'terminal64.exe'))
            facts = snapshot(target)
            if not facts:
                return
            # A new fill can invalidate the gateway's last flat snapshot. Report
            # it promptly so the next poll can resume normal account management.
            self.post('heartbeat', account=account, observation=facts)
            if facts.get('positions') != 0 or facts.get('pending') != 0:
                return
        response = self.post('claim_'+reason+'_release', account=account, revision=revision)
        if response.get('status') != 'RELEASE_AUTHORIZED':
            return
        child = self.children.get(account)
        if child and child[1].poll() is None:
            child[1].terminate()
            child[1].wait(timeout=10)
        target = assigned_path(account, str(TERMINALS / UUID(account).hex / 'terminal64.exe'))
        stop_terminal(target)
        self.post('confirm_'+reason+'_release', account=account, revision=revision)
        self.children.pop(account, None)
        self.checks.pop(account, None)

    def observe(self, account, target):
        try:
            facts = snapshot(target, diagnostics=self.observation_issues)
        except subprocess.TimeoutExpired:
            self.observation_issues[account] = 'timeout'
            return
        except (OSError,ValueError):
            self.observation_issues[account] = 'probe'
            return
        if not facts:
            return
        try:
            reply = self.post('heartbeat', account=account, observation=facts, reporting=1)
        except Exception:
            self.observation_issues[account] = 'gateway'
            raise
        self.observation_issues.pop(account, None)
        job = reply.get('report')
        if not job:
            return
        # Accounting failures never change login status or start trading.
        data = 'CAPTURE_UNAVAILABLE'
        try:
            proc = subprocess.run([sys.executable, '-m', 'operations.remote_agent', 'report', '--account', account],
                input=json.dumps(job), capture_output=True, text=True, timeout=28,
                creationflags=subprocess.CREATE_NO_WINDOW)
            if not proc.returncode:
                data = json.loads(proc.stdout)
        except (OSError, ValueError, subprocess.TimeoutExpired):
            pass
        self.post('report', account=account, token=job['token'], capture=data)

    def process(self,account):
        future=self.checks.get(account)
        if future:
            if not future.done():
                return
            del self.checks[account]
            future.result()
        child=self.children.get(account)
        if child and child[1].poll() is not None:
            self.next_start[account]=time.monotonic()+15
            del self.children[account]
            child=None
        evidence = {}
        if child:
            from .runtime_observation import observation
            value = observation(ROOT, account, datetime.now(timezone.utc))
            if value:
                evidence['runtime'] = value
        job=self.post('work',account=account,running=child[0] if child else '',**evidence)
        if not child and job['action'] in ('run','close-all','prepare','reconcile','activate'):
            if job['action'] in ('prepare','reconcile','activate'):
                self.checks[account]=self.pool.submit(self.launch,account,job)
            elif time.monotonic()>=self.next_start.get(account,0):
                self.next_start[account]=time.monotonic()+15
                self.checks[account]=self.pool.submit(self.launch,account,job)
        if time.monotonic()<self.next_observe.get(account,0):
            return
        self.next_observe[account]=time.monotonic()+30
        if not child and job['action']=='idle':
            verify=self.post('credentials',account=account)
            if verify.get('status')=='VERIFY':
                self.checks[account]=self.pool.submit(self.check_login,account,verify)
                return
        target=TERMINALS/UUID(account).hex/'terminal64.exe'
        if target.exists() and account not in self.checks:
            self.checks[account] = self.pool.submit(self.observe, account, assigned_path(account,str(target)))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('action',choices=['enroll','bootstrap','serve','once','observe','report','release-check'])
    p.add_argument('--state',type=Path,default=ROOT/'state'/'host.dpapi')
    p.add_argument('--account')
    p.add_argument('--desktop-child',action='store_true',help=argparse.SUPPRESS)
    p.add_argument('--require-idle', action='store_true')
    p.add_argument('--origin')
    p.add_argument('--ca')
    p.add_argument('--template',type=Path)
    args=p.parse_args()
    if args.action in ('observe','report'):
        from operations.terminal_desktop import start_probe
        target=assigned_path(args.account, str(TERMINALS / UUID(args.account).hex / 'terminal64.exe'))
        try:
            start_probe(target, args.action, child=args.desktop_child)
        except OSError as exc:
            raise SystemExit({5:58, 170:59}.get(getattr(exc,'winerror',0),51)) from None
    if args.action == 'report':
        import MetaTrader5 as mt5
        target = TERMINALS / UUID(args.account).hex / 'terminal64.exe'
        print(json.dumps(report_page(mt5, assigned_path(args.account, str(target)), json.load(sys.stdin)),
                         separators=(',', ':'), allow_nan=False))
        return
    if args.action=='observe':
        target=TERMINALS/UUID(args.account).hex/'terminal64.exe'
        print(json.dumps(native_snapshot(assigned_path(args.account,str(target)), detailed=True)))
        return
    path=args.state.with_name('enrollment.json')
    from operations.mt5_components import check_bundle
    if args.action=='bootstrap' or (args.action=='serve' and path.exists()):
        request=json.loads(path.read_text(encoding='utf-8-sig'))
        check_bundle(Path(request['template']))
        digest=hashlib.sha256(request['invitation'].encode()).hexdigest()
        previous=json.loads(crypt(args.state.read_bytes(),'tradehum-host-v1',decrypt=True)) if args.state.exists() else {}
        if previous.get('bootstrap_digest')!=digest:
            data=enroll(request['origin'],request['invitation'],request.get('ca'))
            data.update(template=request['template'],bootstrap_digest=digest)
            save_state(args.state,data)
        path.unlink()
        if args.action=='bootstrap':
            return
    if args.action=='enroll':
        if not args.template or not args.template.is_file() or args.template.name.lower()!='terminal64.exe':
            p.error('Select a local broker terminal64.exe')
        check_bundle(args.template)
        data=enroll(args.origin,getpass.getpass('One-time host invitation: ').strip(),args.ca)
        data['template']=str(args.template.resolve())
        args.state.parent.mkdir(parents=True,exist_ok=True)
        save_state(args.state,data)
        print('Windows host enrolled')
        return
    agent=Agent(json.loads(crypt(args.state.read_bytes(),'tradehum-host-v1',decrypt=True)),args.state)
    if args.action=='release-check':
        if agent.data['host'] != args.account:
            raise ValueError('Update kit belongs to another machine.')
        check_bundle(Path(agent.data['template']))
        import MetaTrader5
        import telethon
        from trading_app.services import p2_account_worker
        from operations import terminal_worker, trading_terminal_probe, worker_diagnostics, runtime_observation
        if agent.post('idle_release_probe' if args.require_idle else 'release_probe').get('status') != 'READY':
            raise ValueError('Gateway did not confirm this worker.')
        return
    if args.action=='once':
        agent.cycle()
        return
    while True:
        try:
            agent.cycle()
        except Exception as exc:
            logging.warning('Gateway sync deferred: %s',type(exc).__name__)
        time.sleep(2)


if __name__=='__main__':
    main()

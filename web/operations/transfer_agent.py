"""One host-side transfer job. Never runs the native account command in order mode."""
import base64
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import time
from uuid import UUID

from trading_app.p2.demo.account_session import terminal_session_lock
from trading_app.p2.storage.journal import WriterLock
from .terminal_process import stop_terminal
from .transfer_files import CHUNK, MAX_BYTES, archive_workspace, checked, install_workspace


def run_job(agent, job):
    from .remote_agent import ROOT, TERMINALS, assigned_path
    account, move = str(UUID(job['account'])),str(UUID(job['id']))
    phase=job['phase']
    def rpc(op,**payload):
        return agent.post('transfer',move=move,op=op,**payload)
    root=checked(ROOT/'workspaces')
    terminal=assigned_path(account,str(TERMINALS/UUID(account).hex/'terminal64.exe'))
    ticket=checked(ROOT/'transfers'/move)
    ticket.mkdir(parents=True,exist_ok=True)
    error='TRANSFER_CLEANUP_FAILED'
    try:
        with WriterLock(ticket/'operation.lock'):
            if phase=='return_source':
                # Earlier work for this ticket has finished; the old installation was retained.
                return rpc('returned')
            if phase=='clean_target':
                if rpc('cleanup').get('status') != 'clean_target':
                    return
                if checked(terminal.parent/('.transfer-'+move)).is_file():
                    with terminal_session_lock(root,terminal):
                        stop_terminal(terminal)
                    # Preserve any restored files for review. Only rename our own workspace.
                    folder=checked(root/account)
                    if (folder/('.transfer-'+move)).is_file():
                        folder.rename(ticket/'cancelled-workspace')
                    if terminal.parent.exists():
                        terminal.parent.rename(ticket/'cancelled-terminal')
                checked(ticket/'archive.part').unlink(missing_ok=True)
                return rpc('cleaned')
            if phase=='export':
                error='TRANSFER_EXPORT_FAILED'
                binding=rpc('source')
                if 'status' in binding:
                    return binding
                future=agent.checks.get(account)
                if future and not future.done():
                    return
                child=agent.children.get(account)
                if child and child[1].poll() is None:
                    # The gateway already fenced new sends. Allow in-flight broker work to settle.
                    error='TRANSFER_SOURCE_BUSY'
                    child[1].wait(timeout=35)
                if Path(binding['path'])!=terminal:
                    raise ValueError('TRANSFER_BINDING_MISMATCH')
                with terminal_session_lock(root,terminal), WriterLock(checked(root/account)/'session.lock'):
                    if any((root/account/name).exists() for name in ('engine.stop','worker.stop')):
                        raise ValueError('TRANSFER_SOURCE_STOPPED')
                    raw=archive_workspace(root,account,binding['fingerprint'],binding['settings_digest'])
                    stop_terminal(terminal)
                for n in range(binding['stored'],(len(raw)+CHUNK-1)//CHUNK):
                    offset=n*CHUNK
                    rpc('upload',number=n,bytes=base64.b64encode(raw[offset:offset+CHUNK]).decode())
                    if len(raw)>48*CHUNK:
                        time.sleep(1)  # Leave gateway capacity for heartbeats and other account work.
                return rpc('exported',size=len(raw),sha256=hashlib.sha256(raw).hexdigest())
            if phase!='import':
                raise ValueError('TRANSFER_PHASE_CHANGED')
            error='TRANSFER_IMPORT_FAILED'
            binding=rpc('destination')
            if 'status' in binding:
                return binding
            if not 1<=binding['parts']<=(MAX_BYTES+CHUNK-1)//CHUNK or Path(binding['path'])!=terminal:
                raise ValueError('TRANSFER_BINDING_MISMATCH')
            cache=checked(ticket/'archive.part')
            if cache.exists() and (not cache.is_file() or cache.stat().st_nlink!=1 or cache.stat().st_size>MAX_BYTES):
                raise ValueError('TRANSFER_CACHE_INVALID')
            with cache.open('a+b') as stream:
                # Keep complete blocks across an interrupted download. Re-fetch the last
                # short block, and verify the entire archive against the source receipt.
                complete=stream.tell()//CHUNK
                stream.truncate(complete*CHUNK)
                for number in range(complete,binding['parts']):
                    part=base64.b64decode(rpc('download',number=number)['bytes'],validate=True)
                    if not 0<len(part)<=CHUNK or (len(part)!=CHUNK and number+1!=binding['parts']):
                        raise ValueError('TRANSFER_PART_INVALID')
                    stream.write(part)
                    if binding['parts']>48:
                        time.sleep(1)
            raw=cache.read_bytes()
            if hashlib.sha256(raw).hexdigest()!=binding['hash']:
                cache.unlink()
                raise ValueError('TRANSFER_ARCHIVE_DAMAGED')
            # Reserve an empty destination directory. Never adopt a pre-existing MT5 installation.
            terminal.parent.parent.mkdir(parents=True,exist_ok=True)
            marker=terminal.parent/('.transfer-'+move)
            if not terminal.parent.exists():
                from tempfile import TemporaryDirectory
                with TemporaryDirectory(dir=terminal.parent.parent) as temp:
                    stage=Path(temp)/'account'
                    stage.mkdir()
                    (stage/marker.name).touch()
                    stage.rename(terminal.parent)
            if not checked(marker).is_file():
                raise ValueError('TRANSFER_DESTINATION_TERMINAL_EXISTS')
            install_workspace(root,account,move,binding['hash'],raw,binding['fingerprint'],binding['settings_digest'],
                relocated_paths=(binding['source_path'],terminal) if binding.get('rewrite_path') else None)
            result=check_destination(agent,account,terminal,ticket,binding)
            receipt=rpc('accept',sha256=binding['hash'],result=result)
            if receipt.get('status')=='complete':
                cache.unlink(missing_ok=True)
            return receipt
    except Exception:
        rpc('issue',code=error)
        raise


def check_destination(agent,account,terminal,ticket,binding):
    from .remote_agent import ROOT, prepare_file
    from .windows_secrets import seal
    manifest=binding['manifest']
    if (manifest['binding']['account_id']!=account or Path(manifest['binding']['terminal_path'])!=terminal
            or Path(manifest['workspace'])!=ROOT/'workspaces'
            or manifest['origin'].rstrip('/')!=agent.data['origin'].rstrip('/')):
        raise ValueError('TRANSFER_MANIFEST_CHANGED')
    probe=binding['probe']
    prepare_file(terminal,Path(agent.data['template']),probe['sha256'])
    probe['protected_secret']=base64.b64encode(seal(probe.pop('credentials'),account,probe['host'],probe['version'])).decode()
    probe.update(recovery=True,existing_observer=False,workspace=manifest['workspace'])
    result=subprocess.run([sys.executable,'-m','operations.trading_terminal_probe','--account',account],input=json.dumps(probe),
        text=True,capture_output=True,check=True,timeout=110,creationflags=subprocess.CREATE_NO_WINDOW)
    from .worker_diagnostics import terminal_failure
    if terminal_failure(result):
        raise ValueError('TRANSFER_BROKER_VERIFICATION_FAILED')
    path=ticket/'manifest.json'
    path.write_text(json.dumps(manifest),encoding='utf-8')
    # This read-only subprocess has no credential that can authorize any order or acquire a lease.
    secrets=dict(identity=binding['identity'],identity_proof=binding['proof'],transport='0'*64)
    if 'ledger_secret' in binding:
        secrets['ledger_secret']=binding['ledger_secret']
    result=subprocess.run([sys.executable,'-m','operations.terminal_worker','reconcile',
        '--account',account,'--transfer',str(UUID(ticket.name))],input=json.dumps(secrets),text=True,capture_output=True,
        check=True,timeout=90,creationflags=subprocess.CREATE_NO_WINDOW)
    if len(result.stdout)>32768:
        raise ValueError('TRANSFER_RECONCILIATION_TOO_LARGE')
    return json.loads(result.stdout)

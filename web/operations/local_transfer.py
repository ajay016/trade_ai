"""Export an account owned by the native Windows host to an enrolled worker."""
import hashlib
import json
import logging
import os
import sys
from datetime import timedelta
from pathlib import PureWindowsPath

from django.conf import settings
from django.db import connection, transaction
from django.utils import timezone
from worker_gateway.security import cipher
from . import host_transfer as transfers
from .models import AccountWorker, BrokerEnrollment, TerminalTransfer, TransferPart
from .remote_hosts import seal_remote
from .transfer_files import CHUNK, archive_workspace, checked
from .windows_secrets import unseal


def process_local_moves(host):
    if os.name != 'nt' or host.name != settings.LOCAL_MT5_NODE:
        return
    due = TerminalTransfer.objects.filter(source=host,source_agent=None,finished_at=None,
        phase__in=('export','return_source'),created_at__lte=timezone.now()-timedelta(seconds=6))
    for pk in due.order_by('created_at').values_list('pk',flat=True):
        try:
            export_local(pk,host)
        except Exception as exc:
            logging.getLogger(__name__).warning('Local terminal transfer %s deferred (%s)',pk,type(exc).__name__)
            due.filter(pk=pk).update(issue='TRANSFER_EXPORT_FAILED')


@transaction.atomic
def export_local(pk,host):
    # Only the native host can open its Windows-protected login. The destination
    # receives a new account-bound envelope through its authenticated gateway.
    from .provisioning import account_path
    from .terminal_process import stop_terminal
    if os.name != 'nt' or host.name != settings.LOCAL_MT5_NODE:
        return
    phase=TerminalTransfer.objects.filter(pk=pk).values_list('phase',flat=True).first()
    if phase=='return_source':
        transfers.lock_pool()
    move=TerminalTransfer.objects.select_for_update().filter(pk=pk,source=host,source_agent=None,finished_at=None).first()
    if not move or move.phase!=phase:
        return
    now=timezone.now()
    if phase=='return_source':
        transfers.restore_source(move,now)
        return
    if phase!='export':
        return
    if not transfers.valid(move,now):
        transfers.begin_rollback(move,'TRANSFER_BINDING_CHANGED')
        return
    worker=AccountWorker.objects.select_for_update().get(pk=move.account_id)
    row=BrokerEnrollment.objects.select_for_update().get(pk=move.account_id)
    if any(expiry and expiry>now for expiry in (worker.lease_until,row.lease_until)):
        return
    folder=checked(transfers.config.runtime_root()/'workspaces')
    path=checked(account_path(host.pk,move.account_id))
    if PureWindowsPath(move.source_slot.terminal_path)!=PureWindowsPath(path):
        raise ValueError('The original private installation has changed.')
    # A report collector may still be finishing its final MT5 query.
    with connection.cursor() as cur:
        key=int.from_bytes(hashlib.sha256(('product-report-account:'+str(move.account_id)).encode()).digest()[:8],'big',signed=True)
        cur.execute('SELECT pg_try_advisory_xact_lock(%s)',[key])
        if not cur.fetchone()[0]:
            return
    native=str(settings.BASE_DIR.parent/'src')
    if native not in sys.path:
        sys.path.insert(0,native)
    from trading_app.p2.demo.account_session import terminal_session_lock
    from trading_app.p2.storage.journal import WriterLock
    with terminal_session_lock(folder,path), WriterLock(checked(folder/str(move.account_id))/'session.lock'):
        directory=folder/str(move.account_id)
        if any((directory/name).exists() for name in ('engine.stop','worker.stop')):
            raise ValueError('Resolve the saved worker halt before moving the account.')
        raw=archive_workspace(folder,move.account_id,move.account.identity_fingerprint,move.config.manifest['settings_digest'])
        binding=json.loads((directory/'binding.json').read_bytes())
        if PureWindowsPath(binding['terminal_path'])!=PureWindowsPath(path):
            raise ValueError('The original account journal belongs to another terminal.')
        creds=unseal(bytes(row.protected_secret),row.pk,host.pk,row.version)
        transfers.identity_proof(row,creds)
        move.sealed_source_login=seal_remote(creds,row.pk,move.destination_id,move.pk)
        stop_terminal(path)
    encryption=cipher()
    move.parts.all().delete()
    TransferPart.objects.bulk_create((TransferPart(transfer=move,number=n,encrypted=encryption.encrypt(part),
        digest=hashlib.sha256(part).hexdigest()) for n,part in enumerate(
        raw[offset:offset+CHUNK] for offset in range(0,len(raw),CHUNK))),batch_size=32)
    move.phase,move.size,move.archive_hash,move.issue='import',len(raw),hashlib.sha256(raw).hexdigest(),''
    move.save(update_fields=['phase','size','archive_hash','issue','sealed_source_login'])

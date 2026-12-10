"""Finish a committed account deletion on the Windows host that owns its slot."""
from datetime import timedelta
from pathlib import Path
import os
import shutil
import subprocess

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from .models import TerminalCleanup, TerminalSlot
from .provisioning import safe_path


def terminal_for(job):
    slot = job.slot
    root = safe_path(settings.PROVISIONING_ROOT)
    if not root.is_dir():
        raise OSError('Provisioning storage unavailable')
    terminal = safe_path(slot.terminal_path)
    allowed = (root / 'a' / job.account_id.hex / 'terminal64.exe',
               root / 'accounts' / str(slot.host_id) / str(job.account_id) / 'terminal64.exe')
    if terminal not in allowed or slot.enabled or hasattr(slot, 'assignment') or hasattr(slot, 'terminalpreparation'):
        raise ValidationError('Terminal ownership needs review')
    for other in TerminalSlot.objects.filter(host_id=slot.host_id).exclude(pk=slot.pk).values_list('terminal_path', flat=True):
        if Path(other).is_relative_to(terminal.parent):
            raise ValidationError('Another slot uses this folder')
    return terminal


def stop_terminal(terminal):
    # Keep a process handle while checking its image and waiting for exit.
    # A PID alone can be recycled, and other accounts run the same binary name.
    subprocess.run(['powershell.exe', '-NoProfile', '-NonInteractive', '-Command', """
$ErrorActionPreference = 'Stop'
# No matching process is a successful, already-stopped terminal.
foreach ($process in [System.Diagnostics.Process]::GetProcessesByName('terminal64')) {
    if (-not $process.HasExited -and -not $process.Path) { throw 'Cannot identify terminal process' }
    if ($process.Path -ne $env:SIGNALDESK_TERMINAL) { continue }
    if ($process.HasExited) { continue }
    $null = $process.Handle
    if ($process.Path -ne $env:SIGNALDESK_TERMINAL) { throw 'Terminal image changed' }
    if ($process.CloseMainWindow() -and $process.WaitForExit(10000)) { continue }
    if (-not $process.HasExited) { $process.Kill() }
    if (-not $process.WaitForExit(5000)) { throw 'Terminal still running' }
}
"""], env={**os.environ, 'SIGNALDESK_TERMINAL': str(terminal)}, check=True,
        capture_output=True, timeout=30, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))


@transaction.atomic
def clean_one(host, account_id):
    # The account and startup records are already gone. Hold the job/slot lock
    # across this bounded operation. After a crash a missing folder is success.
    job = (TerminalCleanup.objects.select_for_update(skip_locked=True, of=('self', 'slot'))
           .select_related('slot').filter(account_id=account_id, slot__host=host).first())
    if job is None or host.name != settings.LOCAL_MT5_NODE or not host.enabled:
        return
    try:
        terminal = terminal_for(job)
        stop_terminal(terminal)
        folder = safe_path(terminal.parent)
        try:
            folder.stat()
        except FileNotFoundError:
            pass
        else:
            shutil.rmtree(folder)
    except (ValidationError, OSError, subprocess.SubprocessError) as exc:
        job.issue = 'ownership' if isinstance(exc, ValidationError) else 'files'
        job.retry_at = timezone.now() + timedelta(minutes=1)
        job.save(update_fields=['issue', 'retry_at'])
        return
    slot = job.slot
    job.delete()
    slot.delete()


def attempt_local_cleanup(host, account_id):
    if os.name == 'nt' and host.name == settings.LOCAL_MT5_NODE and host.enabled:
        clean_one(host, account_id)


def process_cleanup(host):
    if host.name != settings.LOCAL_MT5_NODE or not host.enabled:
        return
    due = TerminalCleanup.objects.filter(slot__host=host, retry_at__lte=timezone.now()).order_by('retry_at')
    for account_id in list(due.values_list('account_id', flat=True)[:4]):
        clean_one(host, account_id)

"""Owner-requested reload of the existing Windows scheduled host, not account activation."""
import os
import subprocess
from django.conf import settings
from django.core.exceptions import ValidationError
from .services import _root


def reload_services(host, actor, *, confirmed=False):
    _root(actor)
    if not confirmed:
        raise ValidationError('Confirm the brief interruption for all accounts on this machine first.')
    if os.name != 'nt' or not host.enabled or host.name != settings.LOCAL_MT5_NODE:
        raise ValidationError('Reload is available only for this enabled Windows machine.')
    command=['powershell.exe','-NoProfile','-NonInteractive','-File',
             str(settings.BASE_DIR/'scripts'/'product_host_reload.ps1'),
             '-Node',str(host.pk),'-OwnerId',str(actor.pk)]
    try:
        result=subprocess.run(command,capture_output=True,text=True,timeout=35,
                              creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    except (OSError,subprocess.TimeoutExpired):
        raise ValidationError('Service reload could not be confirmed. Check Accounts before trying again; do not assume trading resumed.') from None
    if result.returncode or result.stdout.strip()!='RELOAD_START_REQUESTED':
        if 'RELOAD_RECENTLY_REQUESTED' in result.stderr or 'RELOAD_ALREADY_RUNNING' in result.stderr:
            raise ValidationError('A reload was recently requested. Wait at least one minute, then check Accounts.')
        raise ValidationError('Services could not be reloaded safely. Check the Windows startup task and account status. Trading has not been confirmed as resumed.')
    return 'Service restart requested. Wait for account recovery, then check Accounts. Only Listening for signals confirms readiness; use Resume trading for an account still needing attention.'

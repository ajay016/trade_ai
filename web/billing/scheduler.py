import json
import os
import subprocess
from pathlib import Path
from django.core.exceptions import ValidationError
from .services import root_required
from .models import BillingAudit


def configure(actor,action):
    root_required(actor)
    if action not in ('Install','Status','Disable'):raise ValidationError('Unknown billing scheduler action.')
    if os.name!='nt':raise ValidationError('This setup control is for Windows. Use the documented billing worker service on other hosts.')
    script=Path(__file__).resolve().parents[1]/'scripts/product_billing_task.ps1'
    try:
        result=subprocess.run(['powershell.exe','-NoProfile','-NonInteractive','-ExecutionPolicy','Bypass','-File',str(script),'-Action',action],
            capture_output=True,text=True,timeout=30,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        if result.returncode:raise ValueError('Task registration failed')
        state=json.loads(result.stdout)
        if not isinstance(state,dict):raise ValueError('Invalid task status')
    except (OSError,ValueError,subprocess.TimeoutExpired) as exc:
        raise ValidationError('Windows could not confirm the billing schedule. Check this Windows user’s Task Scheduler permission, then check status before retrying. Trading was not changed.') from exc
    if action!='Status':BillingAudit.objects.create(actor=actor,action='billing_schedule_'+action.lower(),reason='Owner billing processing screen',after=state)
    return state

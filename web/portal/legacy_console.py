"""Local-only owner controls. Browsers cannot supply a command, path or approval."""
import json
import subprocess
from uuid import uuid4
from urllib.parse import urlsplit

from django.conf import settings
from django.core import signing
from django.core.exceptions import ValidationError
from django.http import HttpResponse, JsonResponse
from django.shortcuts import redirect, render
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from operations.account_supervisor import private_env
from operations.models import AccountLease, AccountProcess, AccountRuntimeControl
from reporting.controller_import import collect
from .views import allowed

ACTIONS = ('start','stop','restart','resume')
NOTICES = {
    'START_ACCEPTED_CHECK_HEARTBEAT':'Start accepted. Waiting for an advancing controller heartbeat.',
    'STOP_REQUESTED_CHECK_EXIT':'Stop requested. Wait for the controller to exit. Existing trades stay open.',
    'ANOTHER_PANEL_ACTION_IN_PROGRESS':'Another controller request is in progress. Refresh status.',
    'CONTROLLER_OR_CHECK_ACTIVE':'This terminal is already in use. No second session was started.',
    'SAVED_HALT_CHECK_RECOVERY':'A saved halt blocks startup. Run Check recovery after the controller exits.',
    'CHECK_RECOVERY_BEFORE_START':'The previous session has no confirmed clean stop. Run Check recovery.',
    'STOP_AND_CONFIRM_EXIT_FIRST':'Stop the active controller and wait for exit before running recovery.',
    'P2_DEMO_RESTART_CHECK_PASSED':'Recovery passed. The controller is stopped. Start it separately when ready.',
    'EXIT_NOT_CONFIRMED':'Exit was not confirmed. The replacement controller was not launched.',
    'START_CANCELLED_BY_STOP':'The stop request cancelled this start.',
    'NO_CONFIRMED_SESSION_TO_RESTART':'No active session was confirmed. Check status before choosing Start.',
    'CONFIGURED_EXNESS_TERMINAL_MISSING':'The configured Exness terminal executable is missing on this host.',
}



def gateway(action, *args):
    root = settings.BASE_DIR.parent
    command = [str(root/'venv/Scripts/python.exe'), '-m', 'trading_app.services.p2_owner_console', action, *args]
    from operations.account_configuration import runtime_root
    env=private_env()
    env['P2_ACCOUNT_WORKSPACES']=str(runtime_root()/'workspaces')
    result = subprocess.run(command, cwd=root, env=env, capture_output=True,
        timeout=105 if action in ACTIONS else 25, creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    if result.returncode:
        raise ValueError('Controller evidence or command unavailable. Check the current status before retrying.')
    return json.loads(result.stdout)


@never_cache
@require_http_methods(['GET','POST'])
def console(request):
    if not allowed(request):
        return redirect('/login/')
    if not request.user.is_superuser:
        return HttpResponse('Owner access required',status=403)
    if (urlsplit('//'+request.get_host()).hostname not in ('localhost','127.0.0.1','::1')
            or request.META.get('REMOTE_ADDR') not in ('127.0.0.1','::1')):
        return HttpResponse('Use the local owner dashboard on the Windows controller host.',status=403)
    tab=request.GET.get('tab','control')
    if tab not in ('control','messages','logs','coverage'):
        return HttpResponse('Unknown section',status=404)
    context={'title':'Telegram demo controller','tab':tab}
    try:
        if request.method=='POST':
            action=request.POST.get('action')
            signed=signing.loads(request.POST.get('ticket',''),salt='legacy-owner-action',max_age=900)
            if action not in ACTIONS or signed[:2]!=[request.user.pk,action]:
                raise ValueError('Expired or invalid action. Refresh the page.')
            if action in ('start','restart','resume') and (settings.NATIVE_GRANTS_ENABLED or
                    AccountLease.objects.filter(expires_at__gt=timezone.now()).exists() or
                    AccountRuntimeControl.objects.exclude(desired='stopped').exists() or
                    AccountProcess.objects.filter(state__in=('STARTING','RUNNING','STOPPING','UNKNOWN','ORPHANED')).exists()):
                raise ValueError('A product execution worker or native grant mode is active. Keep the two execution systems separate.')
            args=['--request-id',signed[2],'--owner',str(request.user.pk)]
            if settings.OWNER_DEMO_TERMINAL:
                args.extend(['--terminal-path',settings.OWNER_DEMO_TERMINAL])
            receipt=gateway(action,*args)
            context['notice']=NOTICES.get(receipt['result'], receipt['result'].replace('_',' '))
        if tab=='control':
            context['status']=gateway('status')
            if request.GET.get('poll')=='1':
                return JsonResponse(context['status'])
            context['controls']=[(a,label,signing.dumps([request.user.pk,a,str(uuid4())],salt='legacy-owner-action'))
                for a,label in (('start','Start demo trading'),('stop','Stop controller'),('resume','Check recovery'),('restart','Restart demo trading'))]
        elif tab=='messages':
            context['evidence']=gateway('evidence','--search='+request.GET.get('q','')[:32],'--page='+request.GET.get('page','1'))
        elif tab=='coverage':
            context['coverage']=gateway('coverage')
        else:
            records,warnings,_=collect(settings.BASE_DIR.parent/'data/p2')
            context['logs']=sorted(records,key=lambda r:r[1],reverse=True)[:100]
            context['warnings']=warnings
    except (signing.BadSignature, OSError, ValueError, subprocess.SubprocessError, KeyError, ValidationError) as exc:
        context['error']=str(exc) if type(exc) is ValueError and not isinstance(exc,json.JSONDecodeError) else 'Result unavailable. Refresh status before issuing another action.'
        if request.GET.get('poll')=='1':
            return JsonResponse({'error':'Status unavailable'},status=503)
    return render(request,'portal/legacy_console.html',context)

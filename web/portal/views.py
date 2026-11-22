"""Server-rendered product pages; existing services remain authoritative."""
import copy
import json
import re
from django.contrib import messages
from django.http import HttpResponse, JsonResponse
from django.urls import reverse
from django.shortcuts import render, redirect
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods
from accounts import views as accounts
from accounts import identity
from billing.models import PackageVersion
from billing import views as billing
from billing import payment_views as payments
from reporting import views as reporting
from operations import views as operations
from . import forms
from uuid import UUID
from django.http import Http404
from django.core.exceptions import ValidationError, PermissionDenied, ImproperlyConfigured, ObjectDoesNotExist
import uuid
from django.views.decorators.debug import sensitive_post_parameters, sensitive_variables


@never_cache
@require_http_methods(['GET','POST'])
def close_all(request):
    if not allowed(request):return redirect('/login/')
    if not request.user.is_superuser:return HttpResponse('Owner only',status=403)
    from operations import close_all as service
    error=None
    if request.method=='POST':
        try:
            service.request(request.user,request.POST.get('request_id'),request.POST.get('reason'),
                            confirmed=request.POST.get('confirmed')=='yes',include_real=True)
            messages.success(request,'Close request recorded. Check every account result below; queued does not mean closed.')
            return redirect(request.path)
        except (ValidationError,ValueError,TypeError) as exc:
            error=exc.messages[0] if isinstance(exc,ValidationError) else 'OWNER_CLOSE_REQUEST_INVALID'
    return render(request,'portal/close_all.html',dict(title='Close all account exposure',
        commands=service.status(request.user),request_id=uuid.uuid4(),error=error))


@never_cache
@require_http_methods(['GET','POST'])
def terminal_resources(request):
    if not allowed(request):return redirect('/login/')
    if not request.user.is_superuser:return HttpResponse('Owner only',status=403)
    from operations import terminal_resources as service
    error=None
    if request.method=='POST':
        try:
            service.collect(request.user,request.POST.get('request_id'))
            messages.success(request,'Resource sample saved. No account connection or capacity change.')
            return redirect(request.path)
        except (ValidationError,ValueError,TypeError) as exc:
            error=exc.messages[0] if isinstance(exc,ValidationError) else 'RESOURCE_REQUEST_INVALID'
    samples=list(service.history(request.user))
    from operations.models import ResourceObservation
    observation=ResourceObservation.objects.filter(actor=request.user).order_by('-started_at').first()
    return render(request,'portal/terminal_resources.html',dict(samples=samples,baselines=service.baselines(samples),dispatch=service.dispatch_summary(request.user),
        request_id=uuid.uuid4(),error=error,resource_observation=observation))


def invoke(request, view, payload=None, **kwargs):
    # Reuse the existing guarded application boundary without making HTTP calls
    # or trusting a user-supplied endpoint. The outer form retains CSRF checks.
    internal = copy.copy(request)
    if payload is not None:
        internal._body = json.dumps(payload).encode()
        internal.method = "POST"
    else:
        internal.method = "GET"
    return view(internal, **kwargs)


@require_http_methods(["GET"])
def home(request):
    from billing.catalogue import public_context
    return render(request, "portal/home.html", public_context())


AUTH = {
    "login": (accounts.sign_in, ["email", "password"], "Sign in"),
    "register": (identity.register, ["email", "password"], "Create an account"),
    "forgot-password": (lambda r: identity.request_link(r, purpose="reset"), ["email"], "Reset your password"),
    "resend-verification": (lambda r: identity.request_link(r, purpose="verify"), ["email"], "Resend verification"),
    "verify-email": (lambda r: identity.confirm_link(r, purpose="verify"), ["uid", "token", "password"], "Verify your email"),
    "reset-password": (lambda r: identity.confirm_link(r, purpose="reset"), ["uid", "token", "password"], "Choose a new password"),
}


@never_cache
@require_http_methods(["GET", "POST"])
@sensitive_post_parameters('password')
def auth_page(request, page="login", owner_only=False):
    view, fields, title = AUTH[page]
    link_page = page in ("verify-email", "reset-password")
    flow_key = "identity_link_" + page
    if link_page and request.method == "GET" and ("uid" in request.GET or "token" in request.GET):
        # Remove bearer tokens before rendering assets/forms. Keep each purpose
        # separate in the server-side session; the identity service checks expiry.
        request.session[flow_key] = {k: request.GET.get(k, "")[:4096] for k in ("uid", "token")}
        response = redirect("/" + page + "/")
        response["Referrer-Policy"] = "no-referrer"
        return response
    error = None
    if request.method == "POST":
        payload = {k: request.POST.get(k, "") for k in fields}
        if page == 'login':
            from accounts.web_login import begin
            try:
                # MFA is a separate, unauthenticated second step for both roles.
                email=request.POST.get('email',request.POST.get('username',''))
                ready=begin(request,email,request.POST.get('password',''),owner_only=owner_only)
                from billing.catalogue import landing
                return redirect(landing(request, owner_only) if ready else '/login/verify/')
            except ValidationError as exc:
                error=exc.messages[0]
        else:
            return _identity_form_post(request,page,view,fields,payload,link_page,flow_key,title)
    controls = _auth_controls(fields,request,link_page)
    return render(request, "portal/auth.html", {"title": title, "fields": controls, "error": error, "auth_page": page,"owner_only":owner_only})


def _identity_form_post(request,page,view,fields,payload,link_page,flow_key,title):
    if link_page:
        payload.update(request.session.get(flow_key, {"uid": "", "token": ""}))
    result = invoke(request, view, payload)
    data = json.loads(result.content)
    if result.status_code < 400:
        if link_page:request.session.pop(flow_key, None)
        messages.success(request, data.get("detail") or data.get("status") or "Request accepted. Check your email, or sign in after verification.")
        return redirect("/login/")
    error = data.get("detail") or data.get("error", "Request failed").replace("_", " ")
    controls=_auth_controls(fields,request,link_page)
    return render(request,'portal/auth.html',dict(title=title,fields=controls,error=error,auth_page=page))


def _auth_controls(fields,request,link_page):
    controls = []
    for field in fields:
        if link_page and field in ("uid", "token"):
            continue
        controls.append({"name": field, "label": "Authenticator code (owner)" if field == "otp" else field.replace('_',' ').capitalize(),
                         "type": "hidden" if field in ("uid","token") else "password" if field == "password" else "email" if field == "email" else "text",
                         "value": request.GET.get(field, "") if field in ("uid","token") else "", "required": field != "otp"})
    return controls


@never_cache
@require_http_methods(['GET','POST'])
@sensitive_post_parameters('otp')
@sensitive_variables('secret')
def verify_login(request):
    from accounts.web_login import pending_user,complete,setup_secret
    from django.core.exceptions import ImproperlyConfigured
    if not pending_user(request):return redirect('/login/')
    error=None
    if request.method=='POST':
        try:return redirect(complete(request,request.POST.get('otp','')))
        except ValidationError as exc:error=exc.messages[0]
    try:secret=setup_secret(request)
    except ImproperlyConfigured:
        secret=None;error='Verification is temporarily unavailable. Please contact the administrator.'
    return render(request,'portal/verify_login.html',dict(error=error,setup_secret=secret))


@never_cache
@require_http_methods(['GET'])
@sensitive_variables('secret')
def login_qr(request):
    from accounts.web_login import pending_user,setup_secret
    from django.core.exceptions import ImproperlyConfigured
    import io,qrcode,pyotp
    from qrcode.image.svg import SvgPathFillImage
    user=pending_user(request)
    if not user:return HttpResponse(status=404)
    try:secret=setup_secret(request)
    except ImproperlyConfigured:return HttpResponse(status=503)
    if not secret:return HttpResponse(status=404)
    output=io.BytesIO()
    qrcode.make(pyotp.TOTP(secret).provisioning_uri(name=user.email,issuer_name='SignalDesk'),image_factory=SvgPathFillImage).save(output)
    return HttpResponse(output.getvalue(),content_type='image/svg+xml')


@require_http_methods(["POST"])
def sign_out(request):
    accounts.sign_out(request)
    return redirect("/login/")


PAGES={'overview':'Overview','accounts':'Accounts','trades':'Trades & reports','subscription':'Subscription',
       'users':'Customers','packages':'Packages','incidents':'Incidents','controllers':'Controllers',
       'notifications':'Notifications','profile':'Profile','help':'Help & readiness','more':'More'}
OWNER_PAGES={'users','packages','incidents','controllers'}


def allowed(request):
    return json.loads(invoke(request, accounts.session).content)['user'] is not None


@never_cache
@require_http_methods(['POST'])
def partner_readiness(request):
    if not allowed(request):
        return redirect('/login/')
    if not request.user.is_superuser:
        return HttpResponse('Owner only', status=403)
    from operations.readiness import check_partner_report
    result = check_partner_report(request.user)
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        return JsonResponse(result, status=200 if result['ok'] else 503)
    (messages.success if result['ok'] else messages.error)(request, result['detail'])
    return redirect('/help/')


def read(request, view, **kwargs):
    result=invoke(request,view,**kwargs)
    if result.status_code>=400:
        raise PageError(result.status_code,json.loads(result.content))
    return json.loads(result.content)


@never_cache
@require_http_methods(['GET','POST'])
def fleet_reports(request):
    if not allowed(request):return redirect('/login/')
    if not request.user.is_superuser:return HttpResponse('Owner only',status=403)
    from operations.models import WorkerHost, AccountWorker
    from reporting.fleet_collection import tick
    from reporting.models import CollectionProgress
    from django.core.exceptions import ObjectDoesNotExist
    if request.method=='POST':
        try:
            host=WorkerHost.objects.get(pk=request.POST.get('host'))
            result=tick(request.user,host.pk)
            messages.success(request,json.dumps(result))
        except (ObjectDoesNotExist,ValidationError,ValueError):
            messages.error(request,'Report host or account binding needs review.')
        return redirect('fleet-report-collection')
    from .tables import paginate
    from django.db.models import Q
    query=AccountWorker.objects.select_related('account__owner','slot__host').filter(slot__isnull=False)
    search=request.GET.get('search','').strip()
    if len(search)>100:return HttpResponse('Search too long',status=400)
    if search:query=query.filter(Q(account__label__icontains=search)|Q(account__owner__email__icontains=search))
    try:page,paging,_=paginate(request,query,{'account':'account__label','time':'created_at'},'account')
    except ValueError:return HttpResponse('Invalid table query',status=400)
    selected=list(page.object_list)
    progress={p.account_id:p for p in CollectionProgress.objects.filter(account_id__in=[w.pk for w in selected])}
    rows=[{'worker':worker,'progress':progress.get(worker.pk)} for worker in selected]
    return render(request,'portal/fleet_reports.html',{'hosts':WorkerHost.objects.all(),'rows':rows,'paging':paging})


@never_cache
@require_http_methods(['GET','POST'])
def signal_inbox(request):
    if not allowed(request):return redirect('/login/')
    if not request.user.is_superuser:return HttpResponse('Owner only',status=403)
    from operations.signal_inbox import route,import_batch,replay_once
    from operations.models import SignalRoute,SignalDelivery,SignalStream,AccountInterpretation,InterpretationResult
    from operations.interpretation import bind,process_once,retry,tick
    from trading.models import TradingAccount
    from django.core.exceptions import ObjectDoesNotExist
    if request.method=='POST':
        try:
            name=request.POST.get('stream','')
            action=request.POST.get('action')
            if action=='route':
                row=route(request.user,name,request.POST.get('account'),request.POST.get('enabled')=='on')
                result={'status':'REPLAY_ROUTE_SAVED','enabled':row.enabled,'orders_sent':0}
            elif action=='import':
                upload=request.FILES.get('file')
                if not upload:raise ValidationError('Select a replay JSON file')
                result=import_batch(request.user,name,upload.read(2*1024*1024+1))
            elif action=='replay':result=replay_once(request.user,request.POST.get('account'),name)
            elif action=='bind':
                bind(request.user,name,request.POST.get('provider'),int(request.POST.get('chat_id','')))
                result={'status':'INTERPRETER_BOUND','orders_sent':0}
            elif action=='interpret':result=process_once(request.user,request.POST.get('account'),name)
            elif action=='retry':result=retry(request.user,request.POST.get('account'),name)
            elif action=='interpret_tick':result=tick(request.user,name)
            else:raise ValidationError('Unknown replay action')
            messages.success(request,json.dumps(result))
        except (ObjectDoesNotExist,ValidationError,ValueError):
            messages.error(request,'Replay configuration or envelope rejected; no trading actions.')
        return redirect('signal-inbox')
    from .tables import paginate
    sections={}
    for key,query,field in (
        ('routes',SignalRoute.objects.select_related('stream','account__owner'),'updated_at'),
        ('deliveries',SignalDelivery.objects.select_related('account','envelope__stream'),'envelope__received_at'),
        ('interpretations',AccountInterpretation.objects.select_related('account','binding__stream'),'updated_at'),
        ('results',InterpretationResult.objects.select_related('delivery__envelope','interpretation__account'),'recorded_at')):
        try:rows,paging,_=paginate(request,query,{'time':field},'-time',prefix=key+'_')
        except ValueError:return HttpResponse('Invalid table query',status=400)
        sections[key]=rows;sections[key+'_paging']=paging
    return render(request,'portal/signal_inbox.html',{
        'accounts':TradingAccount.objects.filter(environment='demo')[:25],
        'streams':SignalStream.objects.all()[:25],
        **sections})


@never_cache
@require_http_methods(['GET','POST'])
def email_check(request):
    if not allowed(request):return redirect('/login/')
    if not request.user.is_superuser:return HttpResponse('Owner only',status=403)
    from accounts.mail_check import check
    result=check() if request.method=='POST' else None
    return render(request,'portal/email_check.html',{'result':result})


@never_cache
@require_http_methods(['GET'])
def order_intents(request,account_id):
    if not allowed(request):return redirect('/login/')
    if not request.user.is_superuser:return HttpResponse('Owner only',status=403)
    from django.shortcuts import get_object_or_404
    from trading.models import TradingAccount
    from operations.models import AccountOrderIntent
    account=get_object_or_404(TradingAccount,pk=account_id)
    from .tables import paginate
    query=AccountOrderIntent.objects.filter(account=account).prefetch_related('events')
    search=request.GET.get('search','').strip()
    if len(search)>100:return HttpResponse('Invalid search',status=400)
    if search:query=query.filter(code__icontains=search)
    try:rows,paging,headers=paginate(request,query,{'time':'created_at','state':'state','operation':'operation'},'-time')
    except ValueError:return HttpResponse('Invalid table query',status=400)
    from operations.native_authorization import approval_status
    from operations.live_signals import status as live_status
    return render(request,'portal/order_intents.html',{'account':account,'rows':rows,'paging':paging,'headers':headers,
        'authorization':approval_status(account_id),'live_queue':live_status(account_id)})


@never_cache
@require_http_methods(['GET','POST'])
def account_runtime(request,account_id):
    if not allowed(request):return redirect('/login/')
    if not request.user.is_superuser:return HttpResponse('Owner only',status=403)
    from django.shortcuts import get_object_or_404
    from trading.models import TradingAccount
    from operations.runtime_controls import control,status
    account=get_object_or_404(TradingAccount,pk=account_id)
    error=None
    if request.method=='POST':
        try:
            event=control(request.user,account_id,request.POST.get('action'),request.POST.get('request_id'),
                          request.POST.get('reason'),source='web')
            messages.success(request,'Runtime request recorded; revision '+str(event.revision)+'. This is not process-start confirmation.')
            return redirect(request.path)
        except (ValidationError,ValueError,TypeError) as exc:
            error=exc.messages[0] if isinstance(exc,ValidationError) else 'RUNTIME_CONTROL_INVALID'
    return render(request,'portal/account_runtime.html',dict(account=account,
        runtime=status(request.user,account_id),request_id=uuid.uuid4(),error=error))


@never_cache
@require_http_methods(['GET','POST'])
def account_configuration(request,account_id):
    if not allowed(request):return redirect('/login/')
    if not request.user.is_superuser:return HttpResponse('Owner only',status=403)
    from django.shortcuts import get_object_or_404
    from django.core.exceptions import ObjectDoesNotExist
    from trading.models import TradingAccount
    from operations import account_configuration as service
    from operations import account_credentials
    from django.core.exceptions import ImproperlyConfigured
    from operations.models import AccountConfiguration
    account=get_object_or_404(TradingAccount,pk=account_id);error=None
    from .recovery_feedback import recovery_feedback
    inline=request.headers.get('X-Requested-With')=='XMLHttpRequest'
    action=None
    if request.method=='POST':
        try:
            action=request.POST.get('action');identifier=request.POST.get('configuration')
            if action=='reconcile':
                row=service.reconcile(request.user,account_id,identifier)
                feedback=recovery_feedback(row.recovery_result.get('failure_code') or row.code)
                if inline:return JsonResponse(feedback,status=200 if feedback['ok'] else 409)
                (messages.success if feedback['ok'] else messages.error)(request,feedback['message']+' '+feedback['hint'])
                return redirect(request.path+'#recovery-result')
            if action=='download-policy':
                from operations.automation import PRESET_FIELDS
                row=AccountConfiguration.objects.get(pk=identifier,account=account,state='APPROVED')
                response=JsonResponse({k:row.manifest[k] for k in PRESET_FIELDS})
                response['Content-Disposition']='attachment; filename="broker-policy.json"'
                return response
            if action=='credential':
                message=account_credentials.create(request.user,account_id)['status']
            elif action=='stage':
                uploaded=request.FILES.get('manifest')
                if not uploaded:raise ValidationError('CONFIGURATION_FILE_REQUIRED')
                row=service.stage(request.user,account_id,uploaded.read(32769));message=row.code
            elif action in ('publish-preset','publish-base-server','publish-base-default'):
                from operations.automation import publish_preset
                row=AccountConfiguration.objects.get(pk=identifier,account=account)
                publish_preset(request.user,row,renew=request.POST.get('renew')=='on',scope={'publish-preset':'server','publish-base-server':'base-server','publish-base-default':'base-default'}[action])
                message='The reviewed policy is now available for the selected account scope.'
            elif action=='activate-terminal':
                row=service.reconcile(request.user,account_id,identifier,activate_terminal=True)
                message=row.code
            elif action=='routes':
                message=service.routes(request.user,account_id,identifier,request.POST.get('reviewed_digest'))['status']
            elif action in ('prepare','approve','revoke','export','reconcile'):
                args=[request.user,account_id,identifier]
                if action=='approve':args.append(request.POST.get('reviewed_digest'))
                result=getattr(service,action)(*args)
                message='CONFIGURATION_EXPORTED' if action=='export' else result.code
            else:raise ValidationError('CONFIGURATION_ACTION_INVALID')
            messages.success(request,message);return redirect(request.path)
        except (ValidationError,ObjectDoesNotExist,ValueError,TypeError,OSError,ImproperlyConfigured) as exc:
            error=exc.messages[0] if isinstance(exc,ValidationError) else 'ACCOUNT_CONFIGURATION_REQUEST_INVALID'
            if action=='reconcile':
                feedback=recovery_feedback(error)
                if inline:return JsonResponse(feedback,status=400)
                error=feedback['message']+' '+feedback['hint']
    from .tables import paginate
    try:rows,paging,_=paginate(request,AccountConfiguration.objects.filter(account=account).prefetch_related('events'),{'time':'created_at','state':'state'},'-time')
    except ValueError:return HttpResponse('Invalid table query',status=400)
    return render(request,'portal/account_configuration.html',dict(account=account,rows=rows,error=error,paging=paging,credentials=account_credentials.rows(request.user,account_id)))


class PageError(Exception):
    def __init__(self,status,data):self.status,self.data=status,data


def _account_edit_redirect(request, account):
    if request.user.is_superuser:
        return None
    required = _account_plan_redirect(request)
    if required:
        return required
    from operations.entry_access import subscription_access
    access = subscription_access(account)
    if access['code'] == 'ORIGINAL_PROFILE_RECOVERY':
        from trading.partner_verification import RECOVER_PROFILE
        messages.error(request, RECOVER_PROFILE)
        return redirect('/billing/')
    if access['code'] == 'PACKAGE_ACCOUNT_NOT_SELECTED' and not access['remaining']:
        messages.error(request, 'All trading slots are in use. Disable an active account or choose a larger package.')
        return redirect(f"/billing/offers/?accounts={access['slots'] + 1}")
    return None


def _account_plan_redirect(request):
    if request.user.is_superuser:
        return None
    from billing.models import Subscription
    from billing.services import entitlement
    sub = Subscription.objects.select_related('package').filter(owner=request.user).first()
    if sub and entitlement(sub)['state'] in ('paid', 'trial', 'grace'):
        return None
    return redirect(reverse('customer-offers') + '?access=required')


@never_cache
@require_http_methods(['GET','POST'])
@sensitive_post_parameters('password', 'login')
@sensitive_variables()
def account_register(request):
    if not allowed(request):
        return redirect('/login/')
    plan_required = _account_plan_redirect(request)
    if plan_required:
        return plan_required
    error = None
    if request.method == 'POST':
        inline = request.headers.get('X-Requested-With') == 'XMLHttpRequest'
        try:
            from django.conf import settings
            local = settings.DEBUG and request.META.get('REMOTE_ADDR') in ('127.0.0.1','::1') and request.get_host().split(':')[0] in ('localhost','127.0.0.1')
            if not request.is_secure() and not local:
                raise ValidationError('Use HTTPS to submit broker credentials')
            password = request.POST.get('password', '')
            if not 1 <= len(password) <= 256 or any(ord(c) < 32 for c in password):
                raise ValidationError('Enter your MT5 trading password')
            handler, _, payload, kwargs = forms.decode('account', request.POST)
            if payload['environment'] != request.POST.get('environment', payload['environment']):
                raise ValidationError('Choose an MT5 server for the selected account type.')
            response = invoke(request, handler, payload, **kwargs)
            result = json.loads(response.content)
            if response.status_code < 400:
                account_id = UUID(result['account']['id'])
                url = reverse('account-connection', args=[account_id])
                from operations.account_onboarding import connect_registered
                from .templatetags.presentation import ACCOUNT_ISSUES
                partner_title = partner_detail = ''
                try:
                    connection = connect_registered(request.user, account_id, payload['login'], password)
                    code = connection['status']
                    verified = code in ('DEMO_LOGIN_VERIFIED', 'LIVE_LOGIN_VERIFIED')
                    message = ('Account connected. Review the account and activate trading when ready.' if verified else
                        'Account saved. ' + ACCOUNT_ISSUES.get(code, 'Connection has not been verified yet') + '. Open connection details to continue.')
                except (ValidationError, ImproperlyConfigured, ObjectDoesNotExist, OSError) as exc:
                    verified = False
                    code = 'CONNECTION_SETUP_INCOMPLETE'
                    message = 'Account saved; connection incomplete. ' + (' '.join(exc.messages) if isinstance(exc, ValidationError) else 'The connection service is unavailable. Open connection details to retry.')
                if (code in ('BROKER_LOGIN_REJECTED', 'NOT_REAL', 'NOT_DEMO') and response.status_code == 201
                        and connection.get('accepted') is not False):
                    from trading.account_removal import discard_rejected_login
                    if discard_rejected_login(request.user, account_id, payload['request_id'], code):
                        detail = ACCOUNT_ISSUES[code] + '. No account was added.'
                        if code == 'BROKER_LOGIN_REJECTED':
                            detail += ' The password field was cleared after the attempt.'
                        raise ValidationError(detail)
                if verified and code == 'LIVE_LOGIN_VERIFIED':
                    from trading.partner_verification import check, MESSAGES
                    state = connection['partner_status'] if 'partner_status' in connection else check(account_id)
                    if state == 'conflict':
                        from trading.account_removal import discard_registration
                        from trading.partner_verification import RECOVER_PROFILE, original_payment_due
                        if response.status_code == 201:
                            discard_registration(request.user, account_id)
                        reason = ('This Exness client is already linked to another profile. ' + RECOVER_PROFILE
                                  if original_payment_due(request.user.pk) else MESSAGES[state][1])
                        raise ValidationError('Account registration blocked. ' + reason)
                    if state:
                        partner_title, partner_detail = MESSAGES[state]
                        message = 'MT5 login verified. ' + ' '.join((partner_title, partner_detail))
                        verified = state == 'verified'
                if inline:
                    return JsonResponse({'message': message, 'url': url, 'verified': verified, 'status': code,
                                         'partner_title': partner_title, 'partner_detail': partner_detail})
                (messages.info if verified else messages.error)(request, message)
                return redirect(url)
            error = result.get('detail') or 'Account registration could not be completed.'
        except ValidationError as exc:
            error = ' '.join(exc.messages)
        except (KeyError, ValueError, TypeError):
            error = 'Check the account details and try again.'
        if inline:
            return JsonResponse({'error': error}, status=400)
    template = 'portal/account_register_fields.html' if request.headers.get('X-Requested-With') == 'XMLHttpRequest' else 'portal/account_register.html'
    from billing.models import PackageVersion, Subscription
    from billing.services import entitlement
    from trading.models import TradingAccount
    from trading.partner_verification import RECOVER_PROFILE, original_payment_due
    sub = None if request.user.is_superuser else Subscription.objects.select_related('package').filter(owner=request.user).first()
    context = {'form':forms.account_form(), 'error':error, 'title':'Add account',
               'real_only':bool(sub and (sub.paid_through or sub.profit_started_at))}
    if sub and original_payment_due(request.user.pk):
        context['recovery_message'] = RECOVER_PROFILE
    elif sub and sub.package.mode == 'fixed' and entitlement(sub)['state'] in ('paid', 'grace'):
        needed = TradingAccount.objects.filter(owner=request.user).count() + 1
        if needed > sub.slots:
            context['needed'] = needed
            context['account_limit'] = sub.slots
            context['upgrade'] = PackageVersion.objects.filter(active=True, mode='fixed', billing_type='monthly',
                currency=sub.package.currency, bundle_size__gte=needed).order_by('bundle_size', 'price', 'pk').first()
    return render(request, template, context)


@sensitive_post_parameters('password','login')
@sensitive_variables()
@never_cache
@require_http_methods(['GET','POST'])
def account_connection(request, account_id):
    if not allowed(request):
        return redirect('/login/')
    from django.core.exceptions import ObjectDoesNotExist
    from operations.enrollment import PERMANENT, READY_PREPARATIONS, account_access, enroll, status, connect_once
    from operations.models import TerminalPreparation
    from operations.entry_access import entry_checks,dispatch_checks
    inline = request.headers.get('X-Requested-With') == 'XMLHttpRequest'
    result = None
    error = None
    try:
        account = account_access(request.user, account_id)
        prepared = TerminalPreparation.objects.filter(pk=account_id, code__in=READY_PREPARATIONS).exists()
        if request.method == 'POST':
            denied = _account_edit_redirect(request, account)
            if denied:
                return denied
            action = request.POST.get('action')
            if action == 'correct-type':
                from operations.account_onboarding import correct_unverified_type
                account = correct_unverified_type(request.user, account_id, request.POST.get('environment'))
                result = {'status':'REGISTRATION_TYPE_CORRECTED','accepted':True}
            elif account.saved_type_error:
                raise ValidationError(account.saved_type_error)
            elif action == 'enroll':
                # Loopback HTTP is allowed only for local development. Never
                # accept broker credentials over cleartext LAN/public requests.
                from django.conf import settings
                local = settings.DEBUG and request.META.get('REMOTE_ADDR') in ('127.0.0.1','::1') and request.get_host().split(':')[0] in ('localhost','127.0.0.1')
                if not request.is_secure() and not local:
                    raise ValidationError('Use HTTPS to submit broker credentials')
                if not prepared:
                    from operations.automation import connection_template
                    from operations.fleet import enqueue
                    from operations.provisioning import prepare
                    template=connection_template(account)
                    enqueue(account)
                    provision=prepare(template.actor,account.pk,template.pk,source='web')
                    if provision['status'] not in READY_PREPARATIONS:raise ValidationError(provision['detail'])
                    prepared=True
                result = enroll(request.user,account_id,request.POST.get('login'),request.POST.get('password'))
            elif action == 'connect':
                from operations.automation import connection_template
                # The customer selects only their own account. Its reviewed preset fixes
                # the host, executable and demo identity for this read-only probe.
                verifier=request.user if request.user.is_superuser else connection_template(account).actor
                result = connect_once(verifier,account_id)
                if result['status'] == 'LIVE_LOGIN_VERIFIED' and account.effective_partner_status:
                    account.refresh_from_db()
            else:
                raise ValidationError('Unknown connection action')
            if not inline:
                recorded = status(request.user, account_id)
                if (result['status'] == 'NOT_DUE_OR_BLOCKED' and
                    recorded['code'] in ('DEMO_LOGIN_VERIFIED', 'LIVE_LOGIN_VERIFIED') and
                    recorded['verified_at']):
                    messages.info(request, 'Already verified successfully. No new verification was run. ' + result['reason'])
                else:
                    if result['status'] == 'REGISTRATION_TYPE_CORRECTED':
                        messages.success(request, 'Account type corrected. Verify your MT5 connection next.')
                    elif result['status'] == 'NOT_DUE_OR_BLOCKED':
                        messages.error(request, 'Verification did not start. ' + result['reason'])
                    elif result.get('accepted') is False:
                        messages.error(request, 'This attempt could not be confirmed. Check the latest recorded result.')
                    # All other outcomes are shown from the saved enrollment after redirect.
                return redirect('account-connection',account_id=account_id)
    except PermissionDenied:
        return HttpResponse('Account access denied',status=403)
    except ObjectDoesNotExist:
        if request.method == 'GET': raise Http404('Account unavailable') from None
        if inline:
            return JsonResponse({'error':'The account or terminal setup is unavailable. Return to Accounts and check its setup.'}, status=404)
        messages.error(request,'Prepare this account terminal before enrollment.')
        return redirect('account-connection',account_id=account_id)
    except ValidationError as exc:
        error = ' '.join(exc.messages)
        if not inline:
            messages.error(request,error)
            return redirect('account-connection',account_id=account_id)
    from operations.models import AccountRuntimeControl
    account.activated=AccountRuntimeControl.objects.filter(pk=account_id,desired='running').exists()
    from operations.account_access_status import access_status
    account.access_notice=access_status(account,viewer=request.user)
    if account.access_notice.get("pending_activation"):
        account.activated=True
    if account.access_notice.get("unselected"):
        account.activated=False
    info = status(request.user,account_id)
    quote=lambda value:"'"+str(value).replace("'","''")+"'"
    base='.\\web\\.venv\\Scripts\\python.exe web/manage.py product_enrollment '
    scope=' --user '+quote(request.user.username)+' --account '+str(account_id)
    access=entry_checks(account_id)
    return render(request,'portal/account_steps.html' if inline else 'portal/account_connection.html',{'account':account,'saved_type_error':account.saved_type_error,'prepared':prepared,'connection':info,
        'result':result, 'error':error,
        'verification_blocked':info['code'] in PERMANENT,
        'access':access,'access_command':'.\\web\\.venv\\Scripts\\python.exe web/manage.py product_entry_access'+scope,
        'management_access':dispatch_checks(account_id,operation='management'),
        'management_command':'.\\web\\.venv\\Scripts\\python.exe web/manage.py product_dispatch_access'+scope+' --operation management',
        'enroll_command':base+'enroll'+scope,'connect_command':base+'connect'+scope,'status_command':base+'status'+scope})


@never_cache
@require_http_methods(['GET', 'POST'])
def provisioning(request):
    if not allowed(request):
        return redirect('/login/')
    if not request.user.is_active or not request.user.is_superuser:
        return HttpResponse('Owner access required', status=403)
    from django.core.exceptions import ObjectDoesNotExist
    from django.db.models import Prefetch
    from operations.models import WorkerHost, BrokerTerminalTemplate, TerminalPreparation, AccountWorker, PreparationEvent
    from operations.provisioning import import_template, prepare, prepare_next, adopt_existing
    if request.method == 'POST':
        try:
            action = request.POST.get('action')
            if action == 'template':
                row = import_template(request.user, request.POST.get('host'), '*' if request.POST.get('shared_base') else request.POST.get('broker'),
                                      request.POST.get('terminal_path', ''))
                messages.success(request, 'TEMPLATE_PINNED: executable snapshot saved; no terminal started.')
            elif action == 'broker_policy':
                from operations.automation import install_broker_policy
                file=request.FILES.get('policy')
                if not file:raise ValidationError('Choose a broker policy file.')
                install_broker_policy(request.user,request.POST.get('template'),file.read(32769),renew=request.POST.get('renew')=='on')
                messages.success(request,'Broker policy validated and saved. No account started trading.')
            elif action == 'adopt':
                result=adopt_existing(request.user,request.POST.get('account'),request.POST.get('template'),source='web')
                messages.success(request,result['status']+': existing terminal retained. Continue to Connect account.')
            elif action == 'prepare':
                result = prepare(request.user, request.POST.get('account'), request.POST.get('template'), source='web')
                (messages.error if result['status'] == 'PREPARATION_FAILED_RETRYABLE' else messages.success)(
                    request, result['status'])
            elif action == 'tick':
                result = prepare_next(request.user, request.POST.get('host'), source='web')
                (messages.error if result['status'] == 'PREPARATION_FAILED_RETRYABLE' else messages.success)(request, result['status'])
            else:
                raise ValidationError('Unknown preparation action')
        except (ValidationError, PermissionDenied, ObjectDoesNotExist, OSError, ValueError) as exc:
            messages.error(request, ' '.join(exc.messages) if isinstance(exc, ValidationError) else
                           'Check the selected account, host and accessible local executable.')
        return redirect('terminal-provisioning')
    quote = lambda value: "'"+str(value).replace("'", "''")+"'"
    base = '.\\web\\.venv\\Scripts\\python.exe web/manage.py product_provision '
    scope = ' --owner '+quote(request.user.username)
    from .tables import paginate
    from django.db.models import Q
    query=TerminalPreparation.objects.select_related('account__owner','slot__host').prefetch_related(
        Prefetch('events',queryset=PreparationEvent.objects.select_related('actor').order_by('-recorded_at')[:20],to_attr='recent_events'))
    search=request.GET.get('search','').strip()
    if len(search)>100:return HttpResponse('Search too long',status=400)
    if search:query=query.filter(Q(account__label__icontains=search)|Q(code__icontains=search)|Q(account__owner__email__icontains=search))
    try:preparations,paging,headers=paginate(request,query,{'time':'updated_at','account':'account__label','status':'code'},'-time')
    except ValueError:return HttpResponse('Invalid table query',status=400)
    return render(request, 'portal/provisioning.html', {
        'hosts':WorkerHost.objects.filter(enabled=True, mode='mt5_readonly').order_by('name'),
        'templates':BrokerTerminalTemplate.objects.select_related('host').order_by('broker'),
        'workers':AccountWorker.objects.filter(slot__isnull=True, mode='mt5_readonly', enabled=True,
                    account__environment__in=('demo','live'), account__owner__is_active=True).select_related('account__owner')[:25],
        'existing_workers':AccountWorker.objects.filter(slot__isnull=False,mode='mt5_readonly',enabled=True,
                    account__environment__in=('demo','live'),account__terminalpreparation__isnull=True).select_related('account','slot__host')[:25],
        'preparations':preparations,'paging':paging,'headers':headers,
        'template_command':base+'template'+scope+" --host HOST_NAME --broker '*' --terminal-path 'C:\\MT5_BASE\\terminal64.exe'",
        'prepare_command':base+'prepare'+scope+' --account ACCOUNT_UUID --template TEMPLATE_UUID',
        'adopt_command':base+'adopt'+scope+' --account ACCOUNT_UUID --template TEMPLATE_UUID',
        'tick_command':base+'tick'+scope+' --host HOST_NAME',
        'status_command':base+'status'+scope})


@never_cache
@require_http_methods(['GET','POST'])
def broker_catalogue(request):
    if not allowed(request):return redirect('/login/')
    if not request.user.is_superuser:return HttpResponse('Owner only',status=403)
    from trading.catalogue import save_broker
    from trading.models import Broker
    from .tables import paginate
    from django.db.models import Q
    if request.method=='POST':
        try:
            row=save_broker(request.user,request.POST.get('broker'),active=request.POST.get('active')=='on')
            message='Broker saved. Users enter their own MT5 server when connecting an account.'
            if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                return JsonResponse({'message':message,'id':str(row.pk)})
            messages.success(request,message)
        except ValidationError as exc:
            if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                return JsonResponse({'error':'; '.join(exc.messages)},status=400)
            messages.error(request,'; '.join(exc.messages))
        return redirect('broker-catalogue')
    query=Broker.objects.all();search=request.GET.get('search','').strip()
    if len(search)>100:return HttpResponse('Search too long',status=400)
    if search:query=query.filter(name__icontains=search)
    try:rows,paging,headers=paginate(request,query,{'broker':'name'},'broker')
    except ValueError:return HttpResponse('Invalid table query',status=400)
    template='portal/broker_editor.html' if request.headers.get('X-Requested-With') == 'XMLHttpRequest' else 'portal/broker_catalogue.html'
    return render(request,template,dict(title='Brokers',rows=rows,paging=paging,headers=headers))


@never_cache
@require_http_methods(['GET','POST'])
def host_setup(request):
    if not allowed(request):return redirect('/login/')
    if not request.user.is_superuser:return HttpResponse('Owner only',status=403)
    from django.shortcuts import get_object_or_404
    from operations.host_setup import save_host
    from operations.models import WorkerHost
    from django.db.models import Count
    from operations import gateway_tls
    from django.core.exceptions import ImproperlyConfigured
    if request.method=='POST':
        try:
            if request.POST.get('action')=='reload_services':
                from operations.host_reload import reload_services
                host=get_object_or_404(WorkerHost,pk=request.POST.get('host'))
                result=reload_services(host,request.user,confirmed=request.POST.get('confirm_interruption')=='yes')
                return JsonResponse({'message':result})
            if request.POST.get('action') in ('Install','Disable','Status'):
                from operations.managed_host import schedule_recovery
                host=get_object_or_404(WorkerHost,pk=request.POST.get('host'))
                messages.info(request,schedule_recovery(host,request.user,request.POST['action']))
                return redirect('host-setup')
            if request.POST.get('action')=='gateway_tls_init':
                gateway_tls.initialize()
                messages.success(request,'Local TLS created. Configure its CA path before starting the gateway. No trading was started.')
                return redirect('host-setup')
            save_host(request.user,request.POST.get('name'),request.POST.get('label'),
                int(request.POST.get('capacity','')),int(request.POST.get('concurrency','')))
            messages.success(request,'Hosting entry saved. No service or trading worker was started.')
        except (ValidationError,ValueError,TypeError,ImproperlyConfigured) as exc:
            if request.POST.get('action')=='reload_services':
                return JsonResponse({'error':'; '.join(exc.messages) if isinstance(exc,ValidationError) else 'Check the selected machine.'},status=400)
            messages.error(request,'; '.join(exc.messages) if isinstance(exc,ValidationError) else 'Check the capacity and concurrency fields')
        return redirect('host-setup')
    try:tls=gateway_tls.status()
    except ValidationError:tls=None
    from portal.tables import paginate
    try:
        hosts,paging,headers=paginate(request,WorkerHost.objects.annotate(used=Count('slots')),{'name':'name'},'name')
    except ValueError:return HttpResponse('Invalid table query',status=400)
    from django.conf import settings
    import os
    for host in hosts:
        host.can_reload=bool(os.name=='nt' and host.enabled and host.name==settings.LOCAL_MT5_NODE)
    return render(request,'portal/host_setup.html',dict(title='Windows hosting',tls=tls,hosts=hosts,paging=paging,headers=headers))


@never_cache
@require_http_methods(['GET', 'POST'])
def account_operations(request, account_id):
    if not allowed(request):
        return redirect('/login/')
    if not request.user.is_active or not request.user.is_superuser:
        return HttpResponse('Owner access required', status=403)
    from operations.controls import account_status, control_observer, relocate_observer, ACTIONS
    from operations.models import AccountWorker
    try:
        if request.method == 'POST':
            try:
                if request.POST.get('action') == 'relocate':
                    result = relocate_observer(request.user, account_id, request.POST.get('terminal_path', ''), source='web')
                    messages.success(request, result['status']+'. The next observer check will refresh status.')
                    return redirect('account-operations', account_id=account_id)
                receipt, created = control_observer(request.user, account_id, request.POST.get('action'),
                    request.POST.get('request_id'), request.POST.get('reason'), source='web')
                messages.success(request, f'{receipt.result_code}. '+
                    ('Request recorded; status below shows subsequent observations.' if created else 'Existing request returned; no duplicate operation.'))
            except (ValidationError, PermissionDenied) as exc:
                messages.error(request, ' '.join(exc.messages) if isinstance(exc, ValidationError) else 'Owner access required')
            return redirect('account-operations', account_id=account_id)
        status = account_status(request.user, account_id)
    except AccountWorker.DoesNotExist:
        raise Http404('No account worker registered') from None
    # Display copyable PowerShell arguments without interpolating shell syntax
    # from a username. Both terminal and browser call control_observer().
    quote = lambda value: "'"+str(value).replace("'", "''")+"'"
    base = '.\\web\\.venv\\Scripts\\python.exe web/manage.py product_account_control '
    scope = ' --owner '+quote(request.user.username)+' --account '+str(account_id)
    labels = dict(start='Start observer', stop='Stop observer', resume='Resume observer',
                  restart='Restart observer checks', recheck='Check connection again')
    controls = []
    for action in ACTIONS:
        key = str(uuid.uuid4())
        controls.append(dict(action=action, label=labels[action], request_id=key,
            command=base+action+scope+' --request-id '+key+' --reason '+quote('Owner requested '+action)))
    return render(request, 'portal/account_operations.html', {
        'title':'Account operations', 'worker':status, 'controls':controls,
        'relocate_command':'.\\web\\.venv\\Scripts\\python.exe web/manage.py product_fleet_relocate'+scope+' --terminal-path '+quote('C:\\REPLACEMENT_FOLDER\\terminal64.exe'),
        'status_command':base+'status'+scope})


@never_cache
@require_http_methods(["POST"])
def action(request, action):
    if not allowed(request):return redirect('/login/')
    if action not in forms.ACTIONS:raise Http404
    error = None
    try:
        view,destination,payload,kwargs=forms.decode(action,request.POST)
        result=invoke(request,view,payload,**kwargs)
        data=json.loads(result.content)
        if result.status_code>=400:
            error = data.get('detail') or data.get('error','Request failed').replace('_',' ')
    except (ValueError,TypeError,KeyError,ValidationError):
        destination=forms.ACTIONS[action][1]
        error = 'Check the form fields and UTC dates. No request was submitted.'
    url = '/' + destination + '/'
    if destination == 'packages':
        tab = {'route':'methods','retire':'methods','quote':'invoices','invoice':'invoices','review':'receipts'}.get(action)
        if tab:
            url += '?tab=' + tab
    inline = destination == 'packages' and request.headers.get('X-Requested-With') == 'XMLHttpRequest'
    if error and inline:
        return JsonResponse({'error':error},status=400)
    if error:
        messages.error(request,error)
    else:
        messages.success(request,'Saved successfully. Refreshing this page will not repeat the action.')
    return JsonResponse({'url':url}) if inline else redirect(url)


@never_cache
@require_http_methods(["GET"])
def workspace(request,page='overview',account_id=None,customer_id=None):
    if not allowed(request):return redirect('/login/')
    if page not in PAGES:raise Http404
    root=request.user.is_superuser
    from trading.workspace_scope import customer as scoped_customer, accounts as scoped_accounts
    if customer_id:
        request.GET=request.GET.copy();request.GET['customer']=str(customer_id)
    if page in ('overview','accounts','trades'):
        request.GET=request.GET.copy()
        # An explicit account-detail link may target a customer's account, but
        # the personal directory must never silently become the whole fleet.
        explicit=account_id or (request.GET.get('account') if len(request.GET.getlist('account'))==1 else None)
        if root and explicit and not request.GET.get('customer') and not request.GET.get('scope'):
            from trading.models import TradingAccount
            try:target=TradingAccount.objects.select_related('owner').filter(pk=explicit).first()
            except (ValueError,ValidationError):target=None
            if target and target.owner_id!=request.user.pk:
                request.GET['customer']=str(target.owner.public_id)
        request.GET.setdefault('scope','personal')
    selected_customer=scoped_customer(request)
    if page in ('accounts','trades','users','incidents','notifications','controllers') and not account_id:
        request.GET=request.GET.copy()
        request.GET.setdefault('page','1')
        request.GET.setdefault('page_size','10')
    if page in OWNER_PAGES and not root:return HttpResponse('Owner access required',status=403)
    menu=['overview','accounts','trades','users','packages','incidents','controllers','help'] if root else ['overview','accounts','trades','subscription','notifications','profile','help']
    c={'title':PAGES[page],'page':page,'root':root,'nav':[(p,PAGES[p]) for p in menu],
       'mobile_nav':[(p,PAGES[p]) for p in menu[:3]]+[('more','More')]}
    c['selected_customer']=selected_customer
    c['account_scope']=request.GET.get('scope','')
    try:
        metadata_request=copy.copy(request)
        if page!='accounts' or account_id:
            from django.http import QueryDict
            metadata_request.GET=QueryDict('',mutable=True)
            for key in ('scope','customer'):
                if request.GET.get(key):metadata_request.GET[key]=request.GET[key]
        if page != 'packages':
            c.update(read(metadata_request,accounts.accounts))
        if account_id:
            if not scoped_accounts(request).filter(pk=account_id).exists():raise Http404
            c['selected']=read(request,accounts.account,account_id=account_id)['account']
        if page == 'overview' or (page == 'accounts' and account_id):
            snapshot_request=copy.copy(request)
            if account_id:
                snapshot_request.GET=request.GET.copy();snapshot_request.GET['account']=str(account_id)
            c['broker_data']=read(snapshot_request,reporting.broker_snapshots)
            if account_id:
                c['broker_data']['snapshots']=[s for s in c['broker_data']['snapshots'] if s['account']==str(account_id)]
        if page=='overview':
            from trading.models import TradingAccount
            from reporting.models import BrokerSnapshot
            visible=scoped_accounts(request)
            c['account_count']=visible.count()
            c['captured_accounts']=BrokerSnapshot.objects.filter(account__in=visible).values('account_id').distinct().count()
            # Overview is a short summary, not a second unbounded account directory.
            c['accounts']=c['accounts'][:6]
        if page in ('accounts','overview'):
            from datetime import timedelta
            from operations.models import AccountRuntimeControl, AccountProcess, AccountLease
            from django.utils import timezone
            displayed=[c['selected']] if account_id else c['accounts']
            keys=[row['id'] for row in displayed]
            requested={str(k) for k in AccountRuntimeControl.objects.filter(account_id__in=keys,desired='running').values_list('account_id',flat=True)}
            observed={str(k) for k in AccountProcess.objects.filter(account_id__in=keys,state='RUNNING',observed_at__gte=timezone.now()-timedelta(seconds=45)).values_list('account_id',flat=True)}
            leased={str(k) for k in AccountLease.objects.filter(account_id__in=keys,expires_at__gt=timezone.now()).values_list('account_id',flat=True)}
            for row in displayed:
                row['activated']=str(row['id']) in requested
                row['worker_online']=str(row['id']) in observed & leased
            from operations.account_access_status import access_status
            from trading.models import TradingAccount
            notices={str(a.pk):access_status(a,viewer=request.user) for a in
                     TradingAccount.visible_to(request.user).filter(pk__in=keys).select_related('owner')}
            for row in displayed:
                row['access_notice']=notices.get(str(row['id']))
                if (row['access_notice'] or {}).get('pending_activation'):
                    row['activated']=True
                if (row['access_notice'] or {}).get('unselected'):
                    row['activated']=False
        if page=='accounts' and not account_id:
            from operations.models import BrokerEnrollment, TerminalCleanup
            c['terminal_cleanups'] = TerminalCleanup.objects.filter(owner=selected_customer or request.user).order_by('label')
            # Limit this lookup to accounts already selected by tenant-scoped pagination.
            states = {str(key):code for key,code in BrokerEnrollment.objects.filter(pk__in=[row['id'] for row in c['accounts']]).values_list('pk','code')}
            for row in c['accounts']:
                row['connection_code'] = states.get(row['id'])
        if page=='trades':
            from reporting import outcome_views
            from .tables import link
            mode=request.GET.get('view','accounting')
            if mode not in ('accounting','allocations','signals'):raise Http404('Unknown report')
            c['report_mode']=mode
            c['report_tabs']=[dict(label=label,active=mode==key,url=link(request,view=key,page=1,sort=None,state=None))
                for key,label in [('accounting','Broker accounting'),('allocations','TP1 / TP2 outcomes'),('signals','Signal outcomes')]]
            c['report']=read(request,reporting.reports if mode=='accounting' else outcome_views.outcomes)
            c['query']=request.GET.urlencode()
            selected_scope=reporting.scope(request)
            c['selected_accounts']=list(selected_scope.values('id','label')[:100]) if request.GET.getlist('account') and selected_scope is not None else []
            c['next_offset']=c['report'].get('offset',0)+100;c['previous_offset']=max(0,c['report'].get('offset',0)-100)
        if page in ('notifications','controllers','incidents'):c['observations']=read(request,reporting.observations)
        if root and page in ('controllers','incidents'):c['controller_data']=read(request,reporting.controller_workspace)
        if page=='controllers':
            c['command_data']=read(request,operations.commands)
            c['commands']=c['command_data']['commands']
            c['fleet']=read(request,operations.fleet_status)
            c['fleet_next']=c['fleet']['offset']+100
            c['fleet_previous']=max(0,c['fleet']['offset']-100)
        if page=='help' and root:c['readiness']=read(request,operations.readiness)
        if page == 'packages':
            tab = request.GET.get('tab', 'plans')
            if tab not in ('plans', 'invoices', 'methods', 'receipts'):
                raise Http404('Billing section unavailable')
            c['billing_tab'] = tab
        if page in ('subscription','users') or (page=='packages' and tab in ('plans','invoices','methods')):
            c.update(read(request,billing.packages))
        if page=='subscription':
            c.update(read(request,billing.subscription))
            c['extension_form']=forms.form('request_extension','Request extension',[forms.field('days','Total extra days requested','number',1),forms.field('reason','Reason','textarea')])
        if page=='packages':c['package_form']=forms.package_form()
        if page=='subscription' or (page=='packages' and tab!='plans'):
            c['payments']=read(request,payments.workspace)
            if root and (page != 'packages' or tab in ('methods','invoices')):
                customers=read(request,billing.root_customers)['customers']
                c['payment_forms']=forms.payment_forms(c['payments'],customers,c['packages'])
            for claim in c['payments']['claims']:
                if root and claim['status']=='pending':claim['form']=forms.receipt_form(claim)
            for route in c['payments'].get('routes',[]):
                route['form']=forms.form('retire','Retire '+route['label'],[forms.field('reason','Retirement reason')],target=route['id'])
        if page=='users':
            c.update(read(request,billing.root_customers))
            c['trial_form']=forms.form('trial','Grant trial',[
                forms.field('owner','Customer','select',options=[(u['id'],u['username']) for u in c['customers'] if not u['ever_paid'] and not u['subscription']]),
                forms.field('package','Package','select',options=[(p['id'],p['name']) for p in c['packages']]),
                forms.field('slots','Account slots','number',1),forms.field('days','Trial days (blank uses owner default)','number',required=False)])
            for customer in c['customers']:
                sub=customer['subscription']
                if sub:customer['form']=forms.form('extend','Grant extension',[forms.field('days','Extension days','number'),forms.field('reason','Extension reason'),forms.field('expected_revision','','hidden',sub['revision'])],target=sub['id'],note='Trial days add to its end. Paid extensions are the total days beyond original expiry.')
            for item in c['requests']:
                item['form']=forms.form('extension_decision','Save decision',[forms.field('approve','Decision','select',options=[('false','Decline'),('true','Approve within policy')]),forms.field('reason','Decision reason')],target=item['id'])
    except PageError as exc:
        return render(request,'portal/problem.html',{'error':exc.data.get('detail') or exc.data.get('error'),'title':'Request unavailable'},status=exc.status)
    if page == 'packages':
        if tab == 'invoices':
            from billing.models import Invoice
            from .tables import paginate
            try:
                c['invoice_rows'], c['invoice_pages'], _ = paginate(
                    request, Invoice.objects.select_related('subscription__owner'),
                    {'time':'period_start','amount':'amount'}, '-time', prefix='invoices_')
            except ValueError:
                return HttpResponse('Invalid invoice page or sort order.',status=400)
        c['title'] = 'Plans & payments'
        return render(request, 'portal/packages.html', c)
    if page == 'controllers':
        c['title'] = 'Operations'
        return render(request, 'portal/controllers.html', c)
    return render(request,'portal/workspace.html',c)


@never_cache
@require_http_methods(['GET'])
def setup_status(request):
    if not allowed(request):return redirect('/login/')
    if not request.user.is_superuser:return HttpResponse('Owner only',status=403)
    from operations.setup_status import inventory
    try:context=inventory(request.user,request)
    except ValueError:return HttpResponse('Invalid table query',status=400)
    return render(request,'portal/setup_status.html',context)

@never_cache
@require_http_methods(['GET','POST'])
def account_lots(request, account_id):
    if not allowed(request):
        return redirect('/login/')
    from django.shortcuts import get_object_or_404
    from trading.models import TradingAccount
    from trading import lot_rules
    account=get_object_or_404(TradingAccount.visible_to(request.user),pk=account_id)
    error=None
    if request.method=='POST':
        denied = _account_edit_redirect(request, account)
        if denied:
            return denied
        try:
            lot_rules.save(request.user,account_id,request.POST.getlist('floor'),request.POST.getlist('lot'),
                           request.POST.get('revision'), request.POST.get('confirm')=='on', reset=request.POST.get('action')=='reset',
                           channel_lot_increases=request.POST.get('channel_lot_increases')=='on')
            messages.success(request,'Lot rules saved for '+account.label+'.')
            return redirect(request.path)
        except ValidationError as exc:
            error=' '.join(exc.messages)
    return render(request,'portal/account_lots.html',{'account':account,'rows':lot_rules.rows(account),'error':error})

@never_cache
@require_http_methods(['POST'])
def account_automation(request,account_id):
    if not allowed(request):
        return redirect('/login/')
    from django.core.exceptions import ObjectDoesNotExist
    from operations.automation import set_automation, resume_automation
    action=request.POST.get('action')
    if action not in ('activate','disable','resume'):
        return HttpResponse('Unknown account action',status=400)
    if action in ('activate', 'resume'):
        plan_required = _account_plan_redirect(request)
        if plan_required:
            return plan_required
    try:
        if action=='resume':
            try:request_id=uuid.UUID(request.POST.get('request_id',''))
            except ValueError:return JsonResponse({'error':'Refresh this page before requesting recovery.'},status=400)
            message=resume_automation(request.user,account_id,request_id)
        else:
            set_automation(request.user,account_id,action=='activate')
            message = ('Activation requested. Waiting for the account worker heartbeat.' if action=='activate'
                       else 'Automation disabled. Existing broker positions and pending orders stay open.')
        if request.headers.get('X-Requested-With')=='XMLHttpRequest':
            return JsonResponse({'message':message,'activated':action!='disable'})
        messages.success(request,message)
    except (ValidationError,ObjectDoesNotExist) as exc:
        message=' '.join(exc.messages) if isinstance(exc,ValidationError) else 'Account configuration unavailable.'
        if action in ('activate','resume') and re.fullmatch(r'[A-Z][A-Z0-9_]+',message):
            from .recovery_feedback import recovery_feedback
            feedback=recovery_feedback(message)
            message=('Recovery did not complete. ' if action=='resume' else 'Activation did not complete. ')+feedback['message']+' '+feedback['hint']
        if request.headers.get('X-Requested-With')=='XMLHttpRequest':
            return JsonResponse({'error':message},status=409)
        messages.error(request,message)
    return redirect('/accounts/')

@never_cache
@require_http_methods(['GET','POST'])
def account_removal(request,account_id):
    if not allowed(request):
        return redirect('/login/')
    from django.shortcuts import get_object_or_404
    from trading.models import TradingAccount
    from trading.account_removal import confirm_removal
    account=get_object_or_404(TradingAccount.visible_to(request.user),pk=account_id)
    error=None
    if request.method=='POST':
        denied = _account_edit_redirect(request, account)
        if denied:
            return denied
        try:
            confirm=request.POST.get('confirmation')
            if confirm_removal(request.user, account, confirm):
                messages.info(request, 'Account removed from trading. Its terminal is queued for deletion.')
            else:
                messages.success(request,'Account deleted.')
            return redirect('/accounts/')
        except ValidationError as exc:
            error=' '.join(exc.messages)
    return render(request,'portal/account_removal.html',{'account':account,'error':error})

@never_cache
@require_http_methods(['GET'])
def account_activity(request,account_id=None):
    if not allowed(request):return redirect('/login/')
    from django.shortcuts import get_object_or_404
    from trading.models import TradingAccount
    from operations.account_activity import activities
    if account_id is not None:
        account=get_object_or_404(TradingAccount.visible_to(request.user),pk=account_id)
        return JsonResponse(activities([account],viewer=request.user)[str(account.pk)])
    keys=request.GET.getlist('account')
    if not 0<len(keys)<=100:return HttpResponse('Use 1â€“100 account IDs',status=400)
    try:ids=[uuid.UUID(k) for k in keys]
    except ValueError:return HttpResponse('Invalid account ID',status=400)
    return JsonResponse(activities(TradingAccount.visible_to(request.user).filter(pk__in=ids).select_related('owner'),viewer=request.user))


@never_cache
@require_http_methods(['GET'])
def signal_history(request,account_id):
    if not allowed(request):return redirect('/login/')
    from django.shortcuts import get_object_or_404
    from trading.models import TradingAccount
    from operations.models import LiveSignalDelivery
    from .tables import paginate
    account=get_object_or_404(TradingAccount.visible_to(request.user),pk=account_id)
    query=LiveSignalDelivery.objects.filter(account=account).select_related('receipt')
    if request.GET.get('state') in ('queued','claimed','done'):query=query.filter(state=request.GET['state'])
    mid=request.GET.get('message','').strip()
    if mid:
        if not mid.isascii() or not mid.isdecimal() or len(mid)>19:return HttpResponse('Invalid message number',status=400)
        query=query.filter(receipt__payload__message_id=int(mid))
    try:rows,paging,_=paginate(request,query,{'received':'receipt__received_at'},'-received')
    except ValueError:return HttpResponse('Invalid table query',status=400)
    return render(request,'portal/signal_history.html',dict(account=account,rows=rows,paging=paging,states=('queued','claimed','done')))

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
from .account_status import account_message, card_activity, login_snapshot, status_accounts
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
    from operations import entry_control
    from operations.models import CommandBatch
    from django.core.paginator import Paginator
    batches=CommandBatch.objects.filter(actor=request.user,simulated=False,action='close_all')
    actions=[('positions','Close all open trades','Close open manual and automated positions across registered demo and real accounts. Pending orders stay in place.'),
             ('limits','Cancel pending limit orders','Cancel pending buy-limit and sell-limit orders. Open trades and stop orders stay in place.')]
    if request.method=='POST':
        try:
            target=request.POST.get('target')
            if target == 'group_size':
                try:
                    size = entry_control.set_group_size(request.user, request.POST.get('size'), request.POST.get('previous'))
                except ValidationError as error:
                    return JsonResponse(dict(error=error.messages[0], size=entry_control.group_size()), status=409)
                return JsonResponse(dict(size=size))
            if target in ('stop_entries','resume_entries'):
                try:
                    status=entry_control.change(request.user, blocked=target=='stop_entries',
                        expected_epoch=int(request.POST.get('stop_epoch','')),
                        confirmed=request.POST.get('confirmed')=='yes')
                except ValidationError as error:
                    return JsonResponse(dict(error=error.messages[0], **entry_control.state()),status=409)
                return JsonResponse(status)
            if target not in ('positions','limits'):raise ValidationError('Choose a valid operation.')
            batch,_=service.request(request.user,request.POST.get('request_id'),request.POST.get('reason'),
                            confirmed=request.POST.get('confirmed')=='yes',include_real=True,target=target)
            return JsonResponse(service.progress(request.user,batch))
        except (ValidationError,ValueError,TypeError) as exc:
            error=exc.messages[0] if isinstance(exc,ValidationError) else 'OWNER_CLOSE_REQUEST_INVALID'
            return JsonResponse({'error':{'CLOSE_ALL_ALREADY_PENDING':'An earlier request is still processing.',
                'NATIVE_AUTHORIZATION_DISABLED':'Trading commands are disabled on this server.'}.get(error,error)},status=400)
    if 'batch' in request.GET:
        try:batch=batches.get(pk=UUID(request.GET['batch']))
        except (ValueError,CommandBatch.DoesNotExist):raise Http404
        if 'details' in request.GET:
            from django.db.models import Q, F
            rows=batch.commands.filter(~Q(state='acknowledged') |
                Q(result_snapshot__affected__lt=F('result_snapshot__matched'))).select_related('account').order_by('account__label','pk')
            page=Paginator(rows,20).get_page(request.GET.get('page',1))
            return JsonResponse(dict(items=[dict(account=c.account.label,state=c.state,result=c.result_code) for c in page],
                                     page=page.number,pages=page.paginator.num_pages))
        return JsonResponse(service.progress(request.user,batch))
    cards=[]
    for target,title,description in actions:
        latest=batches.filter(scope=target+'_all_accounts').order_by('-created_at').first()
        cards.append(dict(target=target,title=title,description=description,request_id=uuid.uuid4(),
                          batch=latest.pk if latest else ''))
    labels=[('affected','Accounts completed'),('partial','Partly completed'),('failed','Failed or timed out'),
            ('pending','Awaiting result'),('empty','No matching exposure'),('already_gone','Already closed or filled')]
    return render(request,'portal/close_all.html',dict(title='Trade controls',cards=cards,result_labels=labels,
                                                       entry_control=entry_control.state(), group_size=entry_control.group_size()))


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
    from .tables import paginate_ordered
    try:
        samples,sample_page=paginate_ordered(request,service.sample_history(request.user),prefix='sample_')
        for sample in samples:
            sample.terminals,sample.terminal_page=paginate_ordered(request,sample.report['terminals'],prefix=f'process_{sample.pk}_')
    except ValueError:
        return HttpResponse('Invalid resource page',status=400)
    from operations.models import ResourceObservation
    observation=ResourceObservation.objects.filter(actor=request.user).order_by('-started_at').first()
    return render(request,'portal/terminal_resources.html',dict(samples=samples,sample_page=sample_page,baselines=service.baselines(service.history(request.user)),dispatch=service.dispatch_summary(request.user),
        request_id=uuid.uuid4(),error=error,resource_observation=observation))


@sensitive_variables("kwargs")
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


@never_cache
@require_http_methods(["GET", "HEAD"])
def home(request):
    from billing.catalogue import public_context
    return render(request, "portal/home.html", public_context(request))


AUTH = {
    "login": (accounts.sign_in, ["email", "password"], "Sign in"),
    "register": (lambda r: identity.register(r, web_signup=True), ["first_name", "last_name", "country", "email", "password", "confirm_password"], "Create an account"),
    "forgot-password": (lambda r: identity.request_link(r, purpose="reset"), ["email"], "Reset your password"),
    "resend-verification": (lambda r: identity.request_link(r, purpose="verify"), ["email"], "Resend verification"),
    "verify-email": (lambda r: identity.confirm_link(r, purpose="verify", web_flow=True), ["uid", "token", "password"], "Verify your email"),
    "reset-password": (lambda r: identity.confirm_link(r, purpose="reset"), ["uid", "token", "password", "confirm_password"], "Choose a new password"),
}


@never_cache
@require_http_methods(["GET", "POST"])
@sensitive_post_parameters('password', 'confirm_password')
def auth_page(request, page="login", owner_only=False):
    if request.method == "GET" and page in ("login", "register") and not owner_only and allowed(request):
        from billing.catalogue import after_login
        return redirect(after_login(request))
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
    if link_page:
        link = request.session.get(flow_key, {})
        customer = identity.lookup(link.get('uid', ''))
        generator = identity.verification_token if page == 'verify-email' else identity.default_token_generator
        if request.method == 'GET' and (not customer or not generator.check_token(customer, link.get('token',''))
                or not (customer.is_active or customer.signup_pending) or (page == 'verify-email' and customer.email_verified_at)):
            return render(request,'portal/identity_link_unavailable.html',{'reset':page == 'reset-password'})
        if page == 'verify-email' and customer and request.session.get('signup_proof') == [str(customer.public_id), customer.get_session_auth_hash()]:
            fields = ['uid', 'token']
    error = None
    if request.method == "POST":
        payload = {k: request.POST.get(k, "") for k in fields}
        if page == 'login':
            from accounts.web_login import begin
            try:
                email=request.POST.get('email',request.POST.get('username',''))
                ready=begin(request,email,request.POST.get('password',''),owner_only=owner_only)
                from billing.catalogue import after_login
                return redirect(after_login(request, owner_only) if ready else '/login/verify/')
            except ValidationError as exc:
                error=exc.messages[0]
        else:
            return _identity_form_post(request,page,view,fields,payload,link_page,flow_key,title)
    controls = _auth_controls(fields,request,link_page)
    return render(request, "portal/auth.html", {"title": title, "fields": controls, "error": error, "auth_page": page,"owner_only":owner_only})


def _identity_form_post(request,page,view,fields,payload,link_page,flow_key,title):
    if 'confirm_password' in fields and payload.pop('confirm_password') != payload['password']:
        return render(request,'portal/auth.html',dict(title=title,fields=_auth_controls(fields,request,link_page),
                      error='Your passwords don’t match. Enter the same password in both fields.',auth_page=page))
    if link_page:
        payload.update(request.session.get(flow_key, {"uid": "", "token": ""}))
    result = invoke(request, view, payload)
    data = json.loads(result.content)
    if result.status_code < 400:
        if link_page:request.session.pop(flow_key, None)
        if page in ('register','resend-verification','forgot-password'):
            failed = request.session.pop('signup_mail_failed', False)
            request.session['identity_inbox'] = {'email':payload['email'].strip(), 'reset':page=='forgot-password','failed':failed}
            return redirect('identity-inbox')
        if page == 'verify-email':
            messages.success(request, 'Email verified. Your email address is confirmed.')
            return redirect(data['next'])
        messages.success(request, 'Password updated. Sign in with your new password.')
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
                         "type": "hidden" if field in ("uid","token") else "password" if field in ("password","confirm_password") else "email" if field == "email" else "text",
                         "value": request.POST.get(field, "") if field in ("first_name","last_name","country","email") else "",
                         "required": field not in ("otp", "last_name")})
        if field == "country":
            from accounts.models import Country
            controls[-1]["countries"] = Country.objects.all()
    return controls


@never_cache
@require_http_methods(['GET'])
def identity_inbox(request):
    inbox = request.session.get('identity_inbox')
    if not inbox:
        return redirect('/login/')
    # Only the browser holding the original signup proof can see a delivery
    # failure. A public resend or reset must never reveal address eligibility.
    proof = request.session.get('signup_proof')
    failed = inbox.get('failed', False)
    if proof and not inbox['reset']:
        from accounts.verification import with_verification, delivery_failed
        pending = with_verification(identity.User.objects.filter(
            public_id=proof[0], email__iexact=inbox['email'], signup_pending=True)).first()
        if pending and proof == [str(pending.public_id), pending.get_session_auth_hash()]:
            failed = delivery_failed(pending)
    if 'delivery' in request.GET:
        return JsonResponse({'failed': failed})
    return render(request,'portal/identity_inbox.html',dict(inbox, failed=failed))


@never_cache
@require_http_methods(['GET','POST'])
@sensitive_post_parameters('otp')
@sensitive_variables('secret')
def verify_login(request):
    from accounts.web_login import PENDING,pending_user,complete,setup_secret
    from accounts import email_login
    from django.core.exceptions import ImproperlyConfigured
    user = pending_user(request)
    if not user:return redirect('/login/')
    profile_setup = request.session[PENDING].get('profile_setup')
    can_email = not profile_setup and email_login.available(user) and not request.session[PENDING]['owner_only']
    error=None
    if request.method=='POST':
        try:
            action=request.POST.get('action')
            if action == 'send_email':
                email_login.send_code(request)
                messages.success(request, f'A sign-in code was sent to {user.email}.')
                return redirect('verify-login')
            if action == 'use_app':
                challenge=request.session[PENDING]
                challenge.pop('email_mode',None)
                request.session[PENDING]=challenge
                return redirect('verify-login')
            if request.session[PENDING].get('email_mode'):
                return redirect(email_login.complete_code(request,request.POST.get('otp','')))
            return redirect(complete(request,request.POST.get('otp','')))
        except ValidationError as exc:error=exc.messages[0]
    email_mode = request.session.get(PENDING,{}).get('email_mode',False)
    setup_unavailable = False
    try:secret=None if email_mode else setup_secret(request)
    except ImproperlyConfigured:
        setup_unavailable = True
        secret=None;error='Verification is temporarily unavailable. Please contact the administrator.'
    return render(request,'portal/verify_login.html',dict(error=error,setup_secret=secret,setup_unavailable=setup_unavailable,
                  profile_setup=profile_setup,email_mode=email_mode,can_email=can_email,email=user.email))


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
    qrcode.make(pyotp.TOTP(secret).provisioning_uri(name=user.email,issuer_name='TradeHum'),image_factory=SvgPathFillImage).save(output)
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
    return accounts.session_denial(request) is None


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
            if result.get('result', {}).get('status') == 'REMOTE_REQUESTED':
                messages.info(request, 'Report requested. The next connected MT5 check will collect the report.')
            else:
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
    return render(request,'portal/fleet_reports.html',{'hosts':WorkerHost.objects.order_by('name','pk')[:25],'rows':rows,'paging':paging})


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
    if result and request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        descriptions = {
            'SMTP_AUTHENTICATION_PASSED': 'The email connection is working.',
            'SMTP_AUTHENTICATION_REJECTED': 'The email provider rejected the sender credentials.',
            'SMTP_CONNECTION_FAILED': 'TradeHum could not connect to the email server.',
            'EMAIL_CONFIGURATION_INCOMPLETE': 'The email connection settings are incomplete.',
            'GMAIL_APP_PASSWORD_REQUIRED': 'Configure a Gmail app password for this sender.',
        }
        return JsonResponse({'ok': result['status'] == 'SMTP_AUTHENTICATION_PASSED',
                             'message': descriptions.get(result['status'], 'Configure an SMTP email provider.')})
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
            if inline and action in ('prepare','activate-terminal'):
                return JsonResponse({'message': message.replace('_', ' ').capitalize(), 'state': (result if action == 'prepare' else row).state})
            messages.success(request,message);return redirect(request.path)
        except (ValidationError,ObjectDoesNotExist,ValueError,TypeError,OSError,ImproperlyConfigured) as exc:
            if inline and action in ('prepare','activate-terminal'):
                return JsonResponse({'error': (exc.messages[0] if isinstance(exc,ValidationError) else 'The terminal check failed.').replace('_',' ')}, status=400)
            error=exc.messages[0] if isinstance(exc,ValidationError) else 'ACCOUNT_CONFIGURATION_REQUEST_INVALID'
            if action=='reconcile':
                feedback=recovery_feedback(error)
                if inline:return JsonResponse(feedback,status=400)
                error=feedback['message']+' '+feedback['hint']
    from .tables import paginate
    from .tables import paginate_ordered
    try:
        rows,paging,_=paginate(request,AccountConfiguration.objects.filter(account=account),{'time':'created_at','state':'state'},'-time')
        credentials,credential_page=paginate_ordered(request,account_credentials.credential_records(request.user,account_id),prefix='credential_')
        for row in rows:
            row.history,row.history_page=paginate_ordered(request,row.events.order_by('-recorded_at','pk'),prefix=f'events_{row.pk}_')
    except ValueError:return HttpResponse('Invalid table query',status=400)
    return render(request,'portal/account_configuration.html',dict(account=account,rows=rows,error=error,paging=paging,credentials=credentials,credential_page=credential_page))


class PageError(Exception):
    def __init__(self,status,data):self.status,self.data=status,data


def _account_edit_redirect(request, account, *, inline=False):
    from operations.deletion_check import pending, BUSY
    if pending().filter(account=account).exists():
        if inline:
            return JsonResponse({'error': BUSY}, status=409)
        messages.error(request, BUSY)
        return redirect('/accounts/')
    if request.user.is_superuser:
        return None
    required = _account_plan_redirect(request)
    if required:
        if isinstance(required, JsonResponse):
            return required
        return JsonResponse({'error': 'Choose an active package to check this account.'}, status=403) if inline else required
    from operations.entry_access import subscription_access
    access = subscription_access(account)
    if access['code'] == 'ORIGINAL_PROFILE_RECOVERY':
        from trading.partner_verification import RECOVER_PROFILE
        if inline:
            return JsonResponse({'error': RECOVER_PROFILE}, status=403)
        messages.error(request, RECOVER_PROFILE)
        return redirect('/billing/')
    if access['code'] == 'PACKAGE_ACCOUNT_NOT_SELECTED' and not access['remaining']:
        detail = 'All trading slots are in use. Disable an active account or choose a larger package.'
        if inline:
            return JsonResponse({'error': detail}, status=403)
        messages.error(request, detail)
        return redirect(f"/billing/offers/?accounts={access['slots'] + 1}")
    return None


def _account_plan_redirect(request, *, registration=False):
    if request.user.is_superuser:
        return None
    from billing.models import Subscription
    from billing.services import OVERDUE_PROFIT_MESSAGE
    sub = Subscription.objects.select_related('package').filter(owner=request.user).first()
    from billing.customer_access import trading_access
    access = trading_access(request.user, sub)
    if getattr(request, "team", None):
        from team.allowance import eligible
        if eligible(request.user, sub, access):
            return None
    if access.get('state') in ('paid', 'trial', 'grace', 'complimentary'):
        return None
    if access.get('reason') == 'overdue_profit':
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            return JsonResponse({'error': OVERDUE_PROFIT_MESSAGE}, status=403)
        messages.error(request, OVERDUE_PROFIT_MESSAGE)
        return redirect('/billing/')
    from billing.presentation import first_payment_invoice, subscription_display
    invoice = first_payment_invoice(sub)
    display = subscription_display(sub, access, invoice)
    if display['awaiting_activation']:
        reviewing = display['subscription_label'] == 'Payment under review'
        plan_name = display['pending_package_name']
        detail = (f'{plan_name} payment is under review. Account registration opens after payment confirmation.'
                  if reviewing else f'Pay the first {plan_name} invoice to unlock your account allowance.')
        tracking = display['subscription_label'] != 'Awaiting first payment'
        if tracking and not reviewing:
            detail = f"{plan_name}: {display['subscription_label']}. Account registration opens after payment confirmation."
        url = reverse('invoice-checkout', args=[invoice.pk])
        if sub.payment_hold or invoice.review_required:
            url = reverse('billing-invoice', args=[invoice.pk])
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            if registration and request.method == 'GET':
                return render(request, 'portal/account_register_fields.html', {
                    'payment_block': detail, 'payment_url': url,
                    'payment_label': 'View payment status' if tracking else 'Continue to payment',
                })
            return JsonResponse({'error': detail, 'payment_url': url}, status=403)
        return redirect(url)
    return redirect(reverse('customer-offers') + '?access=required')


@never_cache
@require_http_methods(['POST'])
def account_partner_recheck(request, account_id):
    inline = request.headers.get('X-Requested-With') == 'XMLHttpRequest'
    if not allowed(request):
        return JsonResponse({'error': 'Sign in again to check this account.'}, status=403) if inline else redirect('/login/')
    from operations.enrollment import account_access
    from operations.account_access_status import access_status
    from trading.partner_verification import MESSAGES, check
    from trading.models import TradingAccount
    try:
        account = account_access(request.user, account_id)
    except TradingAccount.DoesNotExist:
        raise Http404
    denied = _account_edit_redirect(request, account, inline=inline)
    if denied:
        return denied
    notice = access_status(account, viewer=request.user)
    state = account.effective_partner_status
    if notice.get('can_recheck_partner'):
        try:
            state = check(account_id)
        except ValidationError as exc:
            if inline:
                return JsonResponse({'error': ' '.join(exc.messages)}, status=400)
            messages.error(request, ' '.join(exc.messages))
        except TradingAccount.DoesNotExist:
            raise Http404
    elif state != 'verified' and inline:
        return JsonResponse({'error': notice['message'] or 'Verify your real MT5 login before checking affiliation.'}, status=409)
    if inline:
        title, detail = MESSAGES.get(state, MESSAGES['unavailable'])
        tone = 'error' if state in ('not_listed', 'conflict') else 'warning'
        return JsonResponse({'ok': state == 'verified', 'tone': 'success' if state == 'verified' else tone,
                             'message': f'{account.masked_login} · {title}. {detail}'})
    return redirect(reverse('account-connection', args=[account_id]) + '#partner-check')


@never_cache
@require_http_methods(['GET'])
def registration_status(request, request_id):
    """A receipt lookup must still work when billing or the terminal is unavailable."""
    from trading.models import TradingAccount
    from trading.partner_verification import MESSAGES

    if not allowed(request):
        return JsonResponse({'error':'Sign in again to check this registration.'}, status=403)
    account = status_accounts(TradingAccount.objects.filter(owner=request.user, creation_request_id=request_id)).first()
    if not account:
        return JsonResponse({'found':False}, status=404)
    from operations.pending_setup import MESSAGES as setup_messages
    snapshot = login_snapshot(account, {'server_type_conflict':account.saved_type_error})
    if snapshot['setup_state']:
        stage = account.pendingaccountsetup.state
        return JsonResponse(dict(status='SETUP_' + stage.upper(), message=setup_messages[stage],
                                 verified=False, found=True, url=reverse('account-connection', args=[account.pk])))
    row = getattr(account, 'brokerenrollment', None)
    code = getattr(row,'code',None)
    verified = snapshot['login_verified']
    partner = account.effective_partner_status if verified else ''
    following = snapshot['retrying_login'] or snapshot['checking_login']
    status_text = 'MT5 verification has not been confirmed. Open connection details to check its status.'
    if verified:
        status_text = 'MT5 login verified.'
    elif following:
        status_text = snapshot['connection_label'] + '. This page updates automatically.'
    message = f'Account saved as {account.label} ({account.masked_login}). {status_text}'
    title, detail = MESSAGES.get(partner, ('', ''))
    return JsonResponse({'found':True, 'url':reverse('account-connection', args=[account.pk]),
                         'message':message, 'status':code, 'verified':verified and partner in ('','verified'),
                         'follow_verification':following or partner == 'pending',
                         'partner_title':title, 'partner_detail':detail,
                         'partner_guide_url':reverse('website-exness-partner') if partner=='not_listed' else ''})


@never_cache
@require_http_methods(['GET','POST'])
@sensitive_post_parameters('password', 'login')
@sensitive_variables()
def account_register(request):
    if not allowed(request):
        return redirect('/login/')
    plan_required = _account_plan_redirect(request, registration=True)
    if plan_required:
        return plan_required
    error = None
    reason = ""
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
            response = invoke(request, handler, payload, setup_password=password,
                              placement_approval=request.POST.get('placement_approval'), **kwargs)
            result = json.loads(response.content)
            if response.status_code < 400:
                account_id = UUID(result['account']['id'])
                url = reverse('account-connection', args=[account_id])
                from operations.pending_setup import pending_receipt
                receipt = pending_receipt(account_id)
                if receipt:
                    if inline:
                        return JsonResponse(dict(receipt, url=url))
                    messages.info(request, receipt['message'])
                    return redirect(url)
                from operations.account_onboarding import connect_registered
                from .templatetags.presentation import ACCOUNT_ISSUES
                partner_title = partner_detail = partner_guide_url = ''
                state = ''
                try:
                    connection = connect_registered(request.user, account_id, payload['login'], password)
                    code = connection['status']
                    verified = code in ('DEMO_LOGIN_VERIFIED', 'LIVE_LOGIN_VERIFIED')
                    message = ('Account connected. Review the account and activate trading when ready.' if verified else
                        'Account saved. ' + ACCOUNT_ISSUES.get(code, 'Connection has not been verified yet') + '. Open connection details to continue.')
                except (ValidationError, ImproperlyConfigured, ObjectDoesNotExist, OSError) as exc:
                    verified = False
                    code = 'CONNECTION_SETUP_INCOMPLETE'
                    message = 'Account saved. Connection incomplete. ' + (account_message(' '.join(exc.messages)) if isinstance(exc, ValidationError) else 'Open connection details to try again.')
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
                        reason = 'partner_conflict'
                        explanation = ('This Exness client is already linked to another profile. ' + RECOVER_PROFILE
                                  if original_payment_due(request.user.pk) else MESSAGES[state][1])
                        raise ValidationError('Account registration blocked. ' + explanation)
                    if state:
                        partner_title, partner_detail = MESSAGES[state]
                        if state == 'not_listed':
                            partner_guide_url = reverse('website-exness-partner')
                        message = 'MT5 login verified. ' + ' '.join((partner_title, partner_detail))
                        verified = state == 'verified'
                if inline:
                    from operations.enrollment import TRANSIENT
                    return JsonResponse({'message': message, 'url': url, 'verified': verified, 'status': code,
                                         'follow_verification':code in TRANSIENT or state == 'pending',
                                         'partner_guide_url': partner_guide_url, 'partner_title': partner_title, 'partner_detail': partner_detail})
                (messages.info if verified or code == 'REMOTE_VERIFICATION_PENDING' else messages.error)(request, message)
                return redirect(url)
            reason = result.get('reason', '')
            error = account_message(result.get('detail') or 'Account registration could not be completed.')
            if inline and result.get('check_registration'):
                return JsonResponse({'error':error, 'check_registration':True}, status=409)
        except ValidationError as exc:
            error = account_message(' '.join(exc.messages))
        except (KeyError, ValueError, TypeError):
            error = 'Check the account details and try again.'
        if inline:
            return JsonResponse({'error': error, 'reason': reason}, status=400)
    template = 'portal/account_register_fields.html' if request.headers.get('X-Requested-With') == 'XMLHttpRequest' else 'portal/account_register.html'
    from billing.models import PackageVersion, Subscription
    from billing.services import entitlement
    from trading.models import TradingAccount
    from trading.partner_verification import RECOVER_PROFILE, original_payment_due
    sub = None if request.user.is_superuser else Subscription.objects.select_related('package').filter(owner=request.user).first()
    context = {'form':forms.account_form(), 'error':error, 'title':'Add account',
               'real_only':bool(sub and (sub.paid_through or sub.profit_started_at))}
    if request.user.is_superuser:
        from operations.distribution import owner_addition
        context['placement'] = owner_addition(request.user, context['form']['request_id'])
    if not request.user.is_superuser:
        from billing.customer_access import trading_access
        personal = trading_access(request.user, sub)
        if personal['state'] == 'complimentary' or getattr(request, "team", None):
            context['real_only'] = True
    if sub and original_payment_due(request.user.pk):
        context['recovery_message'] = RECOVER_PROFILE
    elif getattr(request, "team", None):
        from team.allowance import usage
        context["team_usage"] = usage(request.user, personal)
    elif sub and sub.package.mode == 'fixed' and (access := entitlement(sub))['state'] in ('paid', 'grace'):
        needed = TradingAccount.objects.filter(owner=request.user,team_included=False).count() + 1
        if needed > access['slots']:
            context['needed'] = needed
            context['account_limit'] = access['slots']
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
    from operations.enrollment import PERMANENT, READY_PREPARATIONS, account_access, enroll, status, connect_once, enrollment_details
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
            if action in ('pause-verification', 'resume-verification'):
                from operations.enrollment import set_retry_paused
                result = set_retry_paused(request.user, account_id, paused=action == 'pause-verification')
            elif action == 'correct-type':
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
                from operations.pending_setup import correct_pending
                if correct_pending(account, request.POST.get('login'), request.POST.get('password')):
                    result = {'status': 'SETUP_WAITING', 'accepted': True}
                else:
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
                from operations.terminal_capacity import verification_slot
                with verification_slot(account_id):
                    result = connect_once(verifier,account_id)
                if result['status'] == 'LIVE_LOGIN_VERIFIED' and account.effective_partner_status:
                    account.refresh_from_db()
            else:
                raise ValidationError('Unknown connection action')
            if result.get('reason'):
                result['reason'] = account_message(result['reason'])
            if not inline:
                recorded = status(request.user, account_id)
                if (result['status'] == 'NOT_DUE_OR_BLOCKED' and
                    recorded['code'] in ('DEMO_LOGIN_VERIFIED', 'LIVE_LOGIN_VERIFIED') and
                    recorded['verified_at']):
                    messages.info(request, 'Already verified successfully. No new verification was run. ' + result['reason'])
                else:
                    if result['status'] == 'REGISTRATION_TYPE_CORRECTED':
                        messages.success(request, 'Account type corrected. Verify your MT5 connection next.')
                    elif result['status'] == 'SETUP_WAITING':
                        messages.success(request, 'Updated MT5 details saved for setup.')
                    elif result['status'] == 'REMOTE_VERIFICATION_PENDING':
                        messages.info(request, result['reason'])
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
            return JsonResponse({'error':'Account setup is unavailable. Return to Accounts to check its status.'}, status=404)
        messages.error(request,'Please wait for account setup to finish before connecting.')
        return redirect('account-connection',account_id=account_id)
    except ValidationError as exc:
        error = account_message(' '.join(exc.messages))
        if not inline:
            messages.error(request,error)
            return redirect('account-connection',account_id=account_id)
    from operations.models import AccountRuntimeControl
    from trading.models import TradingAccount
    from django.shortcuts import get_object_or_404
    account = get_object_or_404(status_accounts(TradingAccount.visible_to(request.user)), pk=account_id)
    account.activated=AccountRuntimeControl.objects.filter(pk=account_id,desired='running').exists()
    from operations.account_access_status import access_status
    account.access_notice=access_status(account,viewer=request.user)
    if account.access_notice.get("pending_activation"):
        account.activated=True
    if account.access_notice.get("unselected"):
        account.activated=False
    from operations.pending_setup import MESSAGES as SETUP_MESSAGES
    snapshot = login_snapshot(account, account.access_notice)
    account.setup_state = snapshot['setup_state']
    pending_setup = account.pendingaccountsetup if account.setup_state else None
    resume_setup = False
    if pending_setup and pending_setup.state == 'cancelled':
        from django.utils import timezone
        from operations.pending_setup import package_covers_setup
        from billing.models import Subscription
        resume_setup = package_covers_setup(account, Subscription.objects.filter(owner=account.owner).first(), timezone.now())
    info = enrollment_details(account, getattr(account, 'brokerenrollment', None), account.credentials_saved)
    from operations.enrollment import TRANSIENT, PAUSED
    row = getattr(account, 'brokerenrollment', None)
    info['retry_controls'] = bool(prepared and row and not row.verified_at and account.credentials_saved
        and getattr(row.host, 'hostconnection', None) and not account.activated
        and (row.code == PAUSED or (row.enabled and row.code in TRANSIENT | {
            'CREDENTIALS_ENROLLED', 'REMOTE_VERIFICATION_PENDING', 'DEMO_LOGIN_CHECKING', 'LIVE_LOGIN_CHECKING'}))
        and not account.accountworker.slot_id and not row.events.filter(
            code__in=('DEMO_LOGIN_VERIFIED', 'LIVE_LOGIN_VERIFIED')).exists())
    if snapshot['login_verified']:
        prepared = True
    elif info['code'] in ('LIVE_LOGIN_VERIFIED', 'DEMO_LOGIN_VERIFIED'):
        info['code'] = 'LOGIN_UNVERIFIED'
    quote=lambda value:"'"+str(value).replace("'","''")+"'"
    base='.\\web\\.venv\\Scripts\\python.exe web/manage.py product_enrollment '
    scope=' --user '+quote(request.user.username)+' --account '+str(account_id)
    # These read-only reports require the current account session to distinguish
    # an active connection from one still starting. Neither check grants execution.
    from operations.models import AccountLease
    lease = AccountLease.objects.filter(pk=account_id, purpose='runtime').values('worker','epoch').first()
    evidence = dict(worker_id=lease['worker'], epoch=lease['epoch']) if lease else {}
    check_scope = scope + (f" --worker {lease['worker']} --epoch {lease['epoch']}" if lease else '')
    access=entry_checks(account_id, **evidence)
    return render(request,'portal/account_steps.html' if inline else 'portal/account_connection.html',{'title':'MT5 connection','account':account,'saved_type_error':account.saved_type_error,'prepared':prepared,'connection':info,
        'connection_stamp':snapshot['connection_stamp'], 'retrying_login':snapshot['retrying_login'],
        'queued_login':info['code'] == 'CREDENTIALS_ENROLLED' and snapshot['checking_login'] and not pending_setup,
        'pending_setup':pending_setup,'resume_setup':resume_setup,'pending_message':SETUP_MESSAGES.get(pending_setup.state, '') if pending_setup else '',
        'result':result, 'error':error,
        'verification_blocked':info['code'] in PERMANENT,
        'access':access,'access_command':'.\\web\\.venv\\Scripts\\python.exe web/manage.py product_entry_access'+check_scope,
        'management_access':dispatch_checks(account_id,operation='management', **evidence),
        'management_command':'.\\web\\.venv\\Scripts\\python.exe web/manage.py product_dispatch_access'+check_scope+' --operation management',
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
    templates=BrokerTerminalTemplate.objects.select_related('host').order_by('broker','host__name','pk')
    from .tables import paginate_ordered
    try:
        preparations,paging,headers=paginate(request,query,{'time':'updated_at','account':'account__label','status':'code'},'-time')
        listed_templates,template_page=paginate_ordered(request,templates,prefix='template_')
    except ValueError:return HttpResponse('Invalid table query',status=400)
    return render(request, 'portal/provisioning.html', {
        'hosts':WorkerHost.objects.filter(enabled=True, mode='mt5_readonly').order_by('name','pk')[:25],
        'templates':list(templates[:25]),'listed_templates':listed_templates,'template_page':template_page,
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
def host_setup(request, section='limits'):
    if not allowed(request):return redirect('/login/')
    if not request.user.is_superuser:return HttpResponse('Owner only',status=403)
    from django.shortcuts import get_object_or_404
    from operations.host_setup import machine_counts, machines_with_counts, save_host
    from operations.models import WorkerHost
    from operations import gateway_tls
    from django.core.exceptions import ImproperlyConfigured
    refresh = section == 'terminals' and request.method == 'POST' and request.POST.get('action') == 'refresh-processes'
    if request.method=='POST' and not refresh:
        actions = {'terminals': (), 'register': ('',), 'gateway': ('gateway_tls_init',),
                   'pairing': ('approve_worker_pairing', 'worker_install_command', 'worker_setup_command', 'worker_apply_preset',
                               'remote_invite', 'remote_revoke'),
                   'recovery': ('Install', 'Disable', 'Status', 'reload_services')}
        if section in actions and request.POST.get('action', '') not in actions[section]:
            return HttpResponse('Unsupported action for this page', status=405)
        if request.POST.get('action')=='approve_worker_pairing':
            from operations.remote_hosts import approve_pairing
            host=get_object_or_404(WorkerHost,pk=request.POST.get('host'),enabled=True)
            try:
                approve_pairing(request.user, host.pk, request.POST.get('code'))
            except ValidationError as exc:
                return JsonResponse({'error':' '.join(exc.messages)},status=400)
            return JsonResponse({'message':f'{host.label} approved. The installer will continue on Windows. Check the machine heartbeat after installation.'})
        if request.POST.get('action')=='worker_setup_command':
            from operations.worker_release import setup_command
            try:
                return JsonResponse({'command': setup_command(request.user),
                    'message':'Run the whole command once in administrator PowerShell on the new Windows server. Approve the displayed code below.'})
            except ValidationError as exc:
                return JsonResponse({'error':' '.join(exc.messages)},status=400)
        if request.POST.get('action')=='worker_install_command':
            from operations.worker_release import installation_command
            try:
                return JsonResponse({'command':installation_command(),
                    'message':'Copy this whole command into administrator PowerShell on the new Windows machine.'})
            except ValidationError as exc:
                return JsonResponse({'error':' '.join(exc.messages)},status=400)
        if request.POST.get('action')=='worker_apply_preset':
            from operations.worker_release import apply_reviewed_preset
            host=get_object_or_404(WorkerHost,pk=request.POST.get('host'),enabled=True)
            try:
                apply_reviewed_preset(request.user,host.pk,int(request.POST.get('preset','')))
            except (ValueError,TypeError,ValidationError) as exc:
                return JsonResponse({'error':' '.join(exc.messages) if isinstance(exc,ValidationError) else 'Choose a reviewed preset.'},status=400)
            return JsonResponse({'message':'Reviewed broker preset applied to '+host.label+'.'})
        if request.POST.get('action') in ('remote_invite','remote_revoke'):
            from operations.remote_hosts import invite, revoke
            host=get_object_or_404(WorkerHost,pk=request.POST.get('host'))
            try:
                if request.POST['action']=='remote_invite':
                    return JsonResponse({'message':'Copy this invitation to the Windows installer within 10 minutes.',
                                         'invitation':invite(request.user,host.pk)})
                revoke(request.user,host.pk)
                return JsonResponse({'message':'Windows worker access revoked.'})
            except ValidationError as exc:
                return JsonResponse({'error':' '.join(exc.messages)},status=400)
        # Only the two small machine editors use this response contract.
        machine_editor = (request.headers.get('X-Requested-With') == 'XMLHttpRequest'
                          and request.POST.get('action') in ('resize','rename'))
        try:
            if request.POST.get('action')=='reload_services':
                from operations.host_reload import reload_services
                host=get_object_or_404(WorkerHost,pk=request.POST.get('host'))
                result=reload_services(host,request.user,confirmed=request.POST.get('confirm_interruption')=='yes')
                return JsonResponse({'message':result})
            if request.POST.get('action') in ('Install','Disable','Status'):
                from operations.managed_host import schedule_recovery
                host=get_object_or_404(WorkerHost,pk=request.POST.get('host'))
                detail = schedule_recovery(host,request.user,request.POST['action'])
                if request.POST['action'] == 'Status' and request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                    return JsonResponse({'message': detail})
                messages.info(request,detail)
                return redirect('host-recovery')
            if request.POST.get('action')=='gateway_tls_init':
                gateway_tls.initialize()
                messages.success(request,'Local TLS created. Configure its CA path before starting the gateway. No trading was started.')
                return redirect('host-gateway')
            if request.POST.get('action')=='resize':
                from operations.host_setup import resize_host
                host=resize_host(request.user,request.POST.get('name'),int(request.POST.get('capacity','')),int(request.POST.get('previous','')))
                message = f'{host.label} now has a limit of {host.capacity} terminal slots.'
                if machine_editor:
                    return JsonResponse({'message':message,'label':host.label,'capacity':host.capacity,'counts':machine_counts(machines_with_counts().get(pk=host.pk))})
                messages.success(request,message)
                return redirect('host-setup')
            host=save_host(request.user,request.POST.get('name'),request.POST.get('label'),
                int(request.POST.get('capacity','')),int(request.POST.get('concurrency','')))
            if machine_editor:
                return JsonResponse({'message':'Machine name saved.','label':host.label,'capacity':host.capacity,'counts':machine_counts(machines_with_counts().get(pk=host.pk))})
            messages.success(request,'Hosting entry saved. No service or trading worker was started.')
        except (ValidationError,ValueError,TypeError,ImproperlyConfigured) as exc:
            if machine_editor or request.POST.get('action')=='reload_services' or (request.POST.get('action')=='Status' and request.headers.get('X-Requested-With')=='XMLHttpRequest'):
                return JsonResponse({'error':'; '.join(exc.messages) if isinstance(exc,ValidationError) else 'Check the selected machine.'},status=400)
            messages.error(request,'; '.join(exc.messages) if isinstance(exc,ValidationError) else 'Check the capacity and concurrency fields')
            return redirect(request.path)
        return redirect('host-setup')
    from django.conf import settings
    from portal.tables import paginate
    import os

    titles = {'limits': 'Windows terminal limits', 'terminals': 'Windows terminal slots', 'register': 'Register a Windows machine', 'pairing': 'Worker pairing', 'gateway': 'Gateway certificate', 'recovery': 'Trading service recovery'}
    context = {'title': titles[section], 'hosting_template': f'portal/hosting/{section}.html'}
    if section == 'gateway':
        context['compose_gateway'] = settings.LOCAL_COMPOSE_CONTAINER
        try:
            context['tls'] = (gateway_tls.compose_status() if settings.LOCAL_COMPOSE_CONTAINER
                              else gateway_tls.status(allow_expired=True))
        except ValidationError:
            context['tls'] = None
    elif section == 'terminals':
        from operations.host_setup import inventory_slots, slot_inventory_rows
        from .tables import paginate_ordered
        from django.db.models import Q
        try:
            inventory=inventory_slots()
            if request.GET.get('cleanup') == '1':
                inventory=inventory.filter(terminalcleanup__isnull=False, parked__isnull=True)
            if request.GET.get('machine'):
                inventory=inventory.filter(host__name=request.GET['machine'])
            search=request.GET.get('slot_search','').strip()
            if len(search)>254:raise ValueError('Search too long')
            if search:
                inventory=inventory.filter(Q(name__icontains=search)|Q(host__name__icontains=search)|
                    Q(host__display_name__icontains=search)|Q(terminalcleanup__label__icontains=search)|
                    Q(terminalpreparation__account__label__icontains=search)|Q(assignment__account__label__icontains=search)|
                    Q(terminalpreparation__account__owner__email__icontains=search)|Q(assignment__account__owner__email__icontains=search))
            slot_page,slot_paging=paginate_ordered(request,inventory,prefix='slot_')
        except ValueError:
            return HttpResponse('Invalid table query', status=400)
        context.update(slots=slot_inventory_rows(slot_page, monitor_actor=request.user if refresh else None),
                       slot_paging=slot_paging, slot_search=search)
        if refresh:
            return render(request, 'portal/hosting/terminals.html#process-table', context)
    elif section == 'recovery':
        hosts = list(WorkerHost.objects.filter(name=settings.LOCAL_MT5_NODE, enabled=True))
        for host in hosts:
            host.can_reload = os.name == 'nt'
        context['hosts'] = hosts
    elif section in ('limits', 'pairing'):
        if section == 'limits':
            rows = machines_with_counts()
        else:
            rows = WorkerHost.objects.filter(enabled=True, mode='mt5_readonly').exclude(
                name=settings.LOCAL_MT5_NODE).select_related('hostconnection')
        if request.GET.get('machine'):
            rows = rows.filter(name=request.GET['machine'])
        try:
            sorts = {'name':'name'}
            if section == 'limits':
                from django.db.models import Q as match
                from django.utils.timezone import now as clock
                from .hosting_overview import fleet_rows, FLEET_SORTS
                search = request.GET.get('server','').strip()
                if len(search) > 80:
                    raise ValueError
                if search:
                    rows = rows.filter(match(name__icontains=search) | match(display_name__icontains=search))
                rows = fleet_rows(rows, clock(), request.GET.get('state',''))
                sorts = FLEET_SORTS
            hosts, paging, headers = paginate(request, rows, sorts, 'name')
        except ValueError:
            return HttpResponse('Invalid table query', status=400)
        context.update(hosts=hosts, paging=paging, headers=headers)
        if section == 'limits':
            for host in hosts:
                host.counts = machine_counts(host)
            if request.headers.get('X-TradeHum-Slots') == 'status':
                from .templatetags.presentation import utcstamp
                return JsonResponse({'machines': [
                    {'name': host.name, 'capacity': host.capacity,
                     'heartbeat': f'{utcstamp(host.heartbeat_at)} UTC' if host.heartbeat_at else 'No heartbeat received',
                     'counts': host.counts} for host in hosts
                ]})
        else:
            from operations.worker_release import compatible_presets
            context['reference_host'] = settings.WORKER_REFERENCE_HOST
            if settings.WORKER_RELEASE_DIR and settings.REMOTE_WORKER_ORIGIN:
                context['installer_url'] = settings.REMOTE_WORKER_ORIGIN.rstrip('/') + '/setup/windows/'
            for host in hosts:
                host.remote_capable = True
                if host.heartbeat_at and not settings.WORKER_REFERENCE_HOST:
                    try:
                        host.reviewed_presets = list(compatible_presets().exclude(template__host=host)
                                                     .order_by('template__broker', 'pk')[:25])
                    except ValidationError:
                        host.reviewed_presets = []
    return render(request, 'portal/host_setup.html', context)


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
                    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                        return JsonResponse({'message':'Replacement terminal verified. The next observer check will refresh its status.'})
                    messages.success(request, result['status']+'. The next observer check will refresh status.')
                    return redirect('account-operations', account_id=account_id)
                receipt, created = control_observer(request.user, account_id, request.POST.get('action'),
                    request.POST.get('request_id'), request.POST.get('reason'), source='web')
                messages.success(request, f'{receipt.result_code}. '+
                    ('Request recorded; status below shows subsequent observations.' if created else 'Existing request returned; no duplicate operation.'))
            except (ValidationError, PermissionDenied) as exc:
                if request.POST.get('action') == 'relocate' and request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                    return JsonResponse({'error':' '.join(exc.messages) if isinstance(exc, ValidationError) else 'Owner access required.'},status=400)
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
@require_http_methods(["GET","POST"])
def workspace(request,page='overview',account_id=None,customer_id=None):
    if request.method == 'POST' and page != 'profile':
        from django.http import HttpResponseNotAllowed
        return HttpResponseNotAllowed(['GET'])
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
    # The directory uses only native row-count buttons and registration inputs.
    # Keep enhanced selects on detail, report, package and customer search forms.
    c['native_controls_only'] = page in ('overview', 'profile') or (page == 'accounts' and not account_id)
    c['selected_customer']=selected_customer
    c['account_scope']=request.GET.get('scope','')
    if page == 'profile':
        name_form = forms.ProfileNameForm(request.POST if request.method == 'POST' else None,
            initial={'first_name':request.user.first_name, 'last_name':request.user.last_name})
        if request.method == 'POST' and name_form.is_valid():
            request.user.first_name = name_form.cleaned_data['first_name']
            request.user.last_name = name_form.cleaned_data['last_name']
            request.user.save(update_fields=['first_name', 'last_name'])
            messages.success(request, 'Profile name updated.')
            return redirect('/profile/')
        c['name_form'] = name_form
    try:
        metadata_request=copy.copy(request)
        if page!='accounts' or account_id:
            from django.http import QueryDict
            metadata_request.GET=QueryDict('',mutable=True)
            for key in ('scope','customer'):
                if request.GET.get(key):metadata_request.GET[key]=request.GET[key]
        if page not in ('packages', 'profile', 'users', 'help'):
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
            if page == 'accounts':
                requested={str(k) for k in AccountRuntimeControl.objects.filter(account_id__in=keys,desired='running').values_list('account_id',flat=True)}
                observed={str(k) for k in AccountProcess.objects.filter(account_id__in=keys,state='RUNNING',observed_at__gte=timezone.now()-timedelta(seconds=45)).values_list('account_id',flat=True)}
                leased={str(k) for k in AccountLease.objects.filter(account_id__in=keys,expires_at__gt=timezone.now()).values_list('account_id',flat=True)}
                for row in displayed:
                    row['activated']=str(row['id']) in requested
                    row['worker_online']=str(row['id']) in observed & leased
            from operations.account_access_status import access_status
            from trading.models import TradingAccount
            from django.db.models import Prefetch
            from operations.models import AccountExecutionApproval
            approvals = AccountExecutionApproval.objects.select_related('actor').only(
                'account_id', 'enabled', 'expires_at', 'actor__is_active', 'actor__is_superuser')
            # These rows only populate maps by ID. Sorting the wide joined rows can
            # trigger expensive PostgreSQL JIT compilation even for two accounts.
            # The original, paginated "displayed" list still determines card order.
            visible_accounts = status_accounts(TradingAccount.visible_to(request.user).filter(pk__in=keys)).order_by().prefetch_related(
                Prefetch('accountexecutionapproval', queryset=approvals, to_attr='display_approval'))
            notices={str(a.pk):access_status(a,viewer=request.user,preloaded=True) for a in visible_accounts}
            states={str(a.pk):login_snapshot(a, notices[str(a.pk)]) for a in visible_accounts} if page == 'accounts' else {}
            for row in displayed:
                row.update(states.get(str(row['id']), {}))
                row['access_notice']=notices.get(str(row['id']))
                if (row['access_notice'] or {}).get('pending_activation'):
                    row['activated']=True
                if (row['access_notice'] or {}).get('unselected'):
                    row['activated']=False
        if page=='accounts':
            from operations.deletion_check import pending
            deleting = {str(k) for k in pending().filter(account_id__in=keys).values_list('account_id', flat=True)}
            for row in displayed:
                row['deleting'] = str(row['id']) in deleting
            from operations.models import AccountManifestCleanup, TerminalCleanup
            if not account_id:
                subject = selected_customer or request.user
                # A search with no matches still needs filters and a reset action.
                c['directory_empty'] = not c['accounts'] and not (
                    request.GET.get('search', '').strip() or request.GET.get('environment')
                )
                from .tables import paginate_ordered
                try:
                    # The central file task can outlive the last Windows slot.
                    # Scope both sources before combining and paginating.
                    fields = ('label', 'account_id', 'issue')
                    terminals = TerminalCleanup.objects.filter(owner=subject)
                    exports = AccountManifestCleanup.objects.filter(owner=subject).exclude(
                        account_id__in=terminals.values('account_id'))
                    cleanups = terminals.values(*fields).union(exports.values(*fields))
                    c['terminal_cleanups'], c['cleanup_page'] = paginate_ordered(request,
                        cleanups.order_by('label', 'account_id', 'issue'), prefix='cleanup_')
                except ValueError:
                    return HttpResponse('Invalid cleanup page', status=400)
                if not subject.is_superuser:
                    from billing.customer_access import REGISTRATION_ACCESS_STATES, trading_access
                    from billing.models import Subscription
                    from trading.models import TradingAccount
                    sub = Subscription.objects.select_related('package').filter(owner=subject).first()
                    entitlement = trading_access(subject, sub)
                    limit = entitlement['slots'] if entitlement['state'] in REGISTRATION_ACCESS_STATES else 0
                    added = TradingAccount.objects.filter(owner=subject,team_included=False).count()
                    c['account_usage'] = {'added':added, 'remaining':max(0, limit-added), 'limit':limit}
                    if getattr(request, "team", None) and subject == request.user:
                        from team.allowance import eligible, usage
                        if eligible(subject, sub, entitlement):
                            c['account_usage'] = usage(subject, entitlement)
        if page=='trades':
            from reporting import outcome_views
            from .tables import link
            mode=request.GET.get('view','accounting')
            if mode not in ('accounting','allocations','signals'):raise Http404('Unknown report')
            c['report_mode']=mode
            c['report_tabs']=[dict(label=label,active=mode==key,url=link(request,view=key,page=1,sort=None,state=None))
                for key,label in [('accounting','Broker accounting'),('allocations','Take-profit outcomes'),('signals','Signal outcomes')]]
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
                customers=read(request,billing.root_customers,payment_choices=True)['customers']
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
                if sub and sub.get('paid_through') and not sub.get('awaiting_activation'):customer['form']=forms.form('extend','Grant extension',[forms.field('days','Extension days','number'),forms.field('reason','Extension reason'),forms.field('expected_revision','','hidden',sub['revision'])],target=sub['id'],note='Paid extensions are the total days beyond original expiry.')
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
            message = ('Activation requested. We’re checking your connection and trading permissions.' if action=='activate'
                       else 'Automation disabled. Existing broker positions and pending orders stay open.')
        if request.headers.get('X-Requested-With')=='XMLHttpRequest':
            return JsonResponse({'message':account_message(message),'activated':action!='disable'})
        messages.success(request,account_message(message))
    except (ValidationError,ObjectDoesNotExist) as exc:
        if action == 'activate' and getattr(exc, 'code', None) == 'verification_pending':
            message = 'Trading was not activated. Check the latest MT5 verification status.'
            if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                return JsonResponse({'message':message, 'activated':False, 'verification_pending':True}, status=202)
            messages.info(request, message)
            return redirect('account-connection', account_id=account_id)
        message=' '.join(exc.messages) if isinstance(exc,ValidationError) else 'Account configuration unavailable.'
        if action in ('activate','resume') and re.fullmatch(r'[A-Z][A-Z0-9_]+',message):
            from .recovery_feedback import recovery_feedback
            feedback=recovery_feedback(message)
            message=('Recovery did not complete. ' if action=='resume' else 'Activation did not complete. ')+feedback['message']+' '+feedback['hint']
        from operations.execution_readiness import activation_issue
        issue = activation_issue(getattr(exc, 'code', None), owner=request.user.is_superuser)
        message = '. '.join(issue) if issue else account_message(message)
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
    from operations.models import AccountDeletion
    account = get_object_or_404(TradingAccount.visible_to(request.user), pk=account_id)
    error = None
    if request.method == 'POST':
        inline = request.headers.get('x-requested-with') == 'XMLHttpRequest'
        try:
            # Ending an existing registration never requires a new subscription,
            # a spare terminal, or credentials for a successful broker login.
            confirm_removal(request.user, account, request.POST.get('confirmation'))
        except ValidationError as exc:
            error = account_message(' '.join(exc.messages))
            if inline:
                return JsonResponse({'error': error}, status=400)
        except TradingAccount.DoesNotExist:
            # Another confirmed request finished between lookup and locking.
            if inline:
                return JsonResponse({'state': 'accepted'}, status=202)
            return redirect('/accounts/')
        else:
            if inline:
                return JsonResponse({'state': 'accepted'}, status=202)
            messages.info(request, 'Deletion requested. You can follow progress on Accounts.')
            return redirect('/accounts/')
    return render(request, 'portal/account_removal.html', {'account': account, 'error': error,
        'deleting': AccountDeletion.objects.filter(pk=account_id).exists()})


@never_cache
@require_http_methods(['GET'])
def removal_status(request):
    if not allowed(request):
        return JsonResponse({}, status=403)
    from operations.models import AccountManifestCleanup, TerminalCleanup
    from trading.models import TradingAccount
    keys = request.GET.getlist('account')
    if not 0 < len(keys) <= 100:
        return JsonResponse({}, status=400)
    try:
        ids = {UUID(key) for key in keys}
    except ValueError:
        return JsonResponse({}, status=400)
    # Read registrations first. A deletion atomically replaces the registration
    # with the central cleanup and any terminal jobs, without a gap.
    rows = TradingAccount.visible_to(request.user).filter(pk__in=ids).values_list('pk','accountdeletion__retrying')
    states = {str(pk): 'active' if retrying is None else 'retrying' if retrying else 'removing'
              for pk, retrying in rows}
    jobs = TerminalCleanup.objects.filter(account_id__in=ids)
    exports = AccountManifestCleanup.objects.filter(account_id__in=ids)
    if not request.user.is_superuser:
        jobs = jobs.filter(owner=request.user)
        exports = exports.filter(owner=request.user)
    fields = ('account_id', 'issue')
    for pk, issue in jobs.values_list(*fields).union(exports.values_list(*fields)):
        key = str(pk)
        if issue == 'ownership' or (issue == 'files' and states.get(key) != 'ownership'):
            states[key] = issue
        elif states.get(key) not in ('files', 'ownership'):
            states[key] = 'cleaning'
    return JsonResponse(states)


@never_cache
@require_http_methods(['GET'])
def account_activity(request,account_id=None):
    if not allowed(request):return redirect('/login/')
    from trading.models import TradingAccount
    from operations.account_activity import activities
    keys=[str(account_id)] if account_id is not None else request.GET.getlist('account')
    if not 0<len(keys)<=100:return HttpResponse('Use 1â€“100 account IDs',status=400)
    try:ids=[uuid.UUID(k) for k in keys]
    except ValueError:return HttpResponse('Invalid account ID',status=400)
    from operations.deletion_check import pending
    from django.db.models import Exists, OuterRef
    from django.utils import timezone
    from operations.models import AccountConfiguration
    # A lost POST response does not cancel an in-flight MT5 check.
    # Like the initial render, this response is keyed by ID, independent of row order.
    accounts=status_accounts(TradingAccount.visible_to(request.user).filter(pk__in=ids)).order_by().annotate(
        mt5_check_pending=Exists(AccountConfiguration.objects.filter(
            account_id=OuterRef('pk'), check_token__isnull=False, check_until__gt=timezone.now())))
    states=activities(accounts,viewer=request.user)
    for account in accounts:
        key=str(account.pk)
        state=states[key]=card_activity(states[key])
        state['mt5_check_pending']=account.mt5_check_pending
        state.update(login_snapshot(account, state['access_notice']))
    for key in pending().filter(account_id__in=states.keys()).values_list('account_id',flat=True):
        states[str(key)]['deleting']=True
    if account_id is not None:
        if str(account_id) not in states:
            return HttpResponse(status=404)
        return JsonResponse(states[str(account_id)])
    return JsonResponse(states)


@never_cache
@require_http_methods(['GET'])
def signal_history(request,account_id):
    if not allowed(request):return redirect('/login/')
    from django.shortcuts import get_object_or_404
    from trading.models import TradingAccount
    from operations.models import LiveSignalDelivery
    from .tables import paginate
    account=get_object_or_404(TradingAccount.visible_to(request.user),pk=account_id)
    query=LiveSignalDelivery.objects.filter(account=account).select_related(
        'receipt__fallback_review' if request.user.is_superuser else 'receipt')
    if request.GET.get('state') in ('queued','claimed','done'):query=query.filter(state=request.GET['state'])
    mid=request.GET.get('message','').strip()
    if mid:
        if not mid.isascii() or not mid.isdecimal() or len(mid)>19:return HttpResponse('Invalid message number',status=400)
        query=query.filter(receipt__payload__message_id=int(mid))
    try:rows,paging,_=paginate(request,query,{'received':'receipt__received_at'},'-received')
    except ValueError:return HttpResponse('Invalid table query',status=400)
    return render(request,'portal/signal_history.html',dict(account=account,rows=rows,paging=paging,states=('queued','claimed','done')))

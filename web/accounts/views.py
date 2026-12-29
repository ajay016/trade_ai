import hashlib
import json
from datetime import timedelta
from functools import wraps
from django.contrib.auth import authenticate, login, logout
from django.db import DatabaseError, connection, transaction
from django.core.exceptions import ValidationError, ImproperlyConfigured
from django.http import JsonResponse
from django.middleware.csrf import get_token
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.debug import sensitive_variables
from django.views.decorators.http import require_GET, require_POST, require_http_methods
from .models import LoginAttempt
from .mfa import mfa_session_valid, requires_mfa, verify_root_code
from django.conf import settings
from trading.models import TradingAccount


def session_denial(request):
    if not request.user.is_authenticated:
        return "authentication_required"
    if not mfa_session_valid(request):
        return "root_mfa_required"
    if settings.REQUIRE_VERIFIED_EMAIL and not request.user.is_superuser and not request.user.email_verified_at:
        return "email_verification_required"
    return None


def authenticated(view):
    @wraps(view)
    @never_cache
    def wrapped(request, *args, **kwargs):
        denial = session_denial(request)
        if denial:
            return JsonResponse({"error": denial}, status=401)
        return view(request, *args, **kwargs)
    return wrapped


def user_data(user):
    member = getattr(user, "team_membership", None)
    role = "root" if user.is_superuser else "team" if member and member.state == "Active" else "customer"
    return {"id": str(user.public_id), "username": user.username,
            "role": role, "timezone": user.timezone}


def account_data(obj):
    return {"id": str(obj.id), "label": obj.label, "broker": obj.broker, "partner_status": obj.effective_partner_status,
            "team_included": obj.team_included,
            "masked_login": obj.masked_login, "server": obj.server, "environment": obj.environment, "status": obj.status}


@require_GET
@never_cache
def health(request):
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            cursor.fetchone()
    except DatabaseError:
        return JsonResponse({"service": "product-platform", "status": "unavailable",
                             "execution_connected": None}, status=503)
    return JsonResponse({"service": "product-platform", "status": "ok", "execution_connected": None,
        "execution_scope":"Not checked by web health; inspect the account activity endpoint"})


@require_GET
@never_cache
def session(request):
    allowed = session_denial(request) is None
    return JsonResponse({"user": user_data(request.user) if allowed else None,
                         "csrf_token": get_token(request)})


@require_POST
@never_cache
def sign_in(request):
    try:
        body = json.loads(request.body)
        email, password = body["email"], body["password"]
        if not isinstance(email, str) or not isinstance(password, str) or len(email) > 254 or len(password) > 4096:
            raise ValueError
        from django.core.validators import validate_email
        email=email.strip().lower();validate_email(email)
    except (ValueError, KeyError, TypeError, ValidationError):
        return JsonResponse({"error": "invalid_request"}, status=400)
    # DB locking makes limits work across processes. Never trust forwarded IP headers.
    raw_keys = ["email:" + email, "ip:" + request.META.get("REMOTE_ADDR", "unknown")]
    now = timezone.now()
    mfa_version = None
    mfa_error = None
    with transaction.atomic():
        buckets = []
        for raw, limit in zip(raw_keys, (5, 30)):
            key = hashlib.sha256(raw.encode()).hexdigest()
            LoginAttempt.objects.get_or_create(key=key, defaults={"window_started_at": now})
            bucket = LoginAttempt.objects.select_for_update().get(key=key)
            if now - bucket.window_started_at >= timedelta(minutes=15):
                bucket.failures, bucket.window_started_at = 0, now
            if bucket.failures >= limit:
                return JsonResponse({"error": "login_rate_limited"}, status=429)
            buckets.append(bucket)
        user = authenticate(request, email=email, password=password)
        if user and requires_mfa(user):
            try:
                mfa_version = verify_root_code(user, body.get("otp", ""))
            except ImproperlyConfigured:
                return JsonResponse({"error":"root_mfa_unavailable"}, status=503)
            if not mfa_version:
                user = None
                mfa_error = "Enter a valid authenticator code. Sign in through the website to set up verification."
        for bucket in buckets:
            bucket.failures = 0 if user else bucket.failures + 1
            bucket.save()
    if user is None:
        if mfa_error:
            return JsonResponse({"error":"root_mfa_required","detail":mfa_error}, status=400)
        if getattr(request, "_pending_verification", False):
            return JsonResponse({'error':'email_verification_required','detail':'Your account is waiting for email verification. Check your inbox and spam folder, or use Resend verification. If no email arrives, contact the administrator.'},status=401)
        return JsonResponse({"error": "invalid_credentials"}, status=401)
    if settings.REQUIRE_VERIFIED_EMAIL and not user.is_superuser and not user.email_verified_at:
        return JsonResponse({"error":"email_verification_required","detail":"Verify your email before signing in. Use Resend verification if needed."}, status=400)
    login(request, user)
    if mfa_version:
        request.session["root_mfa_version"] = mfa_version
    return JsonResponse({"user": user_data(user), "csrf_token": get_token(request)})


@require_POST
@never_cache
def sign_out(request):
    logout(request)
    return JsonResponse({"ok": True})


@require_http_methods(["GET","POST"])
@authenticated
@sensitive_variables("setup_password")
def accounts(request, *, setup_password=None, placement_approval=None):
    if request.method == "POST":
        from trading.services import create_draft_account
        try:
            data=json.loads(request.body)
            from trading.models import Broker
            if not isinstance(data,dict) or not isinstance(data.get('broker'),str):
                raise ValidationError('Select an available broker')
            if not Broker.objects.filter(name__iexact=data['broker'].strip(),active=True).exists():
                raise ValidationError('Select an available broker added by your administrator')
            obj,created=create_draft_account(request.user,data,setup_password=setup_password,
                                             placement_approval=placement_approval)
        except (ValueError,TypeError,ValidationError) as exc:
            detail="; ".join(exc.messages) if isinstance(exc,ValidationError) else "Invalid JSON account metadata"
            if getattr(exc, 'code', '') == 'registration_request_used':
                return JsonResponse({"error":"account_not_added","detail":detail,"check_registration":True},status=400)
            code = getattr(exc, 'code', '')
            return JsonResponse({"error":"account_not_added","detail":detail, "reason":code},
                                status=503 if code == 'partner_unavailable' else 400)
        except ImproperlyConfigured:
            return JsonResponse({"error":"account_setup_unavailable"},status=503)
        if created and not obj.team_included:
            from marketing.journey import record
            record(request, "account_added_at")
        return JsonResponse({"account":account_data(obj),"execution_connected":False},status=201 if created else 200)
    from trading.workspace_scope import accounts as scoped_accounts
    query=scoped_accounts(request)
    paging=None;headers={}
    if request.GET.get('page') or request.GET.get('page_size') or request.GET.get('sort'):
        from portal.tables import paginate
        from django.db.models import Q
        try:
            search=request.GET.get('search','').strip();environment=request.GET.get('environment','')
            if len(search)>100 or environment not in ('','demo','live'):raise ValueError
            if search:query=query.filter(Q(label__icontains=search)|Q(broker__icontains=search)|Q(masked_login__icontains=search))
            if environment:query=query.filter(environment=environment)
            page,paging,headers=paginate(request,query,{'name':'label','broker':'broker','type':'environment','status':'status','created':'created_at'},'name')
            rows=page.object_list
        except (ValueError,OverflowError):return JsonResponse({'error':'invalid_table_query'},status=400)
    else:rows=query[:100]
    return JsonResponse({"accounts": [account_data(obj) for obj in rows],"paging":paging,"headers":headers,
                         "execution_connected": None,"execution_scope":"per_account","activity_url":"/accounts/activity/"})


@require_GET
@authenticated
def account(request, account_id):
    obj = TradingAccount.visible_to(request.user).filter(pk=account_id).first()
    if obj is None:
        return JsonResponse({"error": "not_found"}, status=404)
    from operations.account_activity import activities
    return JsonResponse({"account": account_data(obj),"activity":activities([obj])[str(obj.pk)]})


@require_GET
@authenticated
def root_status(request):
    if not request.user.is_superuser:
        return JsonResponse({"error": "root_required"}, status=403)
    return JsonResponse({"execution_connected": None, "controls_enabled": False,
                         "endpoint_capability":"read_only_summary","runtime_controls_url":"/controllers/",
                         "execution_scope":"per_account","account_count": TradingAccount.objects.count(), "phase": "8.6"})

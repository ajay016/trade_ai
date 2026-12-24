"""Self-service MFA backup codes and bounded recovery challenge screens."""
from django.core.exceptions import ValidationError, ImproperlyConfigured
from django.shortcuts import render, redirect
from django.http import HttpResponseBadRequest
from .tables import paginate_ordered
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.debug import sensitive_post_parameters, sensitive_variables
from django.views.decorators.http import require_http_methods
from accounts.admin_throttle import reserve_attempt
from accounts.models import RootAuthenticator, MfaRecoveryCode, AuthenticationAudit
from accounts.recovery import generate_codes, recover
from accounts.web_login import begin_authenticated, pending_user, PENDING
from accounts.mfa import team_login


@never_cache
@require_http_methods(['GET', 'POST'])
@sensitive_post_parameters('password', 'otp')
@sensitive_variables('codes')
def security(request):
    from .views import allowed
    if not allowed(request):
        return redirect('/login/')
    error, codes = None, None
    user = request.user
    device = RootAuthenticator.objects.filter(user=user).first()
    can_setup = (not device and user.email_verified_at and not user.is_superuser
                 and not user.is_staff and not team_login(user))
    if request.method == "GET" and request.session.get(PENDING, {}).get("profile_setup"):
        request.session.pop(PENDING, None)
    if request.method == 'POST':
        try:
            if not reserve_attempt(request, request.user.email, namespace='mfa_codes'):
                raise ValidationError('Too many attempts. Please wait 15 minutes.')
            if request.POST.get("action") == "setup":
                password = request.POST.get("password", "")
                if not can_setup or len(password) > 4096 or not user.check_password(password):
                    raise ValidationError("Check your current password and try again.")
                begin_authenticated(request, user, profile_setup=True)
                return redirect("verify-login")
            codes = generate_codes(request.user, request.POST.get('password', ''), request.POST.get('otp', ''), request.session.get('root_mfa_version'))
        except ValidationError as exc:
            error = exc.messages[0]
        except ImproperlyConfigured:
            error = 'Security settings are temporarily unavailable. Contact the administrator.'
    device = device if device and device.confirmed else None
    remaining = MfaRecoveryCode.objects.filter(user=request.user, device_version=device.version, used_at__isnull=True).count() if device else 0
    labels={'mfa_notice_disabled':'Email security notices are not configured', 'mfa_notice_failed':'Security email could not be sent',
        'mfa_codes_replaced':'Backup codes replaced', 'mfa_recovery_started':'Authenticator recovery started',
        'mfa_recovery_completed':'Replacement authenticator verified', 'mfa_verified':'Authenticator code verified',
        'mfa_rejected':'Authenticator code rejected', 'mfa_enrolled':'Authenticator enrolled', 'mfa_reset':'Authenticator reset'}
    try:
        events, paging = paginate_ordered(request,AuthenticationAudit.objects.filter(user=request.user)
                                         .order_by('-recorded_at','-pk'),prefix='security_')
    except ValueError:
        return HttpResponseBadRequest('Invalid security history page.')
    for event in events:event.display_label=labels.get(event.action,event.action.replace('_',' ').capitalize())
    return render(request, 'portal/security.html', dict(title='Security', page='profile', error=error, codes=codes,
        can_setup=can_setup, remaining=remaining, device=device, events=events, paging=paging))


@never_cache
@require_http_methods(['GET', 'POST'])
@sensitive_post_parameters('backup_code')
def recovery(request):
    user = pending_user(request)
    if not user:
        return redirect('/login/')
    error = None
    if request.method == 'POST':
        try:
            if not reserve_attempt(request, user.email, namespace='mfa_recovery'):
                raise ValidationError('Too many recovery attempts. Please wait 15 minutes.')
            code = request.POST.get('backup_code', '')
            if len(code) > 80:
                raise ValidationError('That backup code is invalid or already used.')
            challenge = request.session[PENDING]
            version = recover(user, code, challenge.get('mfa_version'), challenge['hash'])
            request.session.cycle_key()
            challenge.update(mfa_version=version, recovery_version=version, expires=timezone.now().timestamp()+300)
            challenge.pop('setup_secret', None)
            request.session[PENDING] = challenge
            return redirect('/login/verify/')
        except ValidationError as exc:
            error = exc.messages[0]
        except ImproperlyConfigured:
            error = 'Recovery is temporarily unavailable. Contact the administrator.'
    return render(request, 'portal/recovery.html', dict(error=error))

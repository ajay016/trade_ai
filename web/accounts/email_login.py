"""Single-use email challenges for customers who have already supplied their password."""
import secrets
import smtplib
from datetime import datetime, timedelta, timezone as utc
from django.conf import settings
from django.contrib.auth import login
from django.core.exceptions import ImproperlyConfigured, ValidationError
from django.core.mail import send_mail
from django.db import transaction
from django.template.loader import render_to_string
from django.utils import timezone
from django.utils.crypto import constant_time_compare, salted_hmac
from .admin_throttle import reserve_attempt, clear_attempts
from .identity import mail_ready
from .models import AuthenticationAudit, EmailLoginCode, RootAuthenticator, User
from .web_login import BACKEND, PENDING, device_version, pending_user


def available(user):
    return bool(user and user.is_active and user.email_verified_at and not user.is_staff and not user.is_superuser
                and not hasattr(user, 'team_membership')
                and settings.IDENTITY_EMAIL_ENABLED and not RootAuthenticator.objects.filter(user=user, confirmed=False).exists())


def signature(user, challenge, code):
    return salted_hmac('tradehum.login-code', f'{user.pk}|{user.email}|{challenge}|{code}', algorithm='sha256').hexdigest()


def challenge_user(request):
    user = pending_user(request)
    pending = request.session.get(PENDING, {})
    if not available(user) or pending.get('owner_only') or pending.get('profile_setup') or not pending.get('challenge_id'):
        raise ValidationError('Email codes are unavailable for this sign-in. Use your authenticator or sign in again.')
    return user, pending


def send_code(request):
    user, pending = challenge_user(request)
    if not reserve_attempt(request, user.email, 'email_code_send'):
        raise ValidationError('Too many email requests. Try again in 15 minutes.')
    challenge = pending['challenge_id']
    code = f'{secrets.randbelow(1000000):06d}'
    now = timezone.now()
    try:
        mail_ready()
        with transaction.atomic():
            User.objects.select_for_update().get(pk=user.pk)
            previous = EmailLoginCode.objects.filter(user=user).first()
            # The request lasts five minutes. Rate limits also cover new sessions.
            if previous and previous.sent_at > now-timedelta(minutes=1):
                raise ValidationError('Wait one minute before requesting another code.')
            expires = min(datetime.fromtimestamp(pending['expires'], utc.utc), now+timedelta(minutes=5))
            EmailLoginCode.objects.update_or_create(user=user, defaults={
                'challenge_id':challenge, 'digest':signature(user, challenge, code), 'expires_at':expires, 'sent_at':now})
            html = render_to_string('accounts/identity_email.html', {'name':user.first_name, 'code':code})
            if send_mail('Your TradeHum sign-in code', f'Your TradeHum sign-in code is {code}. It expires within five minutes. Never share it.',
                         settings.DEFAULT_FROM_EMAIL, [user.email], html_message=html) != 1:
                raise OSError
            AuthenticationAudit.objects.create(user=user, action='login_code_sent')
    except (OSError, smtplib.SMTPException, ImproperlyConfigured):
        raise ValidationError('We couldn’t send the code. Try again or use your authenticator app.') from None
    pending['email_mode'] = True
    request.session[PENDING] = pending


def complete_code(request, code):
    user, pending = challenge_user(request)
    if not reserve_attempt(request, user.email, 'web_mfa'):
        raise ValidationError('Too many verification attempts. Please wait 15 minutes.')
    with transaction.atomic():
        user = User.objects.select_for_update().get(pk=user.pk)
        row = EmailLoginCode.objects.filter(user=user, challenge_id=pending['challenge_id'],
                                             expires_at__gt=timezone.now()).first()
        if (not row or len(code) != 6 or not code.isascii() or not code.isdigit() or not available(user)
                or user.get_session_auth_hash() != pending['hash'] or device_version(user) != pending['mfa_version']
                or not constant_time_compare(row.digest, signature(user, pending['challenge_id'], code))):
            raise ValidationError('Enter the latest six-digit email code for this sign-in.')
        row.delete()
        request.session.pop(PENDING, None)
        login(request, user, backend=BACKEND)
        request.session['customer_email_mfa'] = [str(user.public_id), user.email, pending['mfa_version']]
        AuthenticationAudit.objects.create(user=user, action='email_login_verified')
    clear_attempts(request, user.email, 'web_login')
    clear_attempts(request, user.email, 'web_mfa')
    from billing.catalogue import after_login
    return after_login(request)

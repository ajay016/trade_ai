"""HTML sign-in and password-confirmed authenticator enrollment."""
from django.conf import settings
from django.contrib.auth import authenticate, login
from django.core.exceptions import ValidationError, ImproperlyConfigured
from django.core.validators import validate_email
from django.utils import timezone
from django.utils.crypto import constant_time_compare
from django.views.decorators.debug import sensitive_variables
from cryptography.fernet import InvalidToken
from .admin_throttle import reserve_attempt,clear_attempts
from .models import User,RootAuthenticator
from .mfa import verify_root_code,cipher,enroll_user,requires_mfa
from django.db import transaction
import pyotp

PENDING='owner_login_challenge'
BACKEND='accounts.backends.EmailBackend'


def begin(request, email, password, *, owner_only=False):
    request.session.pop(PENDING,None)
    email=email.strip().lower()
    try:validate_email(email)
    except ValidationError:raise ValidationError('Enter a valid email address.') from None
    if len(email)>254 or len(password)>4096:
        raise ValidationError('Check your email and password.')
    if not reserve_attempt(request,email,namespace='web_login'):
        raise ValidationError('Too many sign-in attempts. Please wait 15 minutes.')
    user=authenticate(request,email=email,password=password)
    if not user and not owner_only:
        if getattr(request, "_pending_verification", False):
            raise ValidationError('Your account is waiting for email verification. Check your inbox and spam folder, or use Resend verification below. If no email arrives, contact the administrator.', code='email_verification_required')
    if not user or (owner_only and not user.is_superuser):
        raise ValidationError('Check your email and password, then try again.')
    if settings.REQUIRE_VERIFIED_EMAIL and not user.is_superuser and not user.email_verified_at:
        raise ValidationError('Verify your email before signing in.')
    return begin_authenticated(request, user, owner_only=owner_only)


def begin_authenticated(request, user, *, owner_only=False, profile_setup=False):
    """Start sign-in after the password or same-browser signup proof was checked."""
    from uuid import uuid4
    request.session.pop(PENDING, None)
    if profile_setup or requires_mfa(user):
        # Rotate before creating an unauthenticated challenge. No password or
        # authenticator secret is stored; password changes invalidate the hash.
        request.session.cycle_key()
        request.session[PENDING]=dict(user=user.pk,hash=user.get_session_auth_hash(),
            expires=timezone.now().timestamp()+300,owner_only=owner_only,profile_setup=profile_setup,
            mfa_version=device_version(user), challenge_id=uuid4().hex, email=user.email)
        return False
    login(request,user,backend=BACKEND)
    clear_attempts(request,user.email,namespace='web_login')
    return True


def device_version(user):
    version=RootAuthenticator.objects.filter(user=user).values_list('version',flat=True).first()
    return str(version) if version else ''


def pending_user(request):
    challenge=request.session.get(PENDING,{})
    if not isinstance(challenge,dict) or challenge.get('expires',0)<=timezone.now().timestamp():
        request.session.pop(PENDING,None)
        return None
    user=User.objects.filter(pk=challenge.get('user'),is_active=True).first()
    if challenge.get('profile_setup') and (not user or request.user.pk != user.pk):
        request.session.pop(PENDING, None)
        return None
    if not user or challenge.get('email',user.email) != user.email or (challenge.get('owner_only') and not user.is_superuser) or not constant_time_compare(user.get_session_auth_hash(),challenge.get('hash','')) or challenge.get('mfa_version') != device_version(user):
        request.session.pop(PENDING,None)
        return None
    return user


@sensitive_variables('secret')
def setup_secret(request):
    user=pending_user(request)
    if not user:return None
    challenge=request.session[PENDING]
    device=RootAuthenticator.objects.filter(user=user).first()
    if device:
        if not device.confirmed and challenge.get('recovery_version') == str(device.version):
            try:return cipher().decrypt(device.encrypted_secret.encode()).decode()
            except InvalidToken:
                request.session.pop(PENDING,None)
                raise ImproperlyConfigured('Recovery setup expired after a configuration change.') from None
        return None
    if not challenge.get('setup_secret'):
        challenge['setup_secret']=cipher().encrypt(pyotp.random_base32().encode()).decode()
        request.session[PENDING]=challenge
    try:return cipher().decrypt(challenge['setup_secret'].encode()).decode()
    except InvalidToken:
        request.session.pop(PENDING,None)
        raise ImproperlyConfigured('Sign-in setup expired after a configuration change.') from None


@sensitive_variables('secret','code')
def complete(request, code):
    user=pending_user(request)
    if not user:raise ValidationError('Your sign-in session expired. Please sign in again.')
    if not reserve_attempt(request,user.email,namespace='web_mfa'):
        raise ValidationError('Too many verification attempts. Please wait 15 minutes.')
    try:
        if not RootAuthenticator.objects.filter(user=user).exists():
            secret=setup_secret(request)
            if not secret or not isinstance(code,str) or len(code)!=6 or not code.isascii() or not code.isdigit() or not pyotp.TOTP(secret).verify(code,valid_window=1):
                raise ValidationError('Enter the current six-digit code from your authenticator app.')
            # Enrollment and consumption are atomic. A second session cannot
            # replace an enrolled authenticator or reuse its accepted code.
            with transaction.atomic():
                user = User.objects.select_for_update().get(pk=user.pk)
                challenge = request.session[PENDING]
                if user.email != challenge['email'] or not constant_time_compare(user.get_session_auth_hash(), challenge['hash']):
                    raise ValidationError('Your sign-in session expired. Please sign in again.')
                enroll_user(user,secret=secret)
                version=verify_root_code(user,code)
                if not version:raise ValidationError('The code changed. Please try again.')
        else:
            with transaction.atomic():
                locked=User.objects.select_for_update().get(pk=user.pk)
                challenge=request.session[PENDING]
                if locked.get_session_auth_hash() != challenge['hash']:
                    raise ValidationError('Your sign-in session expired. Please sign in again.')
                version=verify_root_code(locked,code,expected_version=challenge['mfa_version'])
    except ImproperlyConfigured:
        raise ValidationError('Verification is temporarily unavailable. Please contact the administrator.') from None
    if not version:raise ValidationError('Enter a valid authenticator code.')
    profile_setup = request.session[PENDING].get('profile_setup')
    owner_only=request.session[PENDING]['owner_only']
    request.session.pop(PENDING,None)
    login(request,user,backend=BACKEND)
    request.session.pop('customer_email_mfa', None)
    request.session['root_mfa_version']=version
    clear_attempts(request,user.email,namespace='web_login')
    clear_attempts(request,user.email,namespace='web_mfa')
    from billing.catalogue import after_login
    if profile_setup:
        request.session.cycle_key()
        return '/profile/security/'
    return after_login(request, owner_only)

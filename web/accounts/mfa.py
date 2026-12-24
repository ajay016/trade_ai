import hmac
import uuid
from datetime import timedelta
from cryptography.fernet import Fernet, InvalidToken
import pyotp
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured, ValidationError
from django.db import transaction
from django.utils import timezone
from .models import RootAuthenticator, AuthenticationAudit, User


def cipher():
    try:
        return Fernet(settings.MFA_ENCRYPTION_KEY.encode())
    except (ValueError, TypeError, AttributeError):
        raise ImproperlyConfigured("Product MFA encryption key is not configured") from None


@transaction.atomic
def enroll_root(user, *, reset=False, reason=""):
    if not user.is_superuser:
        raise ValidationError("Only an active root user can enroll")
    return enroll_user(user,reset=reset,reason=reason)


@transaction.atomic
def enroll_user(user, *, reset=False, reason="", secret=None):
    user = User.objects.select_for_update().get(pk=user.pk)
    if not user.is_active:
        raise ValidationError("Only an active user can enroll")
    device = RootAuthenticator.objects.select_for_update().filter(user=user).first()
    if device and not reset:
        raise ValidationError("Authenticator already provisioned; explicit audited reset required")
    if reset and not reason.strip():
        raise ValidationError("Reset requires an operator reason")
    secret = secret or pyotp.random_base32()
    RootAuthenticator.objects.update_or_create(user=user, defaults={"encrypted_secret":cipher().encrypt(secret.encode()).decode(),
        "version":uuid.uuid4(), "confirmed":False, "last_step":-1, "failures":0, "locked_until":None})
    AuthenticationAudit.objects.create(user=user, action="mfa_reset" if reset else "mfa_enrolled", reason=reason[:300])
    return secret


@transaction.atomic
def verify_root_code(user, code, *, at=None, expected_version=None):
    now = at or timezone.now()
    device = RootAuthenticator.objects.select_for_update().filter(user=user).first()
    if not device or not user.is_active:
        return None
    if expected_version is not None and str(device.version) != str(expected_version):
        return None
    if device.locked_until and device.locked_until > now:
        return None
    if device.locked_until:
        device.failures, device.locked_until = 0, None
    try:
        secret = cipher().decrypt(device.encrypted_secret.encode()).decode()
    except InvalidToken:
        raise ImproperlyConfigured("MFA secret cannot be decrypted with the configured key") from None
    step = int(now.timestamp()) // 30
    accepted = None
    if isinstance(code, str) and len(code) == 6 and code.isascii() and code.isdigit():
        totp = pyotp.TOTP(secret)
        for candidate in (step-1, step, step+1):
            if candidate > device.last_step and hmac.compare_digest(totp.at(candidate*30), code):
                accepted = candidate
                break
    if accepted is None:
        device.failures += 1
        if device.failures >= 5:
            device.locked_until = now + timedelta(minutes=15)
        device.save(update_fields=["failures", "locked_until"])
        AuthenticationAudit.objects.create(user=user, action="mfa_rejected")
        return None
    # Persist the accepted time step under a row lock, preventing concurrent replay.
    was_unconfirmed = not device.confirmed
    device.last_step, device.confirmed, device.failures, device.locked_until = accepted, True, 0, None
    device.save(update_fields=["last_step", "confirmed", "failures", "locked_until"])
    AuthenticationAudit.objects.create(user=user, action="mfa_verified")
    if was_unconfirmed:
        from .models import MfaRecoveryCode
        if MfaRecoveryCode.objects.filter(user=user,device_version=device.version).exists():
            # Apply on every verification entry point, including the JSON login
            # API, not only the replacement-enrollment HTML form.
            from .recovery import finish
            finish(user,str(device.version))
    return str(device.version)


def team_login(user):
    team = getattr(user, "_team_login", None)
    return hasattr(user, "team_membership") if team is None else team


def requires_mfa(user):
    """Only verified, ordinary customers without an existing factor may skip setup."""
    if team_login(user):
        return True
    if user.is_superuser or user.is_staff or not user.email_verified_at:
        return settings.REQUIRE_ROOT_MFA
    # Include unconfirmed recovery devices. Preserve existing email-code users
    # even if they never paired an authenticator app.
    if hasattr(user, "_has_authenticator"):
        return user._has_authenticator or user._used_email_codes
    return (RootAuthenticator.objects.filter(user=user).exists()
            or AuthenticationAudit.objects.filter(user=user, action="email_login_verified").exists())


def mfa_session_valid(request):
    if not requires_mfa(request.user):
        return True
    email_proof = request.session.get('customer_email_mfa')
    if email_proof and not team_login(request.user) and request.user.is_authenticated and not request.user.is_superuser and not request.user.is_staff and request.user.email_verified_at:
        from .web_login import device_version
        if email_proof == [str(request.user.public_id), request.user.email, device_version(request.user)]:
            return True
    try:
        version = uuid.UUID(str(request.session.get("root_mfa_version", "")))
    except ValueError:
        return False
    return RootAuthenticator.objects.filter(user=request.user, confirmed=True, version=version).exists()

"""User-bound, single-use recovery; never a password-only MFA reset."""
import hashlib
import secrets
import uuid
import smtplib
import pyotp
from django.conf import settings
from django.core.exceptions import ValidationError, ImproperlyConfigured
from django.core.mail import send_mail
from django.db import transaction
from django.utils import timezone
from django.views.decorators.debug import sensitive_variables
from .models import User, RootAuthenticator, MfaRecoveryCode, AuthenticationAudit
from .mfa import cipher, verify_root_code


def notify(user_id, event):
    user = User.objects.get(pk=user_id)
    if not settings.IDENTITY_EMAIL_ENABLED:
        AuthenticationAudit.objects.create(user=user, action='mfa_notice_disabled')
        return
    try:
        from .identity import mail_ready
        mail_ready()
        sent = send_mail('SignalDesk security change',
            f'{event}\nIf this was not you, contact the administrator immediately. No credentials are included in this email.',
            settings.DEFAULT_FROM_EMAIL, [user.email], fail_silently=False)
        if sent != 1:
            raise OSError('Email not accepted')
    except (OSError, smtplib.SMTPException, ImproperlyConfigured):
        AuthenticationAudit.objects.create(user=user, action='mfa_notice_failed')


def digest(user, code):
    normalized = code.replace('-', '').replace(' ', '').lower()
    return hashlib.sha256(f'{user.public_id}:{normalized}'.encode()).hexdigest()


@sensitive_variables('password', 'otp', 'codes')
def generate_codes(user, password, otp, expected_version):
    # User -> authenticator is the shared lock order for generation and recovery.
    # A rejected TOTP must commit its failure counter before raising an error.
    codes = None
    with transaction.atomic():
        user = User.objects.select_for_update().get(pk=user.pk)
        device = RootAuthenticator.objects.select_for_update().filter(user=user, confirmed=True).first()
        if user.is_active and device and str(device.version) == str(expected_version) and user.check_password(password):
            if verify_root_code(user, otp, expected_version=expected_version):
                codes = ['-'.join(raw[i:i+8] for i in range(0, 32, 8)) for raw in (secrets.token_hex(16) for _ in range(10))]
                MfaRecoveryCode.objects.filter(user=user).delete()
                MfaRecoveryCode.objects.bulk_create([MfaRecoveryCode(user=user, device_version=device.version, digest=digest(user, code)) for code in codes])
                AuthenticationAudit.objects.create(user=user, action='mfa_codes_replaced')
                transaction.on_commit(lambda: notify(user.pk, 'Your MFA backup codes were replaced.'))
    if codes is None:
        raise ValidationError('Check your password and enter a fresh authenticator code. A code already used to sign in cannot be reused.')
    return codes


@sensitive_variables('code', 'secret')
@transaction.atomic
def recover(user, code, expected_version, password_hash):
    user = User.objects.select_for_update().get(pk=user.pk)
    device = RootAuthenticator.objects.select_for_update().filter(user=user).first()
    if not user.is_active or not device or str(device.version) != str(expected_version) or user.get_session_auth_hash() != password_hash:
        raise ValidationError('Your sign-in session expired. Please sign in again.')
    saved = MfaRecoveryCode.objects.select_for_update().filter(user=user,
        device_version=device.version, used_at__isnull=True, digest=digest(user, code)).first()
    if not saved:
        raise ValidationError('That backup code is invalid or already used.')
    saved.used_at = timezone.now()
    saved.save(update_fields=['used_at'])
    device.version = uuid.uuid4()
    device.encrypted_secret = cipher().encrypt(pyotp.random_base32().encode()).decode()
    device.confirmed, device.last_step, device.failures, device.locked_until = False, -1, 0, None
    device.save()
    # Keep unused codes available if the browser closes during re-enrollment.
    # Successful verification invalidates the remaining old batch.
    MfaRecoveryCode.objects.filter(user=user, used_at__isnull=True).update(device_version=device.version)
    AuthenticationAudit.objects.create(user=user, action='mfa_recovery_started')
    transaction.on_commit(lambda: notify(user.pk, 'MFA recovery started. Existing panel sessions were revoked.'))
    return str(device.version)


def finish(user, version):
    MfaRecoveryCode.objects.filter(user=user, device_version=version, used_at__isnull=True).update(used_at=timezone.now())
    AuthenticationAudit.objects.create(user=user, action='mfa_recovery_completed')
    transaction.on_commit(lambda: notify(user.pk, 'Your replacement authenticator was verified. Generate new backup codes in Profile → Security.'))

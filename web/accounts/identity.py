"""Customer identity flows; email delivery is explicitly disabled until configured."""
import json
import uuid
import smtplib
from urllib.parse import urlsplit, urlencode
from django.conf import settings
from django.contrib.auth.password_validation import validate_password
from django.contrib.auth.tokens import PasswordResetTokenGenerator, default_token_generator
from django.core.exceptions import ValidationError, ImproperlyConfigured
from django.core.mail import send_mail
from django.core.validators import validate_email
from django.db import transaction, IntegrityError
from django.http import JsonResponse
from django.utils import timezone
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode, urlsafe_base64_decode
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST
from .models import User, AuthenticationAudit
from .admin_throttle import reserve_attempt


class VerificationToken(PasswordResetTokenGenerator):
    key_salt = "product.customer-email-verification"

    def _make_hash_value(self, user, timestamp):
        return f"{user.pk}|{user.password}|{user.email}|{user.email_verified_at}|{user.signup_pending}|{user.is_active}|{timestamp}"


verification_token = VerificationToken()
GENERIC = {"status":"If this email is eligible, a verification or recovery email has been requested. Check your inbox and spam folder. If it does not arrive, use Resend verification or contact the administrator."}


def mail_ready():
    parsed = urlsplit(settings.PUBLIC_WEB_URL)
    if not settings.IDENTITY_EMAIL_ENABLED or not parsed.netloc or parsed.username or parsed.password or parsed.query or parsed.fragment or parsed.path not in ("", "/"):
        raise ImproperlyConfigured("Identity email delivery is not configured")
    if parsed.scheme != "https" and not (settings.DEBUG and parsed.scheme == "http" and parsed.hostname in ("127.0.0.1", "localhost")):
        raise ImproperlyConfigured("Identity links require HTTPS outside local development")
    if not settings.DEBUG and (not settings.EMAIL_HOST or not settings.EMAIL_USE_TLS or settings.DEFAULT_FROM_EMAIL.endswith(".invalid")):
        raise ImproperlyConfigured("Production identity email requires an explicit TLS mail service")


def send_identity(user, purpose):
    mail_ready()
    generator = verification_token if purpose == "verify" else default_token_generator
    query = urlencode({"uid":urlsafe_base64_encode(force_bytes(user.public_id)), "token":generator.make_token(user)})
    route = "verify-email" if purpose == "verify" else "reset-password"
    link = settings.PUBLIC_WEB_URL.rstrip("/")+"/"+route+"?"+query
    subject = "Verify your SignalDesk email" if purpose == "verify" else "Reset your SignalDesk password"
    text = f"{subject}\n\n{link}\n\nThis link expires in 30 minutes. If you did not request this, ignore it. Never share the link."
    try:
        if send_mail(subject, text, settings.DEFAULT_FROM_EMAIL, [user.email], fail_silently=False) != 1:
            raise OSError("Email was not accepted")
    except (OSError, smtplib.SMTPException):
        # Preserve the same public response for known/unknown addresses even when
        # SMTP fails; the private audit records delivery failure without tokens.
        AuthenticationAudit.objects.create(user=user,action="identity_delivery_failed",reason=purpose)
        return False
    # SMTP acceptance is evidence of a send, not proof of inbox delivery.
    AuthenticationAudit.objects.create(user=user,action="identity_email_sent",reason=purpose)
    return True


def payload(request, fields):
    body = json.loads(request.body)
    if not isinstance(body, dict) or set(body)-fields or any(not isinstance(v,str) or len(v)>4096 for v in body.values()):
        raise ValueError
    return body


def email_address(body):
    email = body["email"].strip().lower()
    validate_email(email)
    if len(email)>254:
        raise ValueError
    return email


def lookup(uid):
    try:
        return User.objects.filter(public_id=urlsafe_base64_decode(uid).decode()).first()
    except (ValueError, UnicodeDecodeError, ValidationError):
        return None


@require_POST
@never_cache
def register(request):
    try:
        mail_ready()
        body=payload(request,{"username","email","password","billing_selection"})
        email=email_address(body)
        username=body.get("username",'user_'+uuid.uuid4().hex).strip()
        User._meta.get_field("username").clean(username,None)
        candidate=User(username=username,email=email)
        validate_password(body["password"],candidate)
        if not reserve_attempt(request,email,"identity"):
            return JsonResponse({"error":"identity_rate_limited","detail":"Too many identity requests. Wait 15 minutes."},status=429)
        with transaction.atomic():
            user=User.objects.create_user(username,email,body["password"],is_active=False,signup_pending=True)
            from billing.commercial import reserve_signup
            reserve_signup(user,body.get('billing_selection',''))
            AuthenticationAudit.objects.create(user=user,action="signup_requested")
        send_identity(user,"verify")
    except IntegrityError:
        # Do not reveal whether an address/username is already registered or change
        # an existing pending user's password. They can explicitly resend a link.
        return JsonResponse(GENERIC,status=202)
    except ImproperlyConfigured:
        return JsonResponse({"error":"identity_delivery_unavailable","detail":"Email delivery is not configured yet. Contact the owner."},status=503)
    except (OSError,smtplib.SMTPException):
        return JsonResponse({"error":"identity_delivery_failed","detail":"Email could not be delivered. Try resending later."},status=503)
    except (ValueError,KeyError,TypeError,ValidationError) as exc:
        detail="; ".join(exc.messages) if isinstance(exc,ValidationError) else "Check the registration fields"
        return JsonResponse({"error":"invalid_registration","detail":detail},status=400)
    return JsonResponse(GENERIC,status=202)


@require_POST
@never_cache
def request_link(request, purpose):
    try:
        mail_ready()
        body=payload(request,{"email"});email=email_address(body)
        if not reserve_attempt(request,email,"identity"):
            return JsonResponse({"error":"identity_rate_limited","detail":"Too many identity requests. Wait 15 minutes."},status=429)
        user=User.objects.filter(email__iexact=email).first()
        if user and (user.is_active or user.signup_pending) and user.has_usable_password():
            if purpose=="reset" or not user.email_verified_at:
                send_identity(user,purpose)
    except ImproperlyConfigured:
        return JsonResponse({"error":"identity_delivery_unavailable","detail":"Email delivery is not configured yet. Contact the owner."},status=503)
    except (OSError,smtplib.SMTPException):
        return JsonResponse({"error":"identity_delivery_failed","detail":"Email could not be delivered. Try again later."},status=503)
    except (ValueError,KeyError,TypeError,ValidationError):
        return JsonResponse({"error":"invalid_request","detail":"Enter a valid email address"},status=400)
    return JsonResponse(GENERIC,status=202)


@require_POST
@never_cache
def confirm_link(request, purpose):
    try:
        body=payload(request,{"uid","token","password"})
        if not reserve_attempt(request,body["uid"],"identity-confirm"):
            return JsonResponse({"error":"identity_rate_limited","detail":"Too many attempts. Wait 15 minutes."},status=429)
        user=lookup(body["uid"])
        if user is None:
            raise ValueError
        with transaction.atomic():
            user=User.objects.select_for_update().get(pk=user.pk)
            generator=verification_token if purpose=="verify" else default_token_generator
            if not (user.is_active or user.signup_pending) or not generator.check_token(user,body["token"]):
                raise ValueError
            if purpose=="verify":
                # Knowing the verification link alone must not activate an account
                # someone else pre-registered with their own password.
                if not user.check_password(body["password"]) or user.email_verified_at:
                    raise ValueError
            else:
                validate_password(body["password"],user)
                user.set_password(body["password"])
            user.email_verified_at=timezone.now()
            if user.signup_pending:
                user.is_active=True
                user.signup_pending=False
            user.save()
            if purpose=='verify':
                from billing.commercial import fulfill_signup
                fulfill_signup(user)
            AuthenticationAudit.objects.create(user=user,action="email_verified" if purpose=="verify" else "password_reset")
    except (ValueError,KeyError,TypeError,ValidationError):
        return JsonResponse({"error":"invalid_identity_link","detail":"The link or password is invalid, expired or already used. Request a new link if needed."},status=400)
    # Verification may fulfill an explicitly selected trial; it never starts a
    # session or worker, and never confirms paid access. Reset grants no trial.
    return JsonResponse({"status":"Email verified. Sign in with your password." if purpose=="verify" else "Password updated. Sign in again; owners still need their authenticator."})

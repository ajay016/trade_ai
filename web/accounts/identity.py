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
from django.urls import reverse
from django.template.loader import render_to_string
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST
from .models import User, Country, AuthenticationAudit
from .admin_throttle import reserve_attempt
from .identity_delivery import queue_if_ready


class VerificationToken(PasswordResetTokenGenerator):
    key_salt = "product.customer-email-verification"

    def _make_hash_value(self, user, timestamp):
        return f"{user.pk}|{user.password}|{user.email}|{user.email_verified_at}|{user.signup_pending}|{user.is_active}|{timestamp}"


verification_token = VerificationToken()
GENERIC = {"status":"If this email is eligible, a verification or recovery email has been requested. Check your inbox and spam folder. If it does not arrive, use Resend verification or contact the administrator."}


def mail_ready():
    origin = settings.IDENTITY_PUBLIC_URL or settings.PUBLIC_WEB_URL
    parsed = urlsplit(origin)
    if not settings.IDENTITY_EMAIL_ENABLED or not parsed.netloc or parsed.username or parsed.password or parsed.query or parsed.fragment or parsed.path not in ("", "/"):
        raise ImproperlyConfigured("Identity email delivery is not configured")
    if parsed.scheme != "https" and not (settings.DEBUG and parsed.scheme == "http" and parsed.hostname in ("127.0.0.1", "localhost")):
        raise ImproperlyConfigured("Identity links require HTTPS outside local development")
    smtp = settings.MAILERS["default"].get("OPTIONS", {})
    if not settings.DEBUG and (not smtp.get("host") or not smtp.get("use_tls") or settings.DEFAULT_FROM_EMAIL.endswith(".invalid")):
        raise ImproperlyConfigured("Production identity email requires an explicit TLS mail service")
    return origin.rstrip('/')


def send_identity(user, purpose):
    origin = mail_ready()
    generator = verification_token if purpose == "verify" else default_token_generator
    query = urlencode({"uid":urlsafe_base64_encode(force_bytes(user.public_id)), "token":generator.make_token(user)})
    route = "verify-email" if purpose == "verify" else "reset-password"
    link = origin + reverse(route) + "?" + query
    subject = "Verify your TradeHum email" if purpose == "verify" else "Reset your TradeHum password"
    minutes = settings.PASSWORD_RESET_TIMEOUT // 60
    text = f"{subject}\n\n{link}\n\nThis link expires in {minutes} minutes. If you did not request this, ignore it. Never share the link."
    next_steps = ""
    if purpose == "verify" and user.signup_pending:
        next_steps = ("After verification, visit Packages to choose a subscription or request a free trial. "
                      "Signing up alone doesn’t reserve space for MT5 accounts. If we don’t have enough "
                      "space for your paid package, we’ll email you when we’ve reserved it for you "
                      "and you can add your MT5 accounts. "
                      "Free trials start only after approval.")
        text += f"\n\nWhat happens next?\n{next_steps}"
    try:
        html = render_to_string('accounts/identity_email.html', {
            'subject':subject, 'link':link, 'verify':purpose == 'verify', 'name':user.first_name,
            'minutes':minutes, 'next_steps':next_steps})
        if send_mail(subject, text, settings.DEFAULT_FROM_EMAIL, [user.email], html_message=html) != 1:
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
def register(request, *, web_signup=False):
    try:
        mail_ready()
        body=payload(request,{"username","email","password","confirm_password","first_name","last_name","country"})
        if "confirm_password" in body and body["confirm_password"] != body["password"]:
            raise ValidationError("Your passwords don’t match.")
        email=email_address(body)
        username=body.get("username",'user_'+uuid.uuid4().hex).strip()
        User._meta.get_field("username").clean(username,None)
        first_name = body.get("first_name", "").strip()
        last_name = body.get("last_name", "").strip()
        if not first_name or len(first_name) > 150 or len(last_name) > 150:
            raise ValidationError("Enter your first name and keep each name within 150 characters.")
        country = Country.objects.filter(pk=body.get("country", "").strip().upper()).first()
        if country is None:
            raise ValidationError("Choose a country from the list.")
        candidate=User(username=username,email=email,first_name=first_name,last_name=last_name)
        validate_password(body["password"],candidate)
        if not reserve_attempt(request,email,"identity"):
            return JsonResponse({"error":"identity_rate_limited","detail":"Too many identity requests. Wait 15 minutes."},status=429)
        with transaction.atomic():
            user=User.objects.create_user(username,email,body["password"],is_active=False,signup_pending=True,
                                          first_name=first_name,last_name=last_name,country=country)
            AuthenticationAudit.objects.create(user=user,action="signup_requested")
            from marketing.tracking import record_signup
            record_signup(request, user)
            from operations.capacity import check_signup
            check_signup(user)
            queued = queue_if_ready(user, "verify")
        if web_signup:
            # A verified mailbox alone must never endorse a password chosen by somebody else.
            request.session.cycle_key()
            request.session['signup_proof'] = [str(user.public_id), user.get_session_auth_hash()]
        sent = queued or send_identity(user, "verify")
        if web_signup and not sent:
            request.session['signup_mail_failed'] = True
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
                sent = queue_if_ready(user, purpose) or send_identity(user, purpose)
                if (not sent and purpose == 'verify' and
                        request.session.get('signup_proof') == [str(user.public_id), user.get_session_auth_hash()]):
                    request.session['signup_mail_failed'] = True
    except ImproperlyConfigured:
        return JsonResponse({"error":"identity_delivery_unavailable","detail":"Email delivery is not configured yet. Contact the owner."},status=503)
    except (OSError,smtplib.SMTPException):
        return JsonResponse({"error":"identity_delivery_failed","detail":"Email could not be delivered. Try again later."},status=503)
    except (ValueError,KeyError,TypeError,ValidationError):
        return JsonResponse({"error":"invalid_request","detail":"Enter a valid email address"},status=400)
    return JsonResponse(GENERIC,status=202)


@require_POST
@never_cache
def confirm_link(request, purpose, *, web_flow=False):
    try:
        allowed = {"uid","token","password"}
        if purpose == 'reset':
            allowed.add('confirm_password')
        body=payload(request,allowed)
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
                same_signup = web_flow and request.session.get('signup_proof') == [str(user.public_id), user.get_session_auth_hash()]
                if user.email_verified_at or (not same_signup and not user.check_password(body.get("password", ""))):
                    raise ValueError
            else:
                if 'confirm_password' in body and body['confirm_password'] != body['password']:
                    return JsonResponse({'error':'invalid_password','detail':'Your passwords don’t match.'},status=400)
                try:
                    validate_password(body["password"],user)
                except ValidationError as exc:
                    return JsonResponse({'error':'invalid_password','detail':' '.join(exc.messages)},status=400)
                user.set_password(body["password"])
            user.email_verified_at=timezone.now()
            if user.signup_pending:
                user.is_active=True
                user.signup_pending=False
            user.save()
            AuthenticationAudit.objects.create(user=user,action="email_verified" if purpose=="verify" else "password_reset")
            if purpose == 'verify' and web_flow:
                from .web_login import begin_authenticated
                from billing.catalogue import after_login
                request.session.pop('signup_proof', None)
                ready = begin_authenticated(request, user)
                return JsonResponse({'next':after_login(request) if ready else '/login/verify/'})
    except (ValueError,KeyError,TypeError,ValidationError):
        return JsonResponse({"error":"invalid_identity_link","detail":"The link or password is invalid, expired or already used. Request a new link if needed."},status=400)
    return JsonResponse({"status":"Email verified. Sign in with your password." if purpose=="verify" else "Password updated. Sign in again; owners still need their authenticator."})

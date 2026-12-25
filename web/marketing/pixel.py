"""Browser-only Meta measurement. No callbacks or changes to identity or billing."""
from datetime import datetime, timedelta, timezone as utc
import logging
import re

from django.conf import settings
from django.db import DatabaseError
from django.db.models import F
from django.http import HttpResponse, JsonResponse
from django.shortcuts import redirect, render
from django.utils import timezone
from django.utils.crypto import constant_time_compare, salted_hmac
from django.views.decorators.cache import never_cache
from django.views.decorators.clickjacking import xframe_options_sameorigin
from django.views.decorators.http import require_GET, require_http_methods

from billing.models import CryptoCheckout
from .models import Signup
from .tracking import opted_out

log = logging.getLogger(__name__)
COOKIE = "th_ad_choice"
LIFETIME = 90 * 86400
PUBLIC = {"register", "home", "public-pricing"}


def configured():
    return bool(re.fullmatch(r"[1-9][0-9]{5,19}", settings.META_PIXEL_ID))


def choice(request):
    if opted_out(request):
        return "blocked", None
    value = request.get_signed_cookie(COOKIE, default="", max_age=LIFETIME)
    if value == "decline":
        return "declined", None
    if value.isdecimal() and len(value) <= 16:
        return "allowed", datetime.fromtimestamp(int(value) / 1_000_000, utc.utc)
    return "unset", None


def preferences(request):
    if not configured():
        return {}
    state, _ = choice(request)
    view = getattr(request.resolver_match, "view_name", "")
    public = view in PUBLIC and not request.user.is_authenticated
    billing = request.user.is_authenticated and not request.user.is_staff and not request.user.is_superuser and (
        view in {"customer-offers", "invoice-result", "billing-invoice"} or request.path_info == "/billing/"
    )
    return {
        "ad_choice": state,
        "ad_landing": public and view != "register",
        "ad_prompt": public and state == "unset" and (view == "register" or "fbclid" in request.GET),
        "ad_measure": state == "allowed" and (public or billing) and request.method == "GET",
        "ad_wait": (state == "allowed" and view == "identity-inbox" and request.method == "GET"
                    and bool(waiting_proof(request))),
    }


@never_cache
@require_http_methods(["GET", "POST"])
def choices(request):
    if request.method == "GET":
        return render(request, "marketing/privacy.html")
    decision = request.POST.get("choice")
    if decision not in ("allow", "decline") or not configured() or opted_out(request):
        return HttpResponse(status=400)
    response = (JsonResponse({"allowed": decision == "allow"})
                if request.headers.get("X-Requested-With") == "XMLHttpRequest" else redirect("ad-privacy"))
    value = "decline"
    if decision == "allow":
        prior = choice(request)[1]
        value = str(int((prior or timezone.now()).timestamp() * 1_000_000))
    else:
        for key in ("_fbp", "_fbc"):
            response.delete_cookie(key, samesite="Lax")
            if request.get_host().split(":")[0] in ("tradehum.com", "www.tradehum.com"):
                response.delete_cookie(key, domain=".tradehum.com", samesite="Lax")
    response.set_signed_cookie(COOKIE, value, max_age=LIFETIME, secure=settings.SESSION_COOKIE_SECURE,
                               httponly=True, samesite="Lax")
    return response


def event(name, key, **data):
    # Same id for retries across tabs, with no raw customer or invoice identifier.
    opaque = salted_hmac("marketing.meta." + name, str(key), algorithm="sha256").hexdigest()
    return {"name": name, "id": opaque, "data": data}


def eligible_signups():
    return Signup.objects.filter(user__is_active=True, user__signup_pending=False, user__is_staff=False,
                                 user__is_superuser=False, user__email_verified_at__isnull=False,
                                 user__team_membership__isnull=True, user__sandbox_memberships__isnull=True)


def waiting_proof(request):
    inbox = request.session.get("identity_inbox") or {}
    if request.user.is_authenticated or inbox.get("reset") or not inbox.get("email"):
        return None
    return request.session.get("signup_proof")


def registration(user, consent):
    if (user.date_joined >= consent and user.email_verified_at
            and user.email_verified_at >= max(consent, timezone.now() - timedelta(days=7))):
        return [event("CompleteRegistration", user.public_id)]
    return []


def waiting_registration(request, consent):
    # Email apps can complete verification in a different browser. Only the
    # original signup session can check its own result. Never sign it in or
    # expose a receipt, a verification token or an account identifier here.
    proof = waiting_proof(request)
    if not proof:
        return []
    signup = eligible_signups().select_related("user").only(
        "user__public_id", "user__password", "user__date_joined", "user__email_verified_at").filter(
        user__public_id=proof[0], user__email__iexact=request.session["identity_inbox"]["email"],
        user__date_joined__gte=consent).first()
    if not signup or not constant_time_compare(proof[1], signup.user.get_session_auth_hash()):
        return []
    return registration(signup.user, consent)


def conversions(user, consent):
    if not eligible_signups().filter(user=user).exists():
        return []
    # Allow for a delayed provider callback or a return to billing after closing checkout.
    since = max(consent, timezone.now() - timedelta(days=7))
    events = registration(user, consent)
    receipts = CryptoCheckout.objects.filter(
        invoice__subscription__owner=user, invoice__kind__in=("monthly", "joining", "package_change"),
        invoice__paid_at__gte=since, invoice__review_required=False, invoice__adjustments__isnull=True,
        invoice__currency="USD", invoice__amount__gt=0, created_at__gte=consent,
        environment="production", provider="nowpayments", state="paid", currency="USD", amount__gt=0,
        tester_grant__isnull=True, payments__credited=True, payments__provider_status="finished",
        payments__environment="production", payments__provider="nowpayments", payments__amount=F("amount"),
    ).select_related("invoice").distinct()
    for receipt in receipts:
        if receipt.invoice.payment_reference == f"crypto:{receipt.pk}":
            events.append(event("Purchase", receipt.invoice_id, currency="USD", value=str(receipt.amount)))
    return events


@never_cache
@xframe_options_sameorigin
@require_GET
def measurement(request, registration_only=False):
    # This empty document is the only page loading the vendor library. Never pass
    # identity links, payment URLs, page contents or arbitrary query strings to it.
    consent = choice(request)[1]
    if (not configured() or not consent or request.headers.get("Sec-Fetch-Site", "same-origin") != "same-origin"
            or request.headers.get("Sec-Fetch-Dest", "iframe") != "iframe"):
        return HttpResponse(status=204)
    if request.META.get("QUERY_STRING") and (
            registration_only or request.user.is_authenticated
            or not re.fullmatch(r"fbclid=[A-Za-z0-9_-]{8,512}", request.META["QUERY_STRING"])):
        return HttpResponse(status=204)
    try:
        if registration_only:
            events = waiting_registration(request, consent)
        elif request.user.is_authenticated:
            events = conversions(request.user, consent)
        else:
            events = [{"name": "PageView"}]
    except DatabaseError:
        log.warning("Ad measurement unavailable")
        return HttpResponse(status=204)
    if not events:
        return HttpResponse(status=204)
    response = render(request, "marketing/measurement.html", {"dataset": settings.META_PIXEL_ID, "events": events})
    response["Referrer-Policy"] = "no-referrer"
    response["Content-Security-Policy"] = (
        "default-src 'none'; frame-ancestors 'self'; base-uri 'none'; form-action 'none'; "
        "script-src 'self' https://connect.facebook.net; "
        "img-src https://www.facebook.com; connect-src https://www.facebook.com https://connect.facebook.net"
    )
    return response

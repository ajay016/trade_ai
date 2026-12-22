"""Keep scoped team operations and personal customer routes separate."""
from django.contrib.auth import logout
from django.core.exceptions import PermissionDenied
from django.http import HttpResponseForbidden, JsonResponse
from django.shortcuts import redirect
from django.utils.cache import add_never_cache_headers

from accounts.views import session_denial
from .models import Membership
from .services import primary


def bind_session(sender, user, request, **kwargs):
    if request is None or user.is_superuser:
        return
    member = Membership.objects.filter(user=user).first()
    if member and member.accepted_at and not member.suspended_at:
        request.session["team_generation"] = str(member.generation)
        member.events.create(actor=user, action="Signed in")


def valid(member, request):
    return bool(member.accepted_at and not member.suspended_at and member.user.is_active
                and not member.user.is_superuser and not member.user.is_staff
                and primary(member.owner)
                and request.session.get("team_generation") == str(member.generation)
                and not request.session.get("customer_email_mfa") and not session_denial(request))


def authorize(request, feature, write=False):
    from .policy import FEATURES
    qs = Membership.objects.select_related("owner", "user")
    if write:
        # Check again under the same lock used for demotion and suspension.
        qs = qs.select_for_update(of=("self",))
    m = qs.filter(user=request.user).first()
    rule = FEATURES.get(feature)
    if (not rule or not m or not valid(m, request)
            or m.level(feature) not in ("read", "write")
            or (write and (m.level(feature) != "write" or not rule.actions))):
        raise PermissionDenied
    return m


def personal_route(match):
    # Only the existing customer views, always under the signed-in customer ID.
    # In particular /users/<id>/accounts/ and owner billing operations stay closed.
    if match.view_name in {
        "account-register", "registration-status", "account-connection", "account-partner-recheck",
        "account-removal-status", "account-activities", "account-activity", "account-automation",
        "account-removal", "account-lots", "account-signals", "customer-offers", "billing-invoice",
        "invoice-checkout", "invoice-result", "invoice-progress", "help-guide", "help-library",
        "website-exness-partner", "website-about", "choose-free-account",
    }:
        return True
    if match.view_name == "workspace-options":
        return match.kwargs.get("kind") in {"accounts", "brokers", "broker-servers", "packages", "invoices"}
    return match.route in {
        "accounts/", "accounts/<uuid:account_id>/", "trades/", "billing/", "subscribe/",
        "billing/invoices/<uuid:invoice_id>/payment/", "billing/days/<int:day_id>/",
    }


class TeamBoundary:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        if hasattr(request, "team"):
            add_never_cache_headers(response)
        return response

    def process_view(self, request, view, args, kwargs):
        if not request.user.is_authenticated or getattr(request.user, "_team_login", None) is False:
            return
        member = Membership.objects.select_related("user", "owner").filter(user=request.user).first()
        if not member:
            return
        if member.suspended_at and member.accepted_at:
            if request.session.get("team_generation"):
                logout(request)
                return redirect("/login/")
            return
        request.team = member
        if request.path in ("/logout/", "/api/v1/logout/"):
            return
        if not valid(member, request):
            logout(request)
            return redirect("/login/")
        match = request.resolver_match
        if match.view_name in ("team:home", "team:feature", "team:command", "team:version",
                               "profile-security", "marketing:overview", "marketing:detail"):
            return
        if request.user.email_verified_at and personal_route(match):
            return
        if request.method in ("GET", "HEAD"):
            if request.path in ("/overview/", "/login/", "/profile/"):
                return redirect("team:home")
            if request.path in ("/", "/privacy/", "/terms/", "/refunds/"):
                return
        if request.path.startswith("/api/"):
            return JsonResponse({"error": "team_access_denied"}, status=403)
        return HttpResponseForbidden("This page is outside your team permissions.")

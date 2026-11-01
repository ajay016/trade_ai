"""Server-rendered product pages; existing services remain authoritative."""
import copy
import json
from django.contrib import messages
from django.http import HttpResponse
from django.shortcuts import render, redirect
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods
from accounts import views as accounts
from accounts import identity
from billing.models import PackageVersion


def invoke(request, view, payload=None, **kwargs):
    # Reuse the existing guarded application boundary without making HTTP calls
    # or trusting a user-supplied endpoint. The outer form retains CSRF checks.
    internal = copy.copy(request)
    if payload is not None:
        internal._body = json.dumps(payload).encode()
        internal.method = "POST"
    else:
        internal.method = "GET"
    return view(internal, **kwargs)


@require_http_methods(["GET"])
def home(request):
    return render(request, "portal/home.html", {"packages": PackageVersion.objects.filter(active=True).order_by('name','version')[:100]})


AUTH = {
    "login": (accounts.sign_in, ["username", "password", "otp"], "Sign in"),
    "register": (identity.register, ["username", "email", "password"], "Create an account"),
    "forgot-password": (lambda r: identity.request_link(r, purpose="reset"), ["email"], "Reset your password"),
    "resend-verification": (lambda r: identity.request_link(r, purpose="verify"), ["email"], "Resend verification"),
    "verify-email": (lambda r: identity.confirm_link(r, purpose="verify"), ["uid", "token", "password"], "Verify your email"),
    "reset-password": (lambda r: identity.confirm_link(r, purpose="reset"), ["uid", "token", "password"], "Choose a new password"),
}


@never_cache
@require_http_methods(["GET", "POST"])
def auth_page(request, page="login"):
    view, fields, title = AUTH[page]
    error = None
    if request.method == "POST":
        result = invoke(request, view, {k: request.POST.get(k, "") for k in fields})
        data = json.loads(result.content)
        if result.status_code < 400:
            if page == "login":
                return redirect("/overview/")
            messages.success(request, data.get("detail") or "Request accepted. Check your email when delivery is configured, or sign in after verification.")
            return redirect("/login/")
        error = data.get("detail") or data.get("error", "Request failed").replace("_", " ")
    controls = []
    for field in fields:
        controls.append({"name": field, "label": "Authenticator code (owner)" if field == "otp" else field.replace('_',' ').capitalize(),
                         "type": "hidden" if field in ("uid","token") else "password" if field == "password" else "email" if field == "email" else "text",
                         "value": request.GET.get(field, "") if field in ("uid","token") else "", "required": field != "otp"})
    return render(request, "portal/auth.html", {"title": title, "fields": controls, "error": error})


@require_http_methods(["POST"])
def sign_out(request):
    accounts.sign_out(request)
    return redirect("/login/")

"""Owner-only product Telegram connection. Secrets are never returned to the page."""
import json
import secrets
import subprocess
from urllib.parse import urlsplit

from django.conf import settings
from django.http import HttpResponse
from django.shortcuts import redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.debug import sensitive_post_parameters, sensitive_variables
from django.views.decorators.http import require_http_methods

from operations.account_supervisor import private_env
from .views import allowed


MESSAGES = {
    "code": "Enter the login code Telegram sent you.",
    "password": "Enter your Telegram two-step password.",
    "connected": "Telegram connection verified. The product collector is signed in.",
    "disconnected": "Sign in to connect the product collector.",
    "invalid_phone": "Enter your phone number with its country code, beginning with +.",
    "invalid_code": "Telegram rejected that code. Check it and try again.",
    "invalid_password": "Telegram rejected that password. Try again.",
    "expired": "This sign-in request expired or was replaced. Request a new code.",
    "wait": "Telegram is limiting code requests. Wait before requesting another.",
    "busy": "The collector session is in use. Try checking it again later.",
    "invalid": "The sign-in step could not be verified. Request a new code.",
    "unavailable": "The Telegram connection could not be verified. Check the connection and collector configuration, then try again.",
}


@sensitive_variables()
def run_step(action, flow, value):
    root = settings.BASE_DIR.parent
    try:
        result = subprocess.run(
            [str(root / "venv/Scripts/python.exe"), "-m", "trading_app.services.product_telegram_login"],
            input=json.dumps({"action": action, "flow": flow, "value": value}).encode(),
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, cwd=root, env=private_env(),
            timeout=45, check=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        status = json.loads(result.stdout)["status"]
        return status if status in MESSAGES else "unavailable"
    except (OSError, subprocess.SubprocessError, ValueError, KeyError, TypeError):
        return "unavailable"


@never_cache
@sensitive_post_parameters()
@sensitive_variables()
@require_http_methods(["GET", "POST"])
def connection(request):
    if not allowed(request):
        return redirect("/login/")
    if not request.user.is_superuser:
        return HttpResponse("Owner access required", status=403)
    local = (urlsplit("//" + request.get_host()).hostname in {"localhost", "127.0.0.1", "::1"}
             and request.META.get("REMOTE_ADDR") in {"127.0.0.1", "::1"})
    if not (request.is_secure() or local):
        return HttpResponse("Use HTTPS or open this page on localhost.", status=403)
    state = request.session.get("telegram_connection", {})
    stage = state.get("stage", "phone")
    if request.method == "POST":
        action = request.POST.get("action")
        expected = {"phone": "send", "code": "code", "password": "password"}
        if action not in {"check", "reset", expected.get(stage)} or not action:
            return HttpResponse("Invalid sign-in step", status=400)
        if action == "reset":
            request.session.pop("telegram_connection", None)
            return redirect("telegram-connection")
        flow = state.get("flow") or secrets.token_hex(16)
        value = request.POST.get("value", "")
        status = run_step(action, flow, value) if len(value) <= 256 else "invalid"
        next_stage = {
            "connected": "connected", "code": "code", "password": "password",
            "expired": "phone", "disconnected": "phone", "invalid": "phone",
        }.get(status, stage)
        # Only the challenge ID and display state survive the redirect.
        request.session["telegram_connection"] = {"stage": next_stage, "flow": flow, "status": status}
        return redirect("telegram-connection")
    return render(request, "portal/telegram_connection.html", {
        "stage": stage, "notice": MESSAGES.get(state.get("status"), "Connection has not been checked in this browser session."),
    })

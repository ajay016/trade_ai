"""Owner-only product Telegram connection. Secrets are never returned to the page."""
import json
import secrets
import subprocess
from urllib.parse import urlsplit

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured, ValidationError
from django.http import HttpResponse, JsonResponse
from django.shortcuts import redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.debug import sensitive_post_parameters, sensitive_variables
from django.views.decorators.http import require_http_methods

from operations.publisher_setup import telegram_process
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
    "rejected_phone": "Telegram rejected the phone number. Check the country code and number before trying again.",
    "blocked_phone": "Telegram has blocked sign-in for this phone number.",
    "api_credentials": "Telegram rejected the configured application credentials. The owner must review the Telegram API configuration.",
    "delivery_failed": "Telegram could not deliver a login code. Wait before requesting another code.",
    "network": "The connection to Telegram timed out or failed. Check the Telegram app for a code before trying again.",
    "invalid": "The sign-in step could not be verified. Request a new code.",
    "unavailable": "The Telegram connection could not be verified. Check the connection and collector configuration, then try again.",
}


@sensitive_variables()
def run_step(action, flow, value):
    root = settings.BASE_DIR.parent
    try:
        interpreter, env = telegram_process()
        result = subprocess.run(
            [interpreter, "-m", "trading_app.services.product_telegram_login"],
            input=json.dumps({"action": action, "flow": flow, "value": value}).encode(),
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, cwd=root, env=env,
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
    if request.method=='POST' and request.POST.get('action')=='prepare_publisher':
        from operations.publisher_setup import prepare
        from django.contrib import messages
        try:
            report=prepare(request.user)
            message = (f"Publisher configuration validated for {report['account_routes']} account routes. "
                       "A running collector can use these routes once Telegram is signed in. "
                       "Signal delivery is still unconfirmed.")
            success = True
        except ValidationError as exc:
            message, success = ' '.join(exc.messages), False
        except (OSError,subprocess.SubprocessError,ImproperlyConfigured):
            message = 'Publisher validation unavailable. Check the trading environment and worker encryption settings.'
            success = False
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            return JsonResponse({'message': message, 'success': success}, status=200 if success else 422)
        messages.add_message(request, messages.SUCCESS if success else messages.ERROR, message)
        return redirect('telegram-connection')
    state = request.session.get("telegram_connection", {})
    stage = state.get("stage", "phone")
    inline = request.method == 'POST' and request.headers.get('X-Requested-With') == 'XMLHttpRequest'
    if request.method == "POST":
        action = request.POST.get("action")
        expected = {"phone": "send", "code": "code", "password": "password"}
        if action not in {"check", "reset", expected.get(stage)} or not action:
            return HttpResponse("Invalid sign-in step", status=400)
        if action == "reset":
            request.session.pop("telegram_connection", None)
            state = {}
        else:
            flow = state.get("flow") or secrets.token_hex(16)
            value = request.POST.get("value", "")
            status = run_step(action, flow, value) if len(value) <= 256 else "invalid"
            # An incomplete sign-in will report disconnected. A status check must
            # not discard the pending code/password step or its challenge ID.
            disconnected_stage = stage if stage in {"code", "password"} else "phone"
            next_stage = {
                "connected": "connected", "code": "code", "password": "password",
                "expired": "phone", "disconnected": disconnected_stage, "invalid": "phone",
            }.get(status, stage)
            state = {"stage": next_stage, "flow": flow, "status": status}
            request.session["telegram_connection"] = state
        if not inline:
            return redirect("telegram-connection")
    notice = MESSAGES.get(state.get("status"), "Connection has not been checked in this browser session.")
    if state.get('status') == 'disconnected' and state.get('stage') in {'code', 'password'}:
        notice = MESSAGES[state['stage']]
    template = 'portal/telegram_fields.html' if inline else 'portal/telegram_connection.html'
    return render(request, template, {
        "stage": state.get('stage','phone'), "notice": notice,
    })

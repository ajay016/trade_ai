"""Recognize HTTPS terminated by the configured loopback ngrok agent."""
from django.conf import settings
from django.http import HttpResponseBadRequest, HttpResponseRedirect
from django.http.request import split_domain_port


class LocalTunnelMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        host = settings.LOCAL_NGROK_HOST
        domain, _ = split_domain_port(request.META.get("HTTP_HOST", "").lower())
        if not host or domain != host or host not in settings.ALLOWED_HOSTS:
            return self.get_response(request)

        if not request.is_secure():
            # ngrok appends the observed scheme after any client-supplied values.
            scheme = request.META.get("HTTP_X_FORWARDED_PROTO", "").rsplit(",", 1)[-1].strip()
            if request.META.get("REMOTE_ADDR") not in ("127.0.0.1", "::1"):
                return HttpResponseBadRequest("Open the secure TradeHum tunnel to continue.")
            if scheme == "http" and request.method in ("GET", "HEAD"):
                return HttpResponseRedirect(f"https://{host}{request.get_full_path()}")
            if scheme != "https":
                return HttpResponseBadRequest("Open TradeHum using its HTTPS link before submitting the form.")
            request.META["tradehum.ngrok_proto"] = "https"

        response = self.get_response(request)
        # Django's development reporter can include locals, request data and schema details.
        if (settings.DEBUG and response.status_code >= 500 and not response.streaming
                and response.get('Content-Type', '').startswith(('text/html', 'text/plain'))):
            response.content = b'TradeHum could not complete this request.'
            response['Content-Type'] = 'text/plain; charset=utf-8'
            response['Content-Length'] = str(len(response.content))
            for header in ('Content-Encoding', 'ETag'):
                del response[header]
            response['Cache-Control'] = 'no-store'
        for name in (settings.SESSION_COOKIE_NAME, settings.CSRF_COOKIE_NAME):
            if name in response.cookies:
                response.cookies[name]["secure"] = True
        return response

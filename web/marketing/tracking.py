"""First known campaign for 30 days. A visit ends after 30 minutes of inactivity."""
import logging
import re
from urllib.parse import urlsplit

from django.conf import settings
from django.db import DatabaseError, transaction
from django.db.models import F
from django.utils import timezone
from django.utils.cache import patch_cache_control

from .models import Campaign, Placement, Signup, Visit

log = logging.getLogger(__name__)
LANDINGS = {"home", "public-pricing", "select-offer", "register", "login", "website-about",
            "website-exness-partner", "help-library", "help-guide"}
ALIASES = {"fb": "facebook", "ig": "instagram", "tg": "telegram"}
DOMAINS = {"facebook.com": "facebook", "instagram.com": "instagram", "t.me": "telegram",
           "telegram.me": "telegram", "telegram.org": "telegram"}
MEDIA = {"social", "organic", "paid", "paid_social", "cpc", "cpm", "channel", "referral", "bio", "post", "ad"}
DIRECT = ("direct", "unknown", "unattributed", "untagged")
# Keep links short in the channel bio and existing captions. Only this fixed
# public inventory can use the shorthand. Other campaigns use standard UTMs.
TELEGRAM_LINKS = {
    "bio": "/", "pin_signup": "/register/", "pin_pricing": "/pricing/",
    "pin_trial": "/pricing/select/trial/", "repost_home": "/",
    "post_05": "/register/", "post_06": "/register/", "post_07": "/exness-partner/",
    "post_08": "/help/guides/connect/", "post_09": "/help/guides/lots/",
    "post_10": "/help/guides/activity/", "post_11": "/help/guides/automation/",
    "post_12": "/help/guides/reports/", "post_13": "/register/",
}
FIRST = "th_source"
LAST = "th_visit"
WINDOW = 30 * 86400
IDLE = 1800
ROBOTS = re.compile(r"bot\b|crawler|spider|facebookexternalhit|meta-external|preview|slurp|headless", re.I)


def tag(value, default):
    value = value.lower()
    if re.fullmatch(r"[a-z][a-z0-9_-]{0,47}", value) and not re.search(r"\d{7}", value):
        return value
    return default


def campaign_tags(request):
    query = request.GET
    short = query.get("tg")
    if TELEGRAM_LINKS.get(short) == request.path_info:
        return "telegram", "channel", "welcome", short
    source = query.get("utm_source", "").lower()
    source = ALIASES.get(source, source)
    if source not in ("telegram", "facebook", "instagram"):
        try:
            host = urlsplit(request.headers.get("Referer", "")).hostname or ""
        except ValueError:
            return DIRECT
        source = next((name for domain, name in DOMAINS.items()
                       if host == domain or host.endswith("." + domain)), None)
        if not source:
            return DIRECT
        return source, "referral", "untagged", "untagged"
    medium = query.get("utm_medium", "").lower()
    return (source, medium if medium in MEDIA else "social",
            tag(query.get("utm_campaign", ""), "untagged"), tag(query.get("utm_content", ""), "untagged"))


def placement(tags):
    source, medium, campaign, content = tags
    group, _ = Campaign.objects.get_or_create(source=source, medium=medium, name=campaign)
    return Placement.objects.get_or_create(campaign=group, content=content)[0]


def opted_out(request):
    return request.headers.get("DNT") == "1" or request.headers.get("Sec-GPC") == "1"


def record_signup(request, user):
    if opted_out(request):
        return
    key = request.get_signed_cookie(FIRST, default="", max_age=WINDOW)
    try:
        # Analytics must never break registration or poison its enclosing transaction.
        with transaction.atomic():
            link = Placement.objects.filter(pk=key).first() if key.isdecimal() else None
            Signup.objects.create(user=user, placement=link or placement(campaign_tags(request)),
                                  day=timezone.localdate(), journey_started_at=timezone.now())
    except DatabaseError:
        log.warning("Marketing signup unavailable")
    # The HTML form invokes the same registration endpoint via a shallow request
    # copy. Its META mapping is shared and this key cannot come from a header.
    request.META["tradehum.clear_marketing"] = True


class Attribution:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        if opted_out(request) or request.META.get("tradehum.clear_marketing"):
            for name in (FIRST, LAST):
                if name in request.COOKIES:
                    response.delete_cookie(name, samesite="Lax")
            return response
        if (request.method != "GET" or response.status_code not in (200, 302)
                or getattr(request.resolver_match, "view_name", None) not in LANDINGS
                or request.user.is_authenticated or ROBOTS.search(request.headers.get("User-Agent", ""))
                or "prefetch" in (request.headers.get("Sec-Purpose", "") + request.headers.get("Purpose", ""))):
            return response

        # Only a signed, shared placement number is stored. No per-visitor ID.
        tags = campaign_tags(request)
        previous = request.get_signed_cookie(LAST, default="", max_age=IDLE)
        first = request.get_signed_cookie(FIRST, default="", max_age=WINDOW)
        if previous and tags == DIRECT:
            current = previous
        else:
            try:
                with transaction.atomic():
                    link = placement(tags)
                    current = str(link.pk)
                    if previous != current:
                        bucket, _ = Visit.objects.get_or_create(placement=link, day=timezone.localdate())
                        Visit.objects.filter(pk=bucket.pk).update(count=F("count") + 1)
            except DatabaseError:
                log.warning("Marketing visit unavailable")
                return response
        flags = dict(httponly=True, secure=settings.SESSION_COOKIE_SECURE, samesite="Lax")
        if not first and tags != DIRECT:
            response.set_signed_cookie(FIRST, current, max_age=WINDOW, **flags)
        response.set_signed_cookie(LAST, current, max_age=IDLE, **flags)
        patch_cache_control(response, private=True, no_store=True)
        return response

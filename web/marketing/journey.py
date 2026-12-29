"""First-party onboarding milestones. Never send these events to an ad network."""
import logging

from django.core import signing
from django.db import DatabaseError, transaction
from django.db.models import F, Q
from django.db.models.functions import Coalesce
from django.http import HttpResponse
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST

from accounts.views import session_denial
from .models import Signup
from .tracking import opted_out

log = logging.getLogger(__name__)
SALT = "marketing.trial-button"
BUTTON_EVENTS = {"visible": "trial_visible_at", "clicked": "trial_clicked_at"}


def measurable(request):
    user = request.user
    return (not opted_out(request) and user.is_authenticated and user.email_verified_at is not None
            and not user.is_staff and not user.is_superuser and not getattr(request, "team", None))


def record(request, *fields):
    if not measurable(request):
        return
    now = timezone.now()
    # A concurrent page load, beacon or retry cannot overwrite an earlier hit.
    missing = Q()
    for field in fields:
        missing |= Q(**{field + "__isnull": True})
    try:
        with transaction.atomic():
            Signup.objects.filter(missing, user_id=request.user.pk, user__team_membership__isnull=True,
                                  user__sandbox_memberships__isnull=True).update(
                **{field: Coalesce(F(field), now) for field in fields})
    except DatabaseError:
        log.warning("Onboarding measurement unavailable")


def button_token(request):
    if measurable(request):
        return signing.dumps(str(request.user.pk), salt=SALT)
    return ""


@never_cache
@require_POST
def button_event(request):
    # Only accept the two browser observations, bound to the account that
    # received an enabled button. Billing outcomes always come from the server.
    if session_denial(request) or not measurable(request):
        return HttpResponse(status=403)
    event = BUTTON_EVENTS.get(request.POST.get("event"))
    try:
        subject = signing.loads(request.POST.get("token", ""), salt=SALT, max_age=3600)
    except signing.BadSignature:
        return HttpResponse(status=400)
    if not event or subject != str(request.user.pk):
        return HttpResponse(status=400)
    record(request, event)
    return HttpResponse(status=204)

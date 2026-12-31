from uuid import uuid4

from django.conf import settings
from django.core import signing
from django.core.exceptions import ValidationError
from django.db.models import Count, Q
from django.http import HttpResponseBadRequest
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_http_methods

from accounts.customer_notices import address_tag, audience, content, queue, State
from accounts.models import CustomerNotice, NoticeDelivery, User
from accounts.notice_text import read_delta
from billing.portal import access
from team.services import require_owner
from .tables import paginate_ordered

SALT = "tradehum.customer-notice.preview"


@never_cache
@require_http_methods(["GET", "POST"])
def compose(request):
    denied = access(request, root=True)
    if denied:
        return denied
    require_owner(request.user)
    count = audience().count()
    context = dict(title="Customer emails", count=count, enabled=settings.BILLING_EMAIL_ENABLED)
    if request.method == "POST":
        action = request.POST.get("action")
        try:
            if action in ("send", "edit"):
                draft = signing.loads(request.POST.get("draft", ""), salt=SALT, max_age=1800)
                if draft["actor"] != request.user.pk:
                    raise signing.BadSignature
                context.update(subject=draft["subject"], body=draft["body"], rich_body=draft.get("rich_body"))
                if action == "send":
                    notice = queue(request.user, draft["reference"], draft["subject"], draft["body"], draft["count"],
                                   rich_body=draft.get("rich_body"))
                    return redirect("customer-email-report", pk=notice.pk)
            elif action == "preview":
                context.update(subject=request.POST.get("subject", ""), body=request.POST.get("body", ""))
                rich_body = read_delta(request.POST.get("rich_body"))
                subject, body = content(context["subject"], context["body"], rich_body)
                draft = dict(reference=str(uuid4()), actor=request.user.pk, subject=subject, body=body,
                             rich_body=rich_body, count=count)
                context.update(subject=subject, body=body, rich_body=rich_body,
                               draft=signing.dumps(draft, salt=SALT, compress=True))
            else:
                return HttpResponseBadRequest("Unknown email action.")
        except signing.BadSignature:
            context["error"] = "This preview expired or changed. Prepare a new preview before sending."
        except ValidationError as error:
            context["error"] = error.messages[0]
    try:
        page, paging = paginate_ordered(request, CustomerNotice.objects.order_by("-created_at", "-pk"))
    except ValueError:
        return HttpResponseBadRequest("Invalid page.")
    rows = list(page)
    totals = {r["notice_id"]: r for r in NoticeDelivery.objects.filter(
        notice__in=rows).values("notice_id").annotate(total=Count("pk"), accepted=Count("pk", filter=Q(state=State.SENT)),
                                                    waiting=Count("pk", filter=Q(state__in=[State.PENDING, State.SENDING])))}
    for item in rows:
        item.stats = totals.get(item.pk)
    return render(request, "portal/customer_emails.html", {**context, "rows": rows, "paging": paging})


@never_cache
@require_GET
def report(request, pk):
    denied = access(request, root=True)
    if denied:
        return denied
    require_owner(request.user)
    notice = get_object_or_404(CustomerNotice, pk=pk)
    counts = dict(notice.deliveries.values_list("state").annotate(n=Count("pk")))
    rows = notice.deliveries.order_by("pk")
    status = request.GET.get("status", "")
    if status:
        if status not in State.values:
            return HttpResponseBadRequest("Unknown delivery status.")
        rows = rows.filter(state=status)
    try:
        page, paging = paginate_ordered(request, rows)
    except ValueError:
        return HttpResponseBadRequest("Invalid page.")
    recipients = list(page)
    users = User.objects.in_bulk([r.recipient for r in recipients], field_name="public_id")
    for row in recipients:
        user = users.get(row.recipient)
        row.label = user.workspace_name if user else "Removed customer"
        if user and address_tag(row.recipient, user.email) == row.address_tag:
            row.email = user.email
    return render(request, "portal/customer_email_report.html", dict(
        title="Email delivery", notice=notice, rows=recipients, paging=paging,
        filters=State.choices, status=status, total=sum(counts.values()), accepted=counts.get(State.SENT, 0),
        waiting=counts.get(State.PENDING, 0)+counts.get(State.SENDING, 0),
        review=sum(counts.get(s, 0) for s in (State.FAILED, State.UNCERTAIN, State.SKIPPED))))

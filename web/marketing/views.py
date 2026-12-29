from datetime import timedelta
from functools import wraps

from django import forms
from django.contrib import messages
from django.http import HttpResponseBadRequest
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_http_methods

from accounts.views import session_denial
from portal.tables import paginate
from team.access import authorize
from team.services import require_owner
from . import report
from .models import Campaign, Placement, Spend
from .services import SpendForm, record_spend


class Filters(forms.Form):
    start = forms.DateField(label="From", widget=forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"}))
    end = forms.DateField(label="Through", widget=forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"}))
    source = forms.ChoiceField(choices=(("", "All sources"), *Campaign.SOURCES), required=False)
    campaign = forms.CharField(max_length=48, required=False, widget=forms.TextInput(attrs={"placeholder": "Search campaigns"}))

    def clean(self):
        data = super().clean()
        if "start" in data and "end" in data and data["start"] > data["end"]:
            raise forms.ValidationError("Choose a start date on or before the end date.")
        return data


def workspace(view):
    @wraps(view)
    @never_cache
    def wrapped(request, *args, **kwargs):
        if session_denial(request):
            return redirect("/login/")
        write = True
        if getattr(request, "team", None):
            write = authorize(request, "marketing").level("marketing") == "write"
        else:
            require_owner(request.user)
        today = timezone.localdate()
        data = {"start": today - timedelta(days=29), "end": today, **request.GET.dict()}
        filters = Filters(data)
        if not filters.is_valid():
            return HttpResponseBadRequest("Check the dates, source and campaign. Choose a valid date range.")
        period = (filters.cleaned_data["start"], filters.cleaned_data["end"])
        ctx = dict(title="Marketing Analytics", filters=filters, period=period, write=write,
                   sizes=(10, 25, 50, 100), today=today)
        try:
            return view(request, ctx, *args, **kwargs)
        except BadPage:
            return HttpResponseBadRequest("Check page size, page number and sort order.")
    return wrapped


class BadPage(Exception):
    pass


def listing(request, rows, columns, default, prefix=""):
    try:
        page, paging, headers = paginate(request, rows, {key: key for key in columns}, default, prefix=prefix)
    except ValueError:
        raise BadPage from None
    return page, paging, [(label, headers[key]) for key, label in columns.items()]


def funnel(ctx, rows, group=None, link=None):
    total = report.totals(rows)
    data = ctx["filters"].cleaned_data
    counts = report.journey(ctx["period"], campaign=group, link=link,
                            source=data["source"], search=data["campaign"])
    sections = [
        ("Getting started", [("Registered", "registered"), ("Verified email", "verified"),
                             ("Opened Packages", "packages"), ("Offered a trial", "offered")]),
        ("Trial requests", [("Button in view", "visible"), ("Clicked request", "clicked"),
                            ("Had a request error", "errors"), ("Requested trial", "requested")]),
        ("Outcomes", [("Trial approved", "approved"), ("Added MT5 account", "accounts"),
                      ("Paid for a package", "paid")]),
    ]

    def observed(key):
        if (counts["legacy"] == counts["registered"] and not counts[key]
                and key in {"packages", "offered", "visible", "clicked", "errors", "accounts"}):
            return None
        return counts[key]

    ctx.update(total=total, journey=counts, focus=link,
               sections=[(title, [(label, observed(key), key) for label, key in items])
                         for title, items in sections],
               conversion=(100 * total["payers"] / total["registrations"]) if total["registrations"] else None)


METRICS = {"visits": "Visits", "registrations": "Signups", "verified": "Verified",
           "payers": "Payers", "revenue": "Net USD"}


@require_GET
@workspace
def overview(request, ctx):
    data = ctx["filters"].cleaned_data
    rows = report.comparison(ctx["period"], source=data["source"], search=data["campaign"])
    funnel(ctx, rows)
    page, paging, headings = listing(request, rows, {"name": "Campaign", **METRICS}, "-visits")
    ctx.update(rows=[report.costs(row) for row in page], paging=paging, headings=headings,
               query=request.GET.urlencode())
    return render(request, "marketing/overview.html", ctx)


@require_http_methods(["GET", "POST"])
@workspace
def detail(request, ctx, pk):
    group = get_object_or_404(Campaign, pk=pk)
    link = None
    if "link" in request.GET:
        link = get_object_or_404(Placement, campaign=group, content=request.GET["link"])
    spend = Spend.objects.filter(campaign=group, current=True)
    query = request.GET.copy()
    for key in list(query):
        if key.startswith(("links_", "spend_")):
            query.pop(key)
    form = SpendForm(request.POST if request.method == "POST" else None, initial={
        "day": min(ctx["period"][1], ctx["today"]),
        "currency": spend.values_list("currency", flat=True).first() or "USD",
    })
    if request.method == "POST":
        item = record_spend(request.user, group.pk, form, request=request)
        if item:
            messages.success(request, f"Recorded {item.amount} {item.currency} for {item.day}.")
            if not ctx["period"][0] <= item.day <= ctx["period"][1]:
                query["start"] = query["end"] = item.day.isoformat()
            return redirect(reverse("marketing:detail", args=[pk], query=query) + "#spend")
    rows = report.comparison(ctx["period"], campaign=group)
    funnel(ctx, rows, group, link)
    links, paging, headings = listing(request, rows, {"content": "Content tag", **METRICS}, "-visits", "links_")
    entries, history, spend_headers = listing(request, spend.filter(day__range=ctx["period"]),
                                               {"day": "Date", "amount": "Amount"}, "-day", "spend_")
    selected = report.comparison(ctx["period"]).filter(pk=pk).first()
    query.pop("link", None)
    ctx.update(group=group, summary=report.costs(selected) if selected else None,
               rows=links, paging=paging, headings=headings, breakdown=report.receipt_breakdown(ctx["period"], group),
               form=form, entries=entries, history=history, spend_headers=spend_headers,
               back=reverse("marketing:overview", query=query))
    return render(request, "marketing/detail.html", ctx)

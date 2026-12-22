from functools import wraps
from types import SimpleNamespace

from django import forms
from django.contrib import messages
from django.core.exceptions import ObjectDoesNotExist, PermissionDenied, ValidationError
from django.db import IntegrityError
from django.db.models import Count, Q
from django.http import Http404, HttpResponseBadRequest, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.cache import never_cache
from django.views.decorators.debug import sensitive_post_parameters
from django.views.decorators.http import require_GET, require_http_methods

from accounts.admin_throttle import reserve_attempt
from accounts.views import session_denial
from portal.tables import paginate
from . import commands, services
from .access import authorize
from .data import heading, records, target_for
from .models import Membership
from .policy import FEATURES, validate_grants


def page(request, template, title, *, status=200, **context):
    return render(request, "team/" + template + ".html", dict(
        title=title, sizes=(10, 25, 50, 100), search=request.GET.get("q", "").strip()[:100], **context), status=status)


def restricted(view):
    @wraps(view)
    @never_cache
    def wrapped(request, *args, **kwargs):
        if session_denial(request):
            return redirect("/login/")
        if not getattr(request, "team", None):
            services.require_owner(request.user)
        elif view.__name__ not in ("home", "feature", "command", "version"):
            raise PermissionDenied
        try:
            return view(request, *args, **kwargs)
        except BadPage:
            return HttpResponseBadRequest("Invalid page, page size or sort order.")
    return wrapped


class BadPage(Exception):
    pass


def paged(request, query, sorts, default):
    try:
        return paginate(request, query, sorts, default)
    except ValueError:
        raise BadPage from None


def members(request):
    return Membership.objects.filter(owner=request.user).select_related("user")


@restricted
@require_GET
def directory(request):
    listing = members(request)
    filters = {"Active": Q(accepted_at__isnull=False, suspended_at=None),
               "Invited": Q(accepted_at=None, suspended_at=None), "Suspended": Q(suspended_at__isnull=False)}
    counts = listing.aggregate(**{name: Count("pk", filter=condition) for name, condition in filters.items()})
    state = request.GET.get("state")
    if state in filters:
        listing = listing.filter(filters[state])
    search = request.GET.get("q", "").strip()[:100]
    listing = listing.filter(Q(user__first_name__icontains=search) | Q(user__email__icontains=search))
    rows, paging, headers = paged(request, listing, {"name":"user__first_name", "invited":"invited_at",
                                                     "login":"user__last_login"}, "-invited")
    return page(request, "directory", "Team management", rows=rows, counts=counts,
                state=state, paging=paging, headers=headers)


class Invitation(forms.Form):
    name = forms.CharField(max_length=100, label="Full name")
    email = forms.EmailField(max_length=254, label="Administrator email")


@restricted
@require_GET
def customer_options(request):
    from billing.customer_access_views import picker_results
    from django.db.models.functions import Lower
    return picker_results(request, services.candidates().annotate(email_key=Lower("email")))


@restricted
@require_http_methods(["GET", "POST"])
def add_customer(request):
    error = ""
    if request.method == "POST":
        try:
            if request.POST.get("confirm") != "yes":
                raise ValidationError("Confirm that you want to add this customer to the team.")
            member = services.promote(request.user, request.POST.get("customer_id", ""))
        except ValidationError as exc:
            error = " ".join(exc.messages)
        else:
            messages.success(request, "Customer added. Their paid accounts are unchanged. Choose which features to share.")
            return redirect("team:permissions", member.pk)
    return page(request, "add_customer", "Add existing customer", error=error)


def delivered(request, sent):
    if sent:
        messages.success(request, "Invitation sent. The code is valid for 24 hours.")
    else:
        messages.error(request, "Invitation saved, but email delivery failed. Check identity email settings and resend.")


@restricted
@require_http_methods(["GET", "POST"])
def invite(request):
    form = Invitation(request.POST if request.method == "POST" else None)
    if form.is_valid():
        try:
            member, sent = services.invite(request.user, **form.cleaned_data)
        except ValidationError as error:
            form.add_error(None, error)
        else:
            delivered(request, sent)
            return redirect("team:permissions", member.pk)
    return page(request, "form", "Invite administrator", form=form, submit="Send invitation",
                description="For someone without a TradeHum login. They’ll set a password and an authenticator app. The role includes one affiliated real Exness account. Choose team access after inviting.")


class Acceptance(forms.Form):
    code = forms.CharField(max_length=80, widget=forms.PasswordInput(attrs={"autocomplete":"one-time-code"}))
    password = forms.CharField(max_length=4096, widget=forms.PasswordInput(attrs={"autocomplete":"new-password"}))
    repeat = forms.CharField(label="Confirm password", max_length=4096,
                             widget=forms.PasswordInput(attrs={"autocomplete":"new-password"}))


@never_cache
@sensitive_post_parameters()
@require_http_methods(["GET", "POST"])
def accept(request, pk):
    if request.user.is_authenticated:
        raise PermissionDenied("Sign out before accepting an invitation.")
    form = Acceptance(request.POST if request.method == "POST" else None)
    if form.is_valid():
        try:
            if not reserve_attempt(request, pk, namespace="team_invite"):
                raise ValidationError("Too many attempts. Try again in 15 minutes.")
            services.accept(pk, **form.cleaned_data)
        except Membership.DoesNotExist:
            form.add_error(None, "Invitation invalid or expired. Ask the owner for a fresh invitation.")
        except ValidationError as error:
            form.add_error(None, error)
        else:
            return page(request, "accept", "Your login is ready", accepted=True)
    return page(request, "accept", "Join TradeHum", form=form)


@restricted
@require_http_methods(["GET", "POST"])
def permissions(request, pk):
    member = get_object_or_404(members(request), pk=pk)
    if request.method == "POST":
        posted = {k[6:]: v for k, v in request.POST.items() if k.startswith("level-")}
        try:
            if set(posted) != set(FEATURES) or any(len(request.POST.getlist("level-" + k)) != 1 for k in posted):
                raise ValidationError("Incomplete permission list. Reload and check your choices.")
            new = validate_grants(posted)
            if any(f.sensitive and new.get(k) == "write" and member.level(k) != "write"
                   for k, f in FEATURES.items()) and request.POST.get("confirm_sensitive") != "yes":
                raise ValidationError("Confirm the sensitive write access before saving.")
            services.change(request.user, pk, request.POST.get("revision"), "permissions", posted)
        except ValidationError as error:
            messages.error(request, " ".join(error.messages))
            return redirect("team:permissions", pk)
        messages.success(request, "Permissions saved. Access checks now use these settings.")
        return redirect("team:permissions", pk)
    groups = {}
    for key, rule in FEATURES.items():
        groups.setdefault(rule.group, []).append((key, rule, member.level(key)))
    return page(request, "permissions", "Team permissions", member=member, groups=groups)


@restricted
@require_GET
def history(request, pk):
    member = get_object_or_404(members(request), pk=pk)
    query = member.events.select_related("actor")
    term = request.GET.get("q", "").strip()[:100]
    if term:
        query = query.filter(Q(actor__email__icontains=term) | Q(action__icontains=term) | Q(feature__icontains=term))
    rows, paging, _ = paged(request, query, {"date": "at"}, "-date")
    return page(request, "history", "Activity history", member=member, rows=rows, paging=paging)


@restricted
@require_http_methods(["GET", "POST"])
def manage(request, pk, action):
    member = get_object_or_404(members(request), pk=pk)
    choices = {
        "suspend": ("Suspend access", "Team access and the included trading allowance will stop. Open sessions and unused invitations expire. Personal sign-in, paid accounts and saved permissions are kept."),
        "resume": ("Restore access", "The included account and saved team permissions will be available again. Sign in again to use the team workspace. Pending invitations will be reissued."),
        "resend": ("Resend invitation", "The previous code will expire immediately. A new code will be sent to this address.")}
    if action not in choices:
        raise Http404
    title, description = choices[action]
    if request.method == "POST":
        try:
            _, sent = services.change(request.user, pk, request.POST.get("revision"), action)
            if action == "resend" or action == "resume" and not member.accepted_at:
                delivered(request, sent)
            else:
                messages.success(request, "Access suspended." if action == "suspend" else "Access restored.")
        except ValidationError as error:
            messages.error(request, " ".join(error.messages))
        return redirect("team:permissions", pk)
    return page(request, "form", title, member=member, submit=title, description=description)


def team_member(request):
    if not getattr(request, "team", None):
        raise PermissionDenied
    return request.team


def available(member):
    return [(key, rule, member.level(key)) for key, rule in FEATURES.items() if member.level(key) in ("read", "write")]


def navigation(request):
    member = team_member(request)
    items = [dict(key="overview", group="", label="My workspace", url=reverse("team:home"))]
    for icon, label, path in (("accounts", "My trading accounts", "/accounts/"),
                              ("trades", "My trades & reports", "/trades/"),
                              ("packages", "Packages", "/billing/offers/"),
                              ("subscription", "Subscription", "/billing/")):
        items.append(dict(key=icon, group="Personal", label=label, url=path))
    for key, rule, level in available(member):
        icon = {"Windows hosting":"controllers", "Trading operations":"trades",
                "Plans & billing":"packages", "Workspace & delivery":"notifications"}.get(rule.group, "users")
        url = reverse("marketing:overview") if key == "marketing" else reverse("team:feature", args=[key])
        items.append(dict(key=icon, group=rule.group, label=rule.label, url=url))
    items.append(dict(key="profile", group="My account", label="Sign-in security", url=reverse("profile-security")))
    current = max((item for item in items if request.path.startswith(item["url"])),
                  key=lambda item: len(item["url"]), default={})
    current["active"] = True
    personal = current.get("group") == "Personal"
    from billing.presentation import billing_summary
    return dict(panel_nav=items, panel_active_group=current.get("group", ""), panel_team=True,
                panel_billing=billing_summary(request.user, viewer=request.user) if personal else None,
                panel_section=request.path.strip("/").split("/")[0] if personal else "team", panel_owner=False)


@restricted
@require_GET
def home(request):
    return page(request, "home", "My workspace", features=available(team_member(request)))


@restricted
@require_GET
def version(request):
    return JsonResponse({"revision": team_member(request).revision})


@restricted
@require_GET
def feature(request, key):
    m = authorize(request, key)
    if key == "marketing":
        from marketing.views import overview
        return overview(request)
    rule = FEATURES[key]
    write = m.level(key) == "write" and rule.actions
    paging = None
    columns = rule.fields
    if rule.singleton:
        obj = target_for(key, "1")
        rows = [dict(pk="1", cells=[getattr(obj, f) for f in columns], actions=commands.actions(key, obj) if write else {})]
    else:
        listing = records(key, request.GET.get("q", "").strip()[:100]).values("pk", *columns)
        date = next((f for f in columns if f.endswith("_at") or f == "date_joined"), None)
        items, paging, _ = paged(request, listing, {"default":date or columns[0]}, "-default" if date else "default")
        rows = []
        for item in items:
            if key == "limits":
                item["in_use"] = f'{item["in_use"]}/{item["capacity"]}'
            rows.append(dict(pk=item["pk"], cells=[item[f] for f in columns],
                             actions=commands.actions(key, SimpleNamespace(**item)) if write else {}))
    return page(request, "feature", rule.label, rule=rule, key=key, rows=rows, write=bool(write),
                columns=[heading(f) for f in columns], paging=paging)


@restricted
@require_http_methods(["GET", "POST"])
def command(request, key, pk, verb):
    m = authorize(request, key)
    if key == "marketing":
        raise PermissionDenied  # Only the dedicated, audited spend form handles this permission.
    if m.level(key) != "write" or verb not in FEATURES[key].actions:
        raise PermissionDenied
    obj = target_for(key, pk)
    label = commands.actions(key, obj).get(verb)
    if not label:
        raise PermissionDenied
    ticket = commands.confirmation(m, key, verb, obj)
    if request.method == "POST":
        ticket = request.POST.get("ticket", "")
        try:
            form = commands.execute(request, key, verb, pk)
        except (IntegrityError, ObjectDoesNotExist):
            messages.error(request, "This record is unavailable or has linked data. Review the current list.")
            return redirect("team:feature", key)
        except ValidationError as error:
            messages.error(request, " ".join(error.messages))
            return redirect("team:feature", key)
        if form is None:
            messages.success(request, "Request recorded." if verb in ("close", "delete-account") else "Changes saved.")
            return redirect("team:feature", key)
    else:
        form = commands.build_form(verb, obj, None)
    rule = FEATURES[key]
    summary = [(heading(f), _value(obj, f)) for f in rule.fields if f != "body"]
    return page(request, "form", label, submit=label, description=rule.description, key=key,
                summary=summary, form=form, ticket=ticket)


def _value(obj, path):
    for attr in path.split("__"):
        obj = getattr(obj, attr)
    return obj

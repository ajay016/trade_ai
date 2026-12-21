"""Read-only projections shared by team lists and write target selection."""
from functools import reduce
from operator import or_

from django.apps import apps
from django.core.exceptions import ValidationError
from django.db.models import Exists, F, OuterRef, Q
from django.db.models.functions import Lower
from django.http import Http404

from .policy import FEATURES


def records(key, search=""):
    rule = FEATURES[key]
    rows = apps.get_model(rule.model).objects.all()
    if rule.model == "accounts.User":
        rows = rows.filter(is_superuser=False, is_staff=False, team_membership__isnull=True,
                           signup_pending=False).exclude(email="")
        if key == "access":
            from billing.models import CustomerAccessGrant
            current = CustomerAccessGrant.objects.filter(email=Lower(OuterRef("email")), ended_at=None)
            rows = rows.filter(is_active=True).annotate(
                free_access=Exists(current.filter(kind="free")),
                sandbox_access=Exists(current.filter(kind="sandbox", tester=OuterRef("pk"))))
    elif key == "remove-accounts":
        rows = rows.filter(owner__is_superuser=False, owner__is_staff=False, owner__team_membership__isnull=True)
    elif key == "plans":
        rows = rows.filter(removed_at=None, historical_terms=False)
    elif key == "refunds":
        rows = rows.filter(paid_at__isnull=False, subscription__owner__team_membership__isnull=True)
    elif key == "trials":
        rows = rows.filter(owner__team_membership__isnull=True)
    elif key == "limits":
        from operations.host_setup import machines_with_counts
        rows = machines_with_counts().select_related(None).annotate(in_use=F("installed") - F("cleaning"))
    elif rule.singleton:
        rows = rows.filter(pk=1)
    if search and rule.search:
        rows = rows.filter(reduce(or_, (Q(**{path + "__icontains": search}) for path in rule.search.split())))
    return rows


def target_for(key, pk):
    rule = FEATURES[key]
    rows = records(key)
    if rule.singleton and pk == "1":
        return rows.first() or rows.model(pk=1)
    try:
        return rows.get(pk=pk)
    except (ValueError, OverflowError, ValidationError, rows.model.DoesNotExist):
        raise Http404 from None


def heading(field):
    return {"owner__email": "Account holder", "customer__email": "Customer", "account__label": "Account",
            "subscription__owner__email": "Customer", "package__name": "Package", "masked_login": "MT5 login",
            "worker__account__label": "Account", "host__name": "Server", "capacity": "Limit",
            "draining": "Assignments paused", "stop_epoch": "Revision", "body": "Page text"}.get(
                field, field.replace("_", " ").capitalize())

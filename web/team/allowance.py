"""The included real login is separate from purchased or trial capacity."""
from django.db.models import Subquery
from accounts.models import User
from .models import Membership


def active_members():
    first = User.objects.filter(is_superuser=True).order_by("pk").values("pk")[:1]
    return Membership.objects.filter(
        accepted_at__isnull=False, suspended_at=None, owner_id=Subquery(first),
        owner__is_active=True, user__is_active=True, user__is_superuser=False,
        user__is_staff=False, user__email_verified_at__isnull=False,
    )


def eligible(owner, sub, access, *, lock=False):
    """Check the role afresh. No role can lift billing or original-profile holds."""
    if owner.is_superuser or (sub and sub.payment_hold) or access.get("reason"):
        return False
    rows = active_members().filter(user_id=owner.pk)
    if lock:
        rows = rows.select_for_update(of=("self",))
    return rows.exists()


def paid_slots(access):
    return access["slots"] if access["state"] in ("paid", "grace") else 0


def included_account(owner, access):
    """An existing complimentary login already uses the one free allowance."""
    from trading.models import TradingAccount
    accounts = TradingAccount.objects.filter(owner=owner)
    included = accounts.filter(team_included=True).only("pk", "label").first()
    if included is None and access["state"] == "complimentary":
        existing = accounts.filter(environment="live").only("pk", "label")
        selected = access.get("selected_account")
        return existing.filter(pk=selected).first() if selected else existing.order_by("created_at").first()
    return included


def usage(owner, access):
    from trading.models import TradingAccount
    accounts = TradingAccount.objects.filter(owner=owner)
    included = included_account(owner, access)
    paid = paid_slots(access)
    other = (accounts.exclude(pk=included.pk) if included else accounts).count()
    remaining = int(included is None) + max(0, paid - other)
    return {"added": other + int(included is not None), "remaining": remaining,
            "limit": paid + 1, "included": included.label if included else None, "paid_slots": paid,
            "next_package": max(other, paid) + 1, "team": True}

"""Operator equivalent for the primary owner's Team management screens."""
from uuid import UUID
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.core.paginator import Paginator

from accounts.models import User
from team import services
from team.models import Membership
from team.policy import FEATURES


class Command(BaseCommand):
    help = "Manage team access as the primary owner. Never prints invitation codes."

    def add_arguments(self, parser):
        parser.add_argument("action", choices=("list","features","invite","promote","show","history","set","suspend","resume","resend"))
        parser.add_argument("--customer", type=UUID)
        parser.add_argument("--owner", required=True)
        parser.add_argument("--email")
        parser.add_argument("--name")
        parser.add_argument("--member")
        parser.add_argument("--revision", type=int)
        parser.add_argument("--grant", action="append", default=[])
        parser.add_argument("--confirm-sensitive", action="store_true")
        parser.add_argument("--page", type=int, default=1)

    def handle(self, *args, **opts):
        try:
            self.run(opts)
        except (User.DoesNotExist, Membership.DoesNotExist, PermissionDenied, ValidationError, ValueError) as exc:
            raise CommandError(" ".join(exc.messages) if isinstance(exc, ValidationError)
                               else "Check the primary owner, member ID and arguments.") from None

    def run(self, opts):
        actor = User.objects.get(email__iexact=opts["owner"])
        services.require_owner(actor)
        action = opts["action"]
        members = Membership.objects.filter(owner=actor).select_related("user")
        if action == "features":
            for key, rule in FEATURES.items():
                self.stdout.write(f"{key}: {rule.label} · none, read" + (", write" if rule.actions else "")
                                  + (" · sensitive" if rule.sensitive else ""))
            return
        if action == "list":
            self.display(members.order_by("-invited_at","pk"), opts["page"], self.describe)
            return
        if action == "promote":
            if not opts["customer"]:
                raise CommandError("Provide the verified customer's public ID with --customer.")
            member, sent = services.promote(actor, opts["customer"]), True
        elif action == "invite":
            if not opts["email"] or not opts["name"]:
                raise CommandError("Provide --email and --name.")
            member, sent = services.invite(actor, opts["email"], opts["name"])
        else:
            if not opts["member"]:
                raise CommandError("Provide --member.")
            member = members.get(pk=opts["member"])
            if action == "history":
                self.display(member.events.select_related("actor"), opts["page"],
                             lambda e: f"{e.at} {e.actor.email} {e.action} {e.feature} {e.target} {e.changes}")
                return
            if action == "show":
                self.stdout.write(self.describe(member))
                for key, level in member.grants.items():
                    self.stdout.write(f"{key}={level}")
                return
            grants = member.grants.copy()
            if action == "set":
                action = "permissions"
                if not opts["grant"]:
                    raise CommandError("Provide at least one --grant feature=level.")
                for pair in opts["grant"]:
                    key, level = pair.split("=", 1)
                    if key not in FEATURES:
                        raise CommandError("Unknown feature. Use features to list choices.")
                    if FEATURES[key].sensitive and level == "write" and not opts["confirm_sensitive"]:
                        raise CommandError("Review the impact and add --confirm-sensitive.")
                    grants[key] = level
            if opts["revision"] is None:
                raise CommandError("Supply the current --revision from show.")
            member, sent = services.change(actor, member.pk, opts["revision"], action, grants)
        self.stdout.write(self.describe(member))
        if not sent:
            raise CommandError("Saved, but invitation delivery failed. Fix email settings and resend.")

    def display(self, rows, number, format_row):
        page = Paginator(rows, 25).get_page(number)
        for index, row in enumerate(page, start=page.start_index()):
            self.stdout.write(f"{index}. {format_row(row)}")
        self.stdout.write(f"Page {page.number} of {page.paginator.num_pages}")

    @staticmethod
    def describe(member):
        return f"{member.pk} {member.user.email} {member.state} revision={member.revision}"

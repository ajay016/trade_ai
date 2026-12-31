from uuid import UUID

from django.core.exceptions import PermissionDenied, ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.db.models import Count

from accounts.customer_notices import audience, content, queue
from accounts.models import CustomerNotice, User
from team.services import require_owner


class Command(BaseCommand):
    help = "Preview or queue a service email for all active verified customers. Read the body from stdin."

    def add_arguments(self, parser):
        parser.add_argument("--owner-id", type=int, required=True)
        parser.add_argument("--reference", type=UUID, required=True)
        parser.add_argument("--subject")
        parser.add_argument("--confirm-count", type=int)
        parser.add_argument("--status", action="store_true")

    def handle(self, *args, **options):
        import sys
        try:
            owner = User.objects.get(pk=options["owner_id"])
            require_owner(owner)
            ref = options["reference"]
            if options["status"]:
                notice = CustomerNotice.objects.get(pk=ref)
            else:
                subject, body = content(options["subject"] or "", sys.stdin.read(5002))
                if options["confirm_count"] is None:
                    return f"Preview only · {audience().count()} customers\n{subject}\n\n{body}"
                notice = queue(owner, ref, subject, body, options["confirm_count"])
            states = dict(notice.deliveries.values_list("state").annotate(n=Count("pk")))
            return f"{notice.pk} · {states}"
        except (PermissionDenied, User.DoesNotExist, CustomerNotice.DoesNotExist):
            raise CommandError("Primary owner and valid notice reference required.") from None
        except ValidationError as exc:
            raise CommandError(exc.messages[0]) from None

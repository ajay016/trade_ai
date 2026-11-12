from django.core.management.base import BaseCommand, CommandError
from django.core.exceptions import ValidationError, PermissionDenied
from accounts.models import User
from accounts.verification import with_verification, summary, send_for_customer
import json


class Command(BaseCommand):
    help = 'Owner-only verification status/send; never activates a customer.'

    def add_arguments(self, parser):
        parser.add_argument('--owner', required=True, help='Owner username')
        parser.add_argument('--customer', required=True, help='Customer public UUID')
        parser.add_argument('--send', action='store_true')

    def handle(self, *args, **options):
        try:
            actor=User.objects.get(username=options['owner'],is_superuser=True,is_active=True)
            result=send_for_customer(actor,options['customer']) if options['send'] else {}
            user=with_verification(User.objects.all()).get(public_id=options['customer'])
            self.stdout.write(json.dumps({**result,**summary(user)},default=str))
        except (User.DoesNotExist, ValidationError, PermissionDenied) as exc:
            raise CommandError('Customer or active owner unavailable.' if isinstance(exc,User.DoesNotExist) else str(exc)) from None

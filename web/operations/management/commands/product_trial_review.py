from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.core.exceptions import ObjectDoesNotExist, PermissionDenied, ValidationError
from billing.trials import decide


class Command(BaseCommand):
    help = 'Approve or decline a free trial using the owner queue rules.'

    def add_arguments(self, parser):
        parser.add_argument('action', choices=['approve', 'decline'])
        parser.add_argument('--owner', required=True)
        parser.add_argument('--request', required=True, type=int)
        parser.add_argument('--server', help='Optional server UUID. Default is automatic placement.')

    def handle(self, *args, **options):
        try:
            item = decide(get_user_model().objects.get(username=options['owner']), options['request'],
                          options['action'], options['server'])
        except (ObjectDoesNotExist, PermissionDenied, ValidationError) as exc:
            raise CommandError(str(exc)) from exc
        self.stdout.write(f'Request #{item.pk} {item.state} {item.host_label}'.strip())

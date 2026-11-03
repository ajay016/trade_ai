"""Trusted server CLI for the same account observer service used by owner pages."""
import json
import uuid
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError, PermissionDenied
from django.core.management.base import BaseCommand, CommandError
from django.core.serializers.json import DjangoJSONEncoder
from django.db import DatabaseError
from operations.controls import account_status, control_observer, ACTIONS
from operations.models import AccountWorker


class Command(BaseCommand):
    help = 'Owner account status/observer controls. Does not start trading, close positions or change risk.'

    def add_arguments(self, parser):
        parser.add_argument('action', choices=('status',)+ACTIONS)
        parser.add_argument('--owner', required=True, help='Existing active root username; requires trusted server OS access')
        parser.add_argument('--account', required=True, type=uuid.UUID, help='Product account UUID, not broker login')
        parser.add_argument('--component', choices=('observer','trading'), default='observer')
        parser.add_argument('--reason')
        parser.add_argument('--request-id', type=uuid.UUID, help='Reuse the same UUID to retry the identical operation')

    def handle(self, *args, **options):
        try:
            actor = get_user_model().objects.get(username=options['owner'])
            # Identical permissions to the UI service; browser MFA remains at
            # the web boundary, while this command requires trusted OS/DB access.
            if options['component'] == 'trading':
                raise ValidationError('TRADING_INTEGRATION_UNAVAILABLE: no trading operation was performed')
            if options['action'] == 'status':
                result = account_status(actor, options['account'])
            else:
                receipt, created = control_observer(actor, options['account'], options['action'],
                    options['request_id'] or uuid.uuid4(), options['reason'], source='cli')
                result = {'request_id':str(receipt.request_id), 'result':receipt.result_code,
                          'created':created, 'orders_sent':0, 'trading_changed':False}
            self.stdout.write(json.dumps(result, cls=DjangoJSONEncoder))
        except (ValidationError, PermissionDenied, AccountWorker.DoesNotExist, get_user_model().DoesNotExist) as exc:
            detail = ' '.join(exc.messages) if isinstance(exc, ValidationError) else 'Owner authorization or registered worker required'
            raise CommandError(detail) from None
        except DatabaseError:
            raise CommandError('PRODUCT_STORAGE_UNAVAILABLE: retry when PostgreSQL is reachable; no trading action performed') from None

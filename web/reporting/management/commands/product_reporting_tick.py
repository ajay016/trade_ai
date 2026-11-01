import json
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from trading.models import TradingAccount
from reporting.collection import collect_tick


class Command(BaseCommand):
    help = 'One bounded automatic product-reporting tick; no orders or controller lifecycle calls.'

    def add_arguments(self, parser):
        parser.add_argument('--account', required=True)
        parser.add_argument('--owner', required=True)
        parser.add_argument('--terminal-path', required=True)
        parser.add_argument('--interval', type=int, default=60)

    def handle(self, *args, **options):
        try:
            owner = get_user_model().objects.get(username=options['owner'])
            account = TradingAccount.objects.get(pk=options['account'])
            result = collect_tick(account, owner, options['terminal_path'], interval=options['interval'])
        except (get_user_model().DoesNotExist, TradingAccount.DoesNotExist, ValidationError, ValueError):
            raise CommandError('Reporting configuration invalid; check owner, account, terminal and interval') from None
        self.stdout.write(json.dumps(result))
        if result['status'] in ('COLLECTION_FAILED','TERMINAL_CHECK_FAILED','CAPTURE_UNAVAILABLE'):
            raise CommandError('Reporting failed; checkpoint retained; no orders or controller changes')

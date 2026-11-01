import json
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from trading.models import TradingAccount
from reporting.broker_import import moment
from reporting.reconciliation import audit_history


class Command(BaseCommand):
    help='Read-only captured history coverage/accounting audit; not a trading-day acceptance report.'
    def add_arguments(self, parser):
        parser.add_argument('--account',required=True)
        parser.add_argument('--start',required=True)
        parser.add_argument('--end',required=True)
    def handle(self,*args,**options):
        try:
            result=audit_history(TradingAccount.objects.get(pk=options['account']),moment(options['start']),moment(options['end']))
        except (ValidationError,ValueError,TradingAccount.DoesNotExist):
            raise CommandError('Invalid account or audit window; use ISO timestamps with timezone') from None
        self.stdout.write(json.dumps(result))

"""Trusted owner CLI equivalent of the account lot-settings screen."""
import json
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from trading.models import TradingAccount
from trading import lot_rules


class Command(BaseCommand):
    help = 'Read account lot rules or set channel sizing using the same stopped-worker checks as the panel. No orders.'

    def add_arguments(self, parser):
        parser.add_argument('action', choices=('status','channel-on','channel-off','reset-defaults'))
        parser.add_argument('--owner',required=True)
        parser.add_argument('--account',required=True)
        parser.add_argument('--revision',type=int)
        parser.add_argument('--confirm',action='store_true')

    def handle(self,*args,**options):
        try:
            actor=get_user_model().objects.get(username=options['owner'],is_active=True,is_superuser=True)
            account=TradingAccount.objects.get(pk=options['account'])
            if options['action']!='status':
                account=lot_rules.save(actor,account.pk,[r[0] for r in account.lot_overrides],
                    [r[1] for r in account.lot_overrides],options['revision'],options['confirm'],
                    reset=options['action']=='reset-defaults',channel_lot_increases=options['action']=='channel-on')
            self.stdout.write(json.dumps(dict(account_id=str(account.pk),revision=account.lot_revision,
                channel_lot_increases=account.channel_lot_increases,rows=lot_rules.rows(account),orders_sent=0)))
        except (get_user_model().DoesNotExist,TradingAccount.DoesNotExist,ValidationError,ValueError) as exc:
            raise CommandError(' '.join(exc.messages) if isinstance(exc,ValidationError)
                               else 'Active owner and valid account required.') from None

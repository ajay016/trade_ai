import getpass
import json
from django.contrib.auth import get_user_model
from django.core.exceptions import ObjectDoesNotExist, PermissionDenied, ValidationError
from django.core.management.base import BaseCommand, CommandError
from operations.enrollment import enroll, status, connect_once, set_retry_paused


class Command(BaseCommand):
    help = 'Enroll a managed demo account or verify its connection. Never sends orders.'

    def add_arguments(self, parser):
        parser.add_argument('action', choices=['enroll','connect','status','partner-check',
                                               'pause-verification','resume-verification'])
        parser.add_argument('--user', required=True)
        parser.add_argument('--account', required=True)

    def handle(self,*args,**options):
        try:
            actor = get_user_model().objects.get(username=options['user'])
            if options['action']=='enroll':
                # No password/login command-line switches: avoid shell history,
                # task definitions and process listings containing credentials.
                login = getpass.getpass('Broker account number (hidden): ')
                password = getpass.getpass('Broker password (hidden): ')
                result = enroll(actor,options['account'],login,password)
            elif options['action'] in ('pause-verification', 'resume-verification'):
                result = set_retry_paused(actor, options['account'], paused=options['action']=='pause-verification')
            elif options['action']=='partner-check':
                from operations.enrollment import account_access
                from trading.partner_verification import check
                account = account_access(actor, options['account'])
                result = {'partner_status': check(account.pk) or 'not_required', 'orders_sent': 0}
            elif options['action']=='connect':
                result = connect_once(actor,options['account'])
            else:
                result = status(actor,options['account'])
        except (PermissionDenied,ObjectDoesNotExist,ValidationError) as exc:
            raise CommandError(' '.join(exc.messages) if isinstance(exc,ValidationError) else 'Account access or preparation is unavailable') from None
        self.stdout.write(json.dumps(result,default=str))

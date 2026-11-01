"""Trusted local reporting import; does not connect to a broker or send orders."""
import json
from pathlib import Path
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError, ImproperlyConfigured
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction, IntegrityError
from trading.models import TradingAccount
from reporting.broker_import import import_capture, owner_report_account


def unique_object(pairs):
    result = {}
    for key,value in pairs:
        if key in result:
            raise ValueError('Duplicate JSON field')
        result[key] = value
    return result


class Command(BaseCommand):
    help = 'Import a private MT5 report into an exactly matched product account; zero orders.'

    def add_arguments(self, parser):
        parser.add_argument('--file',required=True)
        target = parser.add_mutually_exclusive_group(required=True)
        target.add_argument('--account',help='Existing product account UUID')
        target.add_argument('--register-owner-account',action='store_true')
        parser.add_argument('--owner',help='Existing active product superuser username')
        parser.add_argument('--broker',help='Broker name for explicit owner reporting registration')

    def handle(self,*args,**options):
        try:
            path = Path(options['file'])
            # manage.py runs from web/ for test isolation. Operator report paths
            # are documented relative to the repository, independent of that cwd.
            path = (path if path.is_absolute() else settings.BASE_DIR.parent/path).resolve()
            if not path.is_file() or path.stat().st_size > 20*1024*1024:
                raise CommandError('Report missing or over20MiB; use a shorter capture window')
            data = json.loads(path.read_text(encoding='utf-8'),object_pairs_hook=unique_object)
            # Registration and import share one transaction: invalid source data
            # cannot leave a new account, partial deals or a false checkpoint.
            with transaction.atomic():
                if options['register_owner_account']:
                    if not options['owner'] or not options['broker']:
                        raise CommandError('Owner registration needs --owner and --broker; never send a password')
                    owner = get_user_model().objects.get(username=options['owner'])
                    account = owner_report_account(owner,options['broker'],data)
                else:
                    account = TradingAccount.objects.get(pk=options['account'])
                snapshot,new_deals,created = import_capture(account,data)
            self.stdout.write(json.dumps({'status':'REPORT_IMPORTED' if created else 'REPORT_ALREADY_IMPORTED',
                'account':str(account.pk),'snapshot':str(snapshot.pk),'new_deals':new_deals,
                'captured_deals':snapshot.deal_count,'positions':len(snapshot.positions),
                'history_start':snapshot.window_start.isoformat(),'history_end':snapshot.window_end.isoformat(),
                'report_file':str(path),
                'orders_sent':0,'controller_changed':False}))
        except ValidationError as exc:
            raise CommandError('; '.join(exc.messages)) from None
        except (ValueError,TypeError,KeyError,OverflowError,OSError,IntegrityError,ImproperlyConfigured,
                get_user_model().DoesNotExist,TradingAccount.DoesNotExist):
            raise CommandError('REPORT_NOT_IMPORTED: check the existing product owner/account, report format and fingerprint configuration; no partial import saved') from None

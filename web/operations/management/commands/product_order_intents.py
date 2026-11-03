import json
from django.contrib.auth import get_user_model
from django.core.exceptions import ObjectDoesNotExist,PermissionDenied,ValidationError
from django.core.management.base import BaseCommand,CommandError
from operations.models import AccountOrderIntent
from operations.services import _root
from trading.models import TradingAccount


class Command(BaseCommand):
    help='Inspect rehearsal order intents. Does not submit, retry or reconcile broker orders.'

    def add_arguments(self,p):
        p.add_argument('action',choices=['status']);p.add_argument('--owner',required=True);p.add_argument('--account',required=True)

    def handle(self,*args,**o):
        try:
            actor=get_user_model().objects.get(username=o['owner']);_root(actor)
            TradingAccount.objects.get(pk=o['account'])
            rows=AccountOrderIntent.objects.filter(account_id=o['account']).order_by('-created_at')[:100]
            self.stdout.write(json.dumps({'orders_enabled':False,'intents':list(rows.values(
                'id','allocation','operation','state','code','attempts','rehearsal','updated_at'))},default=str))
        except (ObjectDoesNotExist,PermissionDenied,ValidationError,ValueError):
            raise CommandError('Owner and valid account identifier required') from None

import json
from pathlib import Path
from django.contrib.auth import get_user_model
from django.core.exceptions import ObjectDoesNotExist,PermissionDenied,ValidationError
from django.core.management.base import BaseCommand,CommandError
from operations.signal_inbox import route,import_batch,replay_once
from operations.models import SignalDelivery
from operations.services import _root


class Command(BaseCommand):
    help='Replay-only account message transport. No Telegram connection or orders.'

    def add_arguments(self,p):
        p.add_argument('action',choices=['route','import','replay','status'])
        p.add_argument('--owner',required=True)
        p.add_argument('--stream',required=True)
        p.add_argument('--account')
        p.add_argument('--disable',action='store_true')
        p.add_argument('--file')

    def handle(self,*args,**o):
        try:
            actor=get_user_model().objects.get(username=o['owner']);_root(actor)
            if o['action']=='route':
                row=route(actor,o['stream'],o['account'],not o['disable'])
                result={'status':'REPLAY_ROUTE_SAVED','enabled':row.enabled,'orders_sent':0}
            elif o['action']=='import':
                if not o['file']:raise ValidationError('A local replay JSON file is required')
                with Path(o['file']).open('rb') as source:content=source.read(2*1024*1024+1)
                result=import_batch(actor,o['stream'],content)
            elif o['action']=='replay':result=replay_once(actor,o['account'],o['stream'])
            else:
                rows=SignalDelivery.objects.filter(envelope__stream__name=o['stream'])
                if o['account']:rows=rows.filter(account_id=o['account'])
                from django.db.models import Count
                result={'counts':list(rows.values('state').annotate(count=Count('pk'))),'orders_enabled':False}
            self.stdout.write(json.dumps(result))
        except (ObjectDoesNotExist,PermissionDenied,ValidationError,ValueError,OSError):
            raise CommandError('Replay configuration or envelope rejected; no trading actions') from None

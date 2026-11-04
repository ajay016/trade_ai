import json
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand,CommandError
from django.core.exceptions import ValidationError,PermissionDenied
from trading.catalogue import save_entry
from trading.models import BrokerServer


class Command(BaseCommand):
    help='Manage registration catalogue only; never connects or places trades.'
    def add_arguments(self,parser):
        parser.add_argument('action',choices=['list','save'])
        parser.add_argument('--owner',required=True)
        parser.add_argument('--broker');parser.add_argument('--server')
        parser.add_argument('--environment',choices=['demo','live'])
        parser.add_argument('--disabled',action='store_true')
    def handle(self,*args,**o):
        try:
            actor=get_user_model().objects.get(username=o['owner'],is_active=True,is_superuser=True)
            if o['action']=='save':
                row=save_entry(actor,o['broker'],o['server'],o['environment'],not o['disabled'])
                result={'id':str(row.pk),'active':row.active,'orders_sent':0}
            else:result={'brokers':list(BrokerServer.objects.values('id','broker','server','environment','active'))}
        except (get_user_model().DoesNotExist,ValidationError,PermissionDenied) as exc:
            raise CommandError('; '.join(exc.messages) if isinstance(exc,ValidationError) else 'Owner required') from None
        self.stdout.write(json.dumps(result,default=str))

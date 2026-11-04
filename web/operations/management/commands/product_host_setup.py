import json
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand,CommandError
from django.core.exceptions import ValidationError,PermissionDenied
from operations.host_setup import save_host
from operations.models import WorkerHost
from operations.services import _root


class Command(BaseCommand):
    help='Owner hosting catalogue; does not install services or start any worker.'
    def add_arguments(self,p):
        p.add_argument('action',choices=['list','save']);p.add_argument('--owner',required=True)
        p.add_argument('--name');p.add_argument('--label');p.add_argument('--capacity',type=int,default=1)
        p.add_argument('--concurrency',type=int,default=1)
    def handle(self,*args,**o):
        try:
            actor=get_user_model().objects.get(username=o['owner']);_root(actor)
            if o['action']=='save':
                row=save_host(actor,o['name'],o['label'],o['capacity'],o['concurrency'])
                result={'host':row.name,'label':row.label,'orders_sent':0}
            else:result={'hosts':[{'name':h.name,'label':h.label,'capacity':h.capacity,'concurrency':h.concurrency} for h in WorkerHost.objects.all()]}
        except (ValidationError,PermissionDenied,get_user_model().DoesNotExist,TypeError) as exc:
            raise CommandError('; '.join(exc.messages) if isinstance(exc,ValidationError) else 'Check owner and host fields') from None
        self.stdout.write(json.dumps(result))

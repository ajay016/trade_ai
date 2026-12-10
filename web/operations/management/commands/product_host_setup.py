import json
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand,CommandError
from django.core.exceptions import ValidationError,PermissionDenied
from operations.host_setup import save_host,resize_host
from operations.models import WorkerHost
from operations.services import _root


class Command(BaseCommand):
    help='Owner hosting catalogue; does not install services or start any worker.'
    def add_arguments(self,p):
        p.add_argument('action',choices=['list','save','resize','invite','revoke','pin-template','install-command','release-presets','apply-preset','approve-pairing']);p.add_argument('--owner',required=True)
        p.add_argument('--code')
        p.add_argument('--preset',type=int)
        p.add_argument('--sha256');p.add_argument('--size',type=int);p.add_argument('--broker')
        p.add_argument('--previous',type=int)
        p.add_argument('--name');p.add_argument('--label');p.add_argument('--capacity',type=int,default=1)
        p.add_argument('--concurrency',type=int,default=1)
    def handle(self,*args,**o):
        try:
            actor=get_user_model().objects.get(username=o['owner']);_root(actor)
            if o['action']=='install-command':
                from operations.worker_release import installation_command
                self.stdout.write(installation_command())
                return
            if o['action']=='approve-pairing':
                from operations.remote_hosts import approve_pairing
                host=WorkerHost.objects.get(name=o['name'])
                approve_pairing(actor,host.pk,o['code'])
                result={'approved':host.name}
            elif o['action']=='release-presets':
                from operations.worker_release import compatible_presets
                result={'presets':[{'id':p.pk,'machine':p.template.host.name,'broker':p.template.broker,
                    'server':p.policy['settings']['expected_server']} for p in compatible_presets()]}
            elif o['action']=='apply-preset':
                from operations.worker_release import apply_reviewed_preset
                host=WorkerHost.objects.get(name=o['name'])
                result={'preset':apply_reviewed_preset(actor,host.pk,o['preset']).pk,'machine':host.name}
            elif o['action']=='save':
                row=save_host(actor,o['name'],o['label'],o['capacity'],o['concurrency'])
                result={'host':row.name,'label':row.label,'orders_sent':0}
            elif o['action'] in ('invite','revoke','pin-template'):
                from operations.remote_hosts import invite, revoke, pin_template
                host=WorkerHost.objects.get(name=o['name'])
                if o['action']=='invite':
                    result={'invitation':invite(actor,host.pk),'valid_minutes':10}
                elif o['action']=='revoke':
                    revoke(actor,host.pk)
                    result={'revoked':True}
                else:
                    result={'template':str(pin_template(actor,host,o['broker'],o['sha256'],o['size']).pk)}
            elif o['action']=='resize':
                row=resize_host(actor,o['name'],o['capacity'],o['previous'])
                result={'host':row.name,'capacity':row.capacity}
            else:
                from worker_gateway.models import HostConnection
                enrolled=set(HostConnection.objects.filter(worker__active=True).values_list('host_id',flat=True))
                result={'hosts':[{'name':h.name,'label':h.label,'capacity':h.capacity,'concurrency':h.concurrency,
                                  'occupied':h.used_slots(),'reserved':h.bookings.count(),'enrolled':h.pk in enrolled,
                                  'last_heartbeat':h.heartbeat_at.isoformat() if h.heartbeat_at else None}
                                 for h in WorkerHost.objects.all()]}
        except (WorkerHost.DoesNotExist,ValidationError,PermissionDenied,get_user_model().DoesNotExist,TypeError) as exc:
            raise CommandError('; '.join(exc.messages) if isinstance(exc,ValidationError) else 'Check owner and host fields') from None
        self.stdout.write(json.dumps(result))

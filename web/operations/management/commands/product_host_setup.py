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
        p.add_argument('action',choices=['review-placement','allocate-across-servers','transfer','rollback-transfer','update-kit','list','save','resize','check-worker','drain','resume-admission','retry-setup','invite','revoke','pin-template','install-command','setup-command','update-command','release-presets','apply-preset','approve-pairing']);p.add_argument('--owner',required=True)
        p.add_argument('--notice', type=int)
        p.add_argument('--approval')
        from uuid import UUID
        p.add_argument('--account',type=UUID)
        p.add_argument('--move',type=UUID)
        p.add_argument('--output')
        p.add_argument('--code')
        p.add_argument('--preset',type=int)
        p.add_argument('--sha256');p.add_argument('--size',type=int);p.add_argument('--broker')
        p.add_argument('--previous',type=int)
        p.add_argument('--name');p.add_argument('--label');p.add_argument('--capacity',type=int,default=1)
        p.add_argument('--concurrency',type=int,default=1)
    def handle(self,*args,**o):
        try:
            actor=get_user_model().objects.get(username=o['owner']);_root(actor)
            if o['action'] in ('review-placement','allocate-across-servers'):
                from operations.distribution import review, distribute
                result = (review(actor,o['notice']) if o['action']=='review-placement' else
                          distribute(actor,o['notice'],o['approval']))
                self.stdout.write(json.dumps(result))
                return
            if o['action'] in ('transfer','rollback-transfer'):
                from operations.host_transfer import start,cancel
                from operations.models import TerminalTransfer
                from trading.models import TradingAccount
                if o['action']=='transfer' and (not o['account'] or not o['name']):
                    raise CommandError('Supply the account UUID and destination server name.')
                if o['action']=='rollback-transfer' and not o['move']:
                    raise CommandError('Supply the transfer UUID.')
                try:
                    move=start(actor,o['account'],o['name']) if o['action']=='transfer' else cancel(actor,o['move'])
                except TerminalTransfer.DoesNotExist:
                    raise CommandError('Unknown transfer.') from None
                except TradingAccount.DoesNotExist:
                    raise CommandError('Unknown trading account.') from None
                self.stdout.write(json.dumps({'transfer':str(move.pk),'state':move.get_phase_display()}))
                return
            if o['action']=='update-kit':
                from pathlib import Path
                from operations.worker_release import update_kit
                if not o['output']:
                    raise CommandError('Supply an unused output zip path.')
                payload = update_kit(actor, WorkerHost.objects.get(name=o['name']))
                with Path(o['output']).open('xb') as stream:
                    stream.write(payload)
                self.stdout.write('Update kit exported.')
                return
            if o['action'] in ('setup-command','update-command'):
                from operations.worker_release import setup_command
                host=None
                if o['action']=='update-command':
                    host=WorkerHost.objects.filter(name=o['name']).first()
                    if not host:
                        raise CommandError('Supply the enrolled machine identifier with --name.')
                self.stdout.write(setup_command(actor, host))
                return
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
            elif o['action']=='check-worker':
                from operations.server_health import request_check
                host = WorkerHost.objects.get(name=o['name'], hostconnection__worker__active=True)
                row = request_check(actor, host.pk)
                result = {'check':str(row.challenge), 'requested_at':row.requested_at.isoformat()}
            elif o['action']=='retry-setup':
                from operations.models import PendingAccountSetup
                from operations.pending_setup import retry_setup
                try:
                    job = retry_setup(actor, o['account'])
                except PendingAccountSetup.DoesNotExist:
                    raise CommandError('Unknown setup request.') from None
                result = {'account':str(job.pk), 'state':job.state, 'retry_at':job.retry_at.isoformat()}
            elif o['action'] in ('drain','resume-admission'):
                from operations.host_setup import set_host_drain
                row = set_host_drain(actor, o['name'], o['action'] == 'drain')
                result = {'host':row.name, 'draining':row.draining}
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
                result={'hosts':[{'name':h.name,'label':h.label,'order':h.registration_order,'capacity':h.capacity,'concurrency':h.concurrency,
                                  'draining':h.draining,'occupied':h.used_slots(),'reserved':h.bookings.count(),'enrolled':h.pk in enrolled,
                                  'last_heartbeat':h.heartbeat_at.isoformat() if h.heartbeat_at else None}
                                 for h in WorkerHost.objects.order_by('registration_order')]}
        except (WorkerHost.DoesNotExist,ValidationError,PermissionDenied,get_user_model().DoesNotExist,TypeError) as exc:
            raise CommandError('; '.join(exc.messages) if isinstance(exc,ValidationError) else 'Check owner and host fields') from None
        self.stdout.write(json.dumps(result))

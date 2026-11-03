"""Trusted server operator provisioning; never accepts secrets over a web form."""
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.core.exceptions import ValidationError, ImproperlyConfigured
from trading.models import TradingAccount
from operations.models import SignalStream
from worker_gateway.models import Worker, Credential
from worker_gateway.security import issue_key, revoke, SCOPES


class Command(BaseCommand):
    help='Create scoped private worker credentials or revoke a key. Does not start a worker.'
    def add_arguments(self,p):
        p.add_argument('action',choices=['create-worker','create-publisher','issue','revoke','list'])
        p.add_argument('--label');p.add_argument('--account',action='append',default=[])
        p.add_argument('--stream',type=int,action='append',default=[])
        p.add_argument('--worker');p.add_argument('--key');p.add_argument('--scope',action='append',default=[])
        p.add_argument('--days',type=int,default=30)
    def handle(self,*args,**o):
        try:
            if o['action']=='list':
                for k in Credential.objects.select_related('worker').order_by('created_at'):
                    self.stdout.write(f'{k.id} worker={k.worker_id} active={k.active} scopes={k.scopes} expires={k.expires_at.isoformat()}')
            elif o['action']=='create-publisher':
                if not o['label'] or len(o['label'])>80 or not o['stream'] or o['account']:
                    raise CommandError('Provide label and existing stream IDs; publishers have no account assignments')
                with transaction.atomic():
                    rows=list(SignalStream.objects.filter(pk__in=o['stream']))
                    if len(rows)!=len(set(o['stream'])):raise CommandError('Every stream ID must exist')
                    worker=Worker.objects.create(label=o['label']);worker.streams.set(rows)
                self.stdout.write(f'PUBLISHER_CREATED {worker.pk}; no key or process started')
            elif o['action']=='create-worker':
                if not o['label'] or len(o['label'])>80 or not o['account']:raise CommandError('Provide label and at least one existing account UUID')
                with transaction.atomic():
                    rows=list(TradingAccount.objects.filter(pk__in=o['account']))
                    if len(rows)!=len(set(o['account'])):raise CommandError('Every account UUID must exist')
                    worker=Worker.objects.create(label=o['label']);worker.accounts.set(rows)
                self.stdout.write(f'WORKER_CREATED {worker.pk}; no key or process started')
            elif o['action']=='issue':
                worker=Worker.objects.get(pk=o['worker'])
                key,secret=issue_key(worker,o['scope'],o['days'])
                self.stdout.write(f'KEY_ID={key.pk}\nSHARED_SECRET={secret}\nStore privately now. Do not paste this into chat or logs.')
            else:
                revoke(o['key']);self.stdout.write('KEY_REVOKED')
        except (ValueError,TypeError,ValidationError,ImproperlyConfigured,Worker.DoesNotExist,Credential.DoesNotExist) as exc:
            raise CommandError('Invalid worker/key/scope or missing worker encryption configuration') from None

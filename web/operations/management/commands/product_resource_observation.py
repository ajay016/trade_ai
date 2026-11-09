import json,time
from uuid import uuid4
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError,PermissionDenied
from django.core.management.base import BaseCommand,CommandError
from operations import resource_observation as service
from operations.models import ResourceObservation


class Command(BaseCommand):
    help='Bounded local OS observation. No MT5 connection, orders, worker controls or capacity changes.'

    def add_arguments(self,p):
        p.add_argument('action',choices=['start','tick','stop','status','observe'])
        p.add_argument('--owner',required=True);p.add_argument('--run');p.add_argument('--request-id')
        p.add_argument('--seconds',type=int,default=300,choices=[30,60,300,900])
        p.add_argument('--interval',type=int,default=15,choices=[10,15,30])

    def handle(self,*args,**o):
        try:
            actor=get_user_model().objects.get(username=o['owner'])
            if o['action'] in ('start','observe'):
                run=service.start(actor,o['request_id'] or uuid4(),seconds=o['seconds'],interval=o['interval'])
                identifier=run.pk
            else:identifier=o['run']
            if o['action']=='tick':service.tick(actor,identifier)
            elif o['action']=='stop':service.stop(actor,identifier)
            elif o['action']=='observe':
                self.stderr.write(f'RESOURCE_OBSERVATION_STARTED run={identifier}; Ctrl+C stops observation only.')
                try:
                    while service.status(actor,identifier)['state']=='ACTIVE':
                        service.tick(actor,identifier)
                        if service.status(actor,identifier)['state']=='ACTIVE':time.sleep(1)
                except KeyboardInterrupt:
                    service.stop(actor,identifier)
                else:
                    # Persist a finished timer even when the status read saw expiry first.
                    service.tick(actor,identifier)
            result=service.status(actor,identifier)
        except (ValidationError,PermissionDenied,ValueError,TypeError,ResourceObservation.DoesNotExist,get_user_model().DoesNotExist):
            raise CommandError('RESOURCE_OBSERVATION_REQUEST_FAILED: verify owner, run, machine and observation window.') from None
        self.stdout.write(json.dumps(result,indent=2))

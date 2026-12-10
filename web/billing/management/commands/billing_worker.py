import json
import time
from django.core.management.base import BaseCommand, CommandError
from django.db import close_old_connections
from billing.jobs import tick


class Command(BaseCommand):
    help='Independent billing scheduler; never starts, stops or contacts trading workers.'

    def add_arguments(self,parser):
        parser.add_argument('--interval',type=int,default=60)
        parser.add_argument('--iterations',type=int,default=0,help='0 runs continuously')

    def handle(self,**options):
        if not 30<=options['interval']<=3600 or not 0<=options['iterations']<=10000:
            raise CommandError('Use interval 30..3600 seconds and iterations 0..10000.')
        count=0
        try:
            while True:
                close_old_connections()
                try:self.stdout.write(json.dumps(tick(),sort_keys=True))
                except Exception:self.stderr.write('Billing run failed; retrying at the next interval. Check database connectivity.')
                # Remote agents never receive the Exness reporting credentials.
                try:
                    from operations.models import WorkerHost
                    from trading.partner_verification import retry_due_partner_check
                    for host in WorkerHost.objects.filter(enabled=True,hostconnection__worker__active=True).iterator():
                        retry_due_partner_check(host)
                except Exception:
                    self.stderr.write('Remote partner checks deferred until the next interval.')
                count+=1
                if options['iterations'] and count>=options['iterations']:break
                time.sleep(options['interval'])
        except KeyboardInterrupt:self.stdout.write('Billing scheduler stopped; trading is unchanged.')

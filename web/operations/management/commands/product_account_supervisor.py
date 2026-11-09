import json
import time
from django.core.management.base import BaseCommand,CommandError
from operations.account_supervisor import Supervisor,host_lock


class Command(BaseCommand):
    help='Explicit host execution supervisor; may start approved account workers in their verified Demo/Real mode. Not the legacy controller.'

    def add_arguments(self,parser):
        parser.add_argument('--host',required=True,type=str)
        parser.add_argument('--config-dir',required=True)

    def handle(self,*args,**options):
        supervisor=Supervisor(options['host'],options['config_dir'])
        # Keep the same DB connection for the lifetime advisory lock. A lost
        # connection exits and fences owned children; no reconnect/relaunch loop.
        with host_lock(options['host']) as acquired:
            if not acquired:raise CommandError('HOST_SUPERVISOR_BUSY')
            try:
                previous=None
                while True:
                    result=supervisor.step()
                    if result!=previous:self.stdout.write(json.dumps(result));previous=result
                    time.sleep(2)
            except KeyboardInterrupt:
                self.stdout.write('SUPERVISOR_STOP_REQUESTED_POSITIONS_UNCHANGED')
            finally:supervisor.fence_owned()

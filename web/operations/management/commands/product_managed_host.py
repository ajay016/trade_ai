from django.contrib.auth import get_user_model
from django.conf import settings
from django.core.management.base import BaseCommand
from operations.managed_host import serve, recover_host, schedule_recovery, check_customer_accounts
from operations.models import WorkerHost
from operations.services import _root


class Command(BaseCommand):
    help = 'Run, recover or reload local services for explicitly activated accounts.'
    def add_arguments(self, parser):
        parser.add_argument('--host', required=True)
        owner = parser.add_mutually_exclusive_group(required=True)
        owner.add_argument('--owner')
        owner.add_argument('--owner-id', type=int)
        action = parser.add_mutually_exclusive_group()
        action.add_argument('--check', action='store_true')
        action.add_argument('--scheduled', action='store_true')
        action.add_argument('--recovery-task', choices=['Install','Disable','Status'])
        action.add_argument('--reload-services', action='store_true')
        parser.add_argument('--confirm-interruption', action='store_true')

    def handle(self, *args, **options):
        users = get_user_model().objects
        actor = users.get(pk=options['owner_id']) if options['owner_id'] else users.get(username=options['owner'])
        _root(actor)
        host = WorkerHost.objects.get(pk=options['host'])
        if options['reload_services']:
            from operations.host_reload import reload_services
            self.stdout.write(reload_services(host,actor,confirmed=options['confirm_interruption']))
        elif options['check']:
            recovery = recover_host(host, actor)
            if host.enabled and host.name == settings.LOCAL_MT5_NODE:
                from billing.models import PackageAccountChoice
                handled = check_customer_accounts(host)
                if handled:
                    recovery = f'Package activation requests processed: {handled}.'
                pending = PackageAccountChoice.objects.filter(selected=True, retry_at__isnull=False,
                    account__brokerenrollment__host=host).count()
                if pending:
                    retry = f'Package activations awaiting another check: {pending}.'
                    recovery = retry if recovery == 'ALL_ACCOUNTS_DISABLED' else f'{recovery} {retry}'
            self.stdout.write(recovery)
        elif options['recovery_task']:
            self.stdout.write(schedule_recovery(host, actor, options['recovery_task']))
        elif options['scheduled']:
            from operations.managed_host import active_controls
            if host.enabled and host.name == settings.LOCAL_MT5_NODE:
                from operations.terminal_capacity import release_stopped
                release_stopped(host)
                active = active_controls(host)
                if not active.exists():
                    from operations.local_transfer import process_local_moves
                    process_local_moves(host)
                    from operations.terminal_cleanup import process_cleanup
                    process_cleanup(host)
                    # A settled package can be the first reason to start this host.
                    check_customer_accounts(host)
                if active.exists():
                    serve(host.pk, actor)
        else:
            serve(host.pk, actor)

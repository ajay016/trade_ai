"""Trusted operator interface; no broker execution or legacy controller lifecycle."""
import json
import time
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.db import DatabaseError, close_old_connections
from trading.models import TradingAccount
from operations.models import WorkerHost, AccountWorker
from operations.fleet import register_host, register_slot, enqueue, status_rows, request_recheck
from operations.fleet_runtime import tick


class Command(BaseCommand):
    help = 'Manage isolated read-only account workers; never places orders or starts demo trading.'

    def add_arguments(self, parser):
        parser.add_argument('action', choices=['host', 'slot', 'enqueue', 'tick', 'run', 'status', 'recheck'])
        parser.add_argument('--host')
        parser.add_argument('--mode', choices=['simulation','mt5_readonly'], default='mt5_readonly')
        parser.add_argument('--capacity', type=int, default=1)
        parser.add_argument('--concurrency', type=int, default=1)
        parser.add_argument('--slot')
        parser.add_argument('--terminal-path')
        parser.add_argument('--account')
        parser.add_argument('--offset', type=int, default=0)

    def handle(self, *args, **o):
        try:
            action = o['action']
            if action == 'status':
                if o['offset'] < 0:
                    raise ValidationError('Offset must be nonnegative')
                result = status_rows(offset=o['offset'])
            elif action == 'host':
                host = register_host(o['host'] or '', o['mode'], o['capacity'], o['concurrency'])
                result = {'host':host.name, 'mode':host.mode, 'capacity':host.capacity, 'orders_sent':0}
            elif action == 'enqueue':
                worker, created = enqueue(TradingAccount.objects.get(pk=o['account']), o['mode'])
                result = {'account':str(worker.pk), 'state':worker.state, 'created':created, 'orders_sent':0}
            elif action == 'recheck':
                worker = request_recheck(o['account'])
                result = {'account':str(worker.pk), 'code':worker.code, 'orders_sent':0}
            else:
                host = WorkerHost.objects.get(name=o['host'])
                if action == 'slot':
                    account = TradingAccount.objects.get(pk=o['account'])
                    if account.environment not in ('demo','live') or host.mode != 'mt5_readonly':
                        raise ValidationError('CLI slots require a preconfigured registered-account terminal')
                    slot = register_slot(host, o['slot'] or '', o['terminal_path'] or '', account.broker, account.server, account.identity_fingerprint or '')
                    result = {'slot':slot.name, 'host':host.name, 'orders_sent':0}
                elif action == 'tick':
                    # The scheduled observer runs even when a supervisor loaded before an update is still serving.
                    from operations.terminal_capacity import release_stopped
                    release_stopped(host)
                    result = tick(host.pk)
                else:
                    self.stdout.write('READ_ONLY_FLEET: Ctrl+C stops this observer; trading and MT5 are unchanged.')
                    try:
                        while True:
                            try:
                                self.stdout.write(json.dumps(tick(host.pk)))
                            except DatabaseError:
                                close_old_connections()
                                self.stdout.write('FLEET_STORAGE_UNAVAILABLE: no new work; retrying.')
                                time.sleep(10)
                            time.sleep(5)
                    except KeyboardInterrupt:
                        self.stdout.write('READ_ONLY_FLEET_STOPPED')
                        return
            self.stdout.write(json.dumps(result))
        except (ValidationError, ValueError, TypeError, TradingAccount.DoesNotExist, WorkerHost.DoesNotExist, AccountWorker.DoesNotExist) as exc:
            raise CommandError('Fleet request invalid: '+(' '.join(exc.messages) if isinstance(exc, ValidationError) else 'check host/account and arguments')) from None
        except DatabaseError:
            raise CommandError('FLEET_STORAGE_UNAVAILABLE: retry after PostgreSQL is reachable; no orders sent') from None

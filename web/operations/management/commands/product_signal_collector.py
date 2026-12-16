"""Linux supervisor for an owner-prepared, publish-only Telegram connection."""
import json
import subprocess
import time
from pathlib import Path
from tempfile import TemporaryDirectory

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand
from django.db import close_old_connections

from operations.publisher_setup import (
    TELEGRAM_FIELDS, prepared_publisher, telegram_process, validate_collector,
)
from worker_gateway.security import cipher


def readiness():
    if not settings.WORKER_GATEWAY_ENABLED or not settings.LIVE_SIGNALS_ENABLED:
        return 'gateway_disabled', None
    _, env = telegram_process()
    if not all(env.get(name) for name in TELEGRAM_FIELDS):
        return 'waiting_for_telegram_settings', None
    folder = settings.BASE_DIR.parent / 'data/product_platform/telegram_collector'
    if (folder / 'collector.stop').exists():
        return 'stopped_by_owner', None
    if not (folder / 'telegram.session').is_file() or (folder / 'web-login.json').exists():
        return 'waiting_for_telegram_login', None
    return prepared_publisher()


def collect_prepared(routes, key, sleep=time.sleep):
    origin = settings.REMOTE_WORKER_ORIGIN
    validate_collector(routes, origin, key.pk)
    interpreter, env = telegram_process()
    # No database credentials, account keys or long-lived secret files in the child.
    env['PRODUCT_PUBLISHER_HMAC_SECRET'] = cipher().decrypt(key.encrypted_secret.encode()).decode()
    with TemporaryDirectory() as folder:
        path = Path(folder) / 'routes.json'
        path.write_text(json.dumps(routes), encoding='utf-8')
        args = [interpreter, '-m', 'trading_app.services.p2_product_collector', 'run',
                '--key-id', str(key.pk), '--origin', origin, '--routes', str(path)]
        child = subprocess.Popen(args, cwd=settings.BASE_DIR.parent, env=env, stdin=subprocess.DEVNULL)
        try:
            while child.poll() is None:
                sleep(5)
                close_old_connections()
                _, current = readiness()
                if not current or current[0] != routes or current[1].pk != key.pk:
                    # End delivery on revocation. The durable outbox stays with its original routes.
                    return
        finally:
            if child.poll() is None:
                child.terminate()
                try:
                    child.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    child.kill()
                    child.wait()


class Command(BaseCommand):
    help = 'Use only the signed-in Telegram session and the owner-prepared publisher. Never issue keys.'

    def add_arguments(self, parser):
        parser.add_argument('--check', action='store_true', help='Report prerequisites without starting collection.')

    def handle(self, *args, **options):
        previous = None
        while True:
            close_old_connections()
            try:
                status, config = readiness()
                if status != previous:
                    self.stdout.write(status)
                    previous = status
                if options['check']:
                    return
                if config:
                    collect_prepared(*config)
                    previous = None
            except ValidationError:
                if previous != 'configuration_rejected':
                    self.stderr.write('configuration_rejected')
                    previous = 'configuration_rejected'
                if options['check']:
                    return
            time.sleep(10)

"""Remove only exports made by the central server for a committed deletion."""
from datetime import timedelta
from functools import partial
import logging
import re
import stat

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from trading.models import TradingAccount
from .models import AccountManifestCleanup
from .transfer_files import checked


def _remove_exports(account_id):
    from .account_configuration import parse, runtime_root

    # The ordinary export is <uuid>.json. Approval and credential renewals
    # also publish <uuid>.<sha256>.json. Never use a prefix as a deletion rule.
    directory = checked(runtime_root() / 'configs')
    name = str(account_id)
    pattern = re.compile(re.escape(name) + r'(?:\.[0-9a-f]{64})?\.json')
    try:
        paths = list(directory.iterdir())
    except FileNotFoundError:
        return
    for path in paths:
        if not pattern.fullmatch(path.name):
            continue
        try:
            checked(path)
            info = path.lstat()
            if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_size > 32768:
                raise ValueError('Unsafe account export')
            value = parse(path.read_bytes())
            binding = value.get('binding')
            if not isinstance(binding, dict) or binding.get('account_id') != name:
                raise ValueError('Account export belongs to another registration')
            current = checked(path).lstat()
            if (info.st_dev, info.st_ino) != (current.st_dev, current.st_ino):
                raise ValueError('Account export changed during removal')
            path.unlink()
        except FileNotFoundError:
            # The Windows cleanup can share this directory in local deployments.
            continue


@transaction.atomic
def clean_manifest(account_id):
    job = AccountManifestCleanup.objects.select_for_update(skip_locked=True).filter(pk=account_id).first()
    if job is None:
        return
    try:
        if TradingAccount.objects.filter(pk=account_id).exists():
            raise ValueError('Registration still exists')
        _remove_exports(job.account_id)
    except (ValidationError, ValueError, OSError) as exc:
        issue = 'files' if isinstance(exc, OSError) else 'ownership'
        if issue != job.issue:
            logging.getLogger(__name__).warning('Account export cleanup deferred (%s)', issue)
        job.issue = issue
        job.retry_at = timezone.now() + timedelta(seconds=10 if issue == 'files' else 60)
        job.save(update_fields=['issue', 'retry_at'])
        return
    job.delete()


def schedule_manifest_cleanup(account_id):
    # In local Compose the native Windows host also drains deletion requests.
    # It can remove its terminal files, but cannot see the central Docker volume.
    if settings.LOCAL_COMPOSE and not settings.LOCAL_COMPOSE_CONTAINER:
        return
    # Even a second sweep inside a caller's outer transaction must wait for
    # commit. The job survives a crash between commit and this callback.
    transaction.on_commit(partial(clean_manifest, account_id), robust=True)


def retry_manifest_cleanup(*, account_id, limit):
    due = AccountManifestCleanup.objects.filter(retry_at__lte=timezone.now())
    if account_id is not None:
        due = due.filter(pk=account_id)
    for key in due.order_by('retry_at', 'pk').values_list('pk', flat=True)[:limit]:
        schedule_manifest_cleanup(key)

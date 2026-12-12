"""Serialize account lifecycle changes without holding a SQL transaction across MT5 calls."""
from contextlib import contextmanager
from hashlib import sha256

from django.core.exceptions import ValidationError
from django.db import connection

@contextmanager
def account_change(account_id, *, deleting=False):
    key = int.from_bytes(sha256(('account-lifecycle:' + str(account_id)).encode()).digest()[:8], 'big', signed=True)
    with connection.cursor() as cursor:
        cursor.execute('SELECT pg_try_advisory_lock(%s)', [key])
        if not cursor.fetchone()[0]:
            raise ValidationError('Another change is in progress for this account. Wait for it to finish and try again.')
    try:
        if not deleting:
            from operations.deletion_check import require_not_deleting
            require_not_deleting(account_id)
        yield
    finally:
        with connection.cursor() as cursor:
            cursor.execute('SELECT pg_advisory_unlock(%s)', [key])

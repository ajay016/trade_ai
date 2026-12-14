"""Synthetic capacity fixture used only inside celery_acceptance's fresh database."""
from datetime import timedelta
import hashlib
import hmac
import json
from math import ceil
from time import monotonic
from uuid import uuid4

from cryptography.fernet import Fernet
from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import connection, transaction
from django.utils import timezone

from billing.background import control, execute
from billing.models import BackgroundJob, Subscription
from operations.fleet import register_host
from operations.models import AccountWorker, BrokerEnrollment, BrokerTerminalTemplate, PendingAccountSetup, SetupPlacementEvent
from trading.models import PartnerAdmission, TradingAccount
from worker_gateway.models import HostConnection, Worker


def seed(plan, lower, upper):
    users = get_user_model()
    customers = users.objects.bulk_create([
        users(username=f"wait-{n}", email=f"wait-{n}@example.invalid") for n in range(lower, upper)])
    now = timezone.now()
    Subscription.objects.bulk_create([
        Subscription(owner=user, package=plan, slots=1, paid_through=now+timedelta(days=25)) for user in customers])
    key = Fernet(settings.WORKER_ENCRYPTION_KEY.encode())
    accounts, pending = [], []
    for number, user in enumerate(customers, start=lower):
        login = str(100000 + number)
        digest = hmac.new(settings.ACCOUNT_FINGERPRINT_KEY.encode(),
            json.dumps(["exness", "exness-real", login]).encode(), hashlib.sha256).hexdigest()
        account = TradingAccount(owner=user, label=user.username, broker="Exness", server="Exness-Real",
                                 environment="live", masked_login="***", pending_fingerprint=digest)
        accounts.append(account)
        details = [str(account.pk), str(user.pk), digest, login, "synthetic-fixture"]
        pending.append(PendingAccountSetup(account=account, protected_details=key.encrypt(json.dumps(details).encode()),
                                          retry_at=now, expires_at=now+timedelta(days=1)))
    TradingAccount.objects.bulk_create(accounts)
    # Reproduce admitted registrations without contacting the partner API.
    # MT5 login, final affiliation and trading permission remain unverified.
    PartnerAdmission.objects.bulk_create([
        PartnerAdmission(account=account, client_uid=uuid4(), checked_at=now) for account in accounts])
    AccountWorker.objects.bulk_create([AccountWorker(account=a) for a in accounts])
    PendingAccountSetup.objects.bulk_create(pending)


def exercise_load(owner, plan):
    from celery_acceptance import drain_and_switch, until
    assert connection.settings_dict["NAME"].startswith("test_tradehum_celery_")
    Subscription.objects.update(cancelled_at=timezone.now(), paid_through=timezone.now()-timedelta(days=5))
    host = register_host("synthetic", "mt5_readonly", 10, 1)
    BrokerTerminalTemplate.objects.create(host=host, actor=owner, broker="*", size=100)
    HostConnection.objects.create(host=host, worker=Worker.objects.create(label="synthetic"))
    previous = placed = 0
    # Hold reporting at a database read while capacity handles real queued
    # registrations. Partner admission and remote MT5 are simulated.
    for count in (50, 500, 1000):
        with transaction.atomic():
            seed(plan, previous, count)
        with transaction.atomic():
            host.capacity = placed + 10
            host.heartbeat_at = timezone.now()
            host.save(update_fields=["capacity", "heartbeat_at"])
            start = monotonic()
            execute("capacity", "legacy")
            legacy_duration = monotonic() - start
            expected = set(BrokerEnrollment.objects.values_list("pk", flat=True))
            assert len(expected) == placed + 10, (count, placed, len(expected))
            transaction.set_rollback(True)

        with transaction.atomic():
            host.heartbeat_at = timezone.now()
            host.save(update_fields=["capacity", "heartbeat_at"])
            control(owner, "celery", "capacity")
            start_at = timezone.now()
        # Poll from the host connection after COMMIT. A row creation timestamp
        # is earlier than visibility when a slow transaction is still open.
        placement_rows = SetupPlacementEvent.objects.filter(recorded_at__gte=start_at, reason="reserved_for_submission")
        until(lambda: placement_rows.count() == 10, "all 10 committed placement events")
        visible = (timezone.now() - start_at).total_seconds()
        print(f"{count} waiting / 10 slots: all reservations visible at {visible:.3f}s", flush=True)
        until(lambda: BrokerEnrollment.objects.count() == len(expected), f"{count} customers and 10 available slots")
        drained = (timezone.now() - start_at).total_seconds()
        print(f"{count} waiting / 10 slots: final enrollment visible at {drained:.3f}s", flush=True)
        assert set(BrokerEnrollment.objects.values_list("pk", flat=True)) == expected
        times = sorted((end-start_at).total_seconds() for end in BrokerEnrollment.objects.filter(
            created_at__gte=start_at).values_list("created_at", flat=True))
        assert len(times) == 10
        placement = sorted((at-start_at).total_seconds() for at in SetupPlacementEvent.objects.filter(
            recorded_at__gte=start_at, reason="reserved_for_submission").values_list("recorded_at", flat=True))
        assert len(placement) == 10
        for label, observations in (("reservation", placement), ("enrollment", times)):
            for percentile in (.5, .95, .99, 1):
                print(f"{count} waiting / 10 slots: {label} p{percentile*100:g} "
                      f"{observations[ceil(len(observations)*percentile)-1]:.3f}s", flush=True)
        print(f"Legacy batch {legacy_duration:.3f}s; identical assigned accounts", flush=True)
        assert visible < 5, "Committed slot placement exceeded 5 seconds"
        until(lambda: BackgroundJob.objects.filter(name="capacity", succeeded_at__gte=start_at).exists(), "batch receipt")
        drain_and_switch(owner, "legacy", "capacity")
        previous, placed = count, len(expected)

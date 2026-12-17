"""Exercise native Linux Celery entry points on isolated RabbitMQ and Windows PostgreSQL."""
import json
import os
from pathlib import Path
import secrets
import subprocess
import sys
from tempfile import TemporaryDirectory
import time
from uuid import uuid4

import psycopg
from psycopg import sql
from cryptography.fernet import Fernet
from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parents[2]
ROLES = ["finance", "capacity", "reporting", "communications", "beat"]


def until(check, description, timeout=120):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if check():
            return
        time.sleep(.2)
    raise AssertionError("Timed out waiting for " + description)


def drain_and_switch(owner, backend, group):
    from billing.background import control
    from django.core.exceptions import ValidationError

    def switch():
        try:
            control(owner, backend, group)
        except ValidationError as exc:
            if exc.messages == ["A job is running. Retry after it finishes."]:
                return False
            raise
        return True
    until(switch, f"{group} to finish before switching to {backend}")


def sandbox_replay(owner, plan):
    from decimal import Decimal
    from unittest.mock import patch
    from django.contrib.auth import get_user_model
    from django.test import override_settings
    from django.utils import timezone
    from billing.commercial import choose_plan
    from billing.crypto import checkout, verify_payment
    from billing.customer_access import set_membership
    from billing.models import CryptoPayment
    from billing.services import entitlement

    customer = get_user_model().objects.create_user("payment", "sandbox@example.invalid", email_verified_at=timezone.now())
    with override_settings(NOWPAYMENTS_ENABLED=True, NOWPAYMENTS_ENVIRONMENT="sandbox",
            NOWPAYMENTS_API_KEY="fixture", NOWPAYMENTS_IPN_SECRET="fixture",
            NOWPAYMENTS_PUBLIC_URL="https://sandbox.example.test"):
        set_membership(owner, "sandbox", customer.email, add=True)
        sub = choose_plan(customer, plan.pk)
        invoice = sub.invoices.get()
        with patch("billing.nowpayments.merchant_currencies", return_value={"usdtbsc"}), \
                patch("billing.nowpayments.minimum_payment", return_value=Decimal("1")), patch("billing.nowpayments.api",
                return_value={"id": "8001", "invoice_url": "https://sandbox.nowpayments.io/payment/?iid=8001"}):
            item = checkout(customer, invoice.pk, network="usdtbsc")
        boundary = None
        for index, (status, received) in enumerate([("waiting", 0), ("partially_paid", 4), ("finished", 0),
                                                    ("finished", 25), ("finished", 25), ("waiting", 0)]):
            payload = dict(invoice_id="8001", payment_id="901", order_id=str(item.pk), price_amount="25",
                           price_currency="usd", pay_amount="25", pay_currency="usdtbsc",
                           actually_paid=str(received), payment_status=status)
            with patch("billing.nowpayments.api", return_value=payload):
                verify_payment(item.pk, "901", event_digest=f"{min(index, 3) if index < 5 else index:064x}")
            invoice.refresh_from_db()
            sub.refresh_from_db()
            if index < 3:
                assert invoice.paid_at is None
            else:
                assert invoice.test_settlement and entitlement(sub)["state"] == "paid"
                boundary = boundary or sub.paid_through
                assert sub.paid_through == boundary
        assert not CryptoPayment.objects.filter(credited=True).exists()
    print("PASS sandbox receipt ordering, duplicate settlement and unfunded checks during broker outage", flush=True)


def scenario(compose, db):
    from django.contrib.auth import get_user_model
    from django.core.exceptions import ValidationError
    from django.utils import timezone
    from billing.background import control, request_work
    from billing.job_groups import GROUPS
    from billing.models import BackgroundJob, Invoice, PackageVersion, Subscription

    assert dict(BackgroundJob.objects.values_list("name", "backend")) == dict.fromkeys(GROUPS, "celery")
    owner = get_user_model().objects.create_superuser("scheduler-owner", "owner@example.invalid")
    until(lambda: BackgroundJob.objects.exclude(succeeded_at=None).count() == len(GROUPS), "all seven real jobs")
    print("PASS fresh migration and all seven Beat jobs without manual cutover", flush=True)

    plan = PackageVersion.objects.create(name="Acceptance", mode="fixed", bundle_size=1, price=25)
    compose("stop", "rabbitmq")
    sandbox_replay(owner, plan)
    before = BackgroundJob.objects.get(pk="capacity").succeeded_at
    assert request_work("capacity")
    compose("start", "rabbitmq")
    until(lambda: BackgroundJob.objects.filter(pk="capacity", succeeded_at__gt=before, requested_at=None).exists(),
          "committed capacity request after broker restart")
    print("PASS broker outage recovery", flush=True)

    # Use a private test SMTP server that accepts a connection and withholds its
    # greeting. While the sender is awaiting the provider, capacity must progress.
    from django.db import transaction
    from operations.models import CapacityDelivery, CapacityNotice, CapacitySettings
    notice = CapacityNotice.objects.create(owner=owner, stage="signup", required=1)
    destinations = [f"slow-{n}@example.invalid" for n in range(4)]
    with transaction.atomic():
        # The sender drops queued destinations removed from notification settings.
        # Enroll the fixture recipients in this disposable database before dispatch.
        CapacitySettings.objects.update_or_create(pk=1, defaults={
            "email_enabled": True, "extra_emails": "\n".join(destinations)})
        for destination in destinations:
            CapacityDelivery.objects.create(notice=notice, destination=destination,
                                           channel="email", retry_at=timezone.now())
        request_work("capacity_mail")
    deliveries = CapacityDelivery.objects.filter(notice=notice)
    until(lambda: deliveries.filter(delivery_started_at__isnull=False).exists(), "blocked SMTP")
    start = timezone.now()
    request_work("capacity")
    until(lambda: BackgroundJob.objects.filter(pk="capacity", succeeded_at__gte=start).exists(),
          "capacity during SMTP timeout")
    assert deliveries.filter(sent_at=None, issue="").exists()
    until(lambda: deliveries.filter(sent_at=None, delivery_started_at__isnull=False,
          issue="Delivery unconfirmed. Review before retrying.", attempts=1).count() == len(destinations),
          "all SMTP timeouts held for review without automatic retries")
    print("PASS slow SMTP and ambiguous delivery isolated from capacity", flush=True)

    # Block new invoices, but allow the package-change job on the same
    # single-consumer queue to read invoices and finish ahead of renewals.
    # A second session holds the completion row across the real invoice commit.
    drain_and_switch(owner, "legacy", "renewals")
    customer = get_user_model().objects.create_user("renewal", "renew@example.invalid")
    sub = Subscription.objects.create(owner=customer, package=plan, paid_through=timezone.now(), slots=1)
    for after_commit in (False, True):
        before = timezone.now()
        with psycopg.connect(**db) as domain, psycopg.connect(**db) as receipt:
            domain.execute("LOCK TABLE billing_invoice IN SHARE MODE")
            drain_and_switch(owner, "celery", "renewals")
            until(lambda: BackgroundJob.objects.filter(pk="renewals", started_at__gte=before).exists(), "worker claim")
            try:
                control(owner, "legacy", "renewals")
            except ValidationError:
                pass
            else:
                raise AssertionError("Cutover crossed an active claim")
            receipt.execute("SELECT name FROM billing_backgroundjob WHERE name='renewals' FOR UPDATE")
            if after_commit:
                domain.commit()
                until(lambda: Invoice.objects.filter(subscription=sub).exists(), "invoice commit")
            compose("kill", "-s", "SIGKILL", "celery-finance")
        compose("start", "celery-finance")
        until(lambda: BackgroundJob.objects.filter(pk="renewals", succeeded_at__gte=before).exists(), "worker recovery")
        assert Invoice.objects.filter(subscription=sub, paid_at=None).count() == 1
        if not after_commit:
            drain_and_switch(owner, "legacy", "renewals")
            customer = get_user_model().objects.create_user("second-renewal", "second@example.invalid")
            sub = Subscription.objects.create(owner=customer, package=plan, paid_through=timezone.now(), slots=1)
    print("PASS process killed before and after commit, rollback fence and duplicate invoice check", flush=True)
    drain_and_switch(owner, "legacy", "all")
    from celery_load import exercise_load
    with psycopg.connect(**db) as slow:
        slow.execute("LOCK TABLE billing_billingprogress IN ACCESS EXCLUSIVE MODE")
        start_at = timezone.now()
        control(owner, "celery", "statements")
        until(lambda: BackgroundJob.objects.filter(pk="statements", started_at__gte=start_at).exists(),
              "blocked reporting job")
        exercise_load(owner, plan)
        assert not BackgroundJob.objects.filter(pk="statements", succeeded_at__gte=start_at).exists()
    print("PASS pending setup remained available while reporting was blocked", flush=True)


def main():
    from contextlib import closing
    run_id = uuid4().hex[:12]
    name = "test_tradehum_celery_" + run_id
    admin = dotenv_values(ROOT / "web/.env")
    lab = dotenv_values(ROOT / "deploy/phase1/.env")
    if admin.get("WEB_DB_HOST", "localhost") not in {"localhost", "127.0.0.1", "::1"}:
        raise SystemExit("Local Windows PostgreSQL is required.")
    db = dict(host="127.0.0.1", port=lab["WEB_DB_PORT"], dbname=name,
              user="tradehum_phase1", password=lab["WEB_DB_PASSWORD"])
    broker_pass = secrets.token_hex(32)
    env = dict(WEB_DB_NAME=name, WEB_DB_USER=db["user"], WEB_DB_PASSWORD=db["password"],
               WEB_DB_PORT=db["port"], WEB_TEST_DB_NAME=name+"_unit", WEB_DEBUG="1",
               WEB_ACCOUNT_FINGERPRINT_KEY=secrets.token_hex(32), WEB_WORKER_ENCRYPTION_KEY=Fernet.generate_key().decode(),
               WEB_SECRET_KEY=secrets.token_hex(40), WEB_IDENTITY_EMAIL_ENABLED="0", WEB_BILLING_EMAIL_ENABLED="0",
               WEB_EMAIL_HOST="slow-smtp", WEB_EMAIL_PORT="2525", WEB_EMAIL_USE_TLS="0",
               WEB_EMAIL_USER="", WEB_EMAIL_PASSWORD="", WEB_LIVE_SIGNALS_ENABLED="0",
               EXN_API_BASE_URL="", EXN_API_KEY="", EXN_PRIVATE_KEY="",
               WEB_SIGNAL_FALLBACK_MODE="off", WEB_CAPACITY_TELEGRAM_BOT_TOKEN="", WEB_NOWPAYMENTS_ENABLED="0")
    os.environ.update(env, WEB_DB_HOST=db["host"], DJANGO_SETTINGS_MODULE="config.settings")
    sys.path.insert(0, str(ROOT / "web"))
    import django
    django.setup()
    from django.db import connections

    base = dict(image="tradehum-celery:acceptance",
                environment=dict(env, WEB_DB_HOST="host.docker.internal",
                    WEB_CELERY_BROKER_URL=f"amqp://fixture:{broker_pass}@rabbitmq:5672/fixture"))
    services = {f"celery-{role}": dict(base) for role in ROLES}
    services["migrate"] = base
    smtp_fixture = ("from socketserver import BaseRequestHandler, ThreadingTCPServer\n"
                    "from time import sleep\n"
                    "class Slow(BaseRequestHandler):\n"
                    "    def handle(self): sleep(20)\n"
                    "ThreadingTCPServer(('0.0.0.0', 2525), Slow).serve_forever()")
    services["slow-smtp"] = dict(image=base["image"], command=["python", "-c", smtp_fixture], networks=["jobs"])

    services["rabbitmq"] = dict(environment=dict(RABBITMQ_DEFAULT_USER="fixture",
                        RABBITMQ_DEFAULT_PASS=broker_pass, RABBITMQ_DEFAULT_VHOST="fixture"))
    with closing(psycopg.connect(host=db["host"], port=db["port"], dbname="postgres",
            user=admin["WEB_DB_USER"], password=admin["WEB_DB_PASSWORD"], autocommit=True)) as manager:
        manager.execute(sql.SQL("CREATE DATABASE {} OWNER tradehum_phase1 TEMPLATE template0").format(sql.Identifier(name)))
        try:
            with TemporaryDirectory() as tmp:
                override = Path(tmp) / "acceptance.json"
                override.write_text(json.dumps({"services": services}), encoding="utf-8")
                def compose(*args, capture=False):
                    return subprocess.run(["docker", "compose", "-p", "celery-check-"+run_id, "-f", "deploy/compose.yaml",
                        "-f", str(override), "--profile", "celery", *args], cwd=ROOT, timeout=600, check=True,
                        capture_output=capture, text=True)
                try:
                    compose("build", "migrate")
                    compose("up", "-d", "--no-build", "slow-smtp", *["celery-"+role for role in ROLES])
                    users = compose("exec", "-T", "rabbitmq", "rabbitmqctl", "-q", "list_users",
                                    "--formatter=json", capture=True)
                    assert json.loads(users.stdout) == [{"user": "fixture", "tags": []}], users.stdout
                    perms = compose("exec", "-T", "rabbitmq", "rabbitmqctl", "-q", "list_user_permissions",
                                    "fixture", "--formatter=json", capture=True)
                    assert [p["vhost"] for p in json.loads(perms.stdout)] == ["fixture"]
                    print("PASS broker identity limited to fixture vhost with no administrative tags", flush=True)
                    scenario(compose, db)
                    compose("stats", "--no-stream")
                finally:
                    compose("down", "-v")
        finally:
            connections.close_all()
            manager.execute(sql.SQL("DROP DATABASE {} WITH (FORCE)").format(sql.Identifier(name)))


if __name__ == "__main__":
    main()

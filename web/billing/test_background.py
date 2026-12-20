from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from io import BytesIO
from importlib import import_module
from unittest.mock import patch

from django.apps import apps
from django.contrib.auth import get_user_model
from django.contrib.staticfiles.testing import StaticLiveServerTestCase
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import connection, connections, transaction
from django.test import TransactionTestCase, override_settings
from django.utils import timezone

from operations.delivery import process_outbox, review_rows, retry_delivery
from operations.models import CapacityDelivery, CapacityNotice
from .background import control, execute, fence, request_work, status
from .job_groups import GROUPS
from .jobs import tick
from .models import BackgroundJob, BillingAudit, BillingRun, Invoice, Subscription, PackageVersion


@override_settings(BACKGROUND_BROKER_URL="amqp://fixture:fixture@localhost/fixture")
class FreshSchedulerTests(TransactionTestCase):
    def initialize(self):
        migration = import_module("billing.migrations.0039_fresh_celery_jobs")
        with connection.schema_editor() as editor:
            migration.initialize_jobs(apps, editor)

    def test_first_migrate_assigns_all_jobs_and_keeps_rollback(self):
        self.initialize()
        self.assertEqual(dict(BackgroundJob.objects.values_list("name", "backend")), dict.fromkeys(GROUPS, "celery"))
        self.assertEqual(tick()["status"], "NO_LEGACY_JOBS_CLAIMED")
        for name in GROUPS:
            self.assertIsNotNone(execute(name, "celery"))
            self.assertIsNone(execute(name, "celery"))
        BackgroundJob.objects.filter(pk="capacity").update(backend="legacy")
        self.initialize()
        self.assertEqual(BackgroundJob.objects.get(pk="capacity").backend, "legacy")

    @override_settings(BACKGROUND_BROKER_URL="")
    def test_no_broker_keeps_standalone_scheduler(self):
        self.initialize()
        self.assertFalse(BackgroundJob.objects.exists())
        self.assertIsNotNone(execute("capacity", "legacy"))

    def test_preexisting_account_keeps_previous_scheduler(self):
        get_user_model().objects.create_user("existing")
        self.initialize()
        self.assertFalse(BackgroundJob.objects.exists())

    def test_existing_billing_history_keeps_previous_scheduler(self):
        BillingRun.objects.create(finished_at=timezone.now(), summary={})
        self.initialize()
        self.assertFalse(BackgroundJob.objects.exists())

    def test_preserve_partial_rollout(self):
        BackgroundJob.objects.create(name="capacity", backend="legacy")
        self.initialize()
        self.assertEqual(dict(BackgroundJob.objects.values_list("name", "backend")), {"capacity": "legacy"})


@override_settings(REQUIRE_ROOT_MFA=False, REQUIRE_VERIFIED_EMAIL=False)
class BackgroundTests(TransactionTestCase):
    def setUp(self):
        users = get_user_model().objects
        self.owner = users.create_superuser("owner", "owner@example.test")
        self.customer = users.create_user("customer", "cust@example.test")

    @override_settings(LOCAL_COMPOSE=True)
    def test_local_compose_uses_live_worker_until_it_stops_polling(self):
        row = BackgroundJob.objects.create(name="capacity")
        self.assertIsNotNone(execute("capacity", "celery"))
        self.assertIsNone(execute("capacity", "legacy"))
        self.assertEqual(next(item.backend for item in status() if item.name == "capacity"), "celery")
        self.assertTrue(request_work("capacity"))
        control(self.owner, "retry", "capacity")
        self.assertIsNotNone(execute("capacity", "celery"))
        row.refresh_from_db()
        self.assertEqual(row.backend, "legacy")
        BackgroundJob.objects.filter(pk=row.pk).update(polled_at=timezone.now()-timedelta(minutes=2))
        self.assertFalse(request_work("capacity"))
        self.assertIsNotNone(execute("capacity", "legacy"))

    @override_settings(LOCAL_COMPOSE=True)
    def test_local_compose_respects_explicit_legacy_and_celery_choices(self):
        control(self.owner, "legacy", "all")
        self.assertIsNone(execute("changes", "celery"))
        self.assertFalse(request_work("changes"))
        self.assertIsNotNone(execute("changes", "legacy"))
        control(self.owner, "celery", "changes")
        self.assertIsNone(execute("changes", "legacy"))
        self.assertIsNotNone(execute("changes", "celery"))

    def test_outside_local_compose_a_poll_cannot_take_over_legacy(self):
        self.assertIsNone(execute("capacity", "celery"))
        self.assertFalse(request_work("capacity"))
        self.assertIsNotNone(execute("capacity", "legacy"))

    def test_checkout_renewal_and_cutover_replay(self):
        plan = PackageVersion.objects.create(name="Package", mode="fixed", bundle_size=1, price=25)
        sub = Subscription.objects.create(owner=self.customer, package=plan, slots=1,
                                          paid_through=timezone.now(), anchor_day=1)
        control(self.owner, "celery", "renewals")
        self.assertIsNone(execute("renewals", "legacy"))
        self.assertEqual(execute("renewals", "celery")["issued"], 1)
        self.assertIsNone(execute("renewals", "celery"))
        control(self.owner, "legacy", "renewals")
        self.assertIsNone(execute("renewals", "celery"))
        self.assertEqual(tick()["issued"], 0)
        self.assertEqual(list(Invoice.objects.values_list("subscription_id", "paid_at")), [(sub.pk, None)])

    def test_failure_backoff_and_event_committed_during_processing(self):
        control(self.owner, "celery", "capacity")
        with patch("billing.background.perform", side_effect=RuntimeError("private")):
            with self.assertRaises(RuntimeError):
                execute("capacity", "celery")
            self.assertIsNone(execute("capacity", "celery"))
        row = BackgroundJob.objects.get()
        self.assertEqual((row.issue, row.failures), ("RuntimeError", 1))
        with transaction.atomic():
            request_work("capacity")
            transaction.set_rollback(True)
        row.refresh_from_db()
        self.assertIsNone(row.requested_at)
        request_work("capacity")
        def wake_again(*args):
            request_work("capacity")
            return {}
        with patch("billing.background.perform", side_effect=wake_again):
            execute("capacity", "celery")
        row.refresh_from_db()
        self.assertIsNotNone(row.requested_at)
        self.assertIsNotNone(row.succeeded_at)
        self.assertEqual(row.failures, 0)

    def test_inflight_worker_blocks_switch_and_second_claim(self):
        control(self.owner, "celery", "all")
        def competing():
            try:
                self.assertIsNone(execute("changes", "celery"))
                with self.assertRaises(ValidationError):
                    control(self.owner, "legacy", "all")
            finally:
                connections.close_all()
        with fence("changes") as held, ThreadPoolExecutor(max_workers=1) as pool:
            self.assertTrue(held)
            pool.submit(competing).result(timeout=15)
        self.assertEqual(BackgroundJob.objects.filter(backend="celery").count(), len(GROUPS))
        control(self.owner, "legacy", "all")
        self.assertEqual(BackgroundJob.objects.filter(backend="legacy").count(), len(GROUPS))

    def test_all_job_families_run_and_legacy_skips_them(self):
        control(self.owner, "celery", "all")
        self.assertEqual(tick()["status"], "NO_LEGACY_JOBS_CLAIMED")
        for name in GROUPS:
            with self.subTest(name=name):
                self.assertIsNotNone(execute(name, "celery"))
                self.assertIsNone(execute(name, "celery"))
        self.assertEqual(BackgroundJob.objects.exclude(succeeded_at=None).count(), len(GROUPS))

    def test_interrupted_send_requires_owner_and_explicit_retry(self):
        notice = CapacityNotice.objects.create(owner=self.customer, stage="account", required=1)
        row = CapacityDelivery.objects.create(notice=notice, destination="fixture@example.test",
                                             channel="email", retry_at=timezone.now())
        def lose_ack(item):
            raise ConnectionResetError()
        process_outbox(CapacityDelivery.objects.all(), lose_ack, 1)
        process_outbox(CapacityDelivery.objects.all(), lambda _: self.fail("duplicate send"), 1)
        with self.assertRaises(ValidationError):
            retry_delivery(self.owner, "capacity", row.pk)
        CapacityDelivery.objects.update(delivery_started_at=timezone.now() - timedelta(minutes=6))
        self.assertEqual(review_rows("capacity").get(), row)
        with self.assertRaises(PermissionDenied):
            retry_delivery(self.customer, "capacity", row.pk)
        retry_delivery(self.owner, "capacity", row.pk)
        process_outbox(CapacityDelivery.objects.all(), lambda _: None, 1)
        row.refresh_from_db()
        self.assertEqual(row.attempts, 2)
        self.assertIsNotNone(row.sent_at)
        self.assertTrue(BillingAudit.objects.filter(actor=self.owner, action="notification_retry").exists())

    def test_panel_permissions_and_ajax_result(self):
        payload = {"action": "job_control", "group": "changes", "operation": "celery"}
        self.client.force_login(self.customer)
        self.assertEqual(self.client.post("/billing/processing/", payload).status_code, 403)
        with self.assertRaises(PermissionDenied):
            control(self.customer, "legacy", "changes")
        self.client.force_login(self.owner)
        response = self.client.post("/billing/processing/", payload, HTTP_X_REQUESTED_WITH="XMLHttpRequest")
        self.assertEqual(response.status_code, 200)
        self.assertIn("Background jobs", response.json()["html"])
        self.assertEqual(BackgroundJob.objects.get().backend, "celery")

    @override_settings(CAPACITY_TELEGRAM_BOT_TOKEN="fixture")
    def test_telegram_incomplete_reply_requires_review_but_rejection_can_retry(self):
        from operations.capacity_alerts import send_telegram
        from operations.models import CapacitySettings
        CapacitySettings.objects.create(pk=1, telegram_enabled=True, telegram_chat="123")
        notice = CapacityNotice.objects.create(owner=self.customer, stage="account", required=1)
        row = CapacityDelivery.objects.create(notice=notice, channel="telegram", destination="123",
                                             retry_at=timezone.now())
        for reply, uncertain in ((b'{"ok":false}', False), (b'{', True)):
            CapacityDelivery.objects.filter(pk=row.pk).update(retry_at=timezone.now())
            with patch("operations.capacity_alerts.http.urlopen", return_value=BytesIO(reply)):
                process_outbox(CapacityDelivery.objects.all(), lambda r: send_telegram("fixture", r.destination), 1)
            row.refresh_from_db()
            self.assertEqual(row.delivery_started_at is not None, uncertain)
            self.assertIsNone(row.sent_at)

    def test_interrupted_queue_has_its_own_numbered_later_page(self):
        notice = CapacityNotice.objects.create(owner=self.customer, stage="signup", required=1)
        age = timezone.now() - timedelta(minutes=7)
        rows = CapacityDelivery.objects.bulk_create([
            CapacityDelivery(notice=notice, channel="email", destination=f"user-{n}@example.test",
                             retry_at=age, delivery_started_at=age) for n in range(12)])
        self.client.force_login(self.owner)
        response = self.client.get("/billing/processing/", {"capacity_delivery_page": 2})
        section = next(s for s in response.context["interrupted"] if s["kind"] == "capacity")
        self.assertEqual(section["page"]["start"], 11)
        self.assertEqual([obj.pk for obj in section["rows"]], [obj.pk for obj in rows[10:]])
        self.assertEqual(response.context["runs_page"]["number"], 1)


@override_settings(REQUIRE_ROOT_MFA=False, REQUIRE_VERIFIED_EMAIL=False)
class BackgroundBrowserTests(StaticLiveServerTestCase):
    def test_owner_switches_and_returns_to_legacy_without_reloading(self):
        from playwright.sync_api import expect, sync_playwright
        owner = get_user_model().objects.create_superuser("scheduler-owner", "scheduler@example.test")
        self.client.force_login(owner)
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            page = browser.new_page()
            page.context.add_cookies([dict(name="sessionid", value=self.client.cookies["sessionid"].value,
                                           url=self.live_server_url)])
            page.goto(self.live_server_url + "/billing/processing/")
            page.evaluate("window.originalDocument = true")
            row = page.get_by_role("row").filter(has_text="Renewal invoices")
            for backend in ("celery", "legacy"):
                row.get_by_role("combobox").click()
                label = "Use Celery" if backend == "celery" else "Use legacy scheduler"
                page.get_by_role("option", name=label, exact=True).click()
                row.get_by_role("button", name="Apply").click()
                expect(row.get_by_role("cell", name=backend, exact=True)).to_be_visible()
                expect(page.locator("[data-billing-feedback]")).to_contain_text("Renewal invoices")
                self.assertTrue(page.evaluate("window.originalDocument"))
            browser.close()
        self.assertEqual(BackgroundJob.objects.get(pk="renewals").backend, "legacy")
        self.assertEqual(BillingAudit.objects.filter(actor=owner, action="background_job_control").count(), 2)

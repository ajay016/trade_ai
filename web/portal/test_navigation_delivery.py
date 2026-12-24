"""Read-only dashboard rendering must remain scoped and bounded as a directory grows."""
import json
from datetime import timedelta
from tempfile import TemporaryDirectory

from django.core.files.base import ContentFile
from django.db import connection
from django.test import RequestFactory, SimpleTestCase, TestCase, override_settings
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from accounts.models import User
from billing.models import BillingAudit, PackageVersion, Subscription
from billing.services import subscription_revision
from billing.views import root_customers
from config.staticfiles import VersionedStaticFilesStorage
from trading.models import TradingAccount


@override_settings(DEBUG=False)
class StaticDeliveryTests(SimpleTestCase):
    def test_build_versions_and_rewrites_urls_without_requiring_vendor_maps(self):
        with TemporaryDirectory() as root, self.settings(STATIC_ROOT=root):
            storage = VersionedStaticFilesStorage()
            self.assertEqual(storage.url("app.js"), "/static/app.js")
            storage.save("app.js", ContentFile(b"// version one\n//# sourceMappingURL=app.js.map"))
            storage.save("app.css", ContentFile(b"body {background:url(icon.svg)}"))
            storage.save("icon.svg", ContentFile(b"<svg></svg>"))
            files = {name: (storage, name) for name in ["app.js", "app.css", "icon.svg"]}
            list(storage.post_process(files))
            built = VersionedStaticFilesStorage()
            before = built.url("app.js")
            self.assertRegex(before, r"^/static/app\.[a-f0-9]{12}\.js$")
            self.assertEqual(built.url("flags/"), "/static/flags/")
            with built.open(built.stored_name("app.css")) as css:
                self.assertIn(built.stored_name("icon.svg").encode(), css.read())
            storage.delete("app.js")
            storage.save("app.js", ContentFile(b"// version two"))
            list(storage.post_process(files))
            self.assertNotEqual(VersionedStaticFilesStorage().url("app.js"), before)


@override_settings(REQUIRE_ROOT_MFA=False, REQUIRE_VERIFIED_EMAIL=False, DEBUG=True)
class DirectoryDeliveryTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_superuser("owner", "owner@example.test")
        self.client.force_login(self.owner)

    def test_overview_and_profile_skip_enhanced_selects(self):
        TradingAccount.objects.create(owner=self.owner, label="Test", broker="Fixture")
        for path in ("/overview/", "/profile/"):
            response = self.client.get(path)
            self.assertContains(response, "portal/navigation.js")
            self.assertNotContains(response, "jquery.min.js")
            self.assertNotContains(response, "select2.full.min.js")
            self.assertNotContains(response, "broker_management.js")
        accounts = self.client.get("/accounts/")
        self.assertContains(accounts, "broker_management.js")
        self.assertNotContains(accounts, "select2.full.min.js")
        self.assertContains(self.client.get("/users/"), "select2.full.min.js")

    def test_status_maps_skip_sort_without_changing_visible_order_or_scope(self):
        zulu = TradingAccount.objects.create(owner=self.owner, label="Zulu test", broker="Fixture")
        alpha = TradingAccount.objects.create(owner=self.owner, label="Alpha test", broker="Fixture")
        other = User.objects.create_user("other", "other@example.test")
        hidden = TradingAccount.objects.create(owner=other, label="Hidden account", broker="Fixture")
        with CaptureQueriesContext(connection) as queries:
            overview = self.client.get("/overview/")
            directory = self.client.get("/accounts/?sort=name")
            self.client.force_login(other)
            activity = self.client.get("/accounts/activity/", {"account": [alpha.pk, zulu.pk, hidden.pk]})
        self.assertContains(overview, "Zulu test")
        self.assertNotContains(directory, "Hidden account")
        self.assertContains(directory, "Alpha test")
        self.assertContains(directory, "Zulu test")
        self.assertLess(directory.content.index(b"Alpha test"), directory.content.index(b"Zulu test"))
        self.assertEqual(set(activity.json()), {str(hidden.pk)})
        status_reads = [q["sql"] for q in queries if 'FROM "trading_tradingaccount"' in q["sql"]
                        and 'JOIN "operations_pendingaccountsetup"' in q["sql"]
                        and 'JOIN "trading_partneradmission"' in q["sql"]]
        self.assertEqual(len(status_reads), 3)
        for sql in status_reads:
            self.assertNotIn("ORDER BY", sql)

    def test_paid_directory_queries_and_revisions(self):
        package = PackageVersion.objects.create(name="Paid", mode="per_account", price="25", currency="USDT")
        request = RequestFactory().get("/users/")
        request.user = self.owner
        request.session = self.client.session
        counts = []
        for size in (1, 12):
            customer = User.objects.create_user(f"user{size}", f"user{size}@example.test")
            sub = Subscription.objects.create(owner=customer, package=package, slots=2,
                                              paid_through=timezone.now()+timedelta(days=7))
            BillingAudit.objects.create(actor=self.owner, subscription=sub, action="fixture")
            for i in range(2, size):
                customer = User.objects.create_user(f"user{i}", f"user{i}@example.test")
                Subscription.objects.create(owner=customer, package=package, slots=2, paid_through=sub.paid_through)
            with CaptureQueriesContext(connection) as queries:
                response = root_customers(request)
            counts.append(len(queries))
            self.assertEqual(response.status_code, 200)
            rows = json.loads(response.content)["customers"]
            self.assertEqual(len(rows), size)
            self.assertTrue(all(row["subscription"]["state"] == "paid" for row in rows))
            record = next(row["subscription"] for row in rows if row["subscription"]["id"] == str(sub.pk))
            self.assertEqual(record["revision"], subscription_revision(sub))
        # Session resolution can add one query on the first call.
        self.assertLessEqual(counts[1], counts[0])
        self.assertLessEqual(counts[1], 4)

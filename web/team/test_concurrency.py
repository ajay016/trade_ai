"""Exercise the actual PostgreSQL lock, independently of the editor JavaScript."""
from concurrent.futures import ThreadPoolExecutor
from threading import Event

from django.core.exceptions import PermissionDenied
from django.db import connection, transaction
from django.test import RequestFactory, TransactionTestCase, override_settings
from django.utils import timezone

from accounts.models import User, RootAuthenticator
from . import commands, services
from .models import Membership
from .test_access import TEST_SETTINGS


@override_settings(**TEST_SETTINGS)
class CommitOrder(TransactionTestCase):
    def test_owner_downgrade_wins_over_pending_form(self):
        owner = User.objects.create_superuser("owner", "owner@example.test")
        staff = User.objects.create_user("manager", "admin@example.test")
        customer = User.objects.create_user("customer", "customer@example.test")
        device = RootAuthenticator.objects.create(user=staff, confirmed=True)
        m = Membership.objects.create(user=staff, owner=owner, accepted_at=timezone.now(),
                                      grants={"customers":"write"})
        request = RequestFactory().post("/", {
            "ticket":commands.confirmation(m, "customers", "edit-name", customer),
            "first_name":"Should not be saved", "acknowledge":"on"})
        request.user = staff
        request.session = {"root_mfa_version":str(device.version), "team_generation":str(m.generation)}
        started = Event()

        def submit():
            try:
                started.set()
                commands.execute(request, "customers", "edit-name", customer.pk)
            finally:
                connection.close()

        with ThreadPoolExecutor(max_workers=1) as executor:
            with transaction.atomic():
                services.change(owner, m.pk, m.revision, "permissions", {"customers":"read"})
                result = executor.submit(submit)
                self.assertTrue(started.wait(10))
            with self.assertRaises(PermissionDenied):
                result.result(timeout=20)
        customer.refresh_from_db()
        self.assertEqual(customer.first_name, "")
        self.assertFalse(m.events.filter(action="Edit name").exists())

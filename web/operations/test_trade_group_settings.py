from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied, ValidationError
from django.contrib.admin.models import LogEntry
from django.test import TestCase

from . import entry_control
from .models import PlatformControl


class GlobalGroupTests(TestCase):
    def test_permissions_concurrent_changes_and_independent_entry_stop(self):
        users = get_user_model().objects
        owner = users.create_superuser('group-owner', 'owner@example.test', 'test-password')
        customer = users.create_user('group-customer')
        self.assertEqual(entry_control.group_size(), 2)
        with self.assertRaises(PermissionDenied):
            entry_control.set_group_size(customer, '3', '2')
        with self.assertRaises(ValidationError):
            entry_control.set_group_size(owner, '4', '2')
        self.assertEqual(entry_control.set_group_size(owner, '3', '2'), 3)
        self.assertFalse(PlatformControl.objects.exists())
        PlatformControl.objects.create(pk=1, entries_blocked=False, stop_epoch=5)
        with self.assertRaises(ValidationError):
            entry_control.set_group_size(owner, '2', '2')
        self.assertEqual(entry_control.set_group_size(owner, '2', '3'), 2)
        self.assertEqual(entry_control.state(), {'entries_blocked':False, 'stop_epoch':5})
        self.assertEqual(LogEntry.objects.filter(user=owner).count(), 2)

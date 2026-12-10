from uuid import uuid4
from django.contrib.admin.models import LogEntry
from django.core.exceptions import PermissionDenied, ValidationError
from django.test import TestCase, override_settings
from . import close_all, entry_control
from .models import AccountRuntimeControl, ExecutionCommand, PlatformControl
from .test_native_authorization import NativeAuthorizationFixtures


@override_settings(NATIVE_GRANTS_ENABLED=True)
class EntryControlTests(NativeAuthorizationFixtures, TestCase):
    def change(self,blocked,epoch):
        return entry_control.change(self.root,blocked=blocked,expected_epoch=epoch,confirmed=True)

    def test_stop_and_resume_only_change_entry_access(self):
        initial=entry_control.state()['stop_epoch']
        stop=self.change(True,initial)
        self.assertEqual(self.change(True,initial),stop)
        self.assertTrue(stop['entries_blocked'])
        with self.assertRaisesMessage(ValidationError,'OWNER_ENTRIES_STOPPED'):
            self.grant(operation='entry')
        self.grant(operation='management')
        self.grant(operation='cancel')
        self.assertFalse(self.change(False,stop['stop_epoch'])['entries_blocked'])
        self.grant(operation='entry')
        with self.assertRaises(ValidationError):self.change(True,initial)
        self.assertEqual(LogEntry.objects.count(),2)
        self.assertFalse(ExecutionCommand.objects.exists())
        self.assertEqual(AccountRuntimeControl.objects.get(account=self.a).desired,'running')

    def test_legacy_stop_can_be_resumed_and_closure_never_changes_permission(self):
        PlatformControl.objects.update(entries_blocked=True,stop_epoch=1)
        for target in ('positions','limits'):
            close_all.request(self.root,uuid4(),'Manage exposure',target=target,confirmed=True)
            self.assertTrue(entry_control.state()['entries_blocked'])
        self.assertFalse(self.change(False,1)['entries_blocked'])
        with self.assertRaises(ValidationError):
            close_all.request(self.root,uuid4(),'Combined action',target='legacy',confirmed=True)

    def test_owner_and_confirmation_required(self):
        with self.assertRaises(PermissionDenied):
            entry_control.change(self.user,blocked=False,expected_epoch=0,confirmed=True)
        with self.assertRaises(ValidationError):
            entry_control.change(self.root,blocked=True,expected_epoch=0,confirmed=False)
        self.assertFalse(entry_control.state()['entries_blocked'])

    def test_closing_before_first_activation_creates_no_entry_permission_setting(self):
        PlatformControl.objects.all().delete()
        close_all.request(self.root,uuid4(),'Close positions',confirmed=True)
        self.assertFalse(PlatformControl.objects.exists())

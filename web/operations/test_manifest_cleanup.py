"""Use real temporary files and commit boundaries, independent of a Windows login."""
from datetime import timedelta
import os
from types import SimpleNamespace
from unittest.mock import patch
from uuid import uuid4

from django.contrib.auth import get_user_model
from django.db import transaction
from django.test import TransactionTestCase, override_settings
from django.utils import timezone

from trading.account_removal import confirm_removal, process_deletions, remove
from trading.models import TradingAccount
from .account_configuration import write_manifest
from .manifest_cleanup import clean_manifest
from .models import AccountManifestCleanup, TerminalCleanup
from .provisioning import prepare
from .test_provisioning import PreparationFixtures


class ManifestCleanupTests(PreparationFixtures, TransactionTestCase):
    def setUp(self):
        super().setUp()
        self.runtime = self.folder / 'central'
        override = override_settings(ACCOUNT_RUNTIME_ROOT=self.runtime)
        override.enable()
        self.addCleanup(override.disable)
        self.key = self.a.pk
        self.url = f'/accounts/removals/?account={self.key}'

    def export(self, account, suffix='', *, binding=None):
        row = SimpleNamespace(manifest={'binding': {'account_id': str(binding or account.pk)}})
        return write_manifest(row, f'{account.pk}{suffix}.json')

    def delete(self):
        confirm_removal(self.user, self.a, self.a.label, schedule=False)
        process_deletions(account_id=self.key)

    def test_cleanup_includes_rotations_and_preserves_other_registrations(self):
        with self.settings(LOCAL_MT5_NODE='node'):
            prepare(self.root, self.key, self.template.pk)
        exports = [self.export(self.a, ext) for ext in ('', '.'+'a'*64, '.'+'b'*64)]
        peer = self.export(self.b)
        lookalike = self.export(self.a, '.backup')
        with self.settings(LOCAL_MT5_NODE='another-pc'):
            self.delete()
        self.assertFalse(any(p.exists() for p in exports))
        self.assertTrue(peer.exists() and lookalike.exists())
        self.assertFalse(AccountManifestCleanup.objects.exists())
        self.assertTrue(TerminalCleanup.objects.filter(account_id=self.key).exists())
        self.client.force_login(self.user)
        self.assertEqual(self.client.get(self.url).json(), {str(self.key): 'cleaning'})

    def test_no_slot_and_direct_removal(self):
        path = self.export(self.a)
        remove(self.user, self.key, self.a.label)
        self.assertFalse(path.exists())
        self.assertFalse(AccountManifestCleanup.objects.exists())
        self.assertFalse(TerminalCleanup.objects.exists())

    def test_windows_sweep_cannot_acknowledge_a_linux_volume(self):
        path = self.export(self.a)
        with self.settings(LOCAL_COMPOSE=True, LOCAL_COMPOSE_CONTAINER=False,
                           ACCOUNT_RUNTIME_ROOT=self.folder / 'windows'):
            self.delete()
            process_deletions()
        self.assertTrue(AccountManifestCleanup.objects.filter(pk=self.key).exists())
        self.assertTrue(path.exists())
        with self.settings(LOCAL_COMPOSE=True, LOCAL_COMPOSE_CONTAINER=True):
            process_deletions()
        self.assertFalse(path.exists() or AccountManifestCleanup.objects.exists())

    def test_outer_rollback_cancels_cleanup_even_with_a_second_sweep(self):
        path = self.export(self.a)
        with transaction.atomic():
            self.delete()
            process_deletions()
            self.assertTrue(path.exists())
            self.assertTrue(AccountManifestCleanup.objects.filter(pk=self.key).exists())
            transaction.set_rollback(True)
        self.assertTrue(TradingAccount.objects.filter(pk=self.key).exists())
        self.assertFalse(AccountManifestCleanup.objects.exists())
        self.assertTrue(path.exists())

    def test_missed_commit_callback_is_recovered_and_missing_files_are_success(self):
        from billing.background import perform
        path = self.export(self.a)
        with patch('trading.account_removal.schedule_manifest_cleanup'):
            self.delete()
        self.assertTrue(path.exists())
        self.assertTrue(AccountManifestCleanup.objects.filter(pk=self.key).exists())
        perform('capacity', timezone.now(), 10, 1)
        self.assertFalse(path.exists())
        self.assertFalse(AccountManifestCleanup.objects.exists())
        # Simulate a crash after the unlink but before committing the task.
        AccountManifestCleanup.objects.create(account_id=self.key, owner=self.user,
            label=self.a.label, retry_at=timezone.now())
        process_deletions()
        clean_manifest(self.key)
        self.assertFalse(AccountManifestCleanup.objects.exists())

    def test_failed_unlink_stays_visible_and_retries_without_blocking_a_peer(self):
        path = self.export(self.a)
        other = self.export(self.b)
        original = type(path).unlink

        def blocked(p, *args, **kwargs):
            if p == path:
                raise PermissionError()
            return original(p, *args, **kwargs)

        with patch.object(type(path), 'unlink', blocked), self.assertLogs('operations.manifest_cleanup'):
            self.delete()
            remove(self.user, self.b.pk, self.b.label)
        self.assertFalse(other.exists())
        self.assertFalse(TradingAccount.objects.filter(pk=self.key).exists())
        self.assertTrue(path.exists())
        self.client.force_login(self.user)
        self.assertEqual(self.client.get(self.url).json(), {str(self.key): 'files'})
        self.assertContains(self.client.get('/accounts/'), f'data-terminal-cleanup="{self.key}"')
        self.client.force_login(get_user_model().objects.create_user('unrelated', 'other@example.test'))
        self.assertEqual(self.client.get(self.url).json(), {})
        self.assertNotContains(self.client.get('/accounts/'), f'data-terminal-cleanup="{self.key}"')
        self.client.force_login(self.root)
        self.assertEqual(self.client.get(self.url).json(), {str(self.key): 'files'})
        process_deletions()
        self.assertTrue(path.exists())
        AccountManifestCleanup.objects.update(retry_at=timezone.now()-timedelta(seconds=1))
        process_deletions()
        self.assertFalse(path.exists())
        self.assertEqual(self.client.get(self.url).json(), {})

    def test_mismatched_binding_or_reused_registration_cannot_be_erased(self):
        foreign = self.export(self.a, binding=self.b.pk)
        peer = self.export(self.b)
        with self.assertLogs('operations.manifest_cleanup'):
            self.delete()
            AccountManifestCleanup.objects.create(account_id=self.b.pk, owner=self.user,
                label=self.b.label, retry_at=timezone.now())
            clean_manifest(self.b.pk)
        self.assertTrue(peer.exists() and foreign.exists())
        self.assertEqual(AccountManifestCleanup.objects.filter(issue='ownership').count(), 2)

    def test_redirected_config_directory_is_never_followed(self):
        path = self.export(self.a)
        real = self.runtime / 'other'
        path.parent.rename(real)
        if os.name == 'nt':
            import _winapi
            _winapi.CreateJunction(str(real), str(path.parent))
        else:
            path.parent.symlink_to(real, target_is_directory=True)
        with self.assertLogs('operations.manifest_cleanup'):
            self.delete()
        self.assertTrue((real / path.name).exists())
        self.assertEqual(AccountManifestCleanup.objects.get().issue, 'ownership')

    def test_linked_or_unreadable_identity_never_authorizes_cleanup(self):
        path = self.export(self.a)
        peer = self.export(self.b)
        alias = self.folder / 'linked.json'
        alias.hardlink_to(path)
        peer.write_bytes(b'{"binding":')
        with self.assertLogs('operations.manifest_cleanup'):
            self.delete()
            remove(self.user, self.b.pk, self.b.label)
        self.assertTrue(path.samefile(alias))
        self.assertTrue(peer.exists())
        self.assertEqual(AccountManifestCleanup.objects.filter(issue='ownership').count(), 2)
        alias.unlink()
        clean_manifest(self.key)
        self.assertFalse(path.exists())
        self.assertEqual(AccountManifestCleanup.objects.get().pk, self.b.pk)

    def test_pending_file_pagination_is_scoped(self):
        for i in range(11):
            AccountManifestCleanup.objects.create(account_id=uuid4(), owner=self.user,
                label=f'Export {i:02}', retry_at=timezone.now())
        AccountManifestCleanup.objects.create(account_id=uuid4(), owner=self.root,
            label='Export 09B', retry_at=timezone.now())
        self.client.force_login(self.user)
        response = self.client.get('/accounts/?cleanup_page=2')
        self.assertContains(response, '11. Export 10')
        self.assertNotContains(response, 'Export 09B')

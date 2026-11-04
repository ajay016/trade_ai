from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError,PermissionDenied
from django.test import TestCase,override_settings
from .models import WorkerHost
from .host_setup import save_host


@override_settings(REQUIRE_ROOT_MFA=False,REQUIRE_VERIFIED_EMAIL=False)
class HostSetupTests(TestCase):
    def setUp(self):
        self.root=get_user_model().objects.create_superuser('host-root','root@example.test')
        self.customer=get_user_model().objects.create_user('host-customer')

    def test_new_and_existing_name_preserve_capacity(self):
        row=save_host(self.root,'local-pc','My Windows computer',3,1)
        self.assertEqual(row.label,'My Windows computer')
        save_host(self.root,'local-pc','Trading computer',3,1)
        with self.assertRaises(ValidationError):save_host(self.root,'local-pc','Changed',4,1)
        row.refresh_from_db();self.assertEqual(row.capacity,3);self.assertEqual(row.label,'Trading computer')
        self.assertIsNone(row.heartbeat_at)
        self.assertEqual(WorkerHost.objects.count(),1)

    def test_owner_controls_and_friendly_default(self):
        self.assertEqual(WorkerHost(name='local-pc').label,'This Windows computer')
        with self.assertRaises(PermissionDenied):save_host(self.customer,'node','Node',1,1)
        self.client.force_login(self.customer)
        self.assertEqual(self.client.get('/controllers/hosts/').status_code,403)
        self.client.force_login(self.root)
        self.assertEqual(self.client.post('/controllers/hosts/',{'name':'node','label':'Windows server','capacity':'2','concurrency':'1'}).status_code,302)
        self.assertContains(self.client.get('/controllers/hosts/'),'Windows server')

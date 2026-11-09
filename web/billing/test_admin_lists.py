from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.utils import timezone
from .models import PackageVersion, Subscription


@override_settings(REQUIRE_ROOT_MFA=False,REQUIRE_VERIFIED_EMAIL=False)
class MaintenanceListsTests(TestCase):
    def test_customer_search_readonly_columns_and_role_gate(self):
        User=get_user_model()
        root=User.objects.create_superuser('owner','owner@example.test')
        customer=User.objects.create_user('subscriber','subscriber@example.test')
        package=PackageVersion.objects.create(name='Fixture',mode='bundle',price=25,bundle_size=1)
        Subscription.objects.create(owner=customer,package=package,slots=1,trial_end=timezone.now())
        self.client.force_login(root)
        page=self.client.get('/admin/billing/subscription/',{'q':'subscriber@example.test'})
        self.assertContains(page,'subscriber@example.test');self.assertContains(page,'Trial end')
        self.assertNotContains(page,'Add subscription')
        for model in ('invoice','billingaudit','extensionrequest','paymentroute','paymentquote','paymentclaim'):
            self.assertEqual(self.client.get(f'/admin/billing/{model}/').status_code,200)
        self.client.force_login(customer)
        self.assertEqual(self.client.get('/admin/billing/subscription/').status_code,302)

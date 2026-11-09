from django.test import TestCase, override_settings
from .models import User
from .admin_forms import PlatformUserChangeForm


@override_settings(REQUIRE_ROOT_MFA=False,REQUIRE_VERIFIED_EMAIL=False,
                   PASSWORD_HASHERS=['django.contrib.auth.hashers.MD5PasswordHasher'])
class AdminEmailTests(TestCase):
    def setUp(self):
        self.owner=User.objects.create_superuser('owner','owner@example.test','fixture-password')
        self.client.force_login(self.owner)

    def data(self,**changes):
        return dict(username='newuser',email='NEW@example.test',usable_password='true',
                    password1='Strong-fixture-password-9981',password2='Strong-fixture-password-9981',**changes)

    def test_admin_add_requires_email_and_normalizes_sign_in_identity(self):
        data=self.data();data['email']=''
        response=self.client.post('/admin/accounts/user/add/',data)
        self.assertEqual(response.status_code,200)
        self.assertIn('email',response.context['adminform'].form.errors)
        self.assertFalse(User.objects.filter(username='newuser').exists())
        response=self.client.post('/admin/accounts/user/add/',self.data())
        self.assertEqual(response.status_code,302)
        user=User.objects.get(username='newuser')
        self.assertEqual(user.email,'new@example.test')
        self.assertFalse(user.is_superuser)
        self.client.logout()
        response=self.client.post('/api/v1/login/',{'email':'NEW@example.test','password':'Strong-fixture-password-9981'},content_type='application/json')
        self.assertEqual(response.status_code,200)

    def test_case_insensitive_duplicate_is_form_error_not_database_crash(self):
        data=self.data();data['email']='OWNER@example.test'
        response=self.client.post('/admin/accounts/user/add/',data)
        self.assertEqual(response.status_code,200)
        self.assertIn('email',response.context['adminform'].form.errors)
        self.assertFalse(User.objects.filter(username='newuser').exists())

    def test_edit_rejects_missing_and_duplicate_email_but_keeps_own_identity(self):
        user=User.objects.create_user('customer','customer@example.test')
        for email in ('','OWNER@example.test'):
            form=PlatformUserChangeForm(data={'username':'customer','email':email,'timezone':'UTC'},instance=user)
            self.assertFalse(form.is_valid());self.assertIn('email',form.errors)
        form=PlatformUserChangeForm(data={'username':'customer','email':'CUSTOMER@example.test','timezone':'UTC','date_joined':user.date_joined},instance=user)
        self.assertTrue(form.is_valid(),form.errors)
        self.assertEqual(form.save().email,'customer@example.test')

    def test_customer_cannot_create_users_through_maintenance(self):
        user=User.objects.create_user('customer','customer@example.test')
        self.client.force_login(user)
        self.assertEqual(self.client.post('/admin/accounts/user/add/',self.data()).status_code,302)
        self.assertFalse(User.objects.filter(username='newuser').exists())

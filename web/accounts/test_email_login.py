from django.test import TestCase,override_settings
from .models import User


@override_settings(REQUIRE_ROOT_MFA=False,REQUIRE_VERIFIED_EMAIL=False,
    PASSWORD_HASHERS=['django.contrib.auth.hashers.MD5PasswordHasher'])
class EmailLoginTests(TestCase):
    def setUp(self):
        self.user=User.objects.create_user('existing-internal-name','owner@example.test','fixture-password')
        self.original=self.user.password
    def signin(self,**values):
        return self.client.post('/api/v1/login/',values,content_type='application/json')
    def test_email_case_whitespace_preserve_account_and_password(self):
        self.assertEqual(self.signin(email=' OWNER@EXAMPLE.TEST ',password='fixture-password').status_code,200)
        self.assertEqual(int(self.client.session['_auth_user_id']),self.user.pk)
        self.user.refresh_from_db();self.assertEqual(self.user.password,self.original)
        self.assertEqual(self.user.username,'existing-internal-name')
    def test_username_only_cannot_use_public_login(self):
        self.assertEqual(self.signin(username=self.user.username,password='fixture-password').status_code,400)
        self.assertEqual(self.signin(email=self.user.username,password='fixture-password').status_code,400)
    def test_unknown_disabled_and_wrong_password_are_denied(self):
        self.assertEqual(self.signin(email='missing@example.test',password='fixture-password').status_code,401)
        self.assertEqual(self.signin(email=self.user.email,password='wrong').status_code,401)
        self.user.is_active=False;self.user.save()
        self.assertEqual(self.signin(email=self.user.email,password='fixture-password').status_code,401)
    def test_public_forms_have_email_without_username(self):
        for path in ('/login/','/register/'):
            page=self.client.get(path)
            self.assertContains(page,'name="email"');self.assertNotContains(page,'name="username"')

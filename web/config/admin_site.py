from django.contrib.admin import AdminSite
from django.contrib.admin.forms import AdminAuthenticationForm
from django.core.exceptions import ValidationError, ImproperlyConfigured
from django import forms
from django.conf import settings
from accounts.mfa import mfa_session_valid, verify_root_code
from accounts.admin_throttle import reserve_attempt, clear_attempts
from django.contrib.auth import authenticate


class RootAuthenticationForm(AdminAuthenticationForm):
    error_messages={**AdminAuthenticationForm.error_messages,'invalid_login':'Please enter a correct email and password.'}
    username = forms.EmailField(label='Email',max_length=254,widget=forms.EmailInput(attrs={'autocomplete':'email'}))
    otp = forms.CharField(label="Authenticator code", required=False, max_length=6,
                          widget=forms.TextInput(attrs={"autocomplete":"one-time-code", "inputmode":"numeric"}))
    def clean(self):
        email=self.cleaned_data.get("username", "").strip().lower()
        if not reserve_attempt(self.request,email):
            raise ValidationError("Too many login attempts. Wait 15 minutes.",code="rate_limited")
        self.user_cache=authenticate(self.request,email=email,password=self.cleaned_data.get('password'))
        if self.user_cache is None:raise self.get_invalid_login_error()
        self.confirm_login_allowed(self.user_cache)
        clear_attempts(self.request,email)
        return self.cleaned_data

    def confirm_login_allowed(self,user):
        super().confirm_login_allowed(user)
        if not user.is_superuser:
            raise ValidationError("Root administrator access is required.",code="root_required")
        if settings.REQUIRE_ROOT_MFA:
            try:
                version = verify_root_code(user, self.cleaned_data.get("otp", ""))
            except ImproperlyConfigured:
                raise ValidationError("Owner MFA configuration is unavailable.", code="mfa_unavailable") from None
            if not version:
                raise ValidationError("A valid owner authenticator code is required.",code="mfa_required")
            self.request.session["root_mfa_version"] = version


class RootAdminSite(AdminSite):
    login_form=RootAuthenticationForm

    def has_permission(self,request):
        return request.user.is_active and request.user.is_superuser and mfa_session_valid(request)

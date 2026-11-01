from django.contrib.admin import AdminSite
from django.contrib.admin.forms import AdminAuthenticationForm
from django.core.exceptions import ValidationError, ImproperlyConfigured
from django import forms
from django.conf import settings
from accounts.mfa import mfa_session_valid, verify_root_code
from accounts.admin_throttle import reserve_attempt, clear_attempts


class RootAuthenticationForm(AdminAuthenticationForm):
    otp = forms.CharField(label="Authenticator code", required=False, max_length=6,
                          widget=forms.TextInput(attrs={"autocomplete":"one-time-code", "inputmode":"numeric"}))
    def clean(self):
        username=self.cleaned_data.get("username", "")
        if not reserve_attempt(self.request,username):
            raise ValidationError("Too many login attempts. Wait 15 minutes.",code="rate_limited")
        result=super().clean()
        clear_attempts(self.request,username)
        return result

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

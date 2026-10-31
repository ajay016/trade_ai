from django.contrib.admin import AdminSite
from django.contrib.admin.forms import AdminAuthenticationForm
from django.core.exceptions import ValidationError


class RootAuthenticationForm(AdminAuthenticationForm):
    def confirm_login_allowed(self,user):
        super().confirm_login_allowed(user)
        if not user.is_superuser:
            raise ValidationError("Root administrator access is required.",code="root_required")


class RootAdminSite(AdminSite):
    login_form=RootAuthenticationForm

    def has_permission(self,request):
        return request.user.is_active and request.user.is_superuser

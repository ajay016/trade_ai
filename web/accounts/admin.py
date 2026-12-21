from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from django.contrib.admin.widgets import AdminSplitDateTime
from django.db.models import DateTimeField
from .models import User
from .admin_forms import PlatformUserCreationForm, PlatformUserChangeForm


class NamedDateTime(AdminSplitDateTime):
    def get_context(self, name, value, attrs):
        context = super().get_context(name, value, attrs)
        for part, unit in zip(context['widget']['subwidgets'], ('date', 'time')):
            part['attrs']['aria-label'] = f"{name.replace('_', ' ').capitalize()} {unit}"
        return context


@admin.register(User)
class PlatformUserAdmin(UserAdmin):
    def get_queryset(self, request):
        # Team status and login access are managed only through the owner workflow.
        return super().get_queryset(request).exclude(team_membership__isnull=False)

    add_form = PlatformUserCreationForm
    form = PlatformUserChangeForm
    add_fieldsets = ((None, {'classes': ('wide',), 'fields': ('username','email','usable_password','password1','password2')}),)
    formfield_overrides = {DateTimeField: {'widget': NamedDateTime}}
    list_per_page = 10
    readonly_fields = ("public_id", "ever_paid_at", "email_verified_at", "signup_pending")
    fieldsets = UserAdmin.fieldsets + (("Platform", {"fields": ("public_id", "timezone", "ever_paid_at", "email_verified_at", "signup_pending")}),)

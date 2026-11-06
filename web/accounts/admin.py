from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from django.contrib.admin.widgets import AdminSplitDateTime
from django.db.models import DateTimeField
from .models import User


class NamedDateTime(AdminSplitDateTime):
    def get_context(self, name, value, attrs):
        context = super().get_context(name, value, attrs)
        for part, unit in zip(context['widget']['subwidgets'], ('date', 'time')):
            part['attrs']['aria-label'] = f"{name.replace('_', ' ').capitalize()} {unit}"
        return context


@admin.register(User)
class PlatformUserAdmin(UserAdmin):
    formfield_overrides = {DateTimeField: {'widget': NamedDateTime}}
    list_per_page = 10
    readonly_fields = ("public_id", "ever_paid_at", "email_verified_at", "signup_pending")
    fieldsets = UserAdmin.fieldsets + (("Platform", {"fields": ("public_id", "timezone", "ever_paid_at", "email_verified_at", "signup_pending")}),)

from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from .models import User

@admin.register(User)
class PlatformUserAdmin(UserAdmin):
    readonly_fields = ("public_id", "ever_paid_at")
    fieldsets = UserAdmin.fieldsets + (("Platform", {"fields": ("public_id", "timezone", "ever_paid_at")}),)

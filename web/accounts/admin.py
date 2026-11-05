from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from .models import User

@admin.register(User)
class PlatformUserAdmin(UserAdmin):
    list_per_page = 10
    readonly_fields = ("public_id", "ever_paid_at", "email_verified_at", "signup_pending")
    fieldsets = UserAdmin.fieldsets + (("Platform", {"fields": ("public_id", "timezone", "ever_paid_at", "email_verified_at", "signup_pending")}),)

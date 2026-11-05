from django.contrib import admin
from .models import PackageVersion, BillingPolicy, Subscription, Invoice, BillingAudit, ExtensionRequest, PaymentRoute, PaymentQuote, PaymentClaim


class RootAdmin(admin.ModelAdmin):
    list_per_page = 10
    def has_module_permission(self, request):
        return request.user.is_active and request.user.is_superuser

    def has_view_permission(self, request, obj=None):
        return self.has_module_permission(request)

    def has_add_permission(self, request):
        return self.has_module_permission(request)

    def has_change_permission(self, request, obj=None):
        return self.has_module_permission(request)

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(PackageVersion)
class PackageAdmin(RootAdmin):
    list_display = ["name","version","mode","price","currency","bundle_size","active"]

    def get_readonly_fields(self, request, obj=None):
        return ["name","version","mode","price","currency","bundle_size"] if obj else []


@admin.register(BillingPolicy)
class PolicyAdmin(RootAdmin):
    pass


class AuditOnlyAdmin(RootAdmin):
    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False


for model in (Subscription,Invoice,BillingAudit,ExtensionRequest,PaymentRoute,PaymentQuote,PaymentClaim):
    admin.site.register(model,AuditOnlyAdmin)

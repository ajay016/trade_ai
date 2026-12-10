from django.contrib import admin
from django.shortcuts import redirect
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
    list_display = ["name", "mode", "price", "currency", "bundle_size", "active"]

    def get_queryset(self, request):
        return super().get_queryset(request).filter(historical_terms=False)

    def add_view(self, request, form_url='', extra_context=None):
        return redirect('/packages/?new=plan')

    def change_view(self, request, object_id, form_url='', extra_context=None):
        return redirect('edit-package', package_id=object_id)


@admin.register(BillingPolicy)
class PolicyAdmin(RootAdmin):
    pass


class AuditOnlyAdmin(RootAdmin):
    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False


@admin.register(Subscription)
class SubscriptionAdmin(AuditOnlyAdmin):
    list_display = ['customer', 'package', 'slots', 'paid_through', 'trial_end']
    search_fields = ['owner__email', 'owner__username', 'package__name']
    list_select_related = ['owner', 'package']
    @admin.display(ordering='owner__email')
    def customer(self, obj):return obj.owner.email


@admin.register(Invoice)
class InvoiceAdmin(AuditOnlyAdmin):
    list_display = ['customer', 'period_start', 'period_end', 'amount', 'currency', 'paid_at', 'access_end']
    search_fields = ['subscription__owner__email', 'payment_reference']
    list_filter = ['currency', 'paid_at']
    list_select_related = ['subscription__owner']
    @admin.display(ordering='subscription__owner__email')
    def customer(self, obj):return obj.subscription.owner.email


@admin.register(ExtensionRequest)
class ExtensionAdmin(AuditOnlyAdmin):
    list_display = ['customer', 'days', 'status', 'created_at']
    search_fields = ['subscription__owner__email', 'reason']
    list_filter = ['status']
    list_select_related = ['subscription__owner']
    @admin.display(ordering='subscription__owner__email')
    def customer(self, obj):return obj.subscription.owner.email


@admin.register(BillingAudit)
class BillingAuditAdmin(AuditOnlyAdmin):
    list_display = ['actor', 'action', 'reason', 'recorded_at']
    search_fields = ['actor__email', 'subscription__owner__email', 'reason']
    list_filter = ['action']
    list_select_related = ['actor']


@admin.register(PaymentRoute)
class PaymentRouteAdmin(AuditOnlyAdmin):
    list_display = ['label', 'method', 'network', 'active', 'created_at']
    search_fields = ['label', 'network']
    list_filter = ['method', 'active']


@admin.register(PaymentQuote)
class PaymentQuoteAdmin(AuditOnlyAdmin):
    list_display = ['customer', 'amount_usdt', 'expires_at', 'active', 'created_at']
    search_fields = ['invoice__subscription__owner__email']
    list_filter = ['active']
    list_select_related = ['invoice__subscription__owner']
    @admin.display(ordering='invoice__subscription__owner__email')
    def customer(self, obj):return obj.invoice.subscription.owner.email


@admin.register(PaymentClaim)
class PaymentClaimAdmin(AuditOnlyAdmin):
    list_display = ['customer', 'reference', 'status', 'submitted_at', 'reviewed_at']
    search_fields = ['quote__invoice__subscription__owner__email', 'reference']
    list_filter = ['status']
    list_select_related = ['quote__invoice__subscription__owner']
    @admin.display(ordering='quote__invoice__subscription__owner__email')
    def customer(self, obj):return obj.quote.invoice.subscription.owner.email

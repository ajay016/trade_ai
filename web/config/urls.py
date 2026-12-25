from django.contrib import admin
from django.urls import path, include
from accounts import views
from billing import views as billing_views
from reporting import views as reporting_views
from reporting import outcome_views
from operations import views as operations_views
from accounts import identity
from marketing import pixel
from billing import payment_views
from billing import crypto_views
from billing import customer_access_views
from billing import website_policies
from billing import operations_views as billing_operations

urlpatterns = [
    path("ad-privacy/", pixel.choices, name="ad-privacy"),
    path("ad-measurement/", pixel.measurement, name="ad-measurement"),
    path("ad-measurement/registration/", pixel.measurement, {"registration_only": True}, name="ad-registration"),
    path('workspace/marketing/', include('marketing.urls')),
    path('workspace/team/', include('team.urls')),
    path('billing/customer-access/', customer_access_views.manage, name='manage-customer-access'),
    path('billing/customer-access/<str:kind>/customers/', customer_access_views.customer_options, name='access-customer-options'),
    path('billing/free-account/', customer_access_views.free_selection, name='choose-free-account'),
    path('exness-partner/', website_policies.public, {'slug': 'exness-partner'}, name='website-exness-partner'),
    path('about/', website_policies.public, {'slug': 'about'}, name='website-about'),
    path('terms/', website_policies.public, {'slug': 'terms'}, name='website-terms'),
    path('privacy/', website_policies.public, {'slug': 'privacy'}, name='website-privacy'),
    path('refunds/', website_policies.public, {'slug': 'refunds'}, name='website-refunds'),
    path('workspace/policies/', website_policies.manage, name='manage-policies'),
    path('workspace/policies/<slug:slug>/', website_policies.edit, name='edit-policy'),
    path('billing/processing/', billing_operations.maintenance),
    path('billing/invoices/<uuid:invoice_id>/refund/', billing_operations.refund),
    path('billing/invoices/<uuid:invoice_id>/activate/', billing_operations.activation),
    path('billing/subscriptions/<uuid:subscription_id>/change/', billing_operations.change),
    path('billing/nowpayments/', crypto_views.nowpayments_settings, name='nowpayments-settings'),
    path('payments/nowpayments/ipn/', crypto_views.ipn, name='nowpayments-ipn'),
    path('billing/invoices/<uuid:invoice_id>/crypto/', crypto_views.payment, name='invoice-checkout'),
    path('billing/invoices/<uuid:invoice_id>/result/', crypto_views.payment_result, name='invoice-result'),
    path('billing/invoices/<uuid:invoice_id>/progress/', crypto_views.payment_progress_view, name='invoice-progress'),
    path("", include("portal.urls")),
    path("api/v1/payments/", payment_views.workspace),
    path("api/v1/payments/claims/", payment_views.claims),
    path("api/v1/payments/quotes/<uuid:quote_id>/qr/", payment_views.qr),
    path("api/v1/root/payments/routes/", payment_views.routes),
    path("api/v1/root/payments/routes/<uuid:route_id>/retire/", payment_views.retire_route),
    path("api/v1/root/payments/invoices/", payment_views.invoices),
    path("api/v1/root/payments/quotes/", payment_views.quotes),
    path("api/v1/root/payments/claims/<uuid:claim_id>/review/", payment_views.reviews),
    path("api/v1/register/", identity.register),
    path("api/v1/verify-email/request/", identity.request_link, {"purpose":"verify"}),
    path("api/v1/verify-email/confirm/", identity.confirm_link, {"purpose":"verify"}),
    path("api/v1/password-reset/request/", identity.request_link, {"purpose":"reset"}),
    path("api/v1/password-reset/confirm/", identity.confirm_link, {"purpose":"reset"}),
    path("api/v1/root/readiness/", operations_views.readiness),
    path("api/v1/root/commands/", operations_views.commands),
    path("api/v1/root/fleet/", operations_views.fleet_status),
    path("api/v1/reports/", reporting_views.reports),
    path("api/v1/outcomes/", outcome_views.outcomes),
    path("api/v1/outcomes/export/", outcome_views.export),
    path("api/v1/broker-snapshots/", reporting_views.broker_snapshots),
    path("api/v1/root/controller-evidence/", reporting_views.controller_workspace),
    path("api/v1/reports/export/", reporting_views.export),
    path("api/v1/observations/", reporting_views.observations),
    path("admin/", admin.site.urls),
    path("api/v1/health/", views.health),
    path("api/v1/session/", views.session),
    path("api/v1/login/", views.sign_in),
    path("api/v1/logout/", views.sign_out),
    path("api/v1/accounts/", views.accounts),
    path("api/v1/accounts/<uuid:account_id>/", views.account),
    path("api/v1/root/status/", views.root_status),
    path("api/v1/subscription/", billing_views.subscription),
    path("api/v1/packages/", billing_views.packages),
    path("api/v1/extension-requests/", billing_views.request_extension),
    path("api/v1/root/customers/", billing_views.root_customers),
    path("api/v1/root/trials/", billing_views.root_trial),
    path("api/v1/root/extension-requests/<uuid:request_id>/", billing_views.root_extension_decision),
    path("api/v1/root/subscriptions/<uuid:subscription_id>/trial/", billing_views.root_trial_schedule, name="customer-trial-schedule"),
    path("api/v1/root/subscriptions/<uuid:subscription_id>/extend/", billing_views.root_direct_extension, name="customer-direct-extension"),
]

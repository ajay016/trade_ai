from django.contrib import admin
from django.urls import path
from accounts import views
from billing import views as billing_views
from reporting import views as reporting_views
from operations import views as operations_views
from accounts import identity

urlpatterns = [
    path("api/v1/register/", identity.register),
    path("api/v1/verify-email/request/", identity.request_link, {"purpose":"verify"}),
    path("api/v1/verify-email/confirm/", identity.confirm_link, {"purpose":"verify"}),
    path("api/v1/password-reset/request/", identity.request_link, {"purpose":"reset"}),
    path("api/v1/password-reset/confirm/", identity.confirm_link, {"purpose":"reset"}),
    path("api/v1/root/readiness/", operations_views.readiness),
    path("api/v1/root/commands/", operations_views.commands),
    path("api/v1/reports/", reporting_views.reports),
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
    path("api/v1/root/subscriptions/<uuid:subscription_id>/extend/", billing_views.root_direct_extension),
]

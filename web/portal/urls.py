from django.urls import path
from . import views, trials, navigation, help_center
from .legacy_console import console as legacy_console
from .options import options
from .telegram_login import connection as telegram_connection
from .telegram_channel import channel
from . import customer_emails
from .capacity import dashboard as capacity_dashboard, notification_settings

urlpatterns = [path("", views.home, name="home"), path("logout/", views.sign_out)]
urlpatterns += [
    path('users/emails/', customer_emails.compose, name='customer-emails'),
    path('users/emails/<uuid:pk>/', customer_emails.report, name='customer-email-report'),
    path('help/guides/', help_center.library, name='help-library'),
    path('help/guides/<slug:slug>/', help_center.library, name='help-guide'),
    path('workspace/tutorials/', help_center.editor, name='help-editor'),
]
urlpatterns += [path('workspace/queue-counts/', navigation.queue_counts, name='owner-queue-counts')]
urlpatterns += [path('users/free-trials/', trials.queue, name='trial-queue'),
                path('users/free-trials/<int:pk>/servers/', trials.servers, name='trial-servers'),
                path('users/free-trials/<int:pk>/decision/', trials.decision, name='trial-decision')]
from billing import catalogue as billing_catalogue
from marketing.journey import button_event
urlpatterns += [path('pricing/', billing_catalogue.pricing, name='public-pricing'),
                path('pricing/select/<str:choice>/', billing_catalogue.select_offer, name='select-offer'),
                path('billing/offers/', billing_catalogue.offers, name='customer-offers'),
                path('billing/offers/trial-button/', button_event, name='trial-button-event'),
                path('billing/sales/', billing_catalogue.sales, name='sales-enquiries')]
from billing import portal as billing_portal
urlpatterns += [path('packages/settings/',billing_portal.settings),path('subscribe/',billing_portal.choose),
    path('packages/free-trial/',billing_portal.settings,{'section':'trial'},name='trial-settings'),
    path('packages/enterprise/', billing_portal.enterprise_card, name='enterprise-card'),
    path('packages/monthly/',billing_portal.settings,{'section':'monthly'},name='monthly-settings'),
    path('packages/profit-sharing/',billing_portal.settings,{'section':'profit'},name='profit-settings'),
    path('packages/<uuid:package_id>/edit/', billing_portal.edit_package, name='edit-package'),
    path('packages/<uuid:package_id>/<slug:operation>/',billing_portal.package_action,name='package-action'),
    path('billing/invoices/<uuid:invoice_id>/',billing_portal.invoice_detail,name='billing-invoice'),
    path('billing/',billing_portal.customer),path('users/<uuid:customer_id>/billing/',billing_portal.customer),
    path('billing/invoices/<uuid:invoice_id>/payment/',billing_portal.payment),
    path('billing/days/<int:day_id>/',billing_portal.daily_report)]
from .security import security, recovery
urlpatterns += [path('profile/security/', security, name='profile-security'), path('login/recover/', recovery, name='mfa-recovery')]
urlpatterns += [path('help/exness/', views.partner_readiness, name='partner-readiness')]
urlpatterns += [path('workspace/options/<slug:kind>/',options,name='workspace-options')]
urlpatterns += [path('login/verify/',views.verify_login,name='verify-login')]
urlpatterns += [path('check-your-email/',views.identity_inbox,name='identity-inbox')]
urlpatterns += [path('login/verify/qr/',views.login_qr,name='login-qr')]
urlpatterns += [path('controllers/demo-session/', legacy_console, name='legacy-demo-console')]
urlpatterns += [path('controllers/setup/', views.setup_status, name='setup-status')]
urlpatterns += [path('controllers/report-collection/', views.fleet_reports, name='fleet-report-collection')]
urlpatterns += [path('controllers/close-all/', views.close_all, name='owner-close-all')]
urlpatterns += [path('controllers/resources/', views.terminal_resources, name='terminal-resources')]
from . import resource_observation
urlpatterns += [path('controllers/resources/observation/',resource_observation.observation,name='resource-observation')]
urlpatterns += [path('controllers/message-inbox/', views.signal_inbox, name='signal-inbox')]
urlpatterns += [path('controllers/telegram/', telegram_connection, name='telegram-connection')]
urlpatterns += [path('controllers/email-check/', views.email_check, name='email-check')]
urlpatterns += [path('controllers/accounts/<uuid:account_id>/order-intents/', views.order_intents, name='order-intents')]
urlpatterns += [path('controllers/accounts/<uuid:account_id>/runtime/', views.account_runtime, name='account-runtime')]
urlpatterns += [path('controllers/accounts/<uuid:account_id>/configuration/', views.account_configuration, name='account-configuration')]
urlpatterns += [path('controllers/provisioning/', views.provisioning, name='terminal-provisioning')]
urlpatterns += [path('controllers/brokers/', views.broker_catalogue, name='broker-catalogue')]
urlpatterns += [path('controllers/hosts/', views.host_setup, name='host-setup')]
urlpatterns += [
    path('controllers/hosts/terminals/', views.host_setup, {'section': 'terminals'}, name='host-terminals'),
    path('controllers/hosts/register/', views.host_setup, {'section': 'register'}, name='host-register'),
    path('controllers/hosts/pairing/', views.host_setup, {'section': 'pairing'}, name='host-pairing'),
    path('controllers/hosts/gateway/', views.host_setup, {'section': 'gateway'}, name='host-gateway'),
    path('controllers/hosts/recovery/', views.host_setup, {'section': 'recovery'}, name='host-recovery'),
]
from .hosting_overview import windows_installer, setup_requests, setup_history, server_detail, transfer_account
urlpatterns += [path("controllers/hosting/requests/<uuid:account_id>/history/", setup_history, name="host-setup-history")]
urlpatterns += [path("controllers/hosting/servers/<uuid:machine_id>/", server_detail, name="hosting-server"),
                path("controllers/hosting/accounts/<uuid:account_id>/transfer/", transfer_account, name="hosting-transfer")]
urlpatterns += [path("controllers/hosting/requests/", setup_requests, name="host-setup-requests")]
urlpatterns += [path('controllers/hosts/windows-installer/', windows_installer, name='main-windows-installer')]
from .hosting_overview import overview as hosting_overview, placement_review, connection_guide, server_access
urlpatterns += [path('controllers/hosting/access/', server_access, name='server-access')]
urlpatterns += [path('controllers/hosting/guide/', connection_guide, name='hosting-guide')]
urlpatterns += [path('controllers/hosting/placement/<int:notice_id>/', placement_review, name='hosting-placement')]
urlpatterns += [path('controllers/hosting/', hosting_overview, name='hosting-overview')]
urlpatterns += [path('controllers/notifications/', notification_settings, name='notification-settings')]
urlpatterns += [path('controllers/telegram-channel/', channel, name='telegram-channel')]
urlpatterns += [path('controllers/capacity/', capacity_dashboard, name='capacity-alerts')]
urlpatterns += [path('accounts/<uuid:account_id>/connection/', views.account_connection, name='account-connection')]
urlpatterns += [path('accounts/<uuid:account_id>/partner-check/', views.account_partner_recheck, name='account-partner-recheck')]
urlpatterns += [path('accounts/removals/', views.removal_status, name='account-removal-status')]
urlpatterns += [path('accounts/activity/',views.account_activity,name='account-activities')]
urlpatterns += [path('accounts/<uuid:account_id>/activity/',views.account_activity,name='account-activity')]
urlpatterns += [path('accounts/<uuid:account_id>/automation/', views.account_automation,name='account-automation'),path('accounts/<uuid:account_id>/delete/',views.account_removal,name='account-removal')]
urlpatterns += [path('accounts/<uuid:account_id>/lots/', views.account_lots, name='account-lots')]
urlpatterns += [path('accounts/new/', views.account_register, name='account-register')]
urlpatterns += [path('accounts/new/status/<uuid:request_id>/', views.registration_status, name='registration-status')]
urlpatterns += [path('users/<uuid:customer_id>/accounts/', views.workspace, {'page':'accounts'}, name='customer-accounts')]
from .customer_verification import send as send_customer_verification
urlpatterns += [path('users/<uuid:customer_id>/verification/', send_customer_verification, name='customer-verification')]
urlpatterns += [path('controllers/accounts/<uuid:account_id>/', views.account_operations, name='account-operations')]
urlpatterns += [path(name+"/", views.auth_page, {"page":name}, name=name) for name in views.AUTH]
urlpatterns += [path("actions/<slug:action>/",views.action),path("accounts/<uuid:account_id>/",views.workspace,{'page':'accounts'})]
urlpatterns += [path(name+"/",views.workspace,{'page':name}) for name in views.PAGES]

urlpatterns += [path('accounts/<uuid:account_id>/signals/',views.signal_history,name='account-signals')]

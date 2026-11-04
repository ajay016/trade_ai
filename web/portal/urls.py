from django.urls import path
from . import views

urlpatterns = [path("", views.home, name="home"), path("logout/", views.sign_out)]
urlpatterns += [path('controllers/report-collection/', views.fleet_reports, name='fleet-report-collection')]
urlpatterns += [path('controllers/close-all/', views.close_all, name='owner-close-all')]
urlpatterns += [path('controllers/resources/', views.terminal_resources, name='terminal-resources')]
urlpatterns += [path('controllers/message-inbox/', views.signal_inbox, name='signal-inbox')]
urlpatterns += [path('controllers/email-check/', views.email_check, name='email-check')]
urlpatterns += [path('controllers/accounts/<uuid:account_id>/order-intents/', views.order_intents, name='order-intents')]
urlpatterns += [path('controllers/accounts/<uuid:account_id>/runtime/', views.account_runtime, name='account-runtime')]
urlpatterns += [path('controllers/accounts/<uuid:account_id>/configuration/', views.account_configuration, name='account-configuration')]
urlpatterns += [path('controllers/provisioning/', views.provisioning, name='terminal-provisioning')]
urlpatterns += [path('accounts/<uuid:account_id>/connection/', views.account_connection, name='account-connection')]
urlpatterns += [path('controllers/accounts/<uuid:account_id>/', views.account_operations, name='account-operations')]
urlpatterns += [path(name+"/", views.auth_page, {"page":name}, name=name) for name in views.AUTH]
urlpatterns += [path("actions/<slug:action>/",views.action),path("accounts/<uuid:account_id>/",views.workspace,{'page':'accounts'})]
urlpatterns += [path(name+"/",views.workspace,{'page':name}) for name in views.PAGES]

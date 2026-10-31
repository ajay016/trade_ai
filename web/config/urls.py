from django.contrib import admin
from django.urls import path
from accounts import views

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/v1/health/", views.health),
    path("api/v1/session/", views.session),
    path("api/v1/login/", views.sign_in),
    path("api/v1/logout/", views.sign_out),
    path("api/v1/accounts/", views.accounts),
    path("api/v1/accounts/<uuid:account_id>/", views.account),
    path("api/v1/root/status/", views.root_status),
]

from django.urls import path

from . import views

app_name = "team"
urlpatterns = [
    path("", views.directory, name="directory"),
    path("invite/", views.invite, name="invite"),
    path("customers/", views.customer_options, name="customers"),
    path("add-customer/", views.add_customer, name="add-customer"),
    path("join/<uuid:pk>/", views.accept, name="accept"),
    path("members/<uuid:pk>/", views.permissions, name="permissions"),
    path("members/<uuid:pk>/history/", views.history, name="history"),
    path("members/<uuid:pk>/<slug:action>/", views.manage, name="manage"),
    path("desk/", views.home, name="home"),
    path("desk/version/", views.version, name="version"),
    path("desk/<slug:key>/", views.feature, name="feature"),
    path("desk/<slug:key>/<slug:pk>/<slug:verb>/", views.command, name="command"),
]

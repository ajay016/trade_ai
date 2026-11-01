from django.urls import path
from . import views

urlpatterns = [path("", views.home, name="home"), path("logout/", views.sign_out)]
urlpatterns += [path(name+"/", views.auth_page, {"page":name}, name=name) for name in views.AUTH]

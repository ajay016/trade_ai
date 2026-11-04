from django.contrib.admin import AdminSite
from django.shortcuts import redirect
from accounts.mfa import mfa_session_valid


class RootAdminSite(AdminSite):
    def login(self, request, extra_context=None):
        from portal.views import auth_page
        if request.method == 'GET' and self.has_permission(request):
            return redirect('/admin/')
        return auth_page(request, owner_only=True)

    def has_permission(self, request):
        return request.user.is_active and request.user.is_superuser and mfa_session_valid(request)

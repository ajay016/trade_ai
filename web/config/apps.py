from django.contrib.admin.apps import AdminConfig


class RootAdminConfig(AdminConfig):
    # Import the actual site/form only after Django has populated auth models.
    default_site="config.admin_site.RootAdminSite"

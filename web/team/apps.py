from django.apps import AppConfig


class TeamConfig(AppConfig):
    name = "team"

    def ready(self):
        from django.contrib.auth.signals import user_logged_in
        from .access import bind_session
        user_logged_in.connect(bind_session, dispatch_uid="team.bind_session")

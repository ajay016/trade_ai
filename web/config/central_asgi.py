"""Serve collected panel assets and the existing Django application on Linux."""
from django.conf import settings
from starlette.applications import Starlette
from starlette.routing import Mount
from starlette.staticfiles import StaticFiles

from .asgi import application as django_application

if settings.LOCAL_COMPOSE_CONTAINER:
    # Look up edited assets immediately, without writing to the source mount.
    from django.contrib.staticfiles.handlers import ASGIStaticFilesHandler
    application = ASGIStaticFilesHandler(django_application)
else:
    application = Starlette(routes=[
        Mount("/static", app=StaticFiles(directory=settings.STATIC_ROOT)),
        Mount("/", app=django_application),
    ])

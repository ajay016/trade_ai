"""The product test runner supports inventory-free fixtures. Configured fleets always enforce limits."""
from .settings import *  # noqa: F403

CAPACITY_HOSTLESS_FIXTURE = True
LOCAL_COMPOSE = LOCAL_COMPOSE_CONTAINER = False
WORKER_REFERENCE_HOST = ''

# StaticLiveServerTestCase serves source files through finders, even if a prior
# collectstatic left a production manifest in this checkout. Build tests use
# VersionedStaticFilesStorage directly with a disposable STATIC_ROOT.
STORAGES = {**STORAGES, "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"}}

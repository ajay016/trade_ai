"""The product test runner supports inventory-free fixtures. Configured fleets always enforce limits."""
from .settings import *  # noqa: F403

CAPACITY_HOSTLESS_FIXTURE = True
LOCAL_COMPOSE = LOCAL_COMPOSE_CONTAINER = False
WORKER_REFERENCE_HOST = ''

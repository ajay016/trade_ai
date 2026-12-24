"""RabbitMQ carries a job family name. All customer state stays in PostgreSQL."""
import os
from urllib.parse import unquote, urlsplit

from celery import Celery
from kombu import Queue

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
from django.conf import settings

broker = settings.BACKGROUND_BROKER_URL
address = urlsplit(broker)
if (address.scheme not in {"amqp", "amqps"} or not address.username or not address.password
        or not address.hostname or unquote(address.path) in ("", "/", "//")):
    raise ValueError("Configure a private RabbitMQ vhost using WEB_CELERY_BROKER_URL.")

app = Celery("tradehum", broker=broker, include=["billing.tasks"])
app.conf.update(
    accept_content=["json"], task_serializer="json", task_ignore_result=True,
    task_create_missing_queues=False, worker_prefetch_multiplier=1,
    task_acks_late=True, task_reject_on_worker_lost=True,
    broker_connection_retry_on_startup=True, broker_transport_options={"confirm_publish": True},
    worker_enable_remote_control=False, worker_hijack_root_logger=False,
    task_queues=[Queue(queue) for queue in ("finance", "reporting", "communications", "capacity")],
    task_default_queue="finance", timezone="UTC",
)

# Each queue has its own worker. Poll messages can expire safely because the due
# time and event wakeups survive in the database. Beat holds no business state.
from billing.job_groups import GROUPS

app.conf.beat_schedule = {
    name: {
        "task": "tradehum.maintenance", "args": (name,),
        "schedule": 1.0 if name == "capacity" else 10.0,
        "options": {"queue": queue, "expires": 5 if name == "capacity" else 15},
    } for name, (_, queue) in GROUPS.items()
}
app.conf.beat_schedule["identity_mail"] = {
    "task": "tradehum.identity_mail", "schedule": 2.0,
    "options": {"queue": "communications", "expires": 5},
}

"""Choose the scheduler once, before a new broker-backed site starts serving."""
from django.conf import settings
from django.db import migrations


# Freeze the initial set. Later additions need their own rollout decision.
JOBS = ("renewals", "statements", "changes", "billing_mail", "capacity", "capacity_mail", "partners")


def initialize_jobs(apps, schema_editor):
    if not settings.BACKGROUND_BROKER_URL.strip():
        return
    db = schema_editor.connection.alias
    jobs = apps.get_model("billing", "BackgroundJob").objects.using(db)
    # Never silently take over a running installation, even an old release
    # that has users or billing history but no persisted scheduler choices yet.
    if (jobs.exists() or apps.get_model(settings.AUTH_USER_MODEL).objects.using(db).exists()
            or apps.get_model("billing", "BillingRun").objects.using(db).exists()):
        return
    model = jobs.model
    jobs.bulk_create([model(name=name, backend="celery") for name in JOBS])


class Migration(migrations.Migration):
    dependencies = [("billing", "0038_backgroundjob")]

    # Reversing a release must not erase execution history or owner overrides.
    operations = [migrations.RunPython(initialize_jobs, migrations.RunPython.noop)]

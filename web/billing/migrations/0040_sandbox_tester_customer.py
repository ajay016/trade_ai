"""Bind tester privileges to a registered identity. Retire unmatched email invitations."""
from django.conf import settings
from django.db import migrations, models
from django.db.models.functions import Lower
from django.utils import timezone


def bind_testers(apps, schema_editor):
    db = schema_editor.connection.alias
    customers = apps.get_model(settings.AUTH_USER_MODEL).objects.using(db).filter(
        is_superuser=False).annotate(address=Lower('email')).filter(address=models.OuterRef('email'))
    grants = apps.get_model('billing', 'CustomerAccessGrant').objects.using(db).filter(kind='sandbox')
    # Never pass an unmatched invitation on to the next person who registers that email.
    # Leave ambiguous legacy spellings inactive instead of selecting a customer arbitrarily.
    matched = customers.order_by().values('address').annotate(
        matches=models.Count('pk'), customer=models.Min('pk')).filter(matches=1)
    if schema_editor.connection.vendor == 'postgresql':
        # Validate the new FK before subsequent ALTER TABLE constraints in this transaction.
        schema_editor.execute('SET CONSTRAINTS ALL IMMEDIATE')
    grants.update(tester_id=models.Subquery(matched.values('customer')))
    grants.filter(ended_at=None, tester_id=None).update(ended_at=timezone.now())


class Migration(migrations.Migration):
    dependencies = [('billing', '0039_fresh_celery_jobs'), migrations.swappable_dependency(settings.AUTH_USER_MODEL)]
    operations = [
        migrations.AddField(
            model_name='customeraccessgrant', name='tester',
            field=models.ForeignKey(to=settings.AUTH_USER_MODEL, related_name='sandbox_memberships',
                                    null=True, editable=False, on_delete=models.CASCADE)),
        migrations.RunPython(bind_testers, migrations.RunPython.noop),
        migrations.AddConstraint(
            model_name='customeraccessgrant',
            constraint=models.CheckConstraint(
                condition=~models.Q(kind='sandbox') | models.Q(tester__isnull=False) | models.Q(ended_at__isnull=False),
                name='active_sandbox_requires_customer')),
        migrations.AddConstraint(
            model_name='customeraccessgrant',
            constraint=models.UniqueConstraint(fields=['tester'], condition=models.Q(kind='sandbox', ended_at=None),
                                               name='one_active_sandbox_per_customer')),
    ]

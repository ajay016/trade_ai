import uuid
from django.conf import settings
from django.db import migrations, models
from django.db.models.functions import Lower
import django.db.models.deletion


def import_names(apps, schema_editor):
    Broker = apps.get_model('trading', 'Broker')
    Legacy = apps.get_model('trading', 'BrokerServer')
    # Preserve administered catalogue names, not unverified customer-entered names.
    for row in Legacy.objects.order_by('broker', 'pk').iterator():
        broker, _ = Broker.objects.get_or_create(name__iexact=row.broker.strip(),
            defaults={'name': row.broker.strip(), 'active': row.active})
        if row.active and not broker.active:
            broker.active = True
            broker.save(update_fields=['active'])


class Migration(migrations.Migration):
    dependencies = [('trading', '0005_provisional_account_identity'), migrations.swappable_dependency(settings.AUTH_USER_MODEL)]
    operations = [
        migrations.CreateModel(name='Broker', fields=[
            ('id', models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
            ('name', models.CharField(max_length=80)), ('active', models.BooleanField(default=True)),
            ('updated_at', models.DateTimeField(auto_now=True)),
        ], options={'ordering': ['name', 'id'], 'constraints': [models.UniqueConstraint(Lower('name'), name='broker_name_once')]}),
        migrations.CreateModel(name='BrokerEvent', fields=[
            ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
            ('active', models.BooleanField()), ('recorded_at', models.DateTimeField(auto_now_add=True)),
            ('actor', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to=settings.AUTH_USER_MODEL)),
            ('broker', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to='trading.broker')),
        ]),
        migrations.RunPython(import_names, migrations.RunPython.noop),
    ]

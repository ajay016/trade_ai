import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ('operations', '0046_accountlease_remote_status'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]
    operations = [
        migrations.CreateModel(
            name='AccountManifestCleanup',
            fields=[
                ('account_id', models.UUIDField(primary_key=True, serialize=False)),
                ('label', models.CharField(max_length=100)),
                ('retry_at', models.DateTimeField(db_index=True)),
                ('issue', models.CharField(blank=True, max_length=16)),
                ('owner', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,
                                            to=settings.AUTH_USER_MODEL)),
            ],
        ),
    ]

from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [('worker_gateway', '0006_remote_host_checks')]
    operations = [
        migrations.AddField(
            model_name='hostconnection', name='pairing_code',
            field=models.CharField(max_length=12, unique=True, null=True, editable=False),
        ),
    ]

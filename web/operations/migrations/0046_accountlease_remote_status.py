from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [('operations', '0045_capacitysettings_email_enabled')]
    operations = [
        migrations.AddField(model_name='accountlease', name='remote_status',
                            field=models.JSONField(null=True, blank=True)),
    ]

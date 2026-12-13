from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [('operations', '0044_fleet_registration_order')]
    operations = [
        migrations.AddField(model_name='capacitysettings', name='email_enabled', field=models.BooleanField(db_default=True, default=True)),
    ]

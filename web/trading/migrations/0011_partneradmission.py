from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [('trading', '0010_durable_partner_conflicts')]
    operations = [
        migrations.CreateModel(name='PartnerAdmission', fields=[
            ('account', models.OneToOneField(on_delete=models.CASCADE, primary_key=True, serialize=False, to='trading.tradingaccount')),
            ('client_uid', models.UUIDField(db_index=True)),
            ('checked_at', models.DateTimeField()),
        ]),
    ]

from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [('trading', '0006_broker_names')]
    operations = [
        migrations.AddField(model_name='tradingaccount',name='identity_claim_key',field=models.CharField(max_length=64,null=True,editable=False)),
        migrations.CreateModel(name='AccountIdentityClaim',fields=[
            ('key',models.CharField(max_length=64,primary_key=True,serialize=False)),
            ('expires_at',models.DateTimeField(null=True)),
            ('verified',models.BooleanField(default=False)),
            ('account',models.OneToOneField(on_delete=django.db.models.deletion.CASCADE,to='trading.tradingaccount')),
        ]),
    ]

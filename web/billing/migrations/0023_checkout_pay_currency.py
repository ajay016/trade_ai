from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [('billing', '0022_tradehum_public_brand')]
    operations = [
        migrations.AddField(
            model_name='cryptocheckout',
            name='pay_currency',
            field=models.CharField(max_length=24, blank=True, default=''),
        ),
    ]

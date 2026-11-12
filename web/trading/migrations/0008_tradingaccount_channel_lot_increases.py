from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [('trading', '0007_account_identity_claim')]
    operations = [migrations.AddField(model_name='tradingaccount', name='channel_lot_increases',
                                     field=models.BooleanField(default=False))]

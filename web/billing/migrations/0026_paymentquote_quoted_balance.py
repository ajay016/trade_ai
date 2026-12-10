from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [('billing', '0025_withdraw_unstarted_renewals')]
    operations = [
        migrations.AddField(model_name='paymentquote', name='quoted_balance',
                            field=models.DecimalField(max_digits=12, decimal_places=2, null=True, editable=False)),
    ]

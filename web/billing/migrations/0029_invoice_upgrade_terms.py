from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [('billing', '0028_package_card_descriptions')]
    operations = [
        migrations.RemoveConstraint(model_name='invoice', name='subscription_charge_period_once'),
        migrations.AddConstraint(model_name='invoice', constraint=models.UniqueConstraint(
            fields=('subscription','kind','period_start'), name='subscription_charge_period_once',
            condition=~models.Q(review_required=True, review_reason__in=('Superseded by the requested package change. Do not pay this invoice.', 'Renewal cancelled before the next billing period. No payment is due.')))),
        migrations.AddField(model_name='invoice', name='upgrade_terms',
                            field=models.JSONField(null=True, editable=False)),
    ]

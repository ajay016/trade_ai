from django.db import migrations
from django.db.models import F


def withdraw_unstarted_renewals(apps, schema_editor):
    invoices = apps.get_model('billing', 'Invoice').objects.using(schema_editor.connection.alias)
    # Never rewrite the issued price, a paid period or an invoice with a payment trail.
    invoices.filter(kind='monthly', paid_at__isnull=True, review_required=False,
                    subscription__cancelled_at__lt=F('period_start'), period_start=F('subscription__paid_through'),
                    crypto_checkout__isnull=True, manual_payments__isnull=True, payment_quotes__isnull=True).update(
                        review_required=True, review_reason='Renewal cancelled before the next billing period. No payment is due.')


class Migration(migrations.Migration):
    dependencies = [('billing', '0024_invoice_pricing_terms')]
    operations = [migrations.RunPython(withdraw_unstarted_renewals, migrations.RunPython.noop)]

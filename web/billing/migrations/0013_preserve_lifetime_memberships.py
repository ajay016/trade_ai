from django.db import migrations


def preserve(apps,schema_editor):
    Invoice=apps.get_model('billing','Invoice')
    Membership=apps.get_model('billing','LifetimeMembership')
    Day=apps.get_model('billing','DailyProfit')
    for invoice in Invoice.objects.filter(kind='joining',paid_at__isnull=False).select_related('subscription').iterator():
        Membership.objects.get_or_create(owner_id=invoice.subscription.owner_id,defaults={
            'package_id':invoice.subscription.package_id,'invoice_id':invoice.pk,'paid_at':invoice.paid_at})
    for day in Day.objects.filter(status='ready').select_related('invoice').iterator():
        day.assessed_amount=day.invoice.amount if day.invoice_id else 0
        day.save(update_fields=['assessed_amount'])


class Migration(migrations.Migration):
    dependencies=[('billing','0012_billing_catchup_and_transitions')]
    operations=[migrations.RunPython(preserve,migrations.RunPython.noop)]

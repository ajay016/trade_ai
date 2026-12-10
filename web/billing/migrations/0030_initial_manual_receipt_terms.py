from uuid import UUID

from django.db import migrations


def attribute_initial_manual_receipts(apps, schema_editor):
    Invoice = apps.get_model('billing', 'Invoice')
    Audit = apps.get_model('billing', 'BillingAudit')
    Package = apps.get_model('billing', 'PackageVersion')
    Change = apps.get_model('billing', 'PackageChange')
    db = schema_editor.connection.alias
    invoices = Invoice.objects.using(db)
    candidates = invoices.filter(kind='monthly', issued_at__isnull=True, billed_package__isnull=True,
                                 billed_slots__isnull=True, paid_at__isnull=False, review_required=False)
    for bill in candidates.iterator():
        if bill.payment_reference != f'manual:{bill.pk}' or bill.paid_at < bill.period_start:
            continue
        if invoices.filter(subscription_id=bill.subscription_id, paid_at__lte=bill.paid_at).exclude(pk=bill.pk).exists():
            continue
        if Change.objects.using(db).filter(subscription_id=bill.subscription_id, requested_at__lte=bill.paid_at).exists():
            continue
        events = Audit.objects.using(db).filter(subscription_id=bill.subscription_id, recorded_at__lte=bill.paid_at)
        selection = events.filter(action='plan_selected', recorded_at__lte=bill.period_start).first()
        if not selection or events.exclude(pk=selection.pk).exists():
            continue
        # Only attribute the first purchase with a single, matching settled receipt and a recorded choice.
        receipts = list(bill.manual_payments.using(db).filter(voided_at__isnull=True)
                        .values_list('paid_at', 'currency', 'amount'))
        if receipts != [(bill.paid_at, bill.currency, bill.amount)]:
            continue
        slots = selection.after.get('slots')
        try:
            package_id = UUID(str(selection.after.get('package')))
        except ValueError:
            continue
        plan = Package.objects.using(db).filter(pk=package_id, billing_type='monthly', currency=bill.currency).first()
        if not plan or type(slots) is not int or not 1 <= slots <= 1000 or plan.bundle_size < 1:
            continue
        if plan.mode == 'fixed' and slots > plan.bundle_size:
            continue
        units = (slots + plan.bundle_size - 1) // plan.bundle_size
        if units * plan.price == bill.amount:
            invoices.filter(pk=bill.pk, billed_package__isnull=True).update(billed_package_id=plan.pk, billed_slots=slots)


class Migration(migrations.Migration):
    dependencies = [('billing', '0029_invoice_upgrade_terms')]
    operations = [migrations.RunPython(attribute_initial_manual_receipts, migrations.RunPython.noop)]

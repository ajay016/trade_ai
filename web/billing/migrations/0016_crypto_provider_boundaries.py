from django.db import migrations,models


def backfill(apps,schema_editor):
    Checkout=apps.get_model('billing','CryptoCheckout')
    for name in ('CryptoPayment','CryptoEvent'):
        Model=apps.get_model('billing',name)
        for item in Model.objects.using(schema_editor.connection.alias).iterator():
            checkout=Checkout.objects.using(schema_editor.connection.alias).get(pk=item.checkout_id)
            Model.objects.using(schema_editor.connection.alias).filter(pk=item.pk).update(provider=checkout.provider,environment=checkout.environment)


class Migration(migrations.Migration):
    dependencies=[('billing','0015_billing_email_outbox')]
    operations=[
        migrations.AddField(model_name=name,name='provider',field=models.CharField(default='nowpayments',editable=False,max_length=32))
        for name in ('cryptocheckout','cryptopayment','cryptoevent')
    ]+[
        migrations.AddField(model_name=name,name='environment',field=models.CharField(default='',editable=False,max_length=12),preserve_default=False)
        for name in ('cryptopayment','cryptoevent')
    ]+[
        migrations.RunPython(backfill,migrations.RunPython.noop),
        migrations.AlterField(model_name='cryptocheckout',name='provider_invoice_id',field=models.CharField(max_length=80,null=True)),
        migrations.AlterField(model_name='cryptopayment',name='payment_id',field=models.CharField(max_length=80)),
        migrations.AlterField(model_name='cryptoevent',name='digest',field=models.CharField(max_length=64)),
        migrations.AddConstraint(model_name='cryptocheckout',constraint=models.UniqueConstraint(fields=('provider','environment','provider_invoice_id'),name='crypto_provider_invoice_once')),
        migrations.AddConstraint(model_name='cryptopayment',constraint=models.UniqueConstraint(fields=('provider','environment','payment_id'),name='crypto_provider_payment_once')),
        migrations.AddConstraint(model_name='cryptoevent',constraint=models.UniqueConstraint(fields=('provider','environment','digest'),name='crypto_provider_event_once')),
    ]

from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [('billing', '0033_approved_discount_occasions')]

    operations = [
        migrations.AddField(
            model_name='packageversion', name='removed_at',
            field=models.DateTimeField(blank=True, editable=False, null=True),
        ),
        migrations.AddConstraint(
            model_name='packageversion',
            constraint=models.CheckConstraint(
                condition=models.Q(removed_at__isnull=True) | models.Q(active=False),
                name='removed_package_inactive',
            ),
        ),
    ]

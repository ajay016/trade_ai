from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('accounts', '0008_customer_notices'),
    ]

    operations = [
        migrations.AddField(
            model_name='customernotice',
            name='rich_body',
            field=models.JSONField(blank=True, null=True),
        ),
    ]

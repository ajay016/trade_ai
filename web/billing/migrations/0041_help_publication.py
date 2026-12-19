from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [('billing', '0040_sandbox_tester_customer')]
    operations = [
        migrations.CreateModel(
            name='HelpPublication',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('video_ids', models.JSONField(default=dict)),
                ('telegram', models.CharField(blank=True, max_length=32)),
                ('revision', models.PositiveIntegerField(default=0)),
            ],
        ),
    ]

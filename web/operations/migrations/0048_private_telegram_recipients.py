import re

from django.db import migrations, models


def bind_private_deliveries(apps, schema_editor):
    using = schema_editor.connection.alias
    settings = apps.get_model('operations', 'CapacitySettings').objects.using(using)
    config = settings.filter(pk=1).first()
    chat = config.telegram_chat.strip() if config else ''
    if not re.fullmatch(r'[1-9][0-9]{0,12}', chat) or int(chat) > 0xffffffffff:
        # Never convert a negative group ID into a different user's positive ID.
        settings.filter(pk=1).update(telegram_enabled=False, telegram_chat='')
        return
    if not config.telegram_enabled:
        return
    # Only unsent, unclaimed rows had a known destination at upgrade time.
    # Keep historical receipts and uncertain provider claims unchanged.
    for name, field in [('CapacityDelivery', 'channel'), ('TrialNotification', 'kind')]:
        rows = apps.get_model('operations', name).objects.using(using)
        rows.filter(**{field: 'telegram'}, destination='configured chat', sent_at=None,
                    delivery_started_at=None).update(destination=chat)


class Migration(migrations.Migration):
    dependencies = [('operations', '0047_account_manifest_cleanup')]
    operations = [
        migrations.AlterField(model_name='capacitysettings', name='telegram_chat',
                              field=models.TextField(blank=True, help_text='One private Telegram user ID per line.')),
        migrations.AlterField(model_name='capacitysettings', name='telegram_enabled',
                              field=models.BooleanField(default=False)),
        migrations.RunPython(bind_private_deliveries),
    ]

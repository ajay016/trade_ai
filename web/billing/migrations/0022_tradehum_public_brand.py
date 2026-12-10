import re

from django.db import migrations
from django.utils import timezone


def update_public_brand(apps, schema_editor):
    alias = schema_editor.connection.alias
    packages = apps.get_model("billing", "PackageVersion").objects.using(alias)
    # Keep the existing package ID and version so subscriptions retain their terms.
    packages.filter(name="SignalDesk Align").update(name="TradeHum Align")

    policies = apps.get_model("billing", "WebsitePolicy").objects.using(alias)
    for policy in policies.select_for_update().filter(body__contains="SignalDesk"):
        # The editor stores sanitized HTML. Preserve tags and link destinations.
        parts = re.split(r"(<[^>]+>)", policy.body)
        for i in range(0, len(parts), 2):
            parts[i] = parts[i].replace("TradeHum builds SignalDesk so you can", "TradeHum helps you")
            parts[i] = parts[i].replace("SignalDesk", "TradeHum")
        body = "".join(parts)
        if body != policy.body:
            policies.filter(pk=policy.pk).update(
                body=body, revision=policy.revision + 1, updated_at=timezone.now()
            )


class Migration(migrations.Migration):
    dependencies = [("billing", "0021_prepaid_monthly_cycles")]
    operations = [migrations.RunPython(update_public_brand)]

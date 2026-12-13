from django.db import migrations, models


def registration_history(apps, editor):
    db = editor.connection.alias
    hosts = apps.get_model('operations', 'WorkerHost').objects.using(db)
    evidence = {}
    def remember(host, stamp):
        if stamp and (host not in evidence or stamp < evidence[host]):
            evidence[host] = stamp
    for name, field in [('operations.BrokerTerminalTemplate', 'created_at'),
                        ('worker_gateway.HostConnection', 'enrolled_at')]:
        rows = apps.get_model(name).objects.using(db).values('host_id').annotate(first=models.Min(field))
        for row in rows:
            remember(str(row['host_id']), row['first'])
    audits = apps.get_model('billing', 'BillingAudit').objects.using(db).filter(
        action='host_display_saved').values('after__host').annotate(first=models.Min('recorded_at'))
    for row in audits:
        remember(row['after__host'], row['first'])
    # Legacy UUIDs have no chronology. Only use the name for ties or missing evidence.
    rows = list(hosts.all())
    rows.sort(key=lambda h: (str(h.pk) not in evidence, evidence.get(str(h.pk)), h.name))
    for n, host in enumerate(rows, 1):
        host.registration_order = n
    if rows:
        hosts.bulk_update(rows, ['registration_order'])
        with editor.connection.cursor() as cursor:
            cursor.execute("SELECT setval('operations_host_fifo_seq', %s)", [len(rows)])


class Migration(migrations.Migration):
    dependencies = [
        ('operations', '0043_cleanup_external_worker_data'),
        ('worker_gateway', '0007_host_pairing_code'),
        ('billing', '0039_fresh_celery_jobs'),
    ]
    operations = [
        migrations.RunSQL('CREATE SEQUENCE operations_host_fifo_seq', 'DROP SEQUENCE operations_host_fifo_seq'),
        migrations.AddField('workerhost', 'registration_order', models.BigIntegerField(null=True, editable=False)),
        migrations.RunPython(registration_history, migrations.RunPython.noop),
        migrations.AlterField('workerhost', 'registration_order', models.BigIntegerField(
            unique=True, editable=False, db_default=models.Func(models.Value('operations_host_fifo_seq'),
            function='nextval', output_field=models.BigIntegerField()))),
        migrations.AddField('trialrequest', 'host_layout', models.JSONField(default=dict, db_default=dict())),
        migrations.AddField('capacitynotice', 'allocation', models.JSONField(default=dict, db_default=dict())),
    ]

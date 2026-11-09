from django.db import migrations,models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies=[('worker_gateway','0003_credential_rollover')]
    operations=[migrations.CreateModel(name='RequestBudget',fields=[
        ('id',models.BigAutoField(auto_created=True,primary_key=True,serialize=False,verbose_name='ID')),
        ('scope',models.CharField(max_length=32)),
        ('window_started',models.DateTimeField()),
        ('requests',models.PositiveIntegerField(default=0)),
        ('credential',models.ForeignKey(on_delete=django.db.models.deletion.CASCADE,to='worker_gateway.credential')),
    ],options={'constraints':[models.UniqueConstraint(fields=('credential','scope'),name='worker_request_budget_scope')]})]

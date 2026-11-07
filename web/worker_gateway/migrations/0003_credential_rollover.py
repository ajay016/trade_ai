from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [('worker_gateway', '0002_worker_streams')]
    operations = [
        migrations.AddField(model_name='credential',name='replaces',field=models.OneToOneField(
            null=True,blank=True,on_delete=django.db.models.deletion.SET_NULL,related_name='successor',to='worker_gateway.credential')),
        migrations.AddField(model_name='credential',name='handover_at',field=models.DateTimeField(null=True,blank=True)),
    ]

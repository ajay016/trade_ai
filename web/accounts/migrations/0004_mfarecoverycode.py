from django.db import migrations, models
import django.db.models.deletion
from django.conf import settings


class Migration(migrations.Migration):
    dependencies = [('accounts', '0003_user_email_verified_at_user_signup_pending')]
    operations = [migrations.CreateModel(name='MfaRecoveryCode', fields=[
        ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
        ('device_version', models.UUIDField()),
        ('digest', models.CharField(editable=False, max_length=64, unique=True)),
        ('created_at', models.DateTimeField(auto_now_add=True)),
        ('used_at', models.DateTimeField(editable=False, null=True)),
        ('user', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, to=settings.AUTH_USER_MODEL)),
    ])]

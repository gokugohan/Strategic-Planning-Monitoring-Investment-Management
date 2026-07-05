# Generated manually

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('portal', '0003_systemsettings_new_fields'),
    ]

    operations = [
        migrations.RemoveField(
            model_name='systemsettings',
            name='primary_color',
        ),
        migrations.AddField(
            model_name='systemsettings',
            name='favicon',
            field=models.ImageField(blank=True, null=True, upload_to='settings/favicons/'),
        ),
    ]

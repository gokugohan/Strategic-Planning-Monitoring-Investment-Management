# Generated manually

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('portal', '0002_systemsettings_updated_by'),
    ]

    operations = [
        migrations.AddField(
            model_name='systemsettings',
            name='portal_short_name',
            field=models.CharField(default='SPIMIS', max_length=50),
        ),
        migrations.AddField(
            model_name='systemsettings',
            name='primary_color',
            field=models.CharField(default='#ce1126', max_length=20),
        ),
        migrations.AddField(
            model_name='systemsettings',
            name='support_email',
            field=models.EmailField(blank=True, max_length=255, null=True),
        ),
        migrations.AddField(
            model_name='systemsettings',
            name='maintenance_mode',
            field=models.BooleanField(default=False),
        ),
        migrations.AlterField(
            model_name='systemsettings',
            name='portal_name',
            field=models.CharField(default='Strategic Planning and Investment Management Information System', max_length=255),
        ),
    ]

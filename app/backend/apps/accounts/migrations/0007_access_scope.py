import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("accounts", "0006_encrypt_two_factor_secret"),
        ("budget", "0001_initial"),
        ("organization", "0001_initial"),
    ]

    operations = [
        migrations.AddField(
            model_name="user",
            name="funding_sources",
            field=models.ManyToManyField(
                blank=True,
                help_text="Development partners read only what these sources fund.",
                related_name="donor_accounts",
                to="budget.fundingsource",
            ),
        ),
        migrations.AlterField(
            model_name="user",
            name="region",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.PROTECT,
                related_name="users",
                to="organization.municipality",
            ),
        ),
    ]

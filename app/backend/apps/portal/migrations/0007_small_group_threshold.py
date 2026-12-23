import django.core.validators
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("portal", "0006_review_of_values")]

    operations = [
        migrations.AddField(
            model_name="systemsettings",
            name="small_group_threshold",
            field=models.PositiveSmallIntegerField(
                default=5,
                help_text="Public data hides numbers of people below this (reporting/small_groups.py).",
                validators=[
                    django.core.validators.MinValueValidator(3),
                    django.core.validators.MaxValueValidator(100),
                ],
            ),
        ),
    ]

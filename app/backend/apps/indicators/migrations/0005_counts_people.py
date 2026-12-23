from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("indicators", "0004_indicator_is_public")]

    operations = [
        migrations.AddField(
            model_name="indicator",
            name="counts_people",
            field=models.BooleanField(
                default=False,
                help_text="Numbers of people: small groups are hidden in public data (see units.py).",
            ),
        ),
    ]

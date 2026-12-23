from django.db import migrations

import apps.accounts.secret_field


def encrypt_existing(apps, schema_editor):
    User = apps.get_model("accounts", "User")
    for pk, secret in User.objects.exclude(mfa_secret="").values_list("pk", "mfa_secret"):
        User.objects.filter(pk=pk).update(mfa_secret=secret)  # the field encrypts it


class Migration(migrations.Migration):

    dependencies = [
        ("accounts", "0005_must_change_password"),
    ]

    operations = [
        migrations.AlterField(
            model_name="user",
            name="mfa_secret",
            field=apps.accounts.secret_field.EncryptedCharField(
                blank=True, default="", max_length=255
            ),
        ),
        migrations.RunPython(encrypt_existing, migrations.RunPython.noop),
    ]

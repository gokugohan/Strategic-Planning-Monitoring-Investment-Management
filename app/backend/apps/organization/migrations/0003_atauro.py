from django.db import migrations


def add(apps, schema_editor):
    """Ataúro is a municipality of its own since 2022. Systems that already have
    their municipalities get it here, new ones from ``seed_org``."""
    municipality = apps.get_model("organization", "Municipality")
    known = municipality._base_manager
    if known.exists() and not known.filter(code="atauro").exists():
        municipality(code="atauro", name="Ataúro").save()


class Migration(migrations.Migration):
    dependencies = [("organization", "0002_ministry_deleted_at_ministry_deleted_by_and_more")]

    operations = [migrations.RunPython(add, migrations.RunPython.noop)]

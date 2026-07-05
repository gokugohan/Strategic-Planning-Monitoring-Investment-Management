from django.contrib.postgres.operations import CreateExtension
from django.db import migrations


class Migration(migrations.Migration):
    """Ensure the PostGIS extension exists before any geometry column is added.
    Idempotent (CREATE EXTENSION IF NOT EXISTS); also provisions the test DB."""

    dependencies = [
        ("proposals", "0001_initial"),
    ]

    operations = [
        CreateExtension("postgis"),
    ]

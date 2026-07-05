from django.apps import AppConfig
from django.core.management import call_command
from django.db.models.signals import post_migrate


def _seed_roles(sender, **kwargs):
    """Seed the DB with the standard SPIMIS roles after migrations."""
    call_command("seed_roles")


class RbacConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.rbac"
    label = "rbac"

    def ready(self):
        post_migrate.connect(_seed_roles, sender=self)

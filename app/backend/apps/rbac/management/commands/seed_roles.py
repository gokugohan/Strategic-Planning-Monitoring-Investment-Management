from django.core.management.base import BaseCommand

from apps.rbac.constants import ROLE_DEFINITIONS
from apps.rbac.models import Role


class Command(BaseCommand):
    help = "Create/update the 11 SPIMIS roles (idempotent)."

    def handle(self, *args, **options):
        created, updated = 0, 0
        for definition in ROLE_DEFINITIONS:
            _, was_created = Role.objects.update_or_create(
                code=definition["code"],
                defaults={
                    "name": definition["name"],
                    "description": definition["description"],
                    "national_scope": definition["national_scope"],
                },
            )
            if was_created:
                created += 1
            else:
                updated += 1
        self.stdout.write(
            self.style.SUCCESS(f"Roles seeded: {created} created, {updated} updated.")
        )

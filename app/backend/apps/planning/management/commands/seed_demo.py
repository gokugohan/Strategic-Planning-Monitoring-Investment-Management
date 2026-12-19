import os

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError

from apps.organization.models import Ministry
from apps.rbac.models import Role

User = get_user_model()

DEMO_PASSWORD = "password"

DEMO_DISABLED_MESSAGE = (
    "Demo data tools are disabled: they create accounts with a well-known password "
    "and the purge deletes ALL planning data. Allowed only when DEBUG is on or "
    "SPIMIS_ENABLE_DEMO_DATA=true (demo/training servers, never production)."
)


def demo_seeding_allowed() -> bool:
    """Demo accounts and demo-data purge: development, or an explicit opt-in."""
    opt_in = os.environ.get("SPIMIS_ENABLE_DEMO_DATA", "").strip().lower() in ("1", "true", "yes")
    return settings.DEBUG or opt_in


def require_demo_seeding_allowed() -> None:
    if not demo_seeding_allowed():
        raise CommandError(DEMO_DISABLED_MESSAGE)

DEMO_USERS = [
    {
        "email": "admin@spimis.tl",
        "full_name": "System Administrator",
        "role": "system_admin",
        "ministry_code": None,
        "is_staff": True,
        "is_superuser": True,
    },
    {
        "email": "planner@spimis.tl",
        "full_name": "MPIE Sector Planner",
        "role": "sector_planner",
        "ministry_code": "mpie",
    },
    {
        "email": "reviewer@spimis.tl",
        "full_name": "MPIE Reviewer",
        "role": "reviewer",
        "ministry_code": "mpie",
    },
    {
        "email": "financial@spimis.tl",
        "full_name": "Finance Officer",
        "role": "financial_officer",
        "ministry_code": "mof",
    },
    {
        "email": "me@spimis.tl",
        "full_name": "M&E Officer",
        "role": "me_officer",
        "ministry_code": "mpie",
    },
    {
        "email": "approver@spimis.tl",
        "full_name": "Director General (Approver)",
        "role": "approver",
        "ministry_code": "mpie",
    },
    {
        "email": "dataentry@spimis.tl",
        "full_name": "MOH Data Provider",
        "role": "data_provider",
        "ministry_code": "moh",
    },
    {
        "email": "donor@spimis.tl",
        "full_name": "Donor Observer",
        "role": "donor_viewer",
        "ministry_code": None,
    },
    {
        "email": "auditor@spimis.tl",
        "full_name": "Internal Auditor",
        "role": "auditor",
        "ministry_code": None,
    },
    {
        "email": "mpie@spimis.tl",
        "full_name": "MPIE National Planner",
        "role": "mpie_planner",
        "ministry_code": "mpie",
    },
]


class Command(BaseCommand):
    help = (
        "Create/update demo user accounts (idempotent). "
        "Requires seed_roles + seed_org to have run first."
    )

    def handle(self, *args, **options):
        require_demo_seeding_allowed()
        if not Role.objects.exists():
            self.stderr.write(
                self.style.ERROR("No roles found. Run `seed_roles` and `seed_org` first.")
            )
            return

        created_count = 0
        for spec in DEMO_USERS:
            ministry = (
                Ministry.objects.filter(code=spec["ministry_code"]).first()
                if spec.get("ministry_code")
                else None
            )
            defaults = {
                "full_name": spec["full_name"],
                "is_staff": spec.get("is_staff", False),
                "is_superuser": spec.get("is_superuser", False),
            }
            if ministry:
                defaults["ministry"] = ministry

            user, created = User.objects.get_or_create(email=spec["email"], defaults=defaults)
            if created:
                user.set_password(DEMO_PASSWORD)
                user.save()
                created_count += 1
            else:
                # Ensure ministry is always up to date
                if ministry:
                    user.ministry = ministry
                    user.save(update_fields=["ministry"])

            role = Role.objects.filter(code=spec["role"]).first()
            if role:
                user.roles.add(role)

        self.stdout.write(
            self.style.SUCCESS(
                f"Demo users seeded: {created_count} created, "
                f"{len(DEMO_USERS) - created_count} already existed."
            )
        )
        self.stdout.write("")
        self.stdout.write("  Demo accounts (password: 'password'):")
        for u in DEMO_USERS:
            self.stdout.write(f"    {u['email']:<30}  role: {u['role']}")

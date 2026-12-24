"""
seed_initial — Bootstrap a fresh SPIMIS database
=================================================
Creates the minimum data required to log in and operate the system:
  1. Roles (seed_roles)
  2. Organisation structure (seed_org)
  3. Demo users — admin@spimis.tl / password (seed_demo)
  4. Approval workflow of project proposals (seed_workflows)
  5. SystemSettings singleton (portal branding)

Safe to run multiple times — all operations are idempotent.

Usage:
    python manage.py seed_initial
"""

import os

from django.core.management import call_command
from django.core.management.base import BaseCommand

from apps.organization.models import Ministry
from apps.planning.management.commands.seed_demo import demo_seeding_allowed
from apps.portal.models import SystemSettings


class Command(BaseCommand):
    help = "Bootstrap a fresh SPIMIS database with roles, org, demo users, and settings."

    def handle(self, *args, **options):
        # ------------------------------------------------------------------
        # 1. Roles
        # ------------------------------------------------------------------
        self.stdout.write("Step 1/5 — Seeding roles...")
        call_command("seed_roles")

        # ------------------------------------------------------------------
        # 2. Organisation (ministries, municipalities)
        # ------------------------------------------------------------------
        # Only into an empty system: administrators maintain it afterwards.
        if Ministry._base_manager.exists():
            self.stdout.write("Step 2/5 — Organisation structure exists; left as it is.")
        else:
            self.stdout.write("Step 2/5 — Seeding organisation structure...")
            call_command("seed_org")

        # ------------------------------------------------------------------
        # 3. Users. Demo accounts (well-known password) only in development;
        #    everywhere else the first admin comes from environment variables.
        # ------------------------------------------------------------------
        demo = demo_seeding_allowed()
        if demo:
            self.stdout.write("Step 3/5 — Seeding demo users (development only)...")
            call_command("seed_demo")
        else:
            self.stdout.write("Step 3/5 — Creating initial superuser from environment...")
            call_command("create_initial_superuser")

        # ------------------------------------------------------------------
        # 4. Approval workflow; an existing one is left as it is
        # ------------------------------------------------------------------
        self.stdout.write("Step 4/5 — Seeding the approval workflow...")
        call_command("seed_workflows")

        # ------------------------------------------------------------------
        # 5. SystemSettings singleton
        # ------------------------------------------------------------------
        self.stdout.write("Step 5/5 — Initialising system settings...")
        # Only the first time: afterwards the portal settings page decides.
        names = {
            "institution": os.environ.get("SPIMIS_INSTITUTION"),
            "portal_name": os.environ.get("SPIMIS_PORTAL_NAME"),
            "portal_short_name": os.environ.get("SPIMIS_PORTAL_SHORT_NAME"),
        }
        _, created = SystemSettings.objects.get_or_create(
            pk=1, defaults={field: name for field, name in names.items() if name}
        )
        self.stdout.write("  Created." if created else "  Exist; left as they are.")

        self.stdout.write(self.style.SUCCESS("\nDone — SPIMIS is ready."))
        if demo:
            self.stdout.write("")
            self.stdout.write("  Demo login (development only):")
            self.stdout.write("    Email:    admin@spimis.tl")
            self.stdout.write("    Password: password")

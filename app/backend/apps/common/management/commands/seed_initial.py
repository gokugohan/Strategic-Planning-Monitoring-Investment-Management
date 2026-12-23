"""
seed_initial — Bootstrap a fresh SPIMIS database
=================================================
Creates the minimum data required to log in and operate the system:
  1. Roles (seed_roles)
  2. Organisation structure (seed_org)
  3. Demo users — admin@spimis.tl / password (seed_demo)
  4. SystemSettings singleton (portal branding)

Safe to run multiple times — all operations are idempotent.

Usage:
    python manage.py seed_initial
"""

import os

from django.core.management import call_command
from django.core.management.base import BaseCommand

from apps.planning.management.commands.seed_demo import demo_seeding_allowed
from apps.portal.models import SystemSettings


class Command(BaseCommand):
    help = "Bootstrap a fresh SPIMIS database with roles, org, demo users, and settings."

    def handle(self, *args, **options):
        # ------------------------------------------------------------------
        # 1. Roles
        # ------------------------------------------------------------------
        self.stdout.write("Step 1/4 — Seeding roles...")
        call_command("seed_roles")

        # ------------------------------------------------------------------
        # 2. Organisation (ministries, municipalities)
        # ------------------------------------------------------------------
        self.stdout.write("Step 2/4 — Seeding organisation structure...")
        call_command("seed_org")

        # ------------------------------------------------------------------
        # 3. Users. Demo accounts (well-known password) only in development;
        #    everywhere else the first admin comes from environment variables.
        # ------------------------------------------------------------------
        demo = demo_seeding_allowed()
        if demo:
            self.stdout.write("Step 3/4 — Seeding demo users (development only)...")
            call_command("seed_demo")
        else:
            self.stdout.write("Step 3/4 — Creating initial superuser from environment...")
            call_command("create_initial_superuser")

        # ------------------------------------------------------------------
        # 4. SystemSettings singleton
        # ------------------------------------------------------------------
        self.stdout.write("Step 4/4 — Initialising system settings...")
        settings = SystemSettings.load()
        changed = False

        institution = os.environ.get(
            "SPIMIS_INSTITUTION",
            "Ministério do Planeamento e Investimento Estratégico",
        )
        if settings.institution != institution:
            settings.institution = institution
            changed = True

        portal_name = os.environ.get(
            "SPIMIS_PORTAL_NAME",
            "Strategic Planning and Investment Management Information System",
        )
        if settings.portal_name != portal_name:
            settings.portal_name = portal_name
            changed = True

        short_name = os.environ.get("SPIMIS_PORTAL_SHORT_NAME", "SPIMIS")
        if settings.portal_short_name != short_name:
            settings.portal_short_name = short_name
            changed = True

        if settings.maintenance_mode:
            settings.maintenance_mode = False
            changed = True

        if changed:
            settings.save()
            self.stdout.write(self.style.SUCCESS("  System settings updated."))
        else:
            self.stdout.write("  System settings already up to date.")

        self.stdout.write(self.style.SUCCESS("\nDone — SPIMIS is ready."))
        if demo:
            self.stdout.write("")
            self.stdout.write("  Demo login (development only):")
            self.stdout.write("    Email:    admin@spimis.tl")
            self.stdout.write("    Password: password")

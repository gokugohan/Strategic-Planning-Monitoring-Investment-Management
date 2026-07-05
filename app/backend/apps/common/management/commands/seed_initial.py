"""
seed_initial — Bootstrap a fresh SPIMIS database
=================================================
Creates the minimum data required to log in and operate the system:
  1. Roles (delegates to seed_roles)
  2. SystemSettings singleton (portal branding)
  3. Initial superuser from env vars

Safe to run multiple times — all operations are idempotent.

Usage:
    python manage.py seed_initial
"""

import os

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.management.base import BaseCommand

from apps.portal.models import SystemSettings

User = get_user_model()


class Command(BaseCommand):
    help = "Bootstrap a fresh SPIMIS database with roles, settings, and an initial superuser."

    def handle(self, *args, **options):
        # ------------------------------------------------------------------
        # 1. Roles
        # ------------------------------------------------------------------
        self.stdout.write("Step 1/3 — Seeding roles...")
        call_command("seed_roles")

        # ------------------------------------------------------------------
        # 2. SystemSettings singleton
        # ------------------------------------------------------------------
        self.stdout.write("Step 2/3 — Initialising system settings...")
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

        # Turn off maintenance mode on fresh installs
        if settings.maintenance_mode:
            settings.maintenance_mode = False
            changed = True

        if changed:
            settings.save()
            self.stdout.write(self.style.SUCCESS("  System settings updated."))
        else:
            self.stdout.write("  System settings already up to date.")

        # ------------------------------------------------------------------
        # 3. Initial superuser
        # ------------------------------------------------------------------
        self.stdout.write("Step 3/3 — Creating initial superuser...")
        email = os.environ.get("DJANGO_SUPERUSER_EMAIL")
        password = os.environ.get("DJANGO_SUPERUSER_PASSWORD")

        if not email or not password:
            self.stdout.write(
                self.style.WARNING(
                    "  Skipped: set DJANGO_SUPERUSER_EMAIL and "
                    "DJANGO_SUPERUSER_PASSWORD env vars to auto-create a superuser."
                )
            )
        elif User.objects.filter(email=email).exists():
            self.stdout.write(f"  Superuser '{email}' already exists.")
        else:
            User.objects.create_superuser(email=email, password=password)
            self.stdout.write(self.style.SUCCESS(f"  Superuser '{email}' created."))

        self.stdout.write(self.style.SUCCESS("\nDone — SPIMIS is ready."))

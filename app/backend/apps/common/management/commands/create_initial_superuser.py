import os

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = "Create an initial superuser from DJANGO_SUPERUSER_EMAIL and DJANGO_SUPERUSER_PASSWORD env vars."

    def handle(self, *args, **options):
        User = get_user_model()
        email = os.environ.get("DJANGO_SUPERUSER_EMAIL")
        password = os.environ.get("DJANGO_SUPERUSER_PASSWORD")

        if not email or not password:
            self.stdout.write(
                "Skipping superuser creation: DJANGO_SUPERUSER_EMAIL or "
                "DJANGO_SUPERUSER_PASSWORD not set."
            )
            return

        if User.objects.filter(email=email).exists():
            self.stdout.write(f"Superuser '{email}' already exists. Skipping.")
            return

        User.objects.create_superuser(email=email, password=password)
        self.stdout.write(self.style.SUCCESS(f"Superuser '{email}' created successfully."))

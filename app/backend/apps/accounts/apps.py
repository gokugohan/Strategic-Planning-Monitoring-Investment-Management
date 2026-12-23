from django.apps import AppConfig


class AccountsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.accounts"
    label = "accounts"

    def ready(self):
        from django.contrib import admin

        from . import (
            checks,  # noqa: F401  (registers the 2FA policy check)
            schema,  # noqa: F401  (describes the sign-in cookie in the API docs)
        )
        from .console_login import ConsoleLoginForm

        admin.site.login_form = ConsoleLoginForm
        admin.site.login_template = "admin/console_login.html"

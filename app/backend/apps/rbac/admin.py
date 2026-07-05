from django.contrib import admin

from .models import Role


@admin.register(Role)
class RoleAdmin(admin.ModelAdmin):
    list_display = ["name", "code", "national_scope"]
    list_filter = ["national_scope"]
    search_fields = ["name", "code"]

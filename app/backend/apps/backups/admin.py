from django.contrib import admin

from .models import Backup


@admin.register(Backup)
class BackupAdmin(admin.ModelAdmin):
    list_display = ["name", "status", "trigger", "started_at", "verify_ok", "database_bytes", "document_count"]
    list_filter = ["status", "trigger", "verify_ok"]
    readonly_fields = [f.name for f in Backup._meta.fields]

    def has_add_permission(self, request):
        return False

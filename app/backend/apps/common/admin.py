from django.contrib import admin

from .models import AuditLog


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    list_display = ['created_at', 'actor', 'action', 'entity', 'entity_id', 'ip_address']
    list_filter = ['action', 'entity']
    search_fields = ['actor__email', 'entity', 'entity_id', 'ip_address']
    readonly_fields = ['actor', 'action', 'entity', 'entity_id', 'changes', 'ip_address', 'user_agent', 'created_at']
    ordering = ['-created_at']

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

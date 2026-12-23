from django.contrib import admin

from .models import (
    WorkflowDefinition,
    WorkflowInstance,
    WorkflowState,
    WorkflowTransition,
    WorkflowTransitionLog,
)


class WorkflowStateInline(admin.TabularInline):
    model = WorkflowState
    extra = 0


class WorkflowTransitionInline(admin.TabularInline):
    model = WorkflowTransition
    extra = 0
    fk_name = "definition"


@admin.register(WorkflowDefinition)
class WorkflowDefinitionAdmin(admin.ModelAdmin):
    list_display = ["name", "code", "entity_type", "is_active"]
    list_filter = ["is_active", "entity_type"]
    search_fields = ["name", "code"]
    inlines = [WorkflowStateInline, WorkflowTransitionInline]


class ReadOnlyAdmin(admin.ModelAdmin):
    """States and history change only through the workflow engine; editing them
    here would skip its role and maker-checker rules."""

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(WorkflowInstance)
class WorkflowInstanceAdmin(ReadOnlyAdmin):
    list_display = ["id", "definition", "current_state", "content_type", "object_id"]
    list_filter = ["definition", "current_state"]


@admin.register(WorkflowTransitionLog)
class WorkflowTransitionLogAdmin(ReadOnlyAdmin):
    list_display = ["instance", "from_state", "to_state", "actor", "created_at"]
    list_filter = ["to_state"]

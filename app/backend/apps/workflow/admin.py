from django.contrib import admin

from .models import (
    WorkflowDefinition,
    WorkflowInstance,
    WorkflowState,
    WorkflowTransition,
    WorkflowTransitionLog,
)


class ReadOnly:
    """The console shows workflows but cannot change them: states and history
    change only through the workflow engine, which checks roles and
    maker-checker, and the steps only where the rules on them are checked."""

    def has_add_permission(self, request, obj=None):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


class WorkflowStateInline(ReadOnly, admin.TabularInline):
    model = WorkflowState
    extra = 0


class WorkflowTransitionInline(ReadOnly, admin.TabularInline):
    model = WorkflowTransition
    extra = 0
    fk_name = "definition"


@admin.register(WorkflowDefinition)
class WorkflowDefinitionAdmin(ReadOnly, admin.ModelAdmin):
    list_display = ["name", "code", "entity_type", "is_active"]
    list_filter = ["is_active", "entity_type"]
    search_fields = ["name", "code"]
    inlines = [WorkflowStateInline, WorkflowTransitionInline]


@admin.register(WorkflowInstance)
class WorkflowInstanceAdmin(ReadOnly, admin.ModelAdmin):
    list_display = ["id", "definition", "current_state", "content_type", "object_id"]
    list_filter = ["definition", "current_state"]


@admin.register(WorkflowTransitionLog)
class WorkflowTransitionLogAdmin(ReadOnly, admin.ModelAdmin):
    list_display = ["instance", "from_state", "to_state", "actor", "created_at"]
    list_filter = ["to_state"]

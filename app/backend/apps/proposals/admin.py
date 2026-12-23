from django.contrib import admin

from apps.workflow.engine import with_author

from .models import ProjectProposal


@admin.register(ProjectProposal)
class ProjectProposalAdmin(admin.ModelAdmin):
    list_display = ["code", "title", "ministry", "estimated_cost", "priority_score"]
    list_filter = ["ministry"]
    search_fields = ["code", "title"]
    readonly_fields = ["created_by"]  # decides who may not approve it

    # Submitted proposals are locked here too.
    def has_change_permission(self, request, obj=None):
        allowed = super().has_change_permission(request, obj)
        return allowed and (obj is None or with_author(obj.instance))

    def has_delete_permission(self, request, obj=None):
        # Without a record this is the bulk action, which could hit locked ones.
        allowed = super().has_delete_permission(request, obj)
        return allowed and obj is not None and with_author(obj.instance)

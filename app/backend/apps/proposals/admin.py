from django.contrib import admin

from .models import ProjectProposal


@admin.register(ProjectProposal)
class ProjectProposalAdmin(admin.ModelAdmin):
    list_display = ["code", "title", "ministry", "estimated_cost", "priority_score"]
    list_filter = ["ministry"]
    search_fields = ["code", "title"]
    readonly_fields = ["created_by"]  # decides who may not approve it

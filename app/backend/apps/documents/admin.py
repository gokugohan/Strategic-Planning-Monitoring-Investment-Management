from django.contrib import admin

from .models import Document, DocumentVersion


class DocumentVersionInline(admin.TabularInline):
    model = DocumentVersion
    extra = 0
    readonly_fields = ["version", "original_filename", "content_type", "size", "uploaded_by"]


@admin.register(Document)
class DocumentAdmin(admin.ModelAdmin):
    list_display = ["title", "category", "ministry", "uploaded_by", "created_at"]
    list_filter = ["category", "ministry"]
    search_fields = ["title", "description"]
    inlines = [DocumentVersionInline]


@admin.register(DocumentVersion)
class DocumentVersionAdmin(admin.ModelAdmin):
    list_display = ["document", "version", "original_filename", "size", "uploaded_by"]
    search_fields = ["document__title", "original_filename"]

from django.contrib import admin

from .models import Indicator


@admin.register(Indicator)
class IndicatorAdmin(admin.ModelAdmin):
    list_display = ["code", "name", "ministry", "unit", "frequency", "status"]
    list_filter = ["status", "frequency", "direction", "ministry"]
    search_fields = ["code", "name"]
    autocomplete_fields = []

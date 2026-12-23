from django.contrib import admin

from .models import Indicator, IndicatorTarget


class TargetInline(admin.TabularInline):
    model = IndicatorTarget
    extra = 0
    fields = ["year", "value", "source"]


@admin.register(Indicator)
class IndicatorAdmin(admin.ModelAdmin):
    inlines = [TargetInline]
    list_display = ["code", "name", "ministry", "unit", "frequency", "status"]
    list_filter = ["status", "frequency", "direction", "ministry"]
    search_fields = ["code", "name"]
    autocomplete_fields = []

from django.contrib import admin

from .models import IndicatorValue


@admin.register(IndicatorValue)
class IndicatorValueAdmin(admin.ModelAdmin):
    list_display = ["indicator", "period_year", "period_quarter", "dimension", "category", "value"]
    list_filter = ["period_year", "dimension"]
    search_fields = ["indicator__code", "indicator__name"]

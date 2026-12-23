from django.contrib import admin

from .models import BudgetAllocation, BudgetCeiling, Commitment, Expenditure, FundingSource


@admin.register(FundingSource)
class FundingSourceAdmin(admin.ModelAdmin):
    list_display = ["name", "code", "source_type"]
    list_filter = ["source_type"]
    search_fields = ["name", "code"]


@admin.register(BudgetCeiling)
class BudgetCeilingAdmin(admin.ModelAdmin):
    list_display = ["ministry", "fiscal_year", "amount"]
    list_filter = ["fiscal_year", "ministry"]


class ExpenditureInline(admin.TabularInline):
    model = Expenditure
    extra = 0


@admin.register(BudgetAllocation)
class BudgetAllocationAdmin(admin.ModelAdmin):
    list_display = ["title", "ministry", "fiscal_year", "amount", "funding_source"]
    list_filter = ["fiscal_year", "ministry", "funding_source"]
    search_fields = ["title"]
    inlines = [ExpenditureInline]


@admin.register(Commitment)
class CommitmentAdmin(admin.ModelAdmin):
    list_display = ["allocation", "stage", "date", "amount", "reference"]
    list_filter = ["stage", "date"]


@admin.register(Expenditure)
class ExpenditureAdmin(admin.ModelAdmin):
    list_display = ["allocation", "date", "amount"]
    list_filter = ["date"]

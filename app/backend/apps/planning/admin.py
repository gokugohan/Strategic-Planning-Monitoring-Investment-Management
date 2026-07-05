from django.contrib import admin

from .models import Objective, Outcome, Program, StrategicGoal


@admin.register(StrategicGoal)
class StrategicGoalAdmin(admin.ModelAdmin):
    list_display = ["title", "code", "framework", "ministry", "status", "target_year"]
    list_filter = ["framework", "status", "ministry"]
    search_fields = ["title", "code"]


@admin.register(Outcome)
class OutcomeAdmin(admin.ModelAdmin):
    list_display = ["title", "code", "goal", "ministry", "status"]
    list_filter = ["status", "ministry"]
    search_fields = ["title", "code"]


@admin.register(Objective)
class ObjectiveAdmin(admin.ModelAdmin):
    list_display = ["title", "outcome", "ministry", "status"]
    list_filter = ["status", "ministry"]
    search_fields = ["title"]


@admin.register(Program)
class ProgramAdmin(admin.ModelAdmin):
    list_display = ["title", "objective", "ministry", "status", "budget_ceiling"]
    list_filter = ["status", "ministry"]
    search_fields = ["title"]

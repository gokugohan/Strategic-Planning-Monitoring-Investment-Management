"""Serializers for investment project implementation (Spec §8.9)."""

from datetime import date
from decimal import Decimal

from django.utils import timezone
from rest_framework import serializers

from apps.common.serializers import actor_name

from .models import ProgressReport, ProjectMilestone, ProjectProposal
from .schedule import schedule_status
from .years import lacks_dates


def _today() -> date:
    return timezone.localdate()


def _pct(part, whole) -> float | None:
    if part is None or not whole:
        return None
    return round(float(Decimal(part) / Decimal(whole) * 100), 1)


def is_approved(project: ProjectProposal) -> bool:
    inst = project.instance
    return bool(inst and inst.current_state.is_approved)


class ProjectSerializer(serializers.ModelSerializer):
    """An approved proposal seen as an investment project.

    Only the planned/actual dates are editable here, and a location that the
    proposal did not give; what was approved with it stays. Stage and physical progress
    come from progress reports, cost figures from budget allocations and
    expenditures.
    """

    ministry_name = serializers.CharField(source="ministry.name", read_only=True)
    program_title = serializers.CharField(source="program.title", default=None, read_only=True)
    municipality_name = serializers.CharField(
        source="municipality.name", default=None, read_only=True
    )
    stage_display = serializers.CharField(source="get_stage_display", read_only=True)
    allocated = serializers.DecimalField(
        max_digits=18, decimal_places=2, read_only=True, source="allocated_total"
    )
    committed = serializers.DecimalField(
        max_digits=18, decimal_places=2, read_only=True, source="committed_total"
    )
    spent = serializers.DecimalField(
        max_digits=18, decimal_places=2, read_only=True, source="spent_total"
    )
    financial_progress = serializers.SerializerMethodField()
    lacks_dates = serializers.SerializerMethodField()
    schedule = serializers.SerializerMethodField()
    latitude = serializers.DecimalField(
        max_digits=9, decimal_places=6, min_value=-90, max_value=90, required=False
    )
    longitude = serializers.DecimalField(
        max_digits=9, decimal_places=6, min_value=-180, max_value=180, required=False
    )
    next_milestone = serializers.SerializerMethodField()
    publication = serializers.SerializerMethodField()

    class Meta:
        model = ProjectProposal
        fields = [
            "id",
            "code",
            "title",
            "description",
            "ministry",
            "ministry_name",
            "program_title",
            "municipality_name",
            "latitude",
            "longitude",
            "estimated_cost",
            "allocated",
            "committed",
            "spent",
            "financial_progress",
            "stage",
            "stage_display",
            "physical_progress",
            "planned_start",
            "planned_end",
            "actual_start",
            "actual_end",
            "lacks_dates",
            "schedule",
            "publication",
            "next_milestone",
            "updated_at",
        ]
        read_only_fields = [
            f
            for f in fields
            if f
            not in (
                "planned_start",
                "planned_end",
                "actual_start",
                "actual_end",
                "latitude",
                "longitude",
            )
        ]

    def _milestones(self, obj):
        return list(obj.milestones.all())  # prefetched in the view

    def get_lacks_dates(self, obj) -> bool:
        """Its years cannot be told from its dates, so every year lists it."""
        return lacks_dates(obj)

    def get_financial_progress(self, obj) -> float | None:
        """Spent as a share of what is allocated, or of the estimated cost if
        nothing is allocated yet."""
        spent = getattr(obj, "spent_total", None) or 0
        base = getattr(obj, "allocated_total", None) or obj.estimated_cost
        return _pct(spent, base)

    def get_publication(self, obj) -> str:
        """Empty (no text yet), "waiting" or "published"."""
        found = getattr(obj, "publication", None)
        if found is None or found.is_deleted:
            return ""
        return "published" if found.published_at else "waiting"

    def get_schedule(self, obj) -> dict:
        return schedule_status(obj, self._milestones(obj), _today())

    def get_next_milestone(self, obj) -> dict | None:
        pending = [m for m in self._milestones(obj) if m.completed_on is None]
        if not pending:
            return None
        m = min(pending, key=lambda m: m.due_date)
        return {"id": m.id, "title": m.title, "due_date": m.due_date}

    def validate(self, attrs):
        def current(field):
            return attrs.get(field, getattr(self.instance, field, None))

        if "latitude" in attrs or "longitude" in attrs:
            if self.instance.latitude is not None:
                raise serializers.ValidationError(
                    {"latitude": ["The location was approved with the proposal and stays."]}
                )
            if "latitude" not in attrs or "longitude" not in attrs:
                raise serializers.ValidationError(
                    {"latitude": ["Give both the latitude and the longitude."]}
                )
        today = _today()
        for start, end in (("planned_start", "planned_end"), ("actual_start", "actual_end")):
            if current(start) and current(end) and current(end) < current(start):
                raise serializers.ValidationError({end: ["Must not be before the start date."]})
        for field in ("actual_start", "actual_end"):
            if attrs.get(field) and attrs[field] > today:
                raise serializers.ValidationError({field: ["Cannot be in the future."]})
        if current("actual_end") and not current("actual_start"):
            raise serializers.ValidationError(
                {"actual_start": ["Record the actual start before the actual end."]}
            )
        return attrs


class _ProjectChildSerializer(serializers.ModelSerializer):
    """Shared rules for records that belong to a project."""

    def validate_project(self, project):
        if self.instance is not None and project != self.instance.project:
            raise serializers.ValidationError("Cannot be moved to another project.")
        if not is_approved(project):
            raise serializers.ValidationError(
                "Implementation can only be tracked for approved projects."
            )
        return project


class ProjectMilestoneSerializer(_ProjectChildSerializer):
    stage_display = serializers.CharField(source="get_stage_display", read_only=True)
    overdue = serializers.SerializerMethodField()
    completed_late = serializers.SerializerMethodField()

    class Meta:
        model = ProjectMilestone
        fields = [
            "id",
            "project",
            "title",
            "stage",
            "stage_display",
            "due_date",
            "completed_on",
            "notes",
            "overdue",
            "completed_late",
        ]

    def get_overdue(self, obj) -> bool:
        return obj.is_overdue(_today())

    def get_completed_late(self, obj) -> bool:
        return obj.was_late()

    def validate_completed_on(self, value):
        if value and value > _today():
            raise serializers.ValidationError("Cannot be in the future.")
        return value


class ProgressReportSerializer(_ProjectChildSerializer):
    stage_display = serializers.CharField(source="get_stage_display", read_only=True)
    recorded_by_name = serializers.SerializerMethodField()
    physical_progress = serializers.IntegerField(min_value=0, max_value=100)

    class Meta:
        model = ProgressReport
        fields = [
            "id",
            "project",
            "report_date",
            "stage",
            "stage_display",
            "physical_progress",
            "summary",
            "issues",
            "recorded_by",
            "recorded_by_name",
            "created_at",
        ]
        read_only_fields = ["recorded_by", "created_at"]

    def get_recorded_by_name(self, obj) -> str | None:
        return actor_name(obj.recorded_by)

    def validate_report_date(self, value):
        if value > _today():
            raise serializers.ValidationError("Cannot be in the future.")
        return value

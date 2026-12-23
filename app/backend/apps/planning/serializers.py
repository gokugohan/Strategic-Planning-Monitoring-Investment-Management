from datetime import date

from rest_framework import serializers

from apps.common.fields import TARGET_YEAR, ZERO_OR_MORE
from apps.organization.models import Ministry

from .models import (
    GoalMilestone,
    GoalProgressUpdate,
    MilestoneStatus,
    Objective,
    Outcome,
    PlanStatus,
    Program,
    StrategicGoal,
)


class StrategicGoalSerializer(serializers.ModelSerializer):
    ministry_name = serializers.CharField(source="ministry.name", read_only=True)
    framework_display = serializers.CharField(source="get_framework_display", read_only=True)
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    outcome_count = serializers.SerializerMethodField()
    supporting_ministries = serializers.PrimaryKeyRelatedField(
        many=True, queryset=Ministry.objects.all(), required=False
    )
    supporting_ministry_names = serializers.SerializerMethodField()

    class Meta:
        model = StrategicGoal
        fields = [
            "id",
            "code",
            "title",
            "description",
            "framework",
            "framework_display",
            "ministry",
            "ministry_name",
            "status",
            "status_display",
            "target_year",
            "supporting_ministries",
            "supporting_ministry_names",
            "other_institutions",
            "outcome_count",
            "created_by",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["created_by", "created_at", "updated_at"]
        extra_kwargs = {"ministry": {"required": False}, "target_year": TARGET_YEAR}

    def get_supporting_ministry_names(self, obj) -> list[str]:
        if not obj.pk:
            return []
        return [m.name for m in obj.supporting_ministries.all()]

    def validate(self, attrs):
        attrs = super().validate(attrs)
        lead = attrs.get("ministry") or getattr(self.instance, "ministry", None)
        if "supporting_ministries" in attrs and lead is not None:
            # The lead is not also a supporting institution.
            attrs["supporting_ministries"] = [
                m for m in attrs["supporting_ministries"] if m != lead
            ]
        return attrs

    def get_outcome_count(self, obj) -> int:
        # Annotated in the list view, prefetched in the results chain; only a
        # bare instance (e.g. right after create) falls back to a COUNT query.
        annotated = getattr(obj, "outcome_total", None)
        if annotated is not None:
            return annotated
        if "outcomes" in getattr(obj, "_prefetched_objects_cache", {}):
            return len(obj.outcomes.all())
        return obj.outcomes.count()


class OutcomeSerializer(serializers.ModelSerializer):
    ministry_name = serializers.CharField(source="ministry.name", read_only=True)
    status_display = serializers.CharField(source="get_status_display", read_only=True)

    class Meta:
        model = Outcome
        fields = [
            "id",
            "code",
            "title",
            "description",
            "goal",
            "ministry",
            "ministry_name",
            "status",
            "status_display",
            "target_year",
            "created_by",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["created_by", "created_at", "updated_at"]
        extra_kwargs = {"ministry": {"required": False}, "target_year": TARGET_YEAR}


class ObjectiveSerializer(serializers.ModelSerializer):
    status_display = serializers.CharField(source="get_status_display", read_only=True)

    class Meta:
        model = Objective
        fields = [
            "id",
            "title",
            "description",
            "outcome",
            "ministry",
            "status",
            "status_display",
            "target_year",
            "created_by",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["created_by", "created_at", "updated_at"]
        extra_kwargs = {"ministry": {"required": False}, "target_year": TARGET_YEAR}


class ProgramSerializer(serializers.ModelSerializer):
    status_display = serializers.CharField(source="get_status_display", read_only=True)

    class Meta:
        model = Program
        fields = [
            "id",
            "title",
            "description",
            "objective",
            "ministry",
            "status",
            "status_display",
            "target_year",
            "budget_ceiling",
            "created_by",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["created_by", "created_at", "updated_at"]
        extra_kwargs = {
            "ministry": {"required": False},
            "target_year": TARGET_YEAR,
            "budget_ceiling": ZERO_OR_MORE,
        }


class ResultsChainObjectiveSerializer(ObjectiveSerializer):
    programs = ProgramSerializer(many=True, read_only=True)

    class Meta(ObjectiveSerializer.Meta):
        fields = ObjectiveSerializer.Meta.fields + ["programs"]


class ResultsChainOutcomeSerializer(OutcomeSerializer):
    objectives = ResultsChainObjectiveSerializer(many=True, read_only=True)

    class Meta(OutcomeSerializer.Meta):
        fields = OutcomeSerializer.Meta.fields + ["objectives"]


class ResultsChainStrategicGoalSerializer(StrategicGoalSerializer):
    outcomes = ResultsChainOutcomeSerializer(many=True, read_only=True)

    class Meta(StrategicGoalSerializer.Meta):
        fields = StrategicGoalSerializer.Meta.fields + ["outcomes"]


class _GoalChildSerializer(serializers.ModelSerializer):
    """Shared rules for records that belong to a goal."""

    def validate_goal(self, goal):
        if self.instance is not None and goal != self.instance.goal:
            raise serializers.ValidationError("Cannot be moved to another goal.")
        return goal


class GoalMilestoneSerializer(_GoalChildSerializer):
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    responsible_name = serializers.SerializerMethodField()
    overdue = serializers.SerializerMethodField()

    class Meta:
        model = GoalMilestone
        fields = [
            "id",
            "goal",
            "title",
            "description",
            "due_date",
            "status",
            "status_display",
            "completed_on",
            "responsible",
            "responsible_name",
            "overdue",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["created_at", "updated_at"]

    def get_responsible_name(self, obj) -> str | None:
        if obj.responsible_id:
            return obj.responsible.name
        return obj.goal.ministry.name if obj.goal_id else None

    def get_overdue(self, obj) -> bool:
        return obj.is_overdue(date.today())

    def validate(self, attrs):
        attrs = super().validate(attrs)
        status = attrs.get("status", getattr(self.instance, "status", MilestoneStatus.PLANNED))
        if status == MilestoneStatus.COMPLETED:
            done = attrs.get("completed_on") or getattr(self.instance, "completed_on", None)
            if done and done > date.today():
                raise serializers.ValidationError(
                    {"completed_on": ["A milestone cannot be completed in the future."]}
                )
            attrs["completed_on"] = done or date.today()
        else:
            # Only a completed milestone has a completion date.
            attrs["completed_on"] = None
        return attrs


class GoalProgressUpdateSerializer(_GoalChildSerializer):
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    recorded_by_name = serializers.SerializerMethodField()

    class Meta:
        model = GoalProgressUpdate
        fields = [
            "id",
            "goal",
            "report_date",
            "status",
            "status_display",
            "summary",
            "challenges",
            "next_steps",
            "recorded_by",
            "recorded_by_name",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["recorded_by", "created_at", "updated_at"]

    def get_recorded_by_name(self, obj) -> str | None:
        user = obj.recorded_by
        return (user.full_name or user.email) if user else None

    def validate_status(self, value):
        if value == PlanStatus.DRAFT:
            raise serializers.ValidationError(
                "A progress update says where the goal stands, not draft."
            )
        return value

    def validate_report_date(self, value):
        if value > date.today():
            raise serializers.ValidationError("A progress update cannot be dated in the future.")
        return value

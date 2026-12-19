from rest_framework import serializers

from .models import Objective, Outcome, Program, StrategicGoal


class StrategicGoalSerializer(serializers.ModelSerializer):
    ministry_name = serializers.CharField(source="ministry.name", read_only=True)
    framework_display = serializers.CharField(source="get_framework_display", read_only=True)
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    outcome_count = serializers.IntegerField(source="outcomes.count", read_only=True)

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
            "outcome_count",
            "created_by",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["created_by", "created_at", "updated_at"]
        extra_kwargs = {"ministry": {"required": False}}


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
        extra_kwargs = {"ministry": {"required": False}}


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
        extra_kwargs = {"ministry": {"required": False}}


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
        extra_kwargs = {"ministry": {"required": False}}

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

from django.db.models import Count
from rest_framework import serializers

from . import design
from .models import (
    WorkflowDefinition,
    WorkflowInstance,
    WorkflowState,
    WorkflowTransition,
    WorkflowTransitionLog,
)


class WorkflowStateSerializer(serializers.ModelSerializer):
    class Meta:
        model = WorkflowState
        fields = ["id", "code", "name", "order", "is_initial", "is_final", "is_approved"]


class WorkflowTransitionSerializer(serializers.ModelSerializer):
    source_state_code = serializers.CharField(source="source_state.code", read_only=True)
    target_state_code = serializers.CharField(source="target_state.code", read_only=True)

    class Meta:
        model = WorkflowTransition
        fields = [
            "id",
            "code",
            "name",
            "source_state",
            "source_state_code",
            "target_state",
            "target_state_code",
            "required_roles",
            "maker_allowed",
            "comment_required",
        ]


class WorkflowDefinitionSerializer(serializers.ModelSerializer):
    states = WorkflowStateSerializer(many=True, read_only=True)
    transitions = WorkflowTransitionSerializer(many=True, read_only=True)

    class Meta:
        model = WorkflowDefinition
        fields = [
            "id",
            "code",
            "name",
            "description",
            "entity_type",
            "is_active",
            "states",
            "transitions",
        ]


class WorkflowAdminSerializer(WorkflowDefinitionSerializer):
    """For the page where administrators change a workflow."""

    version = serializers.SerializerMethodField()
    problems = serializers.SerializerMethodField()
    in_use = serializers.SerializerMethodField()
    author_roles = serializers.SerializerMethodField()
    review_roles = serializers.SerializerMethodField()

    class Meta(WorkflowDefinitionSerializer.Meta):
        fields = [
            *WorkflowDefinitionSerializer.Meta.fields,
            "version", "problems", "in_use", "author_roles", "review_roles",
        ]

    def get_version(self, obj) -> str:
        return design.version_of(obj)

    def get_problems(self, obj) -> list[dict]:
        return design.current_problems(obj)

    def get_in_use(self, obj) -> dict[str, int]:
        """{status code: records in it}"""
        rows = WorkflowInstance.objects.filter(definition=obj).values("current_state__code")
        return {r["current_state__code"]: r["n"] for r in rows.annotate(n=Count("pk"))}

    def get_author_roles(self, obj) -> list[str]:
        return design.AUTHOR_ROLES

    def get_review_roles(self, obj) -> list[str]:
        return design.REVIEW_ROLES


class WorkflowTransitionLogSerializer(serializers.ModelSerializer):
    # Codes, so that pages can show the names in the user's language.
    from_state_code = serializers.CharField(source="from_state.code", default=None, read_only=True)
    to_state_code = serializers.CharField(source="to_state.code", default=None, read_only=True)
    from_state_name = serializers.CharField(source="from_state.name", default=None, read_only=True)
    to_state_name = serializers.CharField(source="to_state.name", default=None, read_only=True)
    actor_email = serializers.CharField(source="actor.email", default=None, read_only=True)

    class Meta:
        model = WorkflowTransitionLog
        fields = [
            "id",
            "from_state_code",
            "from_state_name",
            "to_state_code",
            "to_state_name",
            "actor_email",
            "comment",
            "created_at",
        ]


class TransitionInputSerializer(serializers.Serializer):
    transition = serializers.CharField()
    comment = serializers.CharField(required=False, allow_blank=True, default="")

from rest_framework import serializers

from .models import (
    WorkflowDefinition,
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

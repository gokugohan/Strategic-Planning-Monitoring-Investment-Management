from rest_framework import serializers

from apps.workflow.engine import available_transitions

from .models import ProjectProposal


class ProjectProposalSerializer(serializers.ModelSerializer):
    ministry_name = serializers.CharField(source="ministry.name", read_only=True)
    program_title = serializers.CharField(source="program.title", default=None, read_only=True)
    municipality_name = serializers.CharField(
        source="municipality.name", default=None, read_only=True
    )
    current_state_code = serializers.SerializerMethodField()
    current_state_name = serializers.SerializerMethodField()
    is_approved = serializers.SerializerMethodField()
    available_transitions = serializers.SerializerMethodField()
    # Coordinates as JSON numbers (DRF renders decimals as strings by default).
    latitude = serializers.DecimalField(
        max_digits=9, decimal_places=6, coerce_to_string=False,
        min_value=-90, max_value=90, required=False, allow_null=True,
    )
    longitude = serializers.DecimalField(
        max_digits=9, decimal_places=6, coerce_to_string=False,
        min_value=-180, max_value=180, required=False, allow_null=True,
    )

    class Meta:
        model = ProjectProposal
        fields = [
            "id",
            "code",
            "title",
            "description",
            "ministry",
            "ministry_name",
            "program",
            "program_title",
            "municipality",
            "municipality_name",
            "estimated_cost",
            "priority_score",
            "feasibility_notes",
            "latitude",
            "longitude",
            "current_state_code",
            "current_state_name",
            "is_approved",
            "available_transitions",
            "created_by",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["created_by", "created_at", "updated_at"]
        extra_kwargs = {"ministry": {"required": False}}

    def get_current_state_code(self, obj):
        inst = obj.instance
        return inst.current_state.code if inst else None

    def get_current_state_name(self, obj):
        inst = obj.instance
        return inst.current_state.name if inst else None

    def get_is_approved(self, obj):
        inst = obj.instance
        return bool(inst and inst.current_state.is_approved)

    def get_available_transitions(self, obj):
        inst = obj.instance
        request = self.context.get("request")
        if not inst or not request:
            return []
        # Same workflow state -> same transitions for this user: compute once per
        # (definition, state) for the whole list instead of once per row.
        memo = self.context.setdefault("_transitions_memo", {})
        key = (inst.definition_id, inst.current_state_id)
        if key not in memo:
            memo[key] = [
                {"code": t.code, "name": t.name, "target_state": t.target_state.code}
                for t in available_transitions(inst, request.user)
            ]
        return memo[key]

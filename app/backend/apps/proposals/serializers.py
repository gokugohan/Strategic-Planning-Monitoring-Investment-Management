from rest_framework import serializers

from apps.common.fields import ZERO_OR_MORE
from apps.rbac.matrix import EDIT, MINISTRY, write_rule
from apps.rbac.scoping import is_hidden_from_donor
from apps.workflow.engine import (
    review_state_ids,
    role_transitions,
    submitted_instance_ids,
    with_author,
)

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
    in_review = serializers.SerializerMethodField()
    available_transitions = serializers.SerializerMethodField()
    needs_other_reviewer = serializers.SerializerMethodField()
    can_edit = serializers.SerializerMethodField()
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
            "in_review",
            "available_transitions",
            "needs_other_reviewer",
            "can_edit",
            "created_by",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["created_by", "created_at", "updated_at"]
        extra_kwargs = {
            "ministry": {"required": False},
            "estimated_cost": ZERO_OR_MORE,
            "priority_score": {"max_value": 100},
        }

    def validate(self, attrs):
        place = [
            attrs.get(field, getattr(self.instance, field, None))
            for field in ("latitude", "longitude")
        ]
        if (place[0] is None) != (place[1] is None):
            raise serializers.ValidationError(
                {"latitude": ["Give both the latitude and the longitude."]}
            )
        return attrs

    def to_representation(self, obj):
        data = super().to_representation(obj)
        request = self.context.get("request")
        if request and is_hidden_from_donor(request.user, obj):
            data["priority_score"] = data["feasibility_notes"] = None
        return data

    def get_current_state_code(self, obj) -> str | None:
        inst = obj.instance
        return inst.current_state.code if inst else None

    def get_current_state_name(self, obj) -> str | None:
        inst = obj.instance
        return inst.current_state.name if inst else None

    def get_is_approved(self, obj) -> bool:
        inst = obj.instance
        return bool(inst and inst.current_state.is_approved)

    def get_in_review(self, obj) -> bool:
        """Waiting for somebody other than the author."""
        inst = obj.instance
        if inst is None:
            return False
        if "_review_states" not in self.context:
            self.context["_review_states"] = review_state_ids()
        return inst.current_state_id in self.context["_review_states"]

    def _transitions(self, obj):
        """(steps the user may do, whether maker-checker removed any)."""
        inst = obj.instance
        request = self.context.get("request")
        if not inst or not request:
            return [], False
        user = request.user
        # Same workflow state -> same transitions for this user: compute once per
        # (definition, state) for the whole list instead of once per row.
        memo = self.context.setdefault("_transitions_memo", {})
        key = (inst.definition_id, inst.current_state_id)
        if key not in memo:
            memo[key] = role_transitions(inst, user)
        allowed = memo[key]
        if all(t.maker_allowed for t in allowed):
            return allowed, False
        if obj.created_by_id != user.pk:
            if "_submitted_ids" not in self.context:
                self.context["_submitted_ids"] = submitted_instance_ids(user)
            if inst.pk not in self.context["_submitted_ids"]:
                return allowed, False
        return [t for t in allowed if t.maker_allowed], True

    def get_available_transitions(self, obj) -> list[dict]:
        return [
            {
                "code": t.code,
                "name": t.name,
                "target_state": t.target_state.code,
                "comment_required": t.comment_required,
            }
            for t in self._transitions(obj)[0]
        ]

    def get_can_edit(self, obj) -> bool:
        """Role, ministry and ownership allow it, and it is not locked."""
        request = self.context.get("request")
        if not request:
            return False
        user = request.user
        if "_edit_rule" not in self.context:
            self.context["_edit_rule"] = write_rule(user, "proposal", EDIT)
        rule = self.context["_edit_rule"]
        if (
            rule is None
            or (rule.scope == MINISTRY and obj.ministry_id != user.ministry_id)
            or (rule.own_only and obj.created_by_id != user.pk)
        ):
            return False
        inst = obj.instance
        memo = self.context.setdefault("_with_author_memo", {})
        key = inst and (inst.definition_id, inst.current_state_id)
        if key not in memo:
            memo[key] = with_author(inst)
        return memo[key]

    def get_needs_other_reviewer(self, obj) -> bool:
        """The user's role could review this, but it is their own submission."""
        return self._transitions(obj)[1]

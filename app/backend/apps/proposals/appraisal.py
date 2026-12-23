"""Scoring of proposals by their reviewers (SRS PIM-007, PIM-008).

A score is advice to whoever decides. It never changes the workflow: who may
approve, and whether, stays with the transitions of the proposal.

* Whoever could decide on the proposal now, and is not its author, may score it.
* Scores are read by the people who take part in the decision, system
  administrators and auditors; not by the author.
* When the author changes and resubmits the proposal, earlier scores are kept
  but no longer count, until the reviewer confirms or changes them.
"""

from decimal import Decimal

from django.db import transaction
from django.utils import timezone
from rest_framework import serializers
from rest_framework.exceptions import PermissionDenied, ValidationError

from apps.rbac.scoping import is_hidden_from_donor
from apps.workflow.engine import available_transitions, is_maker, lock_for_edit
from apps.workflow.models import WorkflowTransition

from .models import AppraisalCriterion, ProposalAppraisal

MAX_SCORE = 5
READERS = {"system_admin", "auditor"}


class CriterionSerializer(serializers.ModelSerializer):
    class Meta:
        model = AppraisalCriterion
        fields = ["id", "name", "description", "weight", "order", "is_active"]


class ScoreInput(serializers.Serializer):
    criterion = serializers.IntegerField()
    score = serializers.IntegerField(min_value=0, max_value=MAX_SCORE)
    comment = serializers.CharField(max_length=1000, allow_blank=True, default="")


class AppraisalInput(serializers.Serializer):
    conflict = serializers.CharField(max_length=1000, allow_blank=True, default="")
    scores = ScoreInput(many=True, default=list)
    recommendation = serializers.ChoiceField(
        ProposalAppraisal.Recommendation.choices, allow_blank=True, default=""
    )
    comment = serializers.CharField(max_length=2000, allow_blank=True, default="")

    def validate(self, attrs):
        if attrs["conflict"]:
            return {**attrs, "scores": [], "recommendation": "", "comment": ""}
        for field, message in (
            ("recommendation", "Choose a recommendation."),
            ("comment", "Explain your appraisal."),
        ):
            if not attrs[field]:
                raise ValidationError({field: [message]})
        return attrs


def _in_review(proposal, user) -> bool:
    instance = proposal.instance
    return instance is not None and any(
        not t.maker_allowed for t in available_transitions(instance, user)
    )


def may_read(proposal, user) -> bool:
    instance = proposal.instance
    if instance is None or is_hidden_from_donor(user, proposal) or is_maker(instance, user):
        return False
    if user.is_superuser or user.role_codes & READERS:
        return True
    deciding = WorkflowTransition.objects.filter(
        definition_id=instance.definition_id, maker_allowed=False
    ).values_list("required_roles", flat=True)
    return any(user.role_codes & set(roles) for roles in deciding)


def _last_submission(proposal):
    log = proposal.instance.logs.filter(transition__maker_allowed=True).first()
    return log.created_at if log else None


def matrix_total(scores) -> Decimal:
    """0–100: each score as a share of the highest, by weight."""
    weight = sum(s["weight"] for s in scores)
    points = sum(Decimal(s["score"]) * s["weight"] for s in scores)
    return round(points * 100 / (MAX_SCORE * weight), 1)


def overview(proposal, user) -> dict:
    if not may_read(proposal, user):
        raise PermissionDenied("Your role does not allow this action.")
    submitted = _last_submission(proposal)
    rows = [
        {
            "id": a.pk,
            "reviewer": a.reviewer.full_name or a.reviewer.email,
            "mine": a.reviewer_id == user.pk,
            "conflict": a.conflict,
            "scores": a.scores,
            "total": None if a.total is None else float(a.total),
            "recommendation": a.recommendation,
            "comment": a.comment,
            "scored_at": a.scored_at,
            "outdated": bool(submitted and a.scored_at < submitted),
        }
        for a in proposal.appraisals.select_related("reviewer")
    ]
    totals = [r["total"] for r in rows if r["total"] is not None and not r["outdated"]]
    return {
        "max_score": MAX_SCORE,
        "criteria": CriterionSerializer(
            AppraisalCriterion.objects.filter(is_active=True), many=True
        ).data,
        "may_score": _in_review(proposal, user),
        "average": round(sum(totals) / len(totals), 1) if totals else None,
        "counted": len(totals),
        "appraisals": rows,
    }


@transaction.atomic
def save(proposal, user, data) -> None:
    lock_for_edit(proposal.instance)  # so the proposal is not decided meanwhile
    if not _in_review(proposal, user):
        raise PermissionDenied("Only a reviewer who can decide on this proposal now may score it.")
    given = AppraisalInput(data=data)
    given.is_valid(raise_exception=True)
    values = dict(given.validated_data)
    if not values["conflict"]:
        criteria = list(AppraisalCriterion.objects.filter(is_active=True))
        scored = {s["criterion"]: s for s in values["scores"]}
        if not criteria:
            raise ValidationError({"scores": ["No appraisal criteria have been defined yet."]})
        if set(scored) != {c.pk for c in criteria} or len(scored) != len(values["scores"]):
            raise ValidationError({"scores": ["Score every criterion once."]})
        values["scores"] = [
            {
                "criterion": c.pk,
                "name": c.name,
                "weight": c.weight,
                "score": scored[c.pk]["score"],
                "comment": scored[c.pk]["comment"],
            }
            for c in criteria
        ]
    values["total"] = matrix_total(values["scores"]) if values["scores"] else None
    ProposalAppraisal.objects.update_or_create(
        proposal=proposal, reviewer=user, defaults={**values, "scored_at": timezone.now()}
    )


# The minimum dimensions of the SRS (Appendix C). Their weights are for MPIE to
# decide (Appendix D), so they start equal.
PROPOSED = [
    "Strategic relevance",
    "Technical feasibility",
    "Economic justification",
    "Financial affordability",
    "Social, gender and disability inclusion",
    "Environment, climate and safeguards",
    "Institutional capacity, procurement and land",
    "Risk, sustainability, operation and maintenance",
    "Geographic equity",
]


@transaction.atomic
def propose_criteria() -> list[AppraisalCriterion]:
    if AppraisalCriterion.objects.exists():
        raise ValidationError({"detail": "There are criteria already."})
    return [
        AppraisalCriterion.objects.create(name=name, weight=10, order=i)
        for i, name in enumerate(PROPOSED, start=1)
    ]

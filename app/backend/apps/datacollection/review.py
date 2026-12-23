"""Review of indicator values: entered by one person, approved by another."""

from collections import defaultdict

from django.db import transaction
from django.db.models import F, OuterRef, Q, Subquery
from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework import serializers
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response

from apps.indicators.progress import period_label
from apps.notifications.services import notify
from apps.rbac.matrix import EDIT, MINISTRY, write_rule
from apps.rbac.permissions import scope_queryset_to_user

from .models import IndicatorValue, ReviewStatus

MAX_ITEMS = 500


def values_in_reach(user):
    """The values whose review is this user's task, whatever their status."""
    rule = write_rule(user, "indicator_review", EDIT)
    if rule is None:
        return IndicatorValue.objects.none()
    values = scope_queryset_to_user(IndicatorValue.objects.all(), user, "indicator__ministry")
    if rule.scope == MINISTRY:
        values = values.filter(indicator__ministry_id=user.ministry_id)
    # Nobody reviews a value they entered or corrected themselves.
    return values.exclude(submitted_by=user)


def values_to_review(user):
    return values_in_reach(user).filter(status=ReviewStatus.PENDING)


class ValueToReviewSerializer(serializers.ModelSerializer):
    indicator_code = serializers.CharField(source="indicator.code")
    indicator_name = serializers.CharField(source="indicator.name")
    unit = serializers.CharField(source="indicator.unit")
    ministry_name = serializers.CharField(source="indicator.ministry.name")
    submitted_by_name = serializers.SerializerMethodField()
    previous_value = serializers.DecimalField(max_digits=18, decimal_places=4, allow_null=True)
    previous_year = serializers.IntegerField(allow_null=True)
    previous_quarter = serializers.IntegerField(allow_null=True)

    class Meta:
        model = IndicatorValue
        fields = [
            "id",
            "indicator",
            "indicator_code",
            "indicator_name",
            "unit",
            "ministry_name",
            "period_year",
            "period_quarter",
            "dimension",
            "category",
            "value",
            "previous_value",
            "previous_year",
            "previous_quarter",
            "source",
            "submitted_by_name",
            "updated_at",
        ]

    def get_submitted_by_name(self, obj) -> str | None:
        person = obj.submitted_by
        return (person.full_name or person.email) if person else None


class ReviewItem(serializers.Serializer):
    id = serializers.IntegerField()
    # The figure the reviewer saw: a correction made meanwhile is not approved unseen.
    value = serializers.DecimalField(max_digits=18, decimal_places=4)


class ReviewInput(serializers.Serializer):
    items = ReviewItem(many=True, allow_empty=False, max_length=MAX_ITEMS)
    decision = serializers.ChoiceField(["approve", "return"])
    comment = serializers.CharField(max_length=500, allow_blank=True, default="")

    def validate(self, attrs):
        if attrs["decision"] == "return" and not attrs["comment"]:
            raise serializers.ValidationError(
                {"comment": ["Say what has to be corrected."]}
            )
        return attrs


def with_previous(values):
    """Adds the latest approved value of the same series from an earlier period."""
    earlier = (
        IndicatorValue.objects.filter(
            indicator=OuterRef("indicator"),
            dimension=OuterRef("dimension"),
            category=OuterRef("category"),
            status=ReviewStatus.APPROVED,
        )
        .filter(
            Q(period_year__lt=OuterRef("period_year"))
            | Q(
                period_year=OuterRef("period_year"),
                period_quarter__lt=OuterRef("period_quarter"),
            )
        )
        .order_by("-period_year", F("period_quarter").desc(nulls_last=True))
    )
    return values.annotate(
        previous_value=Subquery(earlier.values("value")[:1]),
        previous_year=Subquery(earlier.values("period_year")[:1]),
        previous_quarter=Subquery(earlier.values("period_quarter")[:1]),
    )


class ValueReviewMixin:
    """GET to-review/ and POST review/ for the indicator values."""

    delegated_actions = ("review",)  # allowed by the indicator_review rule instead

    @extend_schema(responses=ValueToReviewSerializer(many=True))
    @action(detail=False, url_path="to-review")
    def to_review(self, request):
        values = with_previous(values_to_review(request.user)).select_related(
            "indicator__ministry", "submitted_by"
        )
        page = self.paginate_queryset(
            values.order_by(
                "indicator__ministry__name",
                "indicator__code",
                "period_year",
                "period_quarter",
                "dimension",
                "category",
            )
        )
        return self.get_paginated_response(ValueToReviewSerializer(page, many=True).data)

    @extend_schema(request=ReviewInput, responses={200: dict})
    @action(detail=False, methods=["post"])
    def review(self, request):
        """Approve or return several values at once: all of them or none."""
        if write_rule(request.user, "indicator_review", EDIT) is None:
            raise PermissionDenied("Your role does not allow this action.")
        data = ReviewInput(data=request.data)
        data.is_valid(raise_exception=True)
        seen = {item["id"]: item["value"] for item in data.validated_data["items"]}
        comment = data.validated_data["comment"]
        approve = data.validated_data["decision"] == "approve"

        with transaction.atomic():
            values = list(
                values_to_review(request.user)
                .filter(pk__in=seen)
                .select_for_update(of=("self",))
                .select_related("indicator", "submitted_by")
            )
            if len(values) != len(seen) or any(v.value != seen[v.pk] for v in values):
                raise ValidationError(
                    {
                        "detail": "Some of these values were changed or reviewed meanwhile, "
                        "or are not yours to review. Reload the list."
                    }
                )
            for value in values:
                value.status = ReviewStatus.APPROVED if approve else ReviewStatus.RETURNED
                value.reviewed_by = request.user
                value.reviewed_at = timezone.now()
                value.review_comment = comment
                value._change_reason = comment
                value.save()
            if not approve:
                _tell_submitters(values, comment)
        return Response({"reviewed": len(values)})


def _tell_submitters(values, comment):
    by_person = defaultdict(list)
    for value in values:
        if value.submitted_by:
            by_person[value.submitted_by].append(value)
    for person, theirs in by_person.items():
        names = list(dict.fromkeys(f"{v.indicator.code} {period_label(v)}" for v in theirs))
        items = ", ".join(names[:10]) + (" …" if len(names) > 10 else "")
        notify(
            person,
            template="values_returned",
            values={"count": len(theirs), "items": items, "comment": comment},
            level="warning",
            category="data_review",
            url=f"/planning/indicators/{theirs[0].indicator_id}",
            email=True,
        )

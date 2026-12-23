"""Administration of reporting periods, and each ministry's view of its status."""

from django.contrib.auth import get_user_model
from django.db import transaction
from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework import serializers, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.common.history import HistoryMixin, change_reason
from apps.notifications.services import notify
from apps.organization.models import Ministry
from apps.rbac.matrix import EDIT, NATIONAL, rules_in_force, write_rule
from apps.rbac.permissions import RoleMatrixPermission

from .models import EditGrant, MinistryReportingRule, ReportingPeriod
from .periods import expected_indicators, has_active_grant, period_status

User = get_user_model()
PAGE_URL = "/monitoring/reporting-periods"


def ministry_reporters(ministry_ids):
    """Users who enter indicator values for these ministries."""
    roles = [r for r, rule in rules_in_force("indicator_value").items() if rule.scope != NATIONAL]
    return list(
        User.objects.filter(
            is_active=True, ministry_id__in=ministry_ids, roles__code__in=roles
        ).distinct()
    )


def period_administrators():
    return list(
        User.objects.filter(
            is_active=True, roles__code__in=list(rules_in_force("reporting_period"))
        ).distinct()
    )


class ReportingPeriodSerializer(serializers.ModelSerializer):
    label = serializers.CharField(read_only=True)
    quarter = serializers.IntegerField(
        required=False, allow_null=True, default=None, min_value=1, max_value=4
    )

    class Meta:
        model = ReportingPeriod
        fields = ["id", "year", "quarter", "label", "due_date", "is_locked", "locked_at"]
        read_only_fields = ["is_locked", "locked_at"]
        validators = []  # uniqueness checked below: a blank quarter counts as a value

    def validate(self, attrs):
        if self.instance is not None:
            for field in ("year", "quarter"):
                if field in self.initial_data and attrs[field] != getattr(self.instance, field):
                    raise ValidationError({field: ["Cannot be changed; create another period."]})
                attrs.pop(field, None)
        elif ReportingPeriod.objects.filter(year=attrs["year"], quarter=attrs["quarter"]).exists():
            raise ValidationError({"year": ["This reporting period already exists."]})
        return attrs


class RuleInput(serializers.Serializer):
    ministry = serializers.PrimaryKeyRelatedField(queryset=Ministry.objects.all())
    timeliness = serializers.BooleanField(required=False)
    completeness = serializers.BooleanField(required=False)
    due_date = serializers.DateField(required=False, allow_null=True)


class GrantInput(serializers.Serializer):
    ministry = serializers.PrimaryKeyRelatedField(queryset=Ministry.objects.all())
    reason = serializers.CharField(max_length=500)
    expires_on = serializers.DateField()

    def validate_expires_on(self, value):
        if value < timezone.localdate():
            raise ValidationError("Cannot be in the past.")
        return value


class RevokeInput(serializers.Serializer):
    ministry = serializers.PrimaryKeyRelatedField(queryset=Ministry.objects.all())


class AccessRequestInput(serializers.Serializer):
    reason = serializers.CharField(max_length=500)


class ReportingPeriodViewSet(HistoryMixin, viewsets.ModelViewSet):
    matrix_resource = "reporting_period"
    # Ministry users ask for access here; the view checks who they are.
    delegated_actions = ("request_access",)
    permission_classes = [IsAuthenticated, RoleMatrixPermission]
    queryset = ReportingPeriod.objects.all()
    serializer_class = ReportingPeriodSerializer
    filterset_fields = ["year", "quarter", "is_locked"]

    def _input(self, serializer_class):
        serializer = serializer_class(data=self.request.data)
        serializer.is_valid(raise_exception=True)
        return serializer.validated_data

    def perform_create(self, serializer):
        period = serializer.save()
        ministries = expected_indicators(period).values_list("ministry_id", flat=True).distinct()
        notify(
            ministry_reporters(list(ministries)),
            template="period_opened",
            values={"period": period.label, "due": period.due_date},
            category="deadline",
            url=PAGE_URL,
            related=period,
            email=True,
        )

    def perform_destroy(self, instance):
        if instance.is_locked:
            raise ValidationError({"detail": "Unlock the period before deleting it."})
        instance.delete()

    @extend_schema(responses={200: dict})
    @action(detail=True, methods=["get"])
    def status(self, request, pk=None):
        """Completeness and timeliness per ministry (own ministry only, unless
        the user has national scope)."""
        period = self.get_object()
        if request.user.has_national_scope:
            return Response(period_status(period))
        if request.user.scope_ministry_id is None:
            return Response([])
        return Response(period_status(period, request.user.scope_ministry_id))

    @action(detail=True, methods=["post"])
    def lock(self, request, pk=None):
        return self._set_locked(True)

    @action(detail=True, methods=["post"])
    def unlock(self, request, pk=None):
        return self._set_locked(False)

    def _set_locked(self, locked):
        period = self.get_object()
        reason = change_reason(
            self.request, required=not locked, message="Say why this period is being unlocked."
        )
        if period.is_locked != locked:
            with transaction.atomic():
                period._change_reason = reason
                period.is_locked = locked
                period.locked_at = timezone.now() if locked else None
                period.save()
                # Grants belong to one lock: they must not come back to life if
                # the period is unlocked and locked again.
                if not locked:
                    for grant in period.grants.filter(revoked_at__isnull=True):
                        grant.revoked_at = timezone.now()
                        grant.save()
        return Response(self.get_serializer(period).data)

    @extend_schema(request=RuleInput, responses={204: None})
    @action(detail=True, methods=["post"], url_path="ministry-rule")
    def ministry_rule(self, request, pk=None):
        """Switch checks on or off for a ministry, or extend its due date."""
        period, data = self.get_object(), self._input(RuleInput)
        rule, _ = MinistryReportingRule.objects.get_or_create(
            period=period, ministry=data.pop("ministry")
        )
        # DRF's BooleanField reports False for a key missing from form data;
        # apply only what was actually sent.
        for field, value in data.items():
            if field in request.data:
                setattr(rule, field, value)
        rule.save()
        return Response(status=204)

    @extend_schema(request=GrantInput, responses={204: None})
    @action(detail=True, methods=["post"])
    def grant(self, request, pk=None):
        """Let one ministry edit a locked period until a given day."""
        period, data = self.get_object(), self._input(GrantInput)
        if not period.is_locked:
            raise ValidationError({"detail": "The period is not locked; no grant is needed."})
        with transaction.atomic():
            self._revoke(period, data["ministry"])  # a new grant replaces the old one
            EditGrant.objects.create(period=period, granted_by=request.user, **data)
        notify(
            ministry_reporters([data["ministry"].pk]),
            template="access_granted",
            values={
                "period": period.label,
                "until": data["expires_on"],
                "reason": data["reason"],
            },
            level="success",
            category="deadline",
            url=PAGE_URL,
            related=period,
            email=True,
        )
        return Response(status=204)

    @extend_schema(request=RevokeInput, responses={204: None})
    @action(detail=True, methods=["post"])
    def revoke(self, request, pk=None):
        self._revoke(self.get_object(), self._input(RevokeInput)["ministry"])
        return Response(status=204)

    @staticmethod
    def _revoke(period, ministry):
        for grant in period.grants.filter(ministry=ministry, revoked_at__isnull=True):
            grant.revoked_at = timezone.now()
            grant.save()

    @extend_schema(request=AccessRequestInput, responses={204: None})
    @action(detail=True, methods=["post"], url_path="request-access")
    def request_access(self, request, pk=None):
        """A ministry's data provider asks the administrators for access."""
        period, user = self.get_object(), request.user
        rule = write_rule(user, "indicator_value", EDIT)
        if rule is None or rule.scope == NATIONAL or user.ministry_id is None:
            raise PermissionDenied("Only a ministry's data providers can request access.")
        reason = self._input(AccessRequestInput)["reason"]
        if not period.is_locked or has_active_grant(period, user.ministry_id):
            raise ValidationError({"detail": "Your ministry can already edit this period."})
        notify(
            period_administrators(),
            template="access_requested",
            values={
                "period": period.label,
                "ministry": user.ministry.name,
                "person": user.full_name or user.email,
                "reason": reason,
            },
            level="warning",
            category="deadline",
            url=PAGE_URL,
            related=period,
            email=True,
        )
        return Response(status=204)

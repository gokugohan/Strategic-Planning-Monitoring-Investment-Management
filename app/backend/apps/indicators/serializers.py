from rest_framework import serializers
from rest_framework.validators import UniqueTogetherValidator

from apps.common.fields import TARGET_YEAR

from .constants import VALID_DIMENSION_CODES
from .models import Indicator, IndicatorTarget
from .progress import achievement, latest_total
from .units import counts_people


class IndicatorTargetSerializer(serializers.ModelSerializer):
    actual = serializers.SerializerMethodField()
    achievement = serializers.SerializerMethodField()

    class Meta:
        model = IndicatorTarget
        fields = ["id", "indicator", "year", "value", "source", "actual", "achievement"]
        extra_kwargs = {"year": TARGET_YEAR}
        validators = [
            UniqueTogetherValidator(
                queryset=IndicatorTarget.objects.all(),
                fields=["indicator", "year"],
                message="This indicator already has a target for this year.",
            )
        ]

    def _reached(self, obj):
        values = [v for v in obj.indicator.values.all() if v.period_year == obj.year]
        return latest_total(obj.indicator, values)

    def get_actual(self, obj) -> str | None:
        value = self._reached(obj)
        return str(value.value) if value else None

    def get_achievement(self, obj) -> float | None:
        return achievement(obj.indicator, self._reached(obj))

    def validate(self, attrs):
        """Between the baseline and the final target in time, and within the
        range that recorded values must keep to."""

        def current(field):
            return attrs.get(field, getattr(self.instance, field, None))

        indicator, year, value = current("indicator"), current("year"), current("value")
        if self.instance is not None and indicator != self.instance.indicator:
            raise serializers.ValidationError(
                {"indicator": ["Cannot be moved to another indicator."]}
            )
        if indicator.baseline_year and year <= indicator.baseline_year:
            raise serializers.ValidationError({"year": ["Must be after the baseline year."]})
        if indicator.target_year and year >= indicator.target_year:
            raise serializers.ValidationError(
                {"year": ["Must be before the year of the final target."]}
            )
        low, high = indicator.valid_min, indicator.valid_max
        if (low is not None and value < low) or (high is not None and value > high):
            raise serializers.ValidationError(
                {"value": ["Must lie within the indicator's valid range."]}
            )
        return attrs


class IndicatorSerializer(serializers.ModelSerializer):
    ministry_name = serializers.CharField(source="ministry.name", read_only=True)
    goal_title = serializers.CharField(source="goal.title", default=None, read_only=True)
    program_title = serializers.CharField(source="program.title", default=None, read_only=True)
    direction_display = serializers.CharField(source="get_direction_display", read_only=True)
    frequency_display = serializers.CharField(source="get_frequency_display", read_only=True)
    status_display = serializers.CharField(source="get_status_display", read_only=True)

    hides_small_groups = serializers.SerializerMethodField()

    class Meta:
        model = Indicator
        fields = [
            "id",
            "code",
            "name",
            "description",
            "unit",
            "formula",
            "direction",
            "direction_display",
            "frequency",
            "frequency_display",
            "ministry",
            "ministry_name",
            "goal",
            "goal_title",
            "program",
            "program_title",
            "baseline_value",
            "baseline_year",
            "target_value",
            "target_year",
            "valid_min",
            "valid_max",
            "disaggregations",
            "status",
            "status_display",
            "is_public",
            "counts_people",
            "hides_small_groups",
            "version",
            "created_by",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["created_by", "version", "created_at", "updated_at"]
        extra_kwargs = {
            "ministry": {"required": False},
            "baseline_year": TARGET_YEAR,
            "target_year": TARGET_YEAR,
        }

    def get_hides_small_groups(self, obj) -> bool:
        """Marked by hand, or recognised from the unit and breakdowns."""
        return counts_people(obj)

    def validate_counts_people(self, value):
        published = self.instance is not None and self.instance.is_public
        user = self.context["request"].user
        if published and not value and self.instance.counts_people and not user.has_national_scope:
            raise serializers.ValidationError(
                "Only national planning staff can change this for a published indicator."
            )
        return value

    def validate_is_public(self, value):
        """Publishing is a national decision: a ministry user cannot put its
        indicators on the open data portal, nor take them off."""
        current = self.instance.is_public if self.instance else False
        user = self.context["request"].user
        if value != current and not (user.has_national_scope or user.is_superuser):
            raise serializers.ValidationError(
                "Only national planning staff can publish an indicator as open data."
            )
        return value

    # Changing any of these changes what the indicator measures or how progress
    # is judged, so it starts a new version of the definition (§8.4).
    DEFINITION_FIELDS = (
        "name",
        "unit",
        "formula",
        "direction",
        "frequency",
        "baseline_value",
        "baseline_year",
        "target_value",
        "target_year",
        "valid_min",
        "valid_max",
        "disaggregations",
    )

    def validate(self, attrs):
        def current(field):
            return attrs.get(field, getattr(self.instance, field, None))

        low, high = current("valid_min"), current("valid_max")
        if low is not None and high is not None and low > high:
            raise serializers.ValidationError(
                {"valid_max": ["Must be greater than or equal to the valid minimum."]}
            )
        for field in ("baseline_value", "target_value"):
            v = current(field)
            if v is None:
                continue
            if (low is not None and v < low) or (high is not None and v > high):
                raise serializers.ValidationError(
                    {field: ["Must lie within the indicator's valid range."]}
                )
        return attrs

    def update(self, instance, validated_data):
        if any(
            f in validated_data and validated_data[f] != getattr(instance, f)
            for f in self.DEFINITION_FIELDS
        ):
            validated_data["version"] = instance.version + 1
        return super().update(instance, validated_data)

    def validate_disaggregations(self, value):
        if not isinstance(value, list):
            raise serializers.ValidationError("Must be a list of dimension codes.")
        invalid = sorted(set(value) - VALID_DIMENSION_CODES)
        if invalid:
            raise serializers.ValidationError(
                f"Invalid disaggregation dimensions: {', '.join(invalid)}."
            )
        return value

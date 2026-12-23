from rest_framework import serializers

from apps.common.fields import TARGET_YEAR
from apps.indicators.disaggregation import category_choices, match_category
from apps.portal.models import SystemSettings
from apps.rbac.scoping import is_hidden_from_donor

from .models import IndicatorValue, ReviewStatus


class IndicatorValueSerializer(serializers.ModelSerializer):
    indicator_code = serializers.CharField(source="indicator.code", read_only=True)
    is_total = serializers.BooleanField(read_only=True)
    # Explicit defaults so these optional fields are always present in
    # validated_data — otherwise the auto UniqueTogetherValidator (over the
    # 5-field constraint) treats the absent ones as required and rejects creates.
    period_quarter = serializers.IntegerField(required=False, allow_null=True, default=None)
    dimension = serializers.CharField(required=False, allow_blank=True, default="", max_length=32)
    category = serializers.CharField(required=False, allow_blank=True, default="", max_length=64)

    class Meta:
        model = IndicatorValue
        fields = [
            "id",
            "indicator",
            "indicator_code",
            "period_year",
            "period_quarter",
            "dimension",
            "category",
            "value",
            "is_total",
            "source",
            "client_uuid",
            "recorded_by",
            "created_at",
            "status",
            "review_comment",
            "reviewed_at",
        ]
        read_only_fields = [
            "source",
            "client_uuid",
            "recorded_by",
            "created_at",
            "status",
            "review_comment",
            "reviewed_at",
        ]
        extra_kwargs = {"period_year": TARGET_YEAR}
        # Duplicate prevention is handled explicitly in validate() because the
        # model unique_together includes a nullable period_quarter (NULLs are
        # distinct in Postgres, so neither the DB constraint nor DRF's auto
        # UniqueTogetherValidator catches duplicate annual rows reliably).
        validators = []

    # Once recorded, a value stays attached to its indicator, period and
    # disaggregation; only the number itself may be corrected (with a reason).
    # A value recorded against the wrong period is deleted and re-entered.
    IMMUTABLE_ON_UPDATE = ("indicator", "period_year", "period_quarter", "dimension", "category")

    def to_representation(self, obj):
        data = super().to_representation(obj)
        request = self.context.get("request")
        if request and is_hidden_from_donor(request.user, obj):
            data["review_comment"] = ""
        return data

    def create(self, validated_data):
        return super().create(
            {
                **validated_data,
                "status": self._first_status(),
                "submitted_by": validated_data.get("recorded_by"),
            }
        )

    def update(self, instance, validated_data):
        """A corrected value has to be reviewed again, whoever corrected it."""
        cleared = {"reviewed_by": None, "reviewed_at": None, "review_comment": ""}
        return super().update(
            instance, {**validated_data, **cleared, "status": self._first_status()}
        )

    @staticmethod
    def _first_status():
        review = SystemSettings.load().review_indicator_data
        return ReviewStatus.PENDING if review else ReviewStatus.APPROVED

    def validate_period_quarter(self, value):
        if value is not None and not (1 <= value <= 4):
            raise serializers.ValidationError("Quarter must be between 1 and 4.")
        return value

    def validate(self, attrs):
        if self.instance is not None:
            changed = [
                f
                for f in self.IMMUTABLE_ON_UPDATE
                if f in attrs and attrs[f] != getattr(self.instance, f)
            ]
            if changed:
                raise serializers.ValidationError(
                    {
                        f: ["Cannot be changed on a recorded value; delete it and re-enter."]
                        for f in changed
                    }
                )
        indicator = attrs.get("indicator") or getattr(self.instance, "indicator", None)
        period_year = attrs.get("period_year", getattr(self.instance, "period_year", None))
        period_quarter = attrs.get("period_quarter", getattr(self.instance, "period_quarter", None))
        dimension = attrs.get("dimension", getattr(self.instance, "dimension", ""))
        category = attrs.get("category", getattr(self.instance, "category", ""))

        # Consistency with the indicator's reporting frequency (§8.5).
        # Checked for new entries only, so a legacy row can still be corrected.
        if self.instance is None and indicator.frequency == "annual" and period_quarter is not None:
            raise serializers.ValidationError(
                {"period_quarter": ["This indicator is reported annually; leave the quarter empty."]}
            )

        # Range check against the indicator's plausible range (§8.5).
        value = attrs.get("value", getattr(self.instance, "value", None))
        if value is not None:
            low, high = indicator.valid_min, indicator.valid_max
            if (low is not None and value < low) or (high is not None and value > high):
                bounds = (
                    f"between {low.normalize():f} and {high.normalize():f}"
                    if low is not None and high is not None
                    else f"at least {low.normalize():f}"
                    if low is not None
                    else f"at most {high.normalize():f}"
                )
                raise serializers.ValidationError(
                    {"value": [f"Must be {bounds} {indicator.unit} for this indicator."]}
                )

        if dimension and dimension not in (indicator.disaggregations or []):
            raise serializers.ValidationError(
                {"dimension": f"'{dimension}' is not an allowed disaggregation for this indicator."}
            )
        if dimension and not category:
            raise serializers.ValidationError(
                {"category": "Category is required when a dimension is set."}
            )
        if category and not dimension:
            raise serializers.ValidationError(
                {"dimension": "Dimension is required when a category is set."}
            )

        # Sex, disability and municipality have a fixed list, stored one way so
        # figures can be compared. New entries only, as with the frequency.
        if self.instance is None and dimension:
            choices = category_choices(dimension)
            if choices is not None:
                code = match_category(choices, category)
                if code is None:
                    allowed = ", ".join(label for _, label in choices)
                    raise serializers.ValidationError(
                        {"category": f"'{category}' is not in the list. Use one of: {allowed}."}
                    )
                attrs["category"] = category = code

        duplicates = IndicatorValue.objects.filter(
            indicator=indicator,
            period_year=period_year,
            period_quarter=period_quarter,
            dimension=dimension,
            category=category,
        )
        if self.instance is not None:
            duplicates = duplicates.exclude(pk=self.instance.pk)
        if duplicates.exists():
            raise serializers.ValidationError(
                "A value already exists for this indicator, period and disaggregation."
            )
        return attrs

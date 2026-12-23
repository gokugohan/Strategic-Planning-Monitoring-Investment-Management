from datetime import date
from decimal import Decimal

from django.db.models import Sum
from rest_framework import serializers
from rest_framework.validators import UniqueTogetherValidator

from apps.common.fields import FISCAL_YEAR, POSITIVE_AMOUNT, ZERO_OR_MORE

from .models import BudgetAllocation, BudgetCeiling, Expenditure, FundingSource


class FundingSourceSerializer(serializers.ModelSerializer):
    class Meta:
        model = FundingSource
        fields = ["id", "code", "name", "source_type"]


class BudgetCeilingSerializer(serializers.ModelSerializer):
    ministry_name = serializers.CharField(source="ministry.name", read_only=True)

    allocated = serializers.DecimalField(
        max_digits=18, decimal_places=2, read_only=True, default=None
    )

    class Meta:
        model = BudgetCeiling
        fields = ["id", "ministry", "ministry_name", "fiscal_year", "amount", "allocated"]
        extra_kwargs = {"amount": ZERO_OR_MORE, "fiscal_year": FISCAL_YEAR}
        validators = [
            UniqueTogetherValidator(
                queryset=BudgetCeiling.objects.all(),
                fields=["ministry", "fiscal_year"],
                message="This ministry already has a ceiling for this year.",
            )
        ]


class ExpenditureSerializer(serializers.ModelSerializer):
    class Meta:
        model = Expenditure
        fields = ["id", "allocation", "date", "amount", "description", "recorded_by", "created_at"]
        read_only_fields = ["recorded_by", "created_at"]
        extra_kwargs = {"amount": POSITIVE_AMOUNT}

    def validate_allocation(self, allocation):
        if self.instance is not None and allocation != self.instance.allocation:
            raise serializers.ValidationError("Cannot be moved to another allocation.")
        return allocation

    def validate(self, attrs):
        """Spending stays inside its allocation: the right year, not in the
        future, and never more than was allocated."""
        allocation = attrs.get("allocation") or self.instance.allocation
        # Locked, so two payments entered at once are checked in turn.
        allocation = BudgetAllocation.objects.select_for_update().get(pk=allocation.pk)
        day = attrs.get("date")
        if day and day > date.today():
            raise serializers.ValidationError(
                {"date": ["Spending cannot be dated in the future."]}
            )
        if day and day.year < allocation.fiscal_year:
            raise serializers.ValidationError(
                {"date": ["The date is before the fiscal year of the allocation."]}
            )
        if "amount" in attrs:
            others = allocation.expenditures.all()
            if self.instance is not None:
                others = others.exclude(pk=self.instance.pk)
            spent = others.aggregate(total=Sum("amount"))["total"] or 0
            if spent + attrs["amount"] > allocation.amount:
                raise serializers.ValidationError(
                    {"amount": ["This is more than what remains of the allocation."]}
                )
        return attrs


class BudgetAllocationSerializer(serializers.ModelSerializer):
    ministry_name = serializers.CharField(source="ministry.name", read_only=True)
    funding_source_name = serializers.CharField(source="funding_source.name", read_only=True)
    program_title = serializers.CharField(source="program.title", default=None, read_only=True)
    proposal_code = serializers.CharField(source="proposal.code", default=None, read_only=True)
    spent = serializers.SerializerMethodField()
    remaining = serializers.SerializerMethodField()
    execution_rate = serializers.SerializerMethodField()

    class Meta:
        model = BudgetAllocation
        fields = [
            "id",
            "title",
            "ministry",
            "ministry_name",
            "fiscal_year",
            "amount",
            "funding_source",
            "funding_source_name",
            "program",
            "program_title",
            "proposal",
            "proposal_code",
            "spent",
            "remaining",
            "execution_rate",
            "created_by",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["created_by", "created_at", "updated_at"]
        extra_kwargs = {"amount": POSITIVE_AMOUNT, "fiscal_year": FISCAL_YEAR}

    def validate(self, attrs):
        def current(field):
            return attrs.get(field, getattr(self.instance, field, None))

        def changed(*fields):
            return any(
                f in attrs and attrs[f] != getattr(self.instance, f, None) for f in fields
            )

        ministry, year = current("ministry"), current("fiscal_year")
        for field in ("program", "proposal"):
            record = current(field)
            if record and changed(field, "ministry") and record.ministry_id != ministry.pk:
                raise serializers.ValidationError(
                    {field: ["This belongs to another ministry."]}
                )
        proposal = current("proposal")
        if proposal and changed("proposal"):
            workflow = proposal.instance
            if not (workflow and workflow.current_state.is_approved):
                raise serializers.ValidationError(
                    {"proposal": ["Only approved proposals can receive a budget."]}
                )
        if self.instance is not None and changed("amount"):
            if attrs["amount"] < self._spent(self.instance):
                raise serializers.ValidationError(
                    {"amount": ["More than this has already been spent."]}
                )
        if changed("amount", "ministry", "fiscal_year"):
            # Locked, so two allocations entered at once are checked in turn.
            ceiling = (
                BudgetCeiling.objects.select_for_update()
                .filter(ministry=ministry, fiscal_year=year)
                .first()
            )
            if ceiling:
                others = BudgetAllocation.objects.filter(ministry=ministry, fiscal_year=year)
                if self.instance is not None:
                    others = others.exclude(pk=self.instance.pk)
                allocated = others.aggregate(total=Sum("amount"))["total"] or 0
                if allocated + current("amount") > ceiling.amount:
                    raise serializers.ValidationError(
                        {"amount": ["This would exceed the ministry's budget ceiling for the year."]}
                    )
        return attrs

    def _spent(self, obj) -> Decimal:
        return sum((e.amount for e in obj.expenditures.all()), Decimal("0"))

    def get_spent(self, obj) -> str:
        return str(self._spent(obj))

    def get_remaining(self, obj) -> str:
        return str(obj.amount - self._spent(obj))

    def get_execution_rate(self, obj) -> float | None:
        if not obj.amount:
            return None
        return round(float(self._spent(obj) / obj.amount * 100), 1)

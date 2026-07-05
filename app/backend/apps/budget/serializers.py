from decimal import Decimal

from rest_framework import serializers

from .models import BudgetAllocation, BudgetCeiling, Expenditure, FundingSource


class FundingSourceSerializer(serializers.ModelSerializer):
    class Meta:
        model = FundingSource
        fields = ["id", "code", "name", "source_type"]


class BudgetCeilingSerializer(serializers.ModelSerializer):
    ministry_name = serializers.CharField(source="ministry.name", read_only=True)

    class Meta:
        model = BudgetCeiling
        fields = ["id", "ministry", "ministry_name", "fiscal_year", "amount"]


class ExpenditureSerializer(serializers.ModelSerializer):
    class Meta:
        model = Expenditure
        fields = ["id", "allocation", "date", "amount", "description", "recorded_by", "created_at"]
        read_only_fields = ["recorded_by", "created_at"]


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

    def _spent(self, obj) -> Decimal:
        return sum((e.amount for e in obj.expenditures.all()), Decimal("0"))

    def get_spent(self, obj):
        return str(self._spent(obj))

    def get_remaining(self, obj):
        return str(obj.amount - self._spent(obj))

    def get_execution_rate(self, obj):
        if not obj.amount:
            return None
        return round(float(self._spent(obj) / obj.amount * 100), 1)

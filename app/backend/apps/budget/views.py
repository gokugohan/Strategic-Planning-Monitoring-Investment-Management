from collections import defaultdict
from decimal import Decimal

from django.db.models import DecimalField, OuterRef, Q, Subquery, Sum
from django.db.models.functions import Coalesce
from drf_spectacular.utils import extend_schema
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.rbac.permissions import ScopedModelViewSet

from .models import BudgetAllocation, BudgetCeiling, Expenditure, FundingSource
from .serializers import (
    BudgetAllocationSerializer,
    BudgetCeilingSerializer,
    ExpenditureSerializer,
    FundingSourceSerializer,
)


class FundingSourceViewSet(viewsets.ReadOnlyModelViewSet):
    """Global lookup, not ministry-scoped; a development partner sees its own."""

    queryset = FundingSource.objects.all()
    serializer_class = FundingSourceSerializer
    filterset_fields = ["source_type"]
    search_fields = ["name", "code"]

    def get_queryset(self):
        user, qs = self.request.user, super().get_queryset()
        if user.is_donor and not user.has_national_scope and user.scope_ministry_id is None:
            return qs.filter(donor_accounts=user)
        return qs


class BudgetCeilingViewSet(ScopedModelViewSet):
    matrix_resource = "budget_config"
    queryset = BudgetCeiling.objects.select_related("ministry").annotate(
        allocated=Coalesce(
            Subquery(
                BudgetAllocation.objects.filter(
                    ministry=OuterRef("ministry"), fiscal_year=OuterRef("fiscal_year")
                )
                .order_by()
                .values("ministry")
                .annotate(total=Sum("amount"))
                .values("total")
            ),
            Decimal("0"),
            output_field=DecimalField(max_digits=18, decimal_places=2),
        )
    )
    serializer_class = BudgetCeilingSerializer
    filterset_fields = ["ministry", "fiscal_year"]


class BudgetAllocationViewSet(ScopedModelViewSet):
    matrix_resource = "budget_entry"
    queryset = (
        BudgetAllocation.objects.select_related("ministry", "funding_source", "program", "proposal")
        .prefetch_related("expenditures")
        .all()
    )
    serializer_class = BudgetAllocationSerializer
    filterset_fields = ["ministry", "fiscal_year", "funding_source", "program", "proposal"]
    search_fields = ["title"]
    ordering_fields = ["fiscal_year", "amount", "created_at"]

    def perform_create(self, serializer):
        self.scoped_save(serializer, created_by=self.request.user)

    @extend_schema(responses={200: dict})
    @action(detail=False, methods=["get"])
    def summary(self, request):
        """Allocated vs spent vs execution rate, grouped by ministry + fiscal year
        (respects the caller's ministry scope).

        Two DB queries total: one annotated queryset for allocations + spent sums,
        and zero extra queries per row (no N+1).
        """
        # Annotate each allocation with the sum of its expenditures — all in SQL.
        qs = (
            self.filter_queryset(self.get_queryset())
            .select_related("ministry")
            .annotate(
                spent_sum=Coalesce(
                    Sum(
                        "expenditures__amount", filter=Q(expenditures__is_deleted=False)
                    ),
                    Decimal("0"),
                    output_field=DecimalField(),
                )
            )
        )

        groups: dict[tuple, dict] = defaultdict(
            lambda: {"allocated": Decimal("0"), "spent": Decimal("0"), "name": ""}
        )
        for alloc in qs:
            key = (alloc.ministry_id, alloc.fiscal_year)
            groups[key]["allocated"] += alloc.amount
            groups[key]["spent"] += alloc.spent_sum
            groups[key]["name"] = alloc.ministry.name

        rows = []
        for (ministry_id, fiscal_year), totals in groups.items():
            allocated = totals["allocated"]
            spent = totals["spent"]
            rows.append(
                {
                    "ministry": ministry_id,
                    "ministry_name": totals["name"],
                    "fiscal_year": fiscal_year,
                    "allocated": str(allocated),
                    "spent": str(spent),
                    "execution_rate": (
                        round(float(spent / allocated * 100), 1) if allocated else None
                    ),
                }
            )
        rows.sort(key=lambda r: (r["ministry_name"], r["fiscal_year"]))
        return Response(rows)



class ExpenditureViewSet(ScopedModelViewSet):
    matrix_resource = "budget_entry"
    ministry_scope_field = "allocation__ministry"
    queryset = Expenditure.objects.select_related("allocation", "allocation__ministry").all()
    serializer_class = ExpenditureSerializer
    filterset_fields = ["allocation"]

    def perform_create(self, serializer):
        self.scoped_save(serializer, recorded_by=self.request.user)

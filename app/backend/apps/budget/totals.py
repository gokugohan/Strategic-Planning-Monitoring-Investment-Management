"""Commitments and spending of budget lines (SRS BUD-003).

A payment against a commitment uses that commitment up. So the open part of the
commitments is what was committed less what was paid against them, and no amount
is counted twice: allocated = spent + open commitments + available.
"""

from decimal import Decimal

from django.db.models import DecimalField, OuterRef, Subquery, Sum, Value
from django.db.models.functions import Coalesce

from .models import BudgetAllocation, Commitment, Expenditure

ZERO = Decimal("0")


def _sum(qs, outer="pk", group="allocation"):
    """Sum per line as a subquery: joining both tables would multiply rows."""
    return Coalesce(
        Subquery(
            qs.filter(**{group: OuterRef(outer)})
            .order_by()
            .values(group)
            .annotate(t=Sum("amount"))
            .values("t")
        ),
        Value(ZERO),
        output_field=DecimalField(max_digits=18, decimal_places=2),
    )


def with_totals(allocations):
    """``allocations`` with ``spent_total`` and ``committed_total`` (open part)."""
    return allocations.annotate(
        spent_total=_sum(Expenditure.objects.all()),
        committed_total=_sum(Commitment.objects.all())
        - _sum(Expenditure.objects.filter(commitment__isnull=False)),
    )


def totals_of(allocations) -> dict[str, Decimal]:
    """Allocated, committed (open) and spent over all ``allocations``."""
    lines = {"allocation__in": allocations.order_by()}

    def total(qs):
        return qs.aggregate(t=Sum("amount"))["t"] or ZERO

    paid = Expenditure.objects.filter(**lines)
    return {
        "allocated": total(allocations.order_by()),
        "committed": total(Commitment.objects.filter(**lines))
        - total(paid.filter(commitment__isnull=False)),
        "spent": total(paid),
    }


def available(allocation) -> Decimal:
    """What may still be committed or spent, read afresh."""
    line = with_totals(BudgetAllocation.objects.filter(pk=allocation.pk)).get()
    return line.amount - line.spent_total - line.committed_total


def paid(commitment) -> Decimal:
    return commitment.payments.aggregate(t=Sum("amount"))["t"] or ZERO

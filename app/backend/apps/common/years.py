"""The year a page is read for."""

from datetime import date

from django.utils import timezone
from drf_spectacular.utils import OpenApiParameter
from rest_framework.exceptions import ValidationError

YEAR = OpenApiParameter("year", int, description="As it stood in this year; default: latest data")


def chosen_year(request, name="year") -> int | None:
    raw = request.query_params.get(name, "").strip()
    if not raw:
        return None
    if raw.isdecimal() and raw.isascii() and 2000 <= int(raw) <= 2100:
        return int(raw)
    raise ValidationError({name: ["Enter a year between 2000 and 2100."]})


def _span(start: date | None, end: date | None, today: int) -> range:
    """Years a project was active, up to this year (see proposals/years.py)."""
    return range(start.year, min(end.year if end else today, today) + 1) if start else range(0)


def years_with_data(user) -> list[int]:
    """Years for which ``user`` may see an approved indicator value, a budget
    line, a proposal or an active project; newest first."""
    from apps.budget.models import BudgetAllocation
    from apps.datacollection.models import IndicatorValue, ReviewStatus
    from apps.proposals.models import ProjectProposal
    from apps.proposals.years import with_year
    from apps.rbac.permissions import scope_queryset_to_user

    values = scope_queryset_to_user(
        IndicatorValue.objects.filter(status=ReviewStatus.APPROVED), user, "indicator__ministry"
    )
    lines = scope_queryset_to_user(BudgetAllocation.objects.all(), user)
    proposals = with_year(scope_queryset_to_user(ProjectProposal.objects.all(), user))
    years = {
        *values.order_by().values_list("period_year", flat=True).distinct(),
        *lines.order_by().values_list("fiscal_year", flat=True).distinct(),
        *proposals.order_by().values_list("year", flat=True).distinct(),
    }
    today = timezone.localdate().year
    dates = proposals.filter(workflow__current_state__is_approved=True).values_list(
        "actual_start", "planned_start", "actual_end"
    )
    for actual_start, planned_start, actual_end in dates:
        years.update(_span(actual_start or planned_start, actual_end, today))
    return sorted((y for y in years if y), reverse=True)

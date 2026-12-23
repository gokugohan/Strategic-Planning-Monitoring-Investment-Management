"""Government Programmes dashboard (TOR, dashboard 2): the results chain by
sector, with indicator achievement, annual budget, execution rate and the
five-year budget trend.

A budget line or indicator counts in the sector of its programme; one without a
programme counts in the sector of its own ministry. Everything is limited to
what the user may read, so ministry users see only their ministry's records.
"""

from collections import defaultdict
from decimal import Decimal

from django.db.models import Prefetch, Q, Sum
from django.utils import timezone

from apps.budget.models import BudgetAllocation
from apps.datacollection.models import IndicatorValue, ReviewStatus
from apps.indicators.models import Indicator, IndicatorStatus
from apps.indicators.progress import indicator_row, indicator_summary
from apps.rbac.permissions import scope_queryset_to_user

from .models import Program

TREND_YEARS = 5
ZERO = Decimal("0")


def available_years(user) -> list[int]:
    """Fiscal years with a budget line, plus the current year; newest first."""
    years = scope_queryset_to_user(BudgetAllocation.objects.all(), user).values_list(
        "fiscal_year", flat=True
    )
    return sorted({*years, timezone.localdate().year}, reverse=True)


def default_year(user) -> int:
    """The latest year with a budget line that is not in the future."""
    current = timezone.localdate().year
    latest = (
        scope_queryset_to_user(BudgetAllocation.objects.filter(fiscal_year__lte=current), user)
        .order_by("-fiscal_year")
        .values_list("fiscal_year", flat=True)
        .first()
    )
    return latest or current


def _money(budget: Decimal, spent: Decimal) -> dict:
    return {
        "budget": str(budget),
        "spent": str(spent),
        "execution_rate": round(float(spent / budget * 100), 1) if budget else None,
    }


def _sum_money(allocations) -> dict:
    return _money(
        sum((a.amount for a in allocations), ZERO),
        sum((a.spent_total or ZERO for a in allocations), ZERO),
    )


def _path(programme) -> list[str]:
    """Goal › outcome › objective above the programme; empty if any is deleted."""
    objective = programme.objective
    if objective is None:
        return []
    outcome = objective.outcome
    levels = [outcome.goal, outcome, objective]
    return [] if any(level.is_deleted for level in levels) else [level.title for level in levels]


def _allocation_row(allocation) -> dict:
    return {
        "id": allocation.pk,
        "title": allocation.title,
        "ministry": allocation.ministry_id,
        "ministry_name": allocation.ministry.name,
        "funding_source_name": allocation.funding_source.name,
        **_sum_money([allocation]),
    }


def programme_dashboard(user, year: int) -> dict:
    trend_years = list(range(year - TREND_YEARS + 1, year + 1))

    programmes = {
        p.pk: p
        for p in scope_queryset_to_user(
            Program.objects.select_related(
                "ministry__sector", "objective__outcome__goal"
            ).order_by("title"),
            user,
        )
    }
    indicators = scope_queryset_to_user(
        Indicator.objects.filter(status=IndicatorStatus.ACTIVE)
        .select_related("ministry__sector")
        .prefetch_related(
            "targets",
            # Values as they stood in the chosen year, not later ones.
            Prefetch(
                "values",
                queryset=IndicatorValue.objects.filter(
                    dimension="", period_year__lte=year, status=ReviewStatus.APPROVED
                ),
            )
        )
        .order_by("code"),
        user,
    )
    allocations = scope_queryset_to_user(
        BudgetAllocation.objects.filter(fiscal_year__in=trend_years)
        .select_related("ministry__sector", "funding_source")
        .annotate(
            spent_total=Sum("expenditures__amount", filter=Q(expenditures__is_deleted=False))
        )
        .order_by("title"),
        user,
    )

    # sector id -> programme id (None: not linked) -> records
    sectors, programme_ids = {}, defaultdict(list)
    indicators_in = defaultdict(lambda: defaultdict(list))
    allocations_in = defaultdict(lambda: defaultdict(list))

    def sector_of(ministry):
        sectors[ministry.sector_id] = ministry.sector
        return ministry.sector_id

    for programme in programmes.values():
        programme_ids[sector_of(programme.ministry)].append(programme.pk)
    for record, target in [
        *((i, indicators_in) for i in indicators),
        *((a, allocations_in) for a in allocations),
    ]:
        # A deleted programme, or one the user may not read, counts as no link.
        programme = programmes.get(record.program_id)
        sector_id = sector_of((programme or record).ministry)
        target[sector_id][programme.pk if programme else None].append(record)

    out = []
    for sector_id, sector in sorted(
        sectors.items(), key=lambda kv: (kv[1] is None, kv[1].name if kv[1] else "")
    ):
        lines = allocations_in[sector_id]
        rows = {pk: [indicator_row(i, year) for i in items] for pk, items in indicators_in[sector_id].items()}
        this_year = {pk: [a for a in items if a.fiscal_year == year] for pk, items in lines.items()}
        every_line = [a for items in lines.values() for a in items]

        def branch(pk, rows=rows, this_year=this_year):
            return {
                **_sum_money(this_year.get(pk, [])),
                **indicator_summary(rows.get(pk, [])),
                "indicators": rows.get(pk, []),
                "allocations": [_allocation_row(a) for a in this_year.get(pk, [])],
            }

        out.append(
            {
                "id": sector_id,
                "name": sector.name if sector else "No sector",
                **_sum_money([a for a in every_line if a.fiscal_year == year]),
                **indicator_summary([r for items in rows.values() for r in items]),
                "trend": [
                    {"year": y, **_sum_money([a for a in every_line if a.fiscal_year == y])}
                    for y in trend_years
                ],
                "programmes": [
                    {
                        "id": p.pk,
                        "title": p.title,
                        "description": p.description,
                        "ministry": p.ministry_id,
                        "ministry_name": p.ministry.name,
                        "objective": p.objective_id,
                        "path": _path(p),
                        "status": p.status,
                        "status_display": p.get_status_display(),
                        "target_year": p.target_year,
                        "budget_ceiling": (
                            None
                            if p.budget_ceiling is None or user.reads_as_donor(p.ministry_id)
                            else str(p.budget_ceiling)
                        ),
                        **branch(p.pk),
                    }
                    for p in (programmes[pk] for pk in programme_ids[sector_id])
                ],
                "unlinked": branch(None),
            }
        )

    return {
        "year": year,
        "years": sorted({*available_years(user), year}, reverse=True),
        "national": user.has_national_scope or user.is_superuser,
        "totals": {
            **_sum_money([a for a in allocations if a.fiscal_year == year]),
            "programme_count": len(programmes),
            **indicator_summary(
                [
                    r
                    for s in out
                    for b in [*s["programmes"], s["unlinked"]]
                    for r in b["indicators"]
                ]
            ),
        },
        "sectors": out,
    }

"""Report registry. Each report builds scoped rows from live data, can be
filtered, and is rendered to CSV/JSON/XLSX/PDF (Spec §8.12)."""

from collections import defaultdict
from collections.abc import Callable
from dataclasses import dataclass
from decimal import Decimal

from apps.budget.models import BudgetAllocation
from apps.budget.totals import with_totals
from apps.indicators.disaggregation import category_choices
from apps.indicators.models import Frequency, Indicator, IndicatorStatus
from apps.indicators.progress import (
    achievement,
    counted,
    indicator_summary,
    latest_total,
    period_label,
    target_for,
)
from apps.planning.models import StrategicGoal
from apps.proposals.models import ProjectProposal
from apps.rbac.permissions import scope_queryset_to_user
from apps.rbac.scoping import readable_values

from .filters import as_of


@dataclass(frozen=True)
class ReportDef:
    key: str
    name: str
    description: str
    columns: list[tuple[str, str]]
    builder: Callable[[object, dict], list[dict]]
    filters: tuple[str, ...] = ()

    @property
    def column_keys(self):
        return [c for c, _ in self.columns]

    @property
    def column_labels(self):
        return [label for _, label in self.columns]


def _filtered(qs, filters, fields):
    for key, field in fields.items():
        if key in filters:
            qs = qs.filter(**{field: filters[key]})
    return qs


INDICATOR_FIELDS = {
    "ministry": "ministry_id",
    "sector": "ministry__sector_id",
    "framework": "goal__framework",
}


def _indicators(user, filters):
    qs = scope_queryset_to_user(
        Indicator.objects.filter(status=IndicatorStatus.ACTIVE)
        .select_related("ministry", "goal")
        .prefetch_related("targets", readable_values(user)),
        user,
    )
    return _filtered(qs, filters, INDICATOR_FIELDS).order_by("code")


def _indicators_progress(user, filters):
    rows = []
    for ind in _indicators(user, filters):
        latest = latest_total(ind, as_of(ind.values.all(), filters))
        target = target_for(ind, latest and latest.period_year)
        rows.append(
            {
                "code": ind.code,
                "name": ind.name,
                "ministry": ind.ministry.name,
                "unit": ind.unit,
                "baseline": ind.baseline_value,
                "baseline_year": ind.baseline_year,
                "target": target.value,
                "target_year": target.year,
                "latest": latest.value if latest else None,
                "latest_period": period_label(latest) if latest else None,
                "progress_pct": achievement(ind, latest),
            }
        )
    return rows


def _indicator_values(user, filters):
    """Every approved value, one row each, for analysis in other tools."""
    labels = {}
    rows = []
    for ind in _indicators(user, filters):
        values = as_of(counted(ind.values.all()), filters)
        if ind.frequency == Frequency.ANNUAL:
            values = [v for v in values if v.period_quarter is None]
        for v in sorted(
            values, key=lambda v: (v.period_year, v.period_quarter or 0, v.dimension, v.category)
        ):
            if v.dimension and v.dimension not in labels:
                labels[v.dimension] = dict(category_choices(v.dimension) or [])
            rows.append(
                {
                    "indicator_code": ind.code,
                    "indicator": ind.name,
                    "unit": ind.unit,
                    "year": v.period_year,
                    "quarter": v.period_quarter,
                    "dimension": v.dimension or "total",
                    "category": v.category,
                    "category_label": labels.get(v.dimension, {}).get(v.category, v.category),
                    "value": v.value,
                }
            )
    return rows


def _strategic_goals(user, filters):
    goals = _filtered(
        scope_queryset_to_user(StrategicGoal.objects.select_related("ministry"), user),
        filters,
        {"ministry": "ministry_id", "sector": "ministry__sector_id", "framework": "framework"},
    ).order_by("framework", "code", "title")
    by_goal = defaultdict(list)
    for ind in _indicators(user, {}).filter(goal__in=goals):
        latest = latest_total(ind, as_of(ind.values.all(), filters))
        by_goal[ind.goal_id].append(
            {
                "latest_value": latest and latest.value,
                "achievement": achievement(ind, latest),
            }
        )
    rows = []
    for g in goals:
        summary = indicator_summary(by_goal[g.pk])
        rows.append(
            {
                "framework": g.get_framework_display(),
                "code": g.code,
                "title": g.title,
                "ministry": g.ministry.name,
                "status": g.get_status_display(),
                "target_year": g.target_year,
                "indicators": summary["indicator_count"],
                "with_data": summary["with_data"],
                "achievement": summary["achievement"],
            }
        )
    return rows


def _project_proposals(user, filters):
    proposals = _filtered(
        scope_queryset_to_user(ProjectProposal.objects.all(), user)
        .select_related("ministry")
        .prefetch_related("workflow", "workflow__current_state"),
        filters,
        {"ministry": "ministry_id", "sector": "ministry__sector_id"},
    )
    rows = []
    for p in proposals.order_by("code"):
        inst = p.workflow.first()
        rows.append(
            {
                "code": p.code,
                "title": p.title,
                "ministry": p.ministry.name,
                "status": inst.current_state.name if inst else None,
                "estimated_cost": p.estimated_cost,
                "priority_score": (
                    None if user.reads_as_donor(p.ministry_id) else p.priority_score
                ),
            }
        )
    return rows


def _budget_execution(user, filters):
    allocations = _filtered(
        scope_queryset_to_user(BudgetAllocation.objects.all(), user).select_related("ministry"),
        filters,
        {"ministry": "ministry_id", "sector": "ministry__sector_id", "year": "fiscal_year"},
    )
    groups = defaultdict(
        lambda: {"allocated": Decimal(0), "committed": Decimal(0), "spent": Decimal(0), "name": ""}
    )
    for alloc in with_totals(allocations):
        group = groups[alloc.ministry_id, alloc.fiscal_year]
        group["allocated"] += alloc.amount
        group["committed"] += alloc.committed_total
        group["spent"] += alloc.spent_total
        group["name"] = alloc.ministry.name
    rows = [
        {
            "ministry": g["name"],
            "fiscal_year": year,
            "allocated": g["allocated"],
            "committed": g["committed"],
            "spent": g["spent"],
            "available": g["allocated"] - g["committed"] - g["spent"],
            "execution_rate": (
                round(float(g["spent"] / g["allocated"] * 100), 1) if g["allocated"] else None
            ),
        }
        for (_, year), g in groups.items()
    ]
    rows.sort(key=lambda r: (r["ministry"], r["fiscal_year"]))
    return rows


INDICATOR_FILTERS = ("ministry", "sector", "framework", "year", "quarter")

REPORTS: dict[str, ReportDef] = {
    r.key: r
    for r in [
        ReportDef(
            key="indicators-progress",
            name="Indicator Progress",
            description="Baseline, target and latest value with progress toward the target.",
            columns=[
                ("code", "Code"),
                ("name", "Indicator"),
                ("ministry", "Ministry"),
                ("unit", "Unit"),
                ("baseline", "Baseline"),
                ("baseline_year", "Baseline year"),
                ("target", "Target"),
                ("target_year", "Target year"),
                ("latest", "Latest"),
                ("latest_period", "Latest period"),
                ("progress_pct", "Progress %"),
            ],
            builder=_indicators_progress,
            filters=INDICATOR_FILTERS,
        ),
        ReportDef(
            key="indicator-values",
            name="Indicator Values",
            description="Every approved value, including breakdowns, one row each.",
            columns=[
                ("indicator_code", "Indicator code"),
                ("indicator", "Indicator"),
                ("unit", "Unit"),
                ("year", "Year"),
                ("quarter", "Quarter"),
                ("dimension", "Dimension"),
                ("category", "Category"),
                ("category_label", "Category label"),
                ("value", "Value"),
            ],
            builder=_indicator_values,
            filters=INDICATOR_FILTERS,
        ),
        ReportDef(
            key="strategic-goals",
            name="Strategic Goals",
            description="Goals of each framework with their status and indicator achievement.",
            columns=[
                ("framework", "Framework"),
                ("code", "Code"),
                ("title", "Goal"),
                ("ministry", "Ministry"),
                ("status", "Status"),
                ("target_year", "Target year"),
                ("indicators", "Indicators"),
                ("with_data", "With data"),
                ("achievement", "Avg. achievement %"),
            ],
            builder=_strategic_goals,
            filters=("ministry", "sector", "framework", "year", "quarter"),
        ),
        ReportDef(
            key="project-proposals",
            name="Project Proposals",
            description="Project proposals with current approval status.",
            columns=[
                ("code", "Code"),
                ("title", "Title"),
                ("ministry", "Ministry"),
                ("status", "Status"),
                ("estimated_cost", "Estimated Cost"),
                ("priority_score", "Priority"),
            ],
            builder=_project_proposals,
            filters=("ministry", "sector"),
        ),
        ReportDef(
            key="budget-execution",
            name="Budget Execution",
            description="Allocated, committed, spent and execution rate by ministry and fiscal year.",
            columns=[
                ("ministry", "Ministry"),
                ("fiscal_year", "Fiscal Year"),
                ("allocated", "Allocated"),
                ("committed", "Committed"),
                ("spent", "Spent"),
                ("available", "Available"),
                ("execution_rate", "Execution %"),
            ],
            builder=_budget_execution,
            filters=("ministry", "sector", "year"),
        ),
    ]
}

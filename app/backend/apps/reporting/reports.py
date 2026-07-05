"""Report registry. Each report builds scoped (columns, rows) from live data
and can be rendered to CSV/JSON/XLSX/PDF (Spec §8.12)."""

from collections.abc import Callable
from dataclasses import dataclass
from decimal import Decimal

from apps.budget.models import BudgetAllocation, Expenditure
from apps.indicators.models import Indicator
from apps.proposals.models import ProjectProposal
from apps.rbac.permissions import scope_queryset_to_user


@dataclass(frozen=True)
class ReportDef:
    key: str
    name: str
    description: str
    columns: list[tuple[str, str]]
    builder: Callable[[object], list[dict]]

    @property
    def column_keys(self):
        return [c for c, _ in self.columns]

    @property
    def column_labels(self):
        return [label for _, label in self.columns]


def _progress_pct(indicator, actual):
    baseline, target = indicator.baseline_value, indicator.target_value
    if actual is None or baseline is None or target is None:
        return None
    actual = Decimal(actual)
    if indicator.direction == "increase":
        denom, num = target - baseline, actual - baseline
    elif indicator.direction == "decrease":
        denom, num = baseline - target, baseline - actual
    else:
        return None
    if denom == 0:
        return None
    return round(max(0.0, min(float(num / denom * 100), 100.0)), 1)


def _indicators_progress(user):
    indicators = scope_queryset_to_user(Indicator.objects.all(), user).prefetch_related("values")
    rows = []
    for ind in indicators.order_by("code"):
        totals = sorted(
            (v for v in ind.values.all() if v.dimension == ""),
            key=lambda v: (v.period_year, v.period_quarter or 0),
        )
        latest = totals[-1] if totals else None
        rows.append(
            {
                "code": ind.code,
                "name": ind.name,
                "unit": ind.unit,
                "baseline": ind.baseline_value,
                "target": ind.target_value,
                "latest": latest.value if latest else None,
                "progress_pct": _progress_pct(ind, latest.value if latest else None),
            }
        )
    return rows


def _project_proposals(user):
    proposals = (
        scope_queryset_to_user(ProjectProposal.objects.all(), user)
        .select_related("ministry")
        .prefetch_related("workflow", "workflow__current_state")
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
                "priority_score": p.priority_score,
            }
        )
    return rows


def _budget_execution(user):
    allocations = scope_queryset_to_user(BudgetAllocation.objects.all(), user).select_related(
        "ministry"
    )
    from collections import defaultdict

    groups = defaultdict(lambda: {"allocated": Decimal("0"), "spent": Decimal("0"), "name": ""})
    for alloc in allocations:
        key = (alloc.ministry_id, alloc.fiscal_year)
        groups[key]["allocated"] += alloc.amount
        groups[key]["name"] = alloc.ministry.name
    spent_map = defaultdict(lambda: Decimal("0"))
    for exp in Expenditure.objects.filter(allocation__in=allocations).select_related("allocation"):
        spent_map[(exp.allocation.ministry_id, exp.allocation.fiscal_year)] += exp.amount

    rows = []
    for (ministry_id, fiscal_year), data in groups.items():
        allocated = data["allocated"]
        spent = spent_map[(ministry_id, fiscal_year)]
        rows.append(
            {
                "ministry": data["name"],
                "fiscal_year": fiscal_year,
                "allocated": allocated,
                "spent": spent,
                "execution_rate": round(float(spent / allocated * 100), 1) if allocated else None,
            }
        )
    rows.sort(key=lambda r: (r["ministry"], r["fiscal_year"]))
    return rows


REPORTS: dict[str, ReportDef] = {
    r.key: r
    for r in [
        ReportDef(
            key="indicators-progress",
            name="Indicator Progress",
            description="Baseline, target and latest actual with progress toward target.",
            columns=[
                ("code", "Code"),
                ("name", "Indicator"),
                ("unit", "Unit"),
                ("baseline", "Baseline"),
                ("target", "Target"),
                ("latest", "Latest"),
                ("progress_pct", "Progress %"),
            ],
            builder=_indicators_progress,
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
        ),
        ReportDef(
            key="budget-execution",
            name="Budget Execution",
            description="Allocated vs spent vs execution rate by ministry and fiscal year.",
            columns=[
                ("ministry", "Ministry"),
                ("fiscal_year", "Fiscal Year"),
                ("allocated", "Allocated"),
                ("spent", "Spent"),
                ("execution_rate", "Execution %"),
            ],
            builder=_budget_execution,
        ),
    ]
}

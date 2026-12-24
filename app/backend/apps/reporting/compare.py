"""Two years side by side: results by indicator, and the budget."""

from decimal import Decimal

from django.utils import timezone

from apps.budget.models import BudgetAllocation
from apps.budget.totals import totals_of
from apps.common.years import years_with_data
from apps.indicators.models import Direction
from apps.indicators.progress import period_label, standing
from apps.rbac.permissions import scope_queryset_to_user

from . import references
from .reports import ReportDef, _filtered, _indicators
from .words import say

RESULTS = {
    "better": "Better", "worse": "Worse", "same": "No change", "changed": "Changed",
    "no_data": "No data to compare", "no_newer": "No newer value", "mixed": "Year against quarter: not judged",
}


def default_years(user) -> tuple[int, int]:
    """The last two years with data that are not in the future."""
    current = timezone.localdate().year
    years = [y for y in years_with_data(user) if y <= current][:2]
    last = years[0] if years else current
    return (years[1] if len(years) > 1 else last - 1), last


def _change(a, b) -> dict:
    """Difference, and in % unless the first is zero or either is missing."""
    if a is None or b is None:
        return {"difference": None, "change_pct": None}
    a, b = Decimal(str(a)), Decimal(str(b))
    pct = round(float((b - a) / abs(a) * 100), 1) if a else None
    return {"difference": str((b - a).normalize() + 0), "change_pct": pct}


def _side(indicator, year) -> dict:
    latest, target, reached = standing(indicator, indicator.values.all(), {"year": year})
    return {
        "value": str(latest.value) if latest else None,
        "period": period_label(latest) if latest else None,
        "older": bool(latest and latest.period_year < year),
        "target": str(target.value) if target.value is not None else None,
        "target_year": target.year,
        "achievement": reached,
    }


def _result(direction, a, b) -> str:
    if a["value"] is None or b["value"] is None:
        return "no_data"
    if a["period"] == b["period"]:
        return "no_newer"  # the same value carried over: not "no change"
    if ("Q" in a["period"]) != ("Q" in b["period"]):
        return "mixed"  # e.g. a sum of a year and of a quarter
    before, after = Decimal(a["value"]), Decimal(b["value"])
    if before == after:
        return "same"
    if direction == Direction.INCREASE:
        return "better" if after > before else "worse"
    if direction == Direction.DECREASE:
        return "better" if after < before else "worse"
    return "changed"


def _lines(user, filters, *years):
    return _filtered(
        scope_queryset_to_user(BudgetAllocation.objects.filter(fiscal_year__in=years), user),
        filters,
        {"ministry": "ministry_id", "sector": "ministry__sector_id"},
    )


def compared_sources(user, filters, comparison) -> list[dict]:
    """The documents behind the official figures of a comparison."""
    return references.by_id(
        indicator=[i["id"] for i in comparison["indicators"]],
        allocation=_lines(user, filters, *comparison["years"]).values_list("pk", flat=True),
    )


def _budget(user, filters, year) -> dict:
    lines = _lines(user, filters, year)
    keys = ("allocated", "committed", "spent", "execution_rate")
    if not lines.exists():
        return dict.fromkeys(keys)
    money = totals_of(lines)
    allocated = money["allocated"]
    rate = round(float(money["spent"] / allocated * 100), 1) if allocated else None
    return {**{k: str(money[k]) for k in keys[:3]}, "execution_rate": rate}


def compare_years(user, filters, a: int, b: int) -> dict:
    before, after = _budget(user, filters, a), _budget(user, filters, b)
    budget = [
        {"key": key, "a": before[key], "b": after[key], **_change(before[key], after[key])}
        for key in before
    ]
    budget[-1]["change_pct"] = None  # a rate changes by points, not by %
    indicators = []
    for ind in _indicators(user, filters):
        first, second = _side(ind, a), _side(ind, b)
        result = _result(ind.direction, first, second)
        comparable = result not in ("no_data", "no_newer")
        indicators.append(
            {
                "id": ind.pk, "code": ind.code, "name": ind.name, "unit": ind.unit,
                "ministry_name": ind.ministry.name, "direction": ind.direction,
                "a": first, "b": second, "result": result,
                **(_change(first["value"], second["value"]) if comparable else _change(None, None)),
            }
        )
    return {"years": [a, b], "budget": budget, "indicators": indicators}


BUDGET_LABELS = {
    "allocated": "Allocated", "committed": "Committed", "spent": "Spent",
    "execution_rate": "Execution %",
}


def export_of(comparison) -> tuple[ReportDef, list[dict]]:
    """The comparison as one table: the budget first, then the indicators."""
    a, b = comparison["years"]

    def number(value):
        return None if value is None else Decimal(str(value))

    columns = [("code", "Code"), ("name", "Item"), ("unit", "Unit")]
    for side, year in (("a", a), ("b", b)):
        columns += [
            (f"{side}_value", say("Value {year}", year=year)),
            (f"{side}_period", say("Period of the value {year}", year=year)),
            (f"{side}_target", say("Target {year}", year=year)),
            (f"{side}_achievement", say("Achievement % {year}", year=year)),
        ]
    columns += [("difference", "Difference"), ("change_pct", "Change %"), ("result", "Result")]
    rows = [
        {
            "name": say(BUDGET_LABELS[row["key"]]),
            "unit": "%" if row["key"] == "execution_rate" else "USD",
            "a_value": number(row["a"]), "a_period": str(a) if row["a"] is not None else None,
            "b_value": number(row["b"]), "b_period": str(b) if row["b"] is not None else None,
            "difference": number(row["difference"]), "change_pct": row["change_pct"],
        }
        for row in comparison["budget"]
    ]
    for ind in comparison["indicators"]:
        row = {
            "code": ind["code"], "name": ind["name"], "unit": ind["unit"],
            "difference": number(ind["difference"]), "change_pct": ind["change_pct"],
            "result": say(RESULTS[ind["result"]]),
        }
        for side in ("a", "b"):
            row |= {
                f"{side}_value": number(ind[side]["value"]),
                f"{side}_period": ind[side]["period"],
                f"{side}_target": number(ind[side]["target"]),
                f"{side}_achievement": ind[side]["achievement"],
            }
        rows.append(row)
    keys = [key for key, _ in columns]
    report = ReportDef(
        key="compare-years", name=say("Comparison of {a} and {b}", a=a, b=b),
        description="", columns=columns, builder=lambda *_: [],
    )
    return report, [{k: row.get(k) for k in keys} for row in rows]

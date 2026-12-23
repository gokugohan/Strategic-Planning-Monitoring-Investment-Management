"""Cross-cutting dashboard (TOR, dashboard 5): parity gaps and inclusion by
sex, disability status and municipality.

A recorded value is broken down by one dimension at a time, so the dimensions
are alternatives: "women in Ermera" cannot be derived and is never shown.
"""

import re

from apps.indicators.constants import DISAGGREGATION_DIMENSIONS
from apps.indicators.disaggregation import category_choices, match_category
from apps.indicators.models import Direction, Frequency, Indicator, IndicatorStatus
from apps.indicators.progress import counted, latest_total, period_label, progress_pct
from apps.rbac.permissions import scope_queryset_to_user
from apps.rbac.scoping import readable_values

DIMENSIONS = ("sex", "disability", "municipality")
RATE_UNIT = re.compile(r"%|\bper\b|\bpercent|\brat(e|io)\b|\bindex\b|\bscore\b|/", re.IGNORECASE)


def is_rate(indicator) -> bool:
    """Whether groups can be compared with the national figure and target.

    A share or rate can. A count or an amount cannot: a municipality always has
    fewer pupils than the country, which says nothing about being behind.
    """
    return bool(RATE_UNIT.search(indicator.unit))


def _behind(indicator, a, b) -> bool:
    """Whether value ``a`` is worse than ``b`` for this indicator."""
    if indicator.direction == Direction.INCREASE:
        return a < b
    return indicator.direction == Direction.DECREASE and a > b


def _breakdown(indicator, values, dimension, choices) -> dict | None:
    """The latest period broken down by ``dimension``; None without data.

    Sex and disability compare two groups, so the latest period that has both
    is preferred over a newer one with only one of them.
    """
    periods: dict[tuple, dict] = {}
    for v in values:
        if v.dimension != dimension:
            continue
        code = match_category(choices, v.category)
        if code is not None:
            periods.setdefault((v.period_year, v.period_quarter or 0), {})[code] = v
    if not periods:
        return None
    if dimension == "municipality":
        key = max(periods)
    else:
        key = max(periods, key=lambda k: (len(periods[k]) == len(choices), k))
    groups = periods[key]

    # The national figure of the same period; for a yearly breakdown of a
    # quarterly indicator, the last one of that year or before.
    totals = [v for v in values if v.dimension == ""]
    same = [v for v in totals if (v.period_year, v.period_quarter or 0) == key]
    before = [v for v in totals if v.period_year <= key[0]]
    total = same[0] if same else latest_total(indicator, before)
    rate = is_rate(indicator)
    judged = rate and indicator.direction != Direction.NEUTRAL

    rows = [
        {
            "code": code,
            "label": label,
            "value": str(groups[code].value),
            "achievement": progress_pct(indicator, groups[code].value) if rate else None,
            "gap_to_total": str(groups[code].value - total.value) if rate and total else None,
            "behind_total": (
                _behind(indicator, groups[code].value, total.value) if judged and total else None
            ),
        }
        for code, label in choices
        if code in groups
    ]
    gap = behind = None
    if len(rows) > 1:
        ordered = sorted((v.value, code) for code, v in groups.items())
        (low, low_code), (high, high_code) = ordered[0], ordered[-1]
        gap = str(high - low)
        if judged and high != low:
            behind = high_code if indicator.direction == Direction.DECREASE else low_code
    return {
        "period": period_label(next(iter(groups.values()))),
        "total": str(total.value) if total else None,
        "total_period": period_label(total) if total else None,
        "groups": rows,
        # Between the two groups, or between highest and lowest municipality.
        "gap": gap,
        "behind": behind,
    }


def cross_cutting_dashboard(user) -> dict:
    choices = {d: category_choices(d) for d in DIMENSIONS}
    labels = dict(DISAGGREGATION_DIMENSIONS)
    indicators = scope_queryset_to_user(
        Indicator.objects.filter(status=IndicatorStatus.ACTIVE)
        .select_related("ministry__sector")
        .prefetch_related(readable_values(user))
        .order_by("name"),
        user,
    )

    rows = []
    for indicator in indicators:
        planned = [d for d in DIMENSIONS if d in (indicator.disaggregations or [])]
        # Quarterly rows on an annual indicator are data-entry errors.
        values = [
            v
            for v in counted(indicator.values.all())
            if not (indicator.frequency == Frequency.ANNUAL and v.period_quarter is not None)
        ]
        breakdowns = {d: _breakdown(indicator, values, d, choices[d]) for d in DIMENSIONS}
        if not planned and not any(breakdowns.values()):
            continue
        sector = indicator.ministry.sector
        rows.append(
            {
                "id": indicator.pk,
                "code": indicator.code,
                "name": indicator.name,
                "unit": indicator.unit,
                "direction": indicator.direction,
                "direction_display": indicator.get_direction_display(),
                "is_rate": is_rate(indicator),
                "ministry_name": indicator.ministry.name,
                "sector": sector.pk if sector else None,
                "sector_name": sector.name if sector else "No sector",
                "target_value": (
                    None if indicator.target_value is None else str(indicator.target_value)
                ),
                "target_year": indicator.target_year,
                "planned": planned,
                "breakdowns": breakdowns,
            }
        )

    return {
        "national": user.has_national_scope or user.is_superuser,
        "dimensions": [
            {
                "code": d,
                "label": labels[d],
                "categories": [{"code": c, "label": label} for c, label in choices[d]],
                # Indicators that should have this breakdown, and those that do.
                "planned": sum(d in r["planned"] for r in rows),
                "with_data": sum(r["breakdowns"][d] is not None for r in rows),
            }
            for d in DIMENSIONS
        ],
        "indicators": rows,
    }

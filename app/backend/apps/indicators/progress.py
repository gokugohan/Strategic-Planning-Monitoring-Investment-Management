"""Achievement of an indicator: the one calculation used by the M&E page, the
dashboards and the exported reports, so they always show the same figure."""

from decimal import Decimal
from typing import NamedTuple

from .models import Direction, Frequency


class Target(NamedTuple):
    value: Decimal | None
    year: int | None


def target_for(indicator, year=None) -> Target:
    """The target a value of ``year`` is judged by: that year's own, or else the
    next one after it. Without yearly targets, or after the last of them, it is
    the indicator's final target. Reads ``indicator.targets``, so prefetch them."""
    final = Target(indicator.target_value, indicator.target_year)
    if year is None:
        return final
    ahead = [Target(t.value, t.year) for t in indicator.targets.all() if t.year >= year]
    if final.value is not None and (final.year is None or final.year >= year):
        ahead.append(final)
    return min(ahead, key=lambda t: t.year or 9999, default=final)


def achievement(indicator, value, year=None) -> float | None:
    """Progress of a recorded value (or None) from the baseline to the target
    of ``year`` (without one: of the value's own year), in %."""
    if value is None:
        return None
    return progress_pct(
        indicator, value.value, target_for(indicator, year or value.period_year).value
    )


def progress_pct(indicator, actual, target) -> float | None:
    """Progress from baseline to ``target`` in %, clamped to 0–100.

    None when it cannot be calculated: no value, no baseline or target, a
    track-only indicator, or a baseline equal to the target.
    """
    baseline = indicator.baseline_value
    if actual is None or baseline is None or target is None:
        return None
    if indicator.direction not in (Direction.INCREASE, Direction.DECREASE):
        return None
    if target == baseline:
        return None
    # The same ratio serves both directions: the signs cancel out for a decrease.
    pct = float((Decimal(actual) - baseline) / (target - baseline) * 100)
    return round(max(0.0, min(pct, 100.0)), 1)


def counted(values) -> list:
    """The values that may be shown as results: approved by a reviewer."""
    return [v for v in values if v.status == "approved"]


def latest_total(indicator, values):
    """Most recent approved, non-disaggregated value among ``values`` (or None).

    Quarterly rows on an annual indicator are data-entry errors (now rejected)
    and never count as the latest value.
    """
    totals = [
        v
        for v in counted(values)
        if v.dimension == ""
        and not (indicator.frequency == Frequency.ANNUAL and v.period_quarter is not None)
    ]
    return max(totals, key=lambda v: (v.period_year, v.period_quarter or 0), default=None)


class Standing(NamedTuple):
    """How an indicator stood at the end of a period."""

    latest: object | None  # the newest approved total up to then
    target: Target
    achievement: float | None


def standing(indicator, values, filters=None) -> Standing:
    """The one rule for "data up to a year": the newest value recorded for a
    period up to ``filters`` (year, quarter), against the target of that year.
    Without a year: the newest value of all, against the target of its year."""
    filters = filters or {}
    latest = latest_total(indicator, as_of(values, filters))
    year = filters.get("year") or (latest and latest.period_year)
    return Standing(latest, target_for(indicator, year), achievement(indicator, latest, year))


def as_of(values, filters):
    """Values recorded for periods up to the chosen year (and quarter).

    An annual value covers the whole year, so it counts only once the year is
    complete: without a quarter, or with Q4.
    """
    year, quarter = filters.get("year"), filters.get("quarter")
    if year is None:
        return list(values)

    def keep(v):
        if v.period_year != year:
            return v.period_year < year
        if v.period_quarter is None:
            return quarter in (None, 4)
        return quarter is None or v.period_quarter <= quarter

    return [v for v in values if keep(v)]


def period_label(value) -> str:
    quarter = f" Q{value.period_quarter}" if value.period_quarter else ""
    return f"{value.period_year}{quarter}"


def indicator_row(indicator, year=None) -> dict:
    """One dashboard row: baseline, target, newest value and achievement, today
    or at the end of ``year``. Reads ``values`` and ``targets``: prefetch them."""
    latest, target, reached = standing(indicator, indicator.values.all(), {"year": year})

    def text(value):
        return None if value is None else str(value)

    return {
        "id": indicator.pk,
        "code": indicator.code,
        "name": indicator.name,
        "unit": indicator.unit,
        "ministry": indicator.ministry_id,
        "ministry_name": indicator.ministry.name,
        "baseline_value": text(indicator.baseline_value),
        "baseline_year": indicator.baseline_year,
        "target_value": text(target.value),
        "target_year": target.year,
        "latest_value": text(latest.value) if latest else None,
        "latest_period": period_label(latest) if latest else None,
        # Nothing was recorded for the chosen year itself.
        "older": bool(year and latest and latest.period_year < year),
        "achievement": reached,
    }


def indicator_summary(rows) -> dict:
    """How many of the rows have data, and their average achievement."""
    achieved = [r["achievement"] for r in rows if r["achievement"] is not None]
    return {
        "indicator_count": len(rows),
        "with_data": sum(r["latest_value"] is not None for r in rows),
        "achievement": round(sum(achieved) / len(achieved), 1) if achieved else None,
    }

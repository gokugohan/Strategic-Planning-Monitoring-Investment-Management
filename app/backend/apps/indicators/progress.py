"""Achievement of an indicator: the one calculation used by the M&E page, the
dashboards and the exported reports, so they always show the same figure."""

from decimal import Decimal

from .models import Direction, Frequency


def progress_pct(indicator, actual) -> float | None:
    """Progress from baseline to target in %, clamped to 0–100.

    None when it cannot be calculated: no value, no baseline or target, a
    track-only indicator, or a baseline equal to the target.
    """
    baseline, target = indicator.baseline_value, indicator.target_value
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


def period_label(value) -> str:
    quarter = f" Q{value.period_quarter}" if value.period_quarter else ""
    return f"{value.period_year}{quarter}"


def indicator_row(indicator) -> dict:
    """One dashboard row: baseline, target, current value and achievement.
    Reads ``indicator.values``, so prefetch them."""
    latest = latest_total(indicator, indicator.values.all())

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
        "target_value": text(indicator.target_value),
        "target_year": indicator.target_year,
        "latest_value": text(latest.value) if latest else None,
        "latest_period": period_label(latest) if latest else None,
        "achievement": progress_pct(indicator, latest.value if latest else None),
    }


def indicator_summary(rows) -> dict:
    """How many of the rows have data, and their average achievement."""
    achieved = [r["achievement"] for r in rows if r["achievement"] is not None]
    return {
        "indicator_count": len(rows),
        "with_data": sum(r["latest_value"] is not None for r in rows),
        "achievement": round(sum(achieved) / len(achieved), 1) if achieved else None,
    }

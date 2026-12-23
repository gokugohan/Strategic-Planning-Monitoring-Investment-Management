"""Small groups in public data (SRS §12.2): a number of people below the
threshold can point to a person, so it is not published.

Hiding only that number is not enough: it could be worked out from the total
and the other groups. So wherever a small number is hidden,

* at least two groups of the same breakdown are hidden, together at least the
  threshold, by also hiding the next smallest ones;
* a yearly figure is hidden with any of its quarters, and at least one quarter
  with a hidden year;
* a breakdown of a hidden total is never complete.

Zero is published: it says that there is nobody. Rates and amounts are left as
they are."""

from collections import defaultdict

from apps.indicators.units import counts_people
from apps.portal.models import SystemSettings


def threshold() -> int:
    return SystemSettings.load().small_group_threshold


def is_small(value, limit) -> bool:
    return value is not None and 0 < value < limit


def split(indicator, values, limit) -> tuple[list, list]:
    """(values that may be published, values to hide), in the given order."""
    if not counts_people(indicator):
        return list(values), []
    hidden = _hidden(values, limit)
    return (
        [v for v in values if v.pk not in hidden],
        [v for v in values if v.pk in hidden],
    )


def _hidden(values, limit) -> set:
    breakdowns = defaultdict(list)  # (period, dimension) -> its groups
    totals = {}  # period -> the total
    years = defaultdict(lambda: ([], []))  # (year, group) -> (yearly, quarterly)
    for v in values:
        period = (v.period_year, v.period_quarter)
        if v.dimension:
            breakdowns[period, v.dimension].append(v)
        else:
            totals[period] = v
        years[v.period_year, v.dimension, v.category][v.period_quarter is not None].append(v)

    hidden = {v.pk for v in values if is_small(v.value, limit)}

    def hide_next(group) -> bool:
        """Hide the smallest number still shown, a zero only as the last choice."""
        shown = [v for v in group if v.pk not in hidden]
        if not shown:
            return False
        hidden.add(min(shown, key=lambda v: (v.value == 0, v.value)).pk)
        return True

    changed = bool(hidden)
    while changed:
        changed = False
        for (period, _), group in breakdowns.items():
            gone = [v.value for v in group if v.pk in hidden]
            total = totals.get(period)
            if gone:
                exposed = len(gone) < 2 or sum(gone) < limit
            else:
                exposed = total is not None and total.pk in hidden
            if exposed:
                changed |= hide_next(group)
        for yearly, quarterly in years.values():
            if not (yearly and quarterly):
                continue
            quarter_gone = any(v.pk in hidden for v in quarterly)
            year_gone = any(v.pk in hidden for v in yearly)
            if quarter_gone and not year_gone:
                changed |= hide_next(yearly)
            elif year_gone and not quarter_gone:
                changed |= hide_next(quarterly)
    return hidden

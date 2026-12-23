"""Query filters shared by the reports, checked before any data is read."""

from rest_framework.exceptions import ValidationError

from apps.planning.models import Framework

from .words import say

MAX_IDS = 500


def _int(raw, name, low=1, high=10**9):
    if not raw.isdecimal() or not low <= int(raw) <= high:
        raise ValidationError({name: [f"Enter a whole number from {low} to {high}."]})
    return int(raw)


def parse_filters(params, allowed) -> dict:
    """The filters in ``params`` that ``allowed`` names; anything else is refused."""
    out = {}
    unknown = sorted(set(params) - set(allowed) - {"fmt", "format", "columns", "title"})
    if unknown:
        raise ValidationError({unknown[0]: ["This report cannot be filtered by this."]})
    for name in allowed:
        raw = (params.get(name) or "").strip()
        if not raw:
            continue
        if name == "year":
            out[name] = _int(raw, name, 2000, 2100)
        elif name == "quarter":
            out[name] = _int(raw, name, 1, 4)
        elif name == "framework":
            if raw not in Framework.values:
                raise ValidationError({name: [f"Use one of: {', '.join(Framework.values)}."]})
            out[name] = raw
        elif name == "indicator":
            ids = [_int(p.strip(), name) for p in raw.split(",") if p.strip()]
            if len(ids) > MAX_IDS:
                raise ValidationError({name: [f"At most {MAX_IDS} indicators at a time."]})
            out[name] = ids
        else:  # ministry, sector, program, funding_source
            out[name] = _int(raw, name)
    if "quarter" in out and "year" not in out:
        raise ValidationError({"quarter": ["Choose the year as well."]})
    return out


def until(filters) -> str:
    """The last period of the data, e.g. 2026 Q2."""
    quarter = f" Q{filters['quarter']}" if "quarter" in filters else ""
    return f"{filters['year']}{quarter}"


def describe(filters, names: dict, year_is="until") -> str:
    """Human description of the filters, for report titles."""
    parts = []
    if "year" in filters and year_is == "in":
        parts.append(say("year {year}", year=filters["year"]))
    elif "year" in filters:
        parts.append(say("data up to {period}", period=until(filters)))
    for key, label in names.items():
        if key in filters:
            parts.append(f"{say(key.replace('_', ' '))}: {say(label)}")
    return "; ".join(parts) or say("all data")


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


def sentence(text: str) -> str:
    """First letter upper case, the rest as written (unlike str.capitalize)."""
    return text[:1].upper() + text[1:]

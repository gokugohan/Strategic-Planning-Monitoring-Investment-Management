"""Open data (TOR: open data formats). Anyone may read, without logging in,
the indicators national planning staff have published, and their values.

What is published: the indicator's definition, baseline and target, and its
recorded values, including breakdowns. Values of a reporting period that is
still open (not yet locked) are held back, so only checked figures go out.
Numbers of people in small groups are hidden (see small_groups.py). Nothing about
who entered a value, or how, is published.

Approved projects are listed after somebody published them (see
proposals/publication.py): code, title, public summary, ministry, municipality
and date of publication, nothing else."""

from collections import Counter, defaultdict

from django.db.models import Q
from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework.decorators import api_view, permission_classes
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from apps.datacollection.models import IndicatorValue, ReportingPeriod, ReviewStatus
from apps.indicators.constants import DISAGGREGATION_DIMENSIONS
from apps.indicators.disaggregation import category_choices
from apps.indicators.models import Frequency, Indicator, IndicatorStatus
from apps.indicators.progress import achievement, latest_total, period_label, target_for
from apps.indicators.units import counts_people
from apps.planning.models import Framework
from apps.proposals.publication import published_projects

from . import references
from .exporters import export_report
from .reports import ReportDef
from .small_groups import is_small, split, threshold

INDICATOR_COLUMNS = [
    ("code", "Code"),
    ("name", "Indicator"),
    ("description", "Description"),
    ("unit", "Unit"),
    ("frequency", "Frequency"),
    ("direction", "Direction"),
    ("ministry", "Responsible ministry"),
    ("sector", "Sector"),
    ("framework", "Framework"),
    ("goal", "Goal"),
    ("programme", "Programme"),
    ("baseline", "Baseline"),
    ("baseline_year", "Baseline year"),
    ("target", "Target"),
    ("target_year", "Target year"),
    ("yearly_targets", "Yearly targets"),
]
VALUE_COLUMNS = [
    ("indicator_code", "Indicator code"),
    ("year", "Year"),
    ("quarter", "Quarter"),
    ("dimension", "Dimension"),
    ("category", "Category"),
    ("category_label", "Category label"),
    ("value", "Value"),
    ("hidden", "Hidden (small group)"),
]


def published_indicators():
    return (
        Indicator.objects.filter(is_public=True, status=IndicatorStatus.ACTIVE)
        .select_related("ministry__sector", "goal", "program")
        .prefetch_related("targets")
        .order_by("code")
    )


def published_values(indicators):
    """Approved values of the published indicators, less those of open periods."""
    open_periods = Q()
    for year, quarter in ReportingPeriod.objects.filter(is_locked=False).values_list(
        "year", "quarter"
    ):
        open_periods |= Q(period_year=year, period_quarter=quarter)
    values = IndicatorValue.objects.filter(
        indicator__in=indicators, status=ReviewStatus.APPROVED
    ).select_related("indicator")
    if open_periods:
        values = values.exclude(open_periods)
    return values.order_by(
        "indicator__code", "period_year", "period_quarter", "dimension", "category"
    )


def _baseline(ind, limit):
    """The baseline, unless it is a small number of people itself."""
    small = counts_people(ind) and is_small(ind.baseline_value, limit)
    return None if small else ind.baseline_value


def _indicator_row(ind, limit):
    return {
        "code": ind.code,
        "name": ind.name,
        "description": ind.description,
        "unit": ind.unit,
        "frequency": ind.get_frequency_display(),
        "direction": ind.get_direction_display(),
        "ministry": ind.ministry.name,
        "sector": ind.ministry.sector.name if ind.ministry.sector_id else None,
        "framework": ind.goal.get_framework_display() if ind.goal_id else None,
        "goal": ind.goal.title if ind.goal_id else None,
        "programme": ind.program.title if ind.program_id else None,
        "baseline": _baseline(ind, limit),
        "baseline_year": ind.baseline_year,
        "target": ind.target_value,
        "target_year": ind.target_year,
        "yearly_targets": "; ".join(f"{t.year}: {t.value.normalize():f}" for t in ind.targets.all()),
    }


def _value_rows(values, limit):
    by_indicator = defaultdict(list)
    for v in values:
        by_indicator[v.indicator_id].append(v)
    hidden = {
        v.pk for own in by_indicator.values() for v in split(own[0].indicator, own, limit)[1]
    }
    labels = {}
    rows = []
    for v in (v for own in by_indicator.values() for v in own):
        if v.dimension and v.dimension not in labels:
            labels[v.dimension] = dict(category_choices(v.dimension) or [])
        rows.append(
            {
                "indicator_code": v.indicator.code,
                "year": v.period_year,
                "quarter": v.period_quarter,
                "dimension": v.dimension or "total",
                "category": v.category,
                "category_label": labels.get(v.dimension, {}).get(v.category, v.category),
                "value": None if v.pk in hidden else v.value,
                "hidden": "yes" if v.pk in hidden else "",
            }
        )
    return rows


def _fmt(request):
    fmt = request.query_params.get("fmt", "json").lower()
    if fmt not in ("csv", "json"):
        raise ValidationError({"fmt": "Use csv or json."})
    return fmt


INDICATORS = ReportDef(
    key="open-data-indicators",
    name="Open data: indicators",
    description="Published indicators with their definitions, baselines and targets.",
    columns=INDICATOR_COLUMNS,
    builder=lambda user, filters: [],
)
VALUES = ReportDef(
    key="open-data-values",
    name="Open data: indicator values",
    description="Values of published indicators for locked reporting periods, without small groups.",
    columns=VALUE_COLUMNS,
    builder=lambda user, filters: [],
)

PROJECTS = ReportDef(
    key="open-data-projects",
    name="Open data: projects",
    description="Approved investment projects that have been published.",
    columns=[
        ("code", "Code"),
        ("title", "Title"),
        ("summary", "Summary"),
        ("ministry", "Responsible ministry"),
        ("municipality", "Municipality"),
        ("published_on", "Published on"),
    ],
    builder=lambda user, filters: [],
)


@extend_schema(responses={200: dict})
@api_view(["GET"])
@permission_classes([AllowAny])
def catalogue(request):
    """What is published, and where to download it."""
    indicators = list(published_indicators())
    base = request.build_absolute_uri("/api/open-data/")
    return Response(
        {
            "title": "SPIMIS open data",
            "description": __doc__.split("\n\n")[1].replace("\n", " "),
            "generated": timezone.now().isoformat(timespec="seconds"),
            "indicator_count": len(indicators),
            "datasets": [
                {
                    "key": d.key,
                    "name": d.name,
                    "description": d.description,
                    "columns": [{"key": k, "label": label} for k, label in d.columns],
                    "downloads": {fmt: f"{base}{path}?fmt={fmt}" for fmt in ("csv", "json")},
                }
                for d, path in (
                    (INDICATORS, "indicators/"), (VALUES, "values/"), (PROJECTS, "projects/"),
                )
            ],
            "indicators": [{"code": i.code, "name": i.name, "unit": i.unit} for i in indicators],
        }
    )


@extend_schema(responses={200: bytes})
@api_view(["GET"])
@permission_classes([AllowAny])
def indicators(request):
    fmt = _fmt(request)
    limit = threshold()
    rows = [_indicator_row(i, limit) for i in published_indicators()]
    return export_report(INDICATORS, rows, fmt)


@extend_schema(responses={200: bytes})
@api_view(["GET"])
@permission_classes([AllowAny])
def values(request):
    """All published values; ``indicator=CODE`` narrows to one indicator."""
    fmt = _fmt(request)
    inds = published_indicators()
    code = request.query_params.get("indicator")
    if code:
        inds = inds.filter(code=code)
    return export_report(VALUES, _value_rows(published_values(inds), threshold()), fmt)


@extend_schema(responses={200: bytes})
@api_view(["GET"])
@permission_classes([AllowAny])
def projects(request):
    """The published projects. The fields are named one by one, so that nothing
    added to the project later becomes public by itself."""
    rows = [
        {
            "code": p.project.code,
            "title": p.project.title,
            "summary": p.summary,
            "ministry": p.project.ministry.name,
            "municipality": p.project.municipality.name if p.project.municipality else None,
            "published_on": timezone.localdate(p.published_at).isoformat(),
        }
        for p in published_projects()
    ]
    return export_report(PROJECTS, rows, _fmt(request))


# ---------------------------------------------------------------------------
# Public dashboard (TOR Deliverable 4: go-live of public dashboards)
# ---------------------------------------------------------------------------
STATUS_METHOD = (
    "Achievement is the share of the way from baseline to target reached by the "
    "latest published value; the target is that of the value's year, or the next one. "
    "It is compared with the share of time elapsed from the baseline year to the target "
    "year at that value's year: within 10 points of that pace or ahead is on track, within 25 points is at risk, further "
    "behind is off track. 100% or more is achieved."
)


def _number(value):
    return None if value is None else float(value)


def _totals(ind, values):
    """Total values (no breakdown) that match the indicator's frequency, oldest first."""
    rows = [v for v in values if not v.dimension]
    if ind.frequency == Frequency.ANNUAL:
        rows = [v for v in rows if v.period_quarter is None]
    return sorted(rows, key=lambda v: (v.period_year, v.period_quarter or 0))


def _pace(ind, year):
    """Percent of the time from the baseline to the target of ``year`` elapsed."""
    target_year = target_for(ind, year).year
    if not (ind.baseline_year and target_year and target_year > ind.baseline_year):
        return None
    share = (year - ind.baseline_year) / (target_year - ind.baseline_year) * 100
    return round(min(max(share, 0), 100), 1)


def _status(latest, achievement, expected):
    if latest is None:
        return "no_data"
    if achievement is None:
        return "no_target"
    if achievement >= 100:
        return "achieved"
    if expected is None or achievement >= expected - 10:
        return "on_track"
    if achievement >= expected - 25:
        return "at_risk"
    return "off_track"


def _public_row(ind, values, limit):
    """``values`` without the hidden ones, so nothing here can reveal them."""
    recorded = values
    values = split(ind, recorded, limit)[0]
    totals = _totals(ind, values)
    latest = latest_total(ind, values)
    baseline = _baseline(ind, limit)
    # With the target and the latest value it would give the baseline away.
    baseline_hidden = baseline is None and ind.baseline_value is not None
    reached = None if baseline_hidden else achievement(ind, latest)
    target = target_for(ind, latest and latest.period_year)
    expected = _pace(ind, latest.period_year) if latest else None
    row = _indicator_row(ind, limit)
    row.update(
        {
            "sector_id": ind.ministry.sector_id,
            "framework_code": ind.goal.framework if ind.goal_id else None,
            "baseline": _number(baseline),
            "target": _number(target.value),
            "target_year": target.year,
            "final_target": _number(ind.target_value),
            "final_target_year": ind.target_year,
            "latest": _number(latest.value) if latest else None,
            "latest_period": period_label(latest) if latest else None,
            "totals_hidden": len(totals) < len(_totals(ind, recorded)),
            "achievement": reached,
            "expected": expected,
            "status": _status(latest, reached, expected),
            "series": [
                {
                    "period": period_label(v),
                    "year": v.period_year,
                    "quarter": v.period_quarter,
                    "value": _number(v.value),
                }
                for v in totals
            ],
        }
    )
    return row


def _label(labels, category):
    """A category's name; free-text codes such as under_5 read as "under 5"."""
    return labels.get(category) or category.replace("_", " ")


def _grouped_values(inds):
    by_indicator = defaultdict(list)
    for v in published_values(inds):
        by_indicator[v.indicator_id].append(v)
    return by_indicator


@extend_schema(responses={200: dict})
@api_view(["GET"])
@permission_classes([AllowAny])
def dashboard(request):
    """Everything the public dashboard shows, in one small response."""
    inds = list(published_indicators())
    values = _grouped_values(inds)
    limit = threshold()
    rows = [_public_row(i, values[i.pk], limit) for i in inds]
    frameworks = Counter(r["framework_code"] for r in rows if r["framework_code"])
    sectors = {}
    for r in rows:
        if r["sector_id"]:
            sector = sectors.setdefault(
                r["sector_id"], {"id": r["sector_id"], "name": r["sector"], "count": 0}
            )
            sector["count"] += 1
    return Response(
        {
            "generated": timezone.now().isoformat(timespec="seconds"),
            "method": STATUS_METHOD,
            "small_group_threshold": limit,
            "frameworks": [
                {"code": c, "label": label, "count": frameworks[c]}
                for c, label in Framework.choices
                if frameworks[c]
            ],
            "sectors": sorted(sectors.values(), key=lambda s: s["name"]),
            "summary": {
                "indicators": len(rows),
                "with_data": sum(r["latest"] is not None for r in rows),
                "by_status": dict(Counter(r["status"] for r in rows)),
            },
            "indicators": rows,
            "references": references.by_id(indicator=[i.pk for i in inds]),
        }
    )


@extend_schema(operation_id="open_data_indicator", responses={200: dict})
@api_view(["GET"])
@permission_classes([AllowAny])
def indicator_detail(request, code):
    """One published indicator: definition, trend, and the latest breakdowns."""
    ind = published_indicators().filter(code=code).first()
    if ind is None:
        raise NotFound("No published indicator has this code.")
    values = _grouped_values([ind])[ind.pk]
    limit = threshold()
    hidden = {v.pk for v in split(ind, values, limit)[1]}
    dimension_labels = dict(DISAGGREGATION_DIMENSIONS)
    breakdowns = []
    for dimension in sorted({v.dimension for v in values if v.dimension}):
        rows = [v for v in values if v.dimension == dimension]
        last = max((v.period_year, v.period_quarter or 0) for v in rows)
        labels = dict(category_choices(dimension) or [])
        latest = [v for v in rows if (v.period_year, v.period_quarter or 0) == last]
        latest.sort(key=lambda v: _label(labels, v.category))
        breakdowns.append(
            {
                "dimension": dimension,
                "label": dimension_labels.get(dimension, dimension),
                "period": period_label(latest[0]),
                "rows": [
                    {
                        "category": _label(labels, v.category),
                        "value": None if v.pk in hidden else _number(v.value),
                    }
                    for v in latest
                ],
            }
        )
    row = _public_row(ind, values, limit)
    row.update(
        {
            "formula": ind.formula,
            "method": STATUS_METHOD,
            "breakdowns": breakdowns,
            "references": references.by_id(indicator=[ind.pk]),
            "small_group_threshold": limit,
        }
    )
    return Response(row)

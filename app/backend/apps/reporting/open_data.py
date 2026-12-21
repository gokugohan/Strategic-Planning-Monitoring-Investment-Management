"""Open data (TOR: open data formats). Anyone may read, without logging in,
the indicators national planning staff have published, and their values.

What is published: the indicator's definition, baseline and target, and its
recorded values, including breakdowns. Values of a reporting period that is
still open (not yet locked) are held back, so only checked figures go out.
Nothing about who entered a value, or how, is published."""

from django.db.models import Q
from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework.decorators import api_view, permission_classes
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from apps.datacollection.models import IndicatorValue, ReportingPeriod
from apps.indicators.disaggregation import category_choices
from apps.indicators.models import Indicator, IndicatorStatus

from .exporters import export_report
from .reports import ReportDef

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
]
VALUE_COLUMNS = [
    ("indicator_code", "Indicator code"),
    ("year", "Year"),
    ("quarter", "Quarter"),
    ("dimension", "Dimension"),
    ("category", "Category"),
    ("category_label", "Category label"),
    ("value", "Value"),
]


def published_indicators():
    return (
        Indicator.objects.filter(is_public=True, status=IndicatorStatus.ACTIVE)
        .select_related("ministry__sector", "goal", "program")
        .order_by("code")
    )


def published_values(indicators):
    """Values of the published indicators, less those of open periods."""
    open_periods = Q()
    for year, quarter in ReportingPeriod.objects.filter(is_locked=False).values_list(
        "year", "quarter"
    ):
        open_periods |= Q(period_year=year, period_quarter=quarter)
    values = IndicatorValue.objects.filter(indicator__in=indicators).select_related("indicator")
    if open_periods:
        values = values.exclude(open_periods)
    return values.order_by(
        "indicator__code", "period_year", "period_quarter", "dimension", "category"
    )


def _indicator_row(ind):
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
        "baseline": ind.baseline_value,
        "baseline_year": ind.baseline_year,
        "target": ind.target_value,
        "target_year": ind.target_year,
    }


def _value_rows(values):
    labels = {}
    rows = []
    for v in values:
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
                "value": v.value,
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
    description="Values of published indicators for locked reporting periods.",
    columns=VALUE_COLUMNS,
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
                for d, path in ((INDICATORS, "indicators/"), (VALUES, "values/"))
            ],
            "indicators": [{"code": i.code, "name": i.name, "unit": i.unit} for i in indicators],
        }
    )


@extend_schema(responses={200: bytes})
@api_view(["GET"])
@permission_classes([AllowAny])
def indicators(request):
    fmt = _fmt(request)
    rows = [_indicator_row(i) for i in published_indicators()]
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
    return export_report(VALUES, _value_rows(published_values(inds)), fmt)

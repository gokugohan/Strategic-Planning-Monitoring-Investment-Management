from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework.decorators import api_view, permission_classes
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.budget.models import FundingSource
from apps.common.models import AuditLog
from apps.common.signals import record_event
from apps.common.years import chosen_year, years_with_data
from apps.organization.models import Ministry, Sector
from apps.planning.models import Framework, Program
from apps.rbac.permissions import HasInternalAccess

from . import donor_report, references
from .builder import chosen_columns, datasets, narrowed
from .compare import compare_years, compared_sources, default_years, export_of
from .exporters import CODED, FORMATS, export_report, pdf_response, preview, xlsx_response
from .filters import describe, parse_filters
from .reports import REPORTS
from .sheets import indicator_sheets_pdf, programme_pdf
from .words import say, speak

# CSV and JSON hold the rows only, for other programs.
WITH_REFERENCES = ("xlsx", "pdf")

FILTER_LABELS = {
    "year": "Year: data up to this year (budget: this fiscal year)",
    "quarter": "Quarter: data up to this quarter",
    "ministry": "Ministry",
    "sector": "Sector",
    "framework": "Framework",
    "program": "Programme",
    "indicator": "Indicators",
}


def _record_export(request, name, fmt, filters):
    changes = {"format": fmt, "filters": filters} if filters else {"format": fmt}
    record_event(AuditLog.Action.EXPORT, "reporting.Report", name, changes, actor=request.user)


def _names(filters) -> dict:
    """Readable names of the chosen ministry, sector, programme, framework."""
    names = {}
    for key, model, attr in (
        ("ministry", Ministry, "name"),
        ("sector", Sector, "name"),
        ("program", Program, "title"),
        ("funding_source", FundingSource, "name"),
    ):
        if key in filters:
            obj = model.objects.filter(pk=filters[key]).first()
            names[key] = getattr(obj, attr) if obj else f"#{filters[key]}"
    if "framework" in filters:
        names["framework"] = Framework(filters["framework"]).label
    return names


@extend_schema(responses={200: dict})
@api_view(["GET"])
@permission_classes([IsAuthenticated, HasInternalAccess])
def report_list(request):
    """List available reports, their filters and the formats they export to."""
    speak(request.user.language)
    return Response(
        [
            {
                "key": r.key,
                "name": say(r.name),
                "description": say(r.description),
                "columns": [say(label) for _, label in r.columns],
                "fields": [{"key": key, "label": say(label)} for key, label in r.columns],
                "filters": list(r.filters),
                "required": list(r.required),
                "formats": r.formats,
            }
            for r in datasets().values()
        ]
    )


@extend_schema(
    parameters=[
        OpenApiParameter("fmt", str, description="csv | json | xlsx | pdf"),
        OpenApiParameter("columns", str, description="Columns to keep, separated by commas"),
        OpenApiParameter("title", str, description="Heading of the report"),
    ],
    responses={200: bytes},
)
@api_view(["GET"])
@permission_classes([IsAuthenticated, HasInternalAccess])
def report_export(request, key):
    """Export a report, scoped to the caller's ministry, in the requested format.
    Note: the query param is ``fmt`` (not ``format``) — DRF reserves ``format``
    for renderer negotiation."""
    if key == donor_report.KEY:
        return _donor_report(request)
    report = REPORTS.get(key)
    if not report:
        return Response({"detail": "Unknown report."}, status=404)
    fmt = request.query_params.get("fmt", "csv").lower()
    if fmt not in FORMATS:
        return Response(
            {"detail": f"Unsupported format '{fmt}'. Use one of: {', '.join(FORMATS)}."},
            status=400,
        )
    filters = parse_filters(request.query_params, report.filters)
    speak(request.user.language)
    report = narrowed(report, request.query_params)
    rows = report.builder(request.user, filters)
    _record_export(request, key, fmt, filters)
    sources = references.of_report(key, rows) if fmt in WITH_REFERENCES else []
    subtitle = describe(filters, _names(filters), report.year_is)
    return export_report(report, rows, fmt, request.user, subtitle, sources)


@extend_schema(
    parameters=[OpenApiParameter("columns", str, description="Columns to keep, separated by commas")],
    responses={200: dict},
)
@api_view(["GET"])
@permission_classes([IsAuthenticated, HasInternalAccess])
def report_preview(request, key):
    """The first rows of a report as an export would hold them, by section."""
    dataset = datasets().get(key)
    if not dataset:
        return Response({"detail": "Unknown report."}, status=404)
    params = request.query_params
    filters = parse_filters(params, dataset.filters)
    columns = chosen_columns(dataset, [c for c in params.get("columns", "").split(",") if c])
    speak(request.user.language)
    if key == donor_report.KEY:
        _, sections, _ = donor_report.sections_of(request.user, filters, columns)
        return Response([preview(*section) for section in sections])
    report = narrowed(REPORTS[key], params)
    rows = [
        [say(row.get(k)) if k in CODED else row.get(k) for k in report.column_keys]
        for row in report.builder(request.user, filters)
    ]
    return Response([preview(report.name, report.column_labels, rows)])


def _donor_report(request):
    dataset = datasets()[donor_report.KEY]
    params = request.query_params
    fmt = params.get("fmt", "pdf").lower()
    if fmt not in dataset.formats:
        raise ValidationError({"fmt": [f"Use one of: {', '.join(dataset.formats)}."]})
    filters = parse_filters(params, dataset.filters)
    sections = chosen_columns(dataset, [c for c in params.get("columns", "").split(",") if c])
    speak(request.user.language)
    content, filename = donor_report.donor_report(
        request.user, filters, sections, fmt, params.get("title", "").strip()[:120]
    )
    _record_export(request, dataset.key, fmt, filters)
    if fmt == "pdf":
        return pdf_response(content, filename)
    return xlsx_response(content, filename)


@extend_schema(responses={200: dict})
@api_view(["GET"])
@permission_classes([IsAuthenticated, HasInternalAccess])
def years(request):
    """The years for which the caller may see data, newest first."""
    return Response(years_with_data(request.user))


COMPARED = [
    OpenApiParameter("a", int, description="First year; default: the last but one with data"),
    OpenApiParameter("b", int, description="Second year; default: the last with data"),
    OpenApiParameter("ministry", int),
    OpenApiParameter("sector", int),
]


def _compared(request):
    """(comparison, filters) of the years and the scope asked for."""
    a, b = chosen_year(request, "a"), chosen_year(request, "b")
    if a is None or b is None:
        first, second = default_years(request.user)
        a, b = a or first, b or second
    if a == b:
        raise ValidationError({"b": ["Choose two different years."]})
    others = {k: v for k, v in request.query_params.items() if k not in ("a", "b")}
    filters = parse_filters(others, ("ministry", "sector"))
    return compare_years(request.user, filters, a, b), filters


@extend_schema(parameters=COMPARED, responses={200: dict})
@api_view(["GET"])
@permission_classes([IsAuthenticated, HasInternalAccess])
def comparison(request):
    """Results, budget and execution of two years side by side."""
    return Response(_compared(request)[0])


@extend_schema(
    parameters=[*COMPARED, OpenApiParameter("fmt", str, description="csv | json | xlsx | pdf")],
    responses={200: bytes},
)
@api_view(["GET"])
@permission_classes([IsAuthenticated, HasInternalAccess])
def comparison_export(request):
    fmt = request.query_params.get("fmt", "xlsx").lower()
    if fmt not in FORMATS:
        raise ValidationError({"fmt": [f"Use one of: {', '.join(FORMATS)}."]})
    compared, filters = _compared(request)
    speak(request.user.language)
    report, rows = export_of(compared)
    _record_export(request, report.key, fmt, {"years": compared["years"], **filters})
    sources = compared_sources(request.user, filters, compared) if fmt in WITH_REFERENCES else []
    return export_report(report, rows, fmt, request.user, describe(filters, _names(filters)), sources)


@extend_schema(responses={200: bytes})
@api_view(["GET"])
@permission_classes([IsAuthenticated, HasInternalAccess])
def indicator_sheets(request):
    """One PDF page per indicator, for the quarterly performance report. Filter
    by indicator (ids), ministry, sector, programme, framework, year, quarter."""
    filters = parse_filters(
        request.query_params,
        ("indicator", "ministry", "sector", "program", "framework", "year", "quarter"),
    )
    speak(request.user.language)
    content = indicator_sheets_pdf(request.user, filters, _names(filters))
    _record_export(request, "indicator-sheets", "pdf", filters)
    return pdf_response(*content)


@extend_schema(responses={200: bytes})
@api_view(["GET"])
@permission_classes([IsAuthenticated, HasInternalAccess])
def programme_report(request, pk):
    """A programme with its budget and every linked indicator's sheet."""
    filters = parse_filters(request.query_params, ("year", "quarter"))
    speak(request.user.language)
    content = programme_pdf(request.user, pk, filters)
    _record_export(request, f"programme-{pk}", "pdf", filters)
    return pdf_response(*content)

from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.common.models import AuditLog
from apps.common.signals import record_event
from apps.organization.models import Ministry, Sector
from apps.planning.models import Framework, Program
from apps.rbac.permissions import HasInternalAccess

from .exporters import FORMATS, export_report, pdf_response
from .filters import describe, parse_filters
from .reports import REPORTS
from .sheets import indicator_sheets_pdf, programme_pdf
from .words import say, speak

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
                "columns": [say(label) for label in r.column_labels],
                "filters": list(r.filters),
                "formats": FORMATS,
            }
            for r in REPORTS.values()
        ]
    )


@extend_schema(
    parameters=[OpenApiParameter("fmt", str, description="csv | json | xlsx | pdf")],
    responses={200: bytes},
)
@api_view(["GET"])
@permission_classes([IsAuthenticated, HasInternalAccess])
def report_export(request, key):
    """Export a report, scoped to the caller's ministry, in the requested format.
    Note: the query param is ``fmt`` (not ``format``) — DRF reserves ``format``
    for renderer negotiation."""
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
    rows = report.builder(request.user, filters)
    _record_export(request, key, fmt, filters)
    return export_report(report, rows, fmt, request.user, describe(filters, _names(filters)))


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

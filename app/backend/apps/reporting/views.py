from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.rbac.permissions import HasInternalAccess

from .exporters import FORMATS, export_report
from .reports import REPORTS


@extend_schema(responses={200: dict})
@api_view(["GET"])
@permission_classes([IsAuthenticated, HasInternalAccess])
def report_list(request):
    """List available reports and the formats they can be exported to."""
    return Response(
        [
            {
                "key": r.key,
                "name": r.name,
                "description": r.description,
                "columns": r.column_labels,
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
    rows = report.builder(request.user)
    return export_report(report, rows, fmt)

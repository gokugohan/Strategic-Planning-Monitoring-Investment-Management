from decimal import Decimal

from django.http import HttpResponse
from drf_spectacular.utils import extend_schema
from rest_framework.decorators import api_view, parser_classes, permission_classes
from rest_framework.exceptions import PermissionDenied
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.common.history import HistoryMixin, change_reason
from apps.indicators.models import Indicator
from apps.rbac.matrix import CREATE, DELETE, EDIT
from apps.rbac.permissions import (
    HasInternalAccess,
    ScopedModelViewSet,
    assert_can_write_ministry,
    scope_queryset_to_user,
)

from .collection import build_template_xlsx, parse_upload, to_int
from .models import IndicatorValue
from .periods import assert_period_open
from .serializers import IndicatorValueSerializer


class IndicatorValueViewSet(HistoryMixin, ScopedModelViewSet):
    ministry_scope_field = "indicator__ministry"
    matrix_resource = "indicator_value"
    queryset = IndicatorValue.objects.select_related("indicator", "indicator__ministry").all()
    serializer_class = IndicatorValueSerializer
    filterset_fields = ["indicator", "period_year", "period_quarter", "dimension"]
    ordering_fields = ["period_year", "period_quarter"]

    def perform_create(self, serializer):
        data = serializer.validated_data
        assert_period_open(
            self.request.user,
            CREATE,
            data["indicator"],
            data["period_year"],
            data.get("period_quarter"),
        )
        self.scoped_save(serializer, recorded_by=self.request.user)

    def perform_update(self, serializer):
        self._assert_open(EDIT, serializer.instance)
        serializer.instance._change_reason = change_reason(
            self.request, required=True, message="Say why this recorded value is being changed."
        )
        self.scoped_save(serializer)

    def _assert_open(self, action, value):
        assert_period_open(
            self.request.user, action, value.indicator, value.period_year, value.period_quarter
        )

    def perform_destroy(self, instance):
        self._assert_open(DELETE, instance)
        instance._change_reason = change_reason(
            self.request, required=True, message="Say why this recorded value is being deleted."
        )
        instance.delete()


def _progress_pct(indicator, actual):
    """Progress toward target, accounting for direction. Clamped to 0–100."""
    baseline = indicator.baseline_value
    target = indicator.target_value
    if actual is None or baseline is None or target is None:
        return None
    actual = Decimal(actual)
    if indicator.direction == "increase":
        denom = target - baseline
        numerator = actual - baseline
    elif indicator.direction == "decrease":
        denom = baseline - target
        numerator = baseline - actual
    else:
        return None
    if denom == 0:
        return None
    pct = float(numerator / denom * 100)
    return round(max(0.0, min(pct, 100.0)), 1)


@extend_schema(responses={200: dict})
@api_view(["GET"])
@permission_classes([IsAuthenticated, HasInternalAccess])
def me_progress(request):
    """Baseline vs target vs latest actual + progress per indicator (M&E),
    scoped to the caller's ministry."""
    indicators = scope_queryset_to_user(Indicator.objects.all(), request.user).prefetch_related(
        "values"
    )

    rows = []
    for ind in indicators:
        totals = sorted(
            (
                v
                for v in ind.values.all()
                # Quarterly rows on an annual indicator are data-entry errors
                # (now rejected); they must not count as the latest value.
                if v.dimension == ""
                and not (ind.frequency == "annual" and v.period_quarter is not None)
            ),
            key=lambda v: (v.period_year, v.period_quarter or 0),
        )
        latest = totals[-1] if totals else None
        latest_period = None
        if latest:
            latest_period = f"{latest.period_year}" + (
                f" Q{latest.period_quarter}" if latest.period_quarter else ""
            )
        rows.append(
            {
                "id": ind.id,
                "code": ind.code,
                "name": ind.name,
                "unit": ind.unit,
                "direction": ind.direction,
                "baseline_value": (
                    str(ind.baseline_value) if ind.baseline_value is not None else None
                ),
                "target_value": str(ind.target_value) if ind.target_value is not None else None,
                "latest_value": str(latest.value) if latest else None,
                "latest_period": latest_period,
                "progress_pct": _progress_pct(ind, latest.value if latest else None),
                "disaggregations": ind.disaggregations or [],
            }
        )
    rows.sort(key=lambda r: r["code"])
    return Response(rows)


# ---------------------------------------------------------------------------
# Offline data collection: sync, bulk import, template (Spec §8.6)
# ---------------------------------------------------------------------------
def _ingest(record_data, user, source, client_uuid=None):
    """Validate + create one IndicatorValue, enforcing ministry scope.
    Returns a per-record result dict."""
    serializer = IndicatorValueSerializer(data=record_data)
    if not serializer.is_valid():
        return {"status": "error", "errors": serializer.errors}
    indicator = serializer.validated_data["indicator"]
    try:
        assert_can_write_ministry(user, "indicator_value", CREATE, indicator.ministry_id)
        assert_period_open(
            user,
            CREATE,
            indicator,
            serializer.validated_data["period_year"],
            serializer.validated_data.get("period_quarter"),
        )
    except PermissionDenied as exc:
        return {"status": "error", "errors": {"indicator": [str(exc.detail)]}}
    obj = serializer.save(recorded_by=user, source=source, client_uuid=client_uuid)
    return {"status": "created", "id": obj.id}


_RECORD_FIELDS = ["indicator", "period_year", "period_quarter", "dimension", "category", "value"]


@extend_schema(request={"application/json": dict}, responses={200: dict})
@api_view(["POST"])
@permission_classes([IsAuthenticated, HasInternalAccess])
def sync(request):
    """Idempotent batch upsert for offline-collected values. Each record may carry
    a ``client_uuid``; re-syncing the same uuid is a no-op ('duplicate')."""
    records = request.data.get("records")
    if not isinstance(records, list):
        return Response({"detail": "'records' must be a list."}, status=400)

    results = []
    counts = {"created": 0, "duplicate": 0, "error": 0}
    for record in records:
        cuid = record.get("client_uuid")
        if cuid and IndicatorValue.objects.filter(client_uuid=cuid).exists():
            results.append({"client_uuid": cuid, "status": "duplicate"})
            counts["duplicate"] += 1
            continue
        # Drop None values so the serializer's defaults (dimension/category="",
        # period_quarter=None) apply instead of failing CharField null checks.
        data = {f: record.get(f) for f in _RECORD_FIELDS if record.get(f) is not None}
        result = _ingest(data, request.user, "sync", client_uuid=cuid or None)
        result["client_uuid"] = cuid
        counts[result["status"]] += 1
        results.append(result)
    return Response({"counts": counts, "results": results})


@extend_schema(request=None, responses={200: dict})
@api_view(["POST"])
@parser_classes([MultiPartParser, FormParser])
@permission_classes([IsAuthenticated, HasInternalAccess])
def import_values(request):
    """Bulk import indicator values from an uploaded .xlsx or .csv file."""
    upload = request.FILES.get("file")
    if not upload:
        return Response({"detail": "A 'file' is required."}, status=400)
    try:
        rows = parse_upload(upload)
    except Exception:
        return Response({"detail": "Could not parse the file."}, status=400)

    results = []
    counts = {"created": 0, "error": 0}
    for line, row in enumerate(rows, start=2):  # row 1 is the header
        code = str(row.get("indicator_code") or "").strip()
        indicator = Indicator.objects.filter(code=code).first()
        if not indicator:
            results.append(
                {
                    "row": line,
                    "status": "error",
                    "errors": {"indicator_code": [f"Unknown '{code}'."]},
                }
            )
            counts["error"] += 1
            continue
        data = {
            "indicator": indicator.id,
            "period_year": to_int(row.get("period_year")),
            "period_quarter": to_int(row.get("period_quarter")),
            "dimension": str(row.get("dimension") or "").strip(),
            "category": str(row.get("category") or "").strip(),
            "value": row.get("value"),
        }
        result = _ingest(data, request.user, "import")
        result["row"] = line
        counts[result["status"]] += 1
        results.append(result)
    return Response({"counts": counts, "results": results})


@extend_schema(responses={200: bytes})
@api_view(["GET"])
@permission_classes([IsAuthenticated, HasInternalAccess])
def import_template(request):
    """Download the .xlsx template for bulk indicator-value import."""
    response = HttpResponse(
        build_template_xlsx(),
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )
    response["Content-Disposition"] = 'attachment; filename="indicator_values_template.xlsx"'
    return response

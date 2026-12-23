import uuid

from django.conf import settings
from django.db import IntegrityError, transaction
from django.http import HttpResponse
from drf_spectacular.utils import extend_schema
from rest_framework.decorators import api_view, parser_classes, permission_classes
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.common.history import HistoryMixin, change_reason
from apps.common.uploads import check_upload
from apps.common.years import YEAR, chosen_year
from apps.indicators.models import Indicator
from apps.indicators.progress import period_label, standing
from apps.rbac.matrix import CREATE, DELETE, EDIT
from apps.rbac.permissions import (
    HasInternalAccess,
    ScopedModelViewSet,
    assert_can_write_ministry,
    scope_queryset_to_user,
)
from apps.rbac.scoping import in_region, readable_values

from .collection import TooManyRows, build_template_xlsx, parse_upload, to_int
from .cross_cutting import cross_cutting_dashboard
from .models import IndicatorValue, ReviewStatus
from .periods import assert_period_open
from .review import ValueReviewMixin
from .serializers import IndicatorValueSerializer


class IndicatorValueViewSet(ValueReviewMixin, HistoryMixin, ScopedModelViewSet):
    ministry_scope_field = "indicator__ministry"
    matrix_resource = "indicator_value"
    queryset = IndicatorValue.objects.select_related("indicator", "indicator__ministry").all()
    serializer_class = IndicatorValueSerializer
    filterset_fields = ["indicator", "period_year", "period_quarter", "dimension", "status"]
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
        self.scoped_save(serializer, submitted_by=self.request.user)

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


@extend_schema(parameters=[YEAR], responses={200: dict})
@api_view(["GET"])
@permission_classes([IsAuthenticated, HasInternalAccess])
def me_progress(request):
    """Baseline vs target vs latest actual + progress per indicator (M&E),
    scoped to the caller's ministry; with a year, as it stood at its end."""
    year = chosen_year(request)
    indicators = scope_queryset_to_user(Indicator.objects.all(), request.user).prefetch_related(
        "targets", readable_values(request.user)
    )

    rows = []
    for ind in indicators:
        values = ind.values.all()
        latest, target, reached = standing(ind, values, {"year": year})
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
                "target_value": str(target.value) if target.value is not None else None,
                "target_year": target.year,
                "latest_value": str(latest.value) if latest else None,
                "latest_period": period_label(latest) if latest else None,
                "older": bool(year and latest and latest.period_year < year),
                "progress_pct": reached,
                "disaggregations": ind.disaggregations or [],
                "in_review": sum(v.status == ReviewStatus.PENDING for v in values),
                "returned": sum(v.status == ReviewStatus.RETURNED for v in values),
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
        data = serializer.validated_data
        draft = IndicatorValue(dimension=data["dimension"], category=data["category"])
        if user.limited_region and not in_region(draft, user.limited_region):
            raise PermissionDenied("Your account can only change data of its own municipality.")
        assert_period_open(
            user,
            CREATE,
            indicator,
            serializer.validated_data["period_year"],
            serializer.validated_data.get("period_quarter"),
        )
    except PermissionDenied as exc:
        return {"status": "error", "errors": {"indicator": [str(exc.detail)]}}
    try:
        with transaction.atomic():
            obj = serializer.save(recorded_by=user, source=source, client_uuid=client_uuid)
    except IntegrityError:  # sent twice at the same moment
        if client_uuid and _already_received(client_uuid):
            return {"status": "duplicate"}
        return {
            "status": "error",
            "errors": {"non_field_errors": ["A value already exists for this period."]},
        }
    return {"status": "created", "id": obj.id}


def _already_received(client_uuid) -> bool:
    return IndicatorValue.all_objects.filter(client_uuid=client_uuid).exists()


def _uuid(raw):
    try:
        return uuid.UUID(str(raw))
    except ValueError:
        return None


_RECORD_FIELDS = ["indicator", "period_year", "period_quarter", "dimension", "category", "value"]


@extend_schema(request={"application/json": dict}, responses={200: dict})
@api_view(["POST"])
@permission_classes([IsAuthenticated, HasInternalAccess])
def sync(request):
    """Idempotent batch upsert for offline-collected values. Each record may carry
    a ``client_uuid``; re-syncing the same uuid is a no-op ('duplicate')."""
    data = request.data
    records = data.get("records") if isinstance(data, dict) else None
    if not isinstance(records, list) or not all(isinstance(r, dict) for r in records):
        return Response({"detail": "'records' must be a list of records."}, status=400)
    if len(records) > settings.SYNC_MAX_RECORDS:
        return Response(
            {"detail": f"Send at most {settings.SYNC_MAX_RECORDS} records at a time."}, status=400
        )

    results = []
    counts = {"created": 0, "duplicate": 0, "error": 0}
    for record in records:
        cuid = record.get("client_uuid")
        if cuid and _uuid(cuid) is None:
            errors = {"client_uuid": ["Not a valid identifier."]}
            results.append({"client_uuid": cuid, "status": "error", "errors": errors})
            counts["error"] += 1
            continue
        if cuid and _already_received(cuid):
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
        check_upload(upload, {"xlsx", "csv"}, settings.IMPORT_MAX_UPLOAD_MB)
    except ValidationError as exc:
        return Response({"detail": exc.detail[0]}, status=400)
    try:
        rows = parse_upload(upload)
    except TooManyRows:
        return Response(
            {"detail": f"The file has more than {settings.IMPORT_MAX_ROWS} rows. Split it."},
            status=400,
        )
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


@extend_schema(responses={200: dict})
@api_view(["GET"])
@permission_classes([IsAuthenticated, HasInternalAccess])
def dashboard_cross_cutting(request):
    """Cross-cutting dashboard: indicators by sex, disability and municipality."""
    return Response(cross_cutting_dashboard(request.user))

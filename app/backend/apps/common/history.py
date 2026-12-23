"""Per-record change history and change reasons, built on the audit log (§14)."""

from drf_spectacular.utils import extend_schema
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response

from apps.rbac.scoping import is_hidden_from_donor

from .models import AuditLog
from .serializers import HistoryEntrySerializer

REASON_MAX_LENGTH = 500


def history_for(obj):
    return (
        AuditLog.objects.filter(entity=obj._meta.label, entity_id=str(obj.pk))
        .select_related("actor")
        .order_by("-created_at", "-id")
    )


class HistoryMixin:
    """Adds GET <detail>/history/: the record's audit entries, newest first.

    Uses get_object(), so it is visible exactly to those who can read the record.
    """

    @extend_schema(responses=HistoryEntrySerializer(many=True))
    @action(detail=True, methods=["get"])
    def history(self, request, pk=None):
        record = self.get_object()
        if is_hidden_from_donor(request.user, record):
            raise PermissionDenied("Your role does not allow this action.")
        return Response(HistoryEntrySerializer(history_for(record), many=True).data)


def change_reason(request, *, required: bool, message: str = "") -> str:
    """The reason for a change, from the request body or ?reason= (for DELETE)."""
    raw = ""
    data = getattr(request, "data", None)
    if hasattr(data, "get"):
        raw = data.get("reason") or ""
    if not raw:
        raw = request.query_params.get("reason", "")
    reason = str(raw).strip()
    if required and not reason:
        raise ValidationError({"reason": [message or "A reason for this change is required."]})
    if len(reason) > REASON_MAX_LENGTH:
        raise ValidationError(
            {"reason": [f"Keep the reason under {REASON_MAX_LENGTH} characters."]}
        )
    return reason

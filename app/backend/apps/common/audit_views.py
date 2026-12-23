"""Reading, searching and exporting the audit log."""

import csv
import json

from django.http import StreamingHttpResponse
from django.utils import timezone
from django_filters import rest_framework as df
from drf_spectacular.utils import extend_schema
from rest_framework import filters
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.viewsets import ReadOnlyModelViewSet

from .models import AuditLog
from .serializers import AuditLogSerializer
from .signals import record_event

FULL_ACCESS_ROLES = {"system_admin", "auditor"}


class AuditLogFilter(df.FilterSet):
    entity = df.CharFilter(lookup_expr="icontains")
    date_from = df.DateFilter(field_name="created_at", lookup_expr="date__gte")
    date_to = df.DateFilter(field_name="created_at", lookup_expr="date__lte")

    class Meta:
        model = AuditLog
        fields = ["entity", "entity_id", "action", "actor"]


class _Echo:
    """A file whose write() returns the text, for streaming csv.writer rows."""

    def write(self, value):
        return value


class AuditLogViewSet(ReadOnlyModelViewSet):
    """The audit log. Administrators and auditors see all of it; everyone else
    only their own entries."""

    queryset = AuditLog.objects.select_related("actor")
    serializer_class = AuditLogSerializer
    permission_classes = [IsAuthenticated]
    filter_backends = [df.DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_class = AuditLogFilter
    search_fields = [
        "entity", "entity_id", "actor_email", "actor__full_name", "ip_address", "reason",
    ]
    ordering_fields = ["created_at", "action", "entity"]
    ordering = ["-created_at", "-id"]

    def get_queryset(self):
        user = self.request.user
        qs = super().get_queryset()
        if user.is_superuser or FULL_ACCESS_ROLES & user.role_codes:
            return qs
        return qs.filter(actor=user)

    @extend_schema(responses={(200, "text/csv"): bytes})
    @action(detail=False, methods=["get"])
    def export(self, request):
        """The entries that match the filters, as CSV. The export is itself logged."""
        from apps.reporting.exporters import _sanitize_csv_cell as safe

        entries = self.filter_queryset(self.get_queryset())
        chosen = {k: v for k, v in request.query_params.items() if v and k != "page_size"}
        record_event(
            AuditLog.Action.EXPORT, AuditLog._meta.label, "", {"filters": chosen}, actor=request.user
        )
        writer = csv.writer(_Echo())

        def lines():
            yield "\ufeff"  # so that Excel reads the accents
            yield writer.writerow(
                ["id", "time", "person", "email", "action", "record", "record_id",
                 "changes", "reason", "ip_address", "user_agent"]
            )
            for e in entries.iterator(chunk_size=1000):
                yield writer.writerow([
                    e.pk,
                    timezone.localtime(e.created_at).isoformat(timespec="seconds"),
                    safe(e.actor.full_name if e.actor else ""),
                    safe(e.actor_email),
                    e.action,
                    safe(e.entity),
                    e.entity_id,
                    safe(_compact(e.changes)),
                    safe(e.reason),
                    e.ip_address or "",
                    safe(e.user_agent),
                ])

        response = StreamingHttpResponse(lines(), content_type="text/csv; charset=utf-8")
        name = f"audit-log-{timezone.localdate().isoformat()}.csv"
        response["Content-Disposition"] = f'attachment; filename="{name}"'
        return response


def _compact(changes) -> str:
    return json.dumps(changes, ensure_ascii=False) if changes else ""

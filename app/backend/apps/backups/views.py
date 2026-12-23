import shutil
from datetime import timedelta

from django.conf import settings
from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework import serializers
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.rbac.permissions import IsSystemAdmin

from .models import Backup
from .service import root


class BackupSerializer(serializers.ModelSerializer):
    requested_by_name = serializers.SerializerMethodField()

    class Meta:
        model = Backup
        fields = [
            "id", "name", "trigger", "status", "requested_by_name", "started_at", "finished_at",
            "database_bytes", "document_count", "documents_bytes", "documents_copied", "error",
            "verified_at", "verify_ok", "verify_detail",
        ]

    def get_requested_by_name(self, obj):
        user = obj.requested_by
        return (user.full_name or user.email) if user else ""


def health():
    """Is there a recent backup that passed verification?"""
    last = (
        Backup.objects.filter(status=Backup.Status.SUCCEEDED, verify_ok=True).order_by("-started_at").first()
    )
    max_age = timedelta(hours=settings.BACKUP_MAX_AGE_HOURS)
    try:
        usage = shutil.disk_usage(root())
        disk = {"free_bytes": usage.free, "total_bytes": usage.total}
    except OSError:
        disk = None
    return {
        "ok": bool(last and timezone.now() - last.started_at <= max_age),
        "last_good_at": last.started_at if last else None,
        "max_age_hours": settings.BACKUP_MAX_AGE_HOURS,
        "running": Backup.objects.filter(status=Backup.Status.RUNNING).exists(),
        "disk": disk,
    }


@extend_schema(responses={200: dict})
@api_view(["GET"])
@permission_classes([IsAuthenticated, IsSystemAdmin])
def backup_list(request):
    """GET /api/admin/backups/ — recent runs, health and the policy in force."""
    runs = Backup.objects.select_related("requested_by")[:60]
    return Response({
        "health": health(),
        "policy": {
            "schedule": f"Daily at {settings.BACKUP_HOUR:02d}:{settings.BACKUP_MINUTE:02d} ({settings.TIME_ZONE})",
            "keep_daily": settings.BACKUP_KEEP_DAILY,
            "keep_weekly": settings.BACKUP_KEEP_WEEKLY,
            "keep_monthly": settings.BACKUP_KEEP_MONTHLY,
            "location": str(root()),
        },
        "results": BackupSerializer(runs, many=True).data,
    })


@extend_schema(request=None, responses={200: dict})
@api_view(["POST"])
@permission_classes([IsAuthenticated, IsSystemAdmin])
def backup_run(request):
    """POST /api/admin/backups/run/ — take a backup now (runs in the background)."""
    from .service import BackupError, start_run
    from .tasks import manual_backup

    try:
        backup = start_run(Backup.Trigger.MANUAL, request.user)
    except BackupError as exc:
        return Response({"detail": str(exc)}, status=409)
    try:
        manual_backup.delay(backup.pk)
    except Exception:  # broker unreachable
        backup.status, backup.error, backup.finished_at = (
            Backup.Status.FAILED, "Could not reach the task queue.", timezone.now()
        )
        backup.save()
        return Response({"detail": "The background worker could not be reached."}, status=503)
    return Response({"detail": "Backup started.", "id": backup.pk}, status=202)


@extend_schema(request=None, responses={200: dict})
@api_view(["POST"])
@permission_classes([IsAuthenticated, IsSystemAdmin])
def backup_verify(request, pk):
    """POST /api/admin/backups/<id>/verify/ — check a backup again."""
    from .tasks import verify_backup

    backup = Backup.objects.filter(pk=pk, status=Backup.Status.SUCCEEDED).first()
    if backup is None:
        return Response({"detail": "Only completed backups can be verified."}, status=404)
    verify_backup.delay(backup.pk)
    return Response({"detail": "Verification started."}, status=202)

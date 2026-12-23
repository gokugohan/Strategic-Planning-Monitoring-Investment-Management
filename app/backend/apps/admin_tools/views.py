from io import StringIO

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.backups.views import health as backup_health
from apps.budget.models import BudgetAllocation, BudgetCeiling
from apps.common import health
from apps.datacollection.models import IndicatorValue
from apps.indicators.models import Indicator
from apps.planning.management.commands.seed_demo import DEMO_DISABLED_MESSAGE, demo_seeding_allowed
from apps.planning.models import Objective, Outcome, Program, StrategicGoal
from apps.proposals.models import ProjectProposal
from apps.rbac.permissions import IsSystemAdmin

User = get_user_model()


def _get_seed_status():
    """Return current seeded data counts."""
    return {
        "is_seeded": StrategicGoal.objects.exists(),
        "demo_tools_enabled": demo_seeding_allowed(),
        "counts": {
            "users": User.objects.count(),
            "strategic_goals": StrategicGoal.objects.count(),
            "outcomes": Outcome.objects.count(),
            "objectives": Objective.objects.count(),
            "programs": Program.objects.count(),
            "proposals": ProjectProposal.objects.count(),
            "indicators": Indicator.objects.count(),
            "indicator_values": IndicatorValue.objects.count(),
            "budget_ceilings": BudgetCeiling.objects.count(),
            "budget_allocations": BudgetAllocation.objects.count(),
        },
    }


@extend_schema(responses={200: dict})
@api_view(["GET"])
@permission_classes([IsAuthenticated, IsSystemAdmin])
def system_health(request):
    """GET /api/admin/health/ — the state of every part the system depends on."""
    results = health.run(health.ALL)
    backups = backup_health()
    results["backups"] = {"ok": backups["ok"], "detail": ""}
    return Response({
        "ok": all(r["ok"] for r in results.values()),
        "checked_at": timezone.now(),
        "checks": results,
        "last_good_backup": backups["last_good_at"],
    })


@extend_schema(responses={200: dict})
@api_view(["GET"])
@permission_classes([IsAuthenticated, IsSystemAdmin])
def seed_status(request):
    """GET /api/admin/seed-demo/ — return current seeded data status."""
    return Response(_get_seed_status())


@extend_schema(request=None, responses={200: dict})
@api_view(["POST"])
@permission_classes([IsAuthenticated, IsSystemAdmin])
def seed_demo(request):
    """POST /api/admin/seed-demo/ — trigger full demo data seeding.

    Body (optional):
        { "force": true }   — re-seed even if data exists
    """
    if not demo_seeding_allowed():
        return Response({"success": False, "error": DEMO_DISABLED_MESSAGE}, status=403)
    force = request.data.get("force", False)

    stdout = StringIO()
    stderr = StringIO()
    try:
        kwargs = {"force": bool(force), "purge": False, "stdout": stdout, "stderr": stderr}
        call_command("seed_full_demo", **kwargs)
    except Exception as exc:
        return Response(
            {"success": False, "error": str(exc), "output": stdout.getvalue()},
            status=500,
        )

    err = stderr.getvalue()
    if err and "already seeded" in err.lower():
        return Response(
            {
                "success": False,
                "error": "Data already seeded. Pass force=true to override.",
                "status": _get_seed_status(),
            },
            status=409,
        )

    return Response(
        {
            "success": True,
            "output": stdout.getvalue(),
            "status": _get_seed_status(),
        }
    )


@extend_schema(request=None, responses={200: dict})
@api_view(["POST"])
@permission_classes([IsAuthenticated, IsSystemAdmin])
def purge_demo(request):
    """POST /api/admin/seed-demo/purge/ — delete all demo data (users preserved)."""
    if not demo_seeding_allowed():
        return Response({"success": False, "error": DEMO_DISABLED_MESSAGE}, status=403)
    stdout = StringIO()
    stderr = StringIO()
    try:
        call_command("seed_full_demo", purge=True, force=False, stdout=stdout, stderr=stderr)
    except Exception as exc:
        return Response(
            {"success": False, "error": str(exc), "output": stdout.getvalue()},
            status=500,
        )

    return Response(
        {
            "success": True,
            "output": stdout.getvalue(),
            "status": _get_seed_status(),
        }
    )

from collections import Counter
from decimal import Decimal

from django.contrib.contenttypes.models import ContentType
from django.db import connection
from django.db.models import Count, Sum
from drf_spectacular.utils import extend_schema
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from apps.budget.models import BudgetAllocation, Expenditure
from apps.datacollection.models import IndicatorValue
from apps.indicators.models import Indicator
from apps.planning.models import Framework, StrategicGoal
from apps.proposals.models import ProjectProposal
from apps.rbac.permissions import scope_queryset_to_user
from apps.reporting.reports import REPORTS
from apps.workflow.models import WorkflowInstance

REVIEW_STATES = {"submitted", "technical_review", "financial_review"}


@extend_schema(responses={200: dict}, auth=[])
@api_view(["GET"])
@permission_classes([AllowAny])
def health(request):
    """Liveness + DB connectivity probe."""
    db_ok = True
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            cursor.fetchone()
    except Exception:
        db_ok = False
    return Response({"status": "ok", "database": db_ok})


@extend_schema(responses={200: dict})
@api_view(["GET"])
def dashboard_summary(request):
    """Cross-module dashboard metrics, scoped to the caller's ministry."""
    user = request.user

    goals = scope_queryset_to_user(StrategicGoal.objects.all(), user)
    indicators = scope_queryset_to_user(Indicator.objects.all(), user)
    proposals = scope_queryset_to_user(ProjectProposal.objects.all(), user)
    allocations = scope_queryset_to_user(BudgetAllocation.objects.all(), user)

    counts = {
        "strategic_goals": goals.count(),
        "indicators": indicators.count(),
        "proposals": proposals.count(),
        "allocations": allocations.count(),
    }

    framework_labels = dict(Framework.choices)
    goals_by_framework = [
        {
            "framework": row["framework"],
            "label": framework_labels.get(row["framework"], row["framework"]),
            "count": row["count"],
        }
        for row in goals.values("framework").annotate(count=Count("id")).order_by("framework")
    ]

    ct = ContentType.objects.get_for_model(ProjectProposal)
    instances = WorkflowInstance.objects.filter(
        content_type=ct, object_id__in=proposals.values("id")
    ).select_related("current_state")
    counter: Counter = Counter()
    labels: dict[str, str] = {}
    state_by_obj = {}
    for inst in instances:
        state = inst.current_state
        state_by_obj[inst.object_id] = state
        counter[state.code] += 1
        labels[state.code] = state.name
    proposals_by_state = [
        {"state": code, "label": labels[code], "count": n} for code, n in counter.most_common()
    ]

    allocated = allocations.aggregate(s=Sum("amount"))["s"] or Decimal("0")
    spent = Expenditure.objects.filter(allocation__in=allocations).aggregate(s=Sum("amount"))[
        "s"
    ] or Decimal("0")
    budget = {
        "allocated": str(allocated),
        "spent": str(spent),
        "execution_rate": round(float(spent / allocated * 100), 1) if allocated else None,
    }

    # ---- Lifecycle flow + "needs action" cues ----
    review_pending = sum(1 for s in state_by_obj.values() if s.code in REVIEW_STATES)
    approved_ids = [oid for oid, s in state_by_obj.items() if s.is_approved]
    funded_ids = set(
        BudgetAllocation.objects.filter(proposal_id__in=approved_ids).values_list(
            "proposal_id", flat=True
        )
    )
    unfunded = len([i for i in approved_ids if i not in funded_ids])
    revision_ids = [oid for oid, s in state_by_obj.items() if s.code == "revision_requested"]
    revision_mine = (
        proposals.filter(id__in=revision_ids, created_by=user).count() if revision_ids else 0
    )

    indicator_ids = list(indicators.values_list("id", flat=True))
    reported_ids = set(
        IndicatorValue.objects.filter(indicator_id__in=indicator_ids, dimension="").values_list(
            "indicator_id", flat=True
        )
    )
    missing_actuals = len([i for i in indicator_ids if i not in reported_ids])

    phases = {
        "planning": {"goals": counts["strategic_goals"], "indicators": counts["indicators"]},
        "approval": {"pending": review_pending},
        "allocation": {"allocations": counts["allocations"], "allocated": str(allocated)},
        "implementation": {"available": False},
        "monitoring": {
            "tracked": len(reported_ids),
            "total": len(indicator_ids),
            "execution_rate": budget["execution_rate"],
        },
        "evaluation": {"reports": len(REPORTS)},
    }

    candidate_actions = [
        {
            "key": "review",
            "label": "Proposals in review",
            "count": review_pending,
            "href": "/appraisal/proposals",
            "level": "info",
        },
        {
            "key": "unfunded",
            "label": "Approved proposals not yet funded",
            "count": unfunded,
            "href": "/budget",
            "level": "warning",
        },
        {
            "key": "missing_actuals",
            "label": "Indicators with no actuals recorded",
            "count": missing_actuals,
            "href": "/monitoring/progress",
            "level": "info",
        },
        {
            "key": "revision",
            "label": "Your proposals sent back for revision",
            "count": revision_mine,
            "href": "/appraisal/proposals",
            "level": "danger",
        },
    ]
    actions = [a for a in candidate_actions if a["count"] > 0]

    return Response(
        {
            "counts": counts,
            "goals_by_framework": goals_by_framework,
            "proposals_by_state": proposals_by_state,
            "budget": budget,
            "phases": phases,
            "actions": actions,
        }
    )


@extend_schema(responses={200: dict})
@api_view(["GET"])
def dashboard_sdp(request):
    """Aggregated dashboard data for the Strategic Development Plan 2011–2030."""
    user = request.user
    goals = scope_queryset_to_user(
        StrategicGoal.objects.filter(framework=Framework.SDP), user
    ).order_by("code")

    status_labels = {"draft": "Draft", "on_track": "On Track", "at_risk": "At Risk",
                     "delayed": "Delayed", "completed": "Completed", "cancelled": "Cancelled"}

    goal_data = []
    for g in goals:
        # Count proposals linked (through outcomes→objectives→programs→proposals)
        linked_indicators = list(Indicator.objects.filter(
            goal=g
        ).values_list("id", flat=True))
        indicator_count = len(linked_indicators)

        actuals_count = IndicatorValue.objects.filter(
            indicator_id__in=linked_indicators
        ).count()

        goal_data.append({
            "id": g.id,
            "code": g.code,
            "title": g.title,
            "status": g.status,
            "status_label": status_labels.get(g.status, g.status),
            "target_year": g.target_year,
            "indicator_count": indicator_count,
            "actuals_recorded": actuals_count,
            "ministry": g.ministry.name if g.ministry_id else None,
        })

    status_counts = {}
    for g in goal_data:
        status_counts[g["status_label"]] = status_counts.get(g["status_label"], 0) + 1

    status_chart = [{"status": k, "count": v} for k, v in status_counts.items()]

    return Response({
        "framework": "SDP 2011–2030",
        "total_goals": len(goal_data),
        "goals": goal_data,
        "status_summary": status_chart,
    })


@extend_schema(responses={200: dict})
@api_view(["GET"])
def dashboard_sdg(request):
    """Aggregated dashboard data for the Sustainable Development Goals."""
    user = request.user
    goals = scope_queryset_to_user(
        StrategicGoal.objects.filter(framework=Framework.SDG), user
    ).order_by("code")

    SDG_ICONS = {
        "SDG-1": "🏚️", "SDG-2": "🌾", "SDG-3": "❤️", "SDG-4": "📚",
        "SDG-5": "⚧️", "SDG-6": "💧", "SDG-7": "⚡", "SDG-8": "💼",
        "SDG-9": "🏭", "SDG-10": "⚖️", "SDG-11": "🏙️", "SDG-12": "♻️",
        "SDG-13": "🌡️", "SDG-14": "🐟", "SDG-15": "🌲", "SDG-16": "🕊️",
        "SDG-17": "🤝",
    }
    SDG_COLORS = {
        "SDG-1": "#E5243B", "SDG-2": "#DDA63A", "SDG-3": "#4C9F38", "SDG-4": "#C5192D",
        "SDG-5": "#FF3A21", "SDG-6": "#26BDE2", "SDG-7": "#FCC30B", "SDG-8": "#A21942",
        "SDG-9": "#FD6925", "SDG-10": "#DD1367", "SDG-11": "#FD9D24", "SDG-12": "#BF8B2E",
        "SDG-13": "#3F7E44", "SDG-14": "#0A97D9", "SDG-15": "#56C02B", "SDG-16": "#00689D",
        "SDG-17": "#19486A",
    }

    goal_data = []
    for g in goals:
        linked_indicators = list(Indicator.objects.filter(
            goal=g
        ).values_list("id", flat=True))
        indicator_count = len(linked_indicators)
        actuals_count = IndicatorValue.objects.filter(
            indicator_id__in=linked_indicators
        ).count()

        goal_data.append({
            "id": g.id,
            "code": g.code,
            "title": g.title,
            "status": g.status,
            "indicator_count": indicator_count,
            "actuals_recorded": actuals_count,
            "icon": SDG_ICONS.get(g.code, "🎯"),
            "color": SDG_COLORS.get(g.code, "#6c757d"),
        })

    tracked = sum(1 for g in goal_data if g["actuals_recorded"] > 0)
    total = len(goal_data)

    return Response({
        "framework": "SDG 2030 Agenda",
        "total_goals": total,
        "goals_with_actuals": tracked,
        "coverage_pct": round(tracked / total * 100, 1) if total else 0,
        "goals": goal_data,
    })

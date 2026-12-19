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
            "href": "/dashboard/proposals",
            "level": "info",
        },
        {
            "key": "unfunded",
            "label": "Approved proposals not yet funded",
            "count": unfunded,
            "href": "/dashboard/budget",
            "level": "warning",
        },
        {
            "key": "missing_actuals",
            "label": "Indicators with no actuals recorded",
            "count": missing_actuals,
            "href": "/dashboard/me",
            "level": "info",
        },
        {
            "key": "revision",
            "label": "Your proposals sent back for revision",
            "count": revision_mine,
            "href": "/dashboard/proposals",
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

from rest_framework import filters
from rest_framework.decorators import action
from rest_framework.viewsets import ReadOnlyModelViewSet, ViewSet
from rest_framework.permissions import IsAuthenticated
from django.apps import apps
from apps.rbac.permissions import IsSystemAdmin
from .models import AuditLog, SoftDeleteModel
from .serializers import AuditLogSerializer

class AuditLogViewSet(ReadOnlyModelViewSet):
    """Read-only audit log viewer for system administrators and users (restricted)."""
    serializer_class = AuditLogSerializer
    permission_classes = [IsAuthenticated]
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ['entity', 'entity_id', 'actor__email', 'actor__full_name', 'ip_address']
    ordering_fields = ['created_at', 'action', 'entity']
    ordering = ['-created_at']

    def get_queryset(self):
        qs = AuditLog.objects.select_related('actor').all()
        
        user = self.request.user
        # System admins and auditors see the whole log; everyone else their own entries.
        sees_all = user.is_superuser or bool({"system_admin", "auditor"} & set(user.role_codes))
        if not sees_all:
            qs = qs.filter(actor=user)

        # Manual filters
        entity = self.request.query_params.get('entity')
        action_param = self.request.query_params.get('action')
        actor_id = self.request.query_params.get('actor')
        date_from = self.request.query_params.get('date_from')
        date_to = self.request.query_params.get('date_to')
        entity_id = self.request.query_params.get('entity_id')

        if entity:
            qs = qs.filter(entity__icontains=entity)
        if action_param:
            qs = qs.filter(action=action_param)
        if actor_id:
            qs = qs.filter(actor_id=actor_id)
        if date_from:
            qs = qs.filter(created_at__date__gte=date_from)
        if date_to:
            qs = qs.filter(created_at__date__lte=date_to)
        if entity_id:
            qs = qs.filter(entity_id=entity_id)
        return qs

class RecycleBinViewSet(ViewSet):
    """Lists all soft-deleted records and allows restore or hard-delete."""
    permission_classes = [IsSystemAdmin]

    RECOVERABLE_MODELS = [
        ('Ministry', 'organization.Ministry'),
        ('Sector', 'organization.Sector'),
        ('Municipality', 'organization.Municipality'),
        ('Funding Source', 'budget.FundingSource'),
        ('Strategic Goal', 'planning.StrategicGoal'),
        ('Outcome', 'planning.Outcome'),
        ('Objective', 'planning.Objective'),
        ('Program', 'planning.Program'),
        ('Project Proposal', 'proposals.ProjectProposal'),
        ('Budget Ceiling', 'budget.BudgetCeiling'),
        ('Budget Allocation', 'budget.BudgetAllocation'),
        ('Expenditure', 'budget.Expenditure'),
        ('Indicator', 'indicators.Indicator'),
        ('Indicator Value', 'datacollection.IndicatorValue'),
        ('Document', 'documents.Document'),
        ('Role', 'rbac.Role'),
    ]

    def _get_display_name(self, obj):
        for attr in ('name', 'title', 'code', 'email'):
            val = getattr(obj, attr, None)
            if val:
                return str(val)
        return f'#{obj.pk}'

    def list(self, request):
        results = []
        entity_filter = request.query_params.get('entity')

        for label, model_path in self.RECOVERABLE_MODELS:
            if entity_filter and label.lower() != entity_filter.lower():
                continue
            try:
                model = apps.get_model(model_path)
                qs = model.all_objects.filter(is_deleted=True).select_related('deleted_by').order_by('-deleted_at')
                for obj in qs:
                    results.append({
                        'id': obj.pk,
                        'entity_type': label,
                        'entity_model': model_path,
                        'display_name': self._get_display_name(obj),
                        'deleted_at': obj.deleted_at.isoformat() if obj.deleted_at else None,
                        'deleted_by': obj.deleted_by.get_full_name() if obj.deleted_by else None,
                        'deleted_by_email': obj.deleted_by.email if obj.deleted_by else None,
                    })
            except Exception:
                continue

        results.sort(key=lambda x: x['deleted_at'] or '', reverse=True)
        return Response({'count': len(results), 'results': results})

    @action(detail=False, methods=['post'], url_path='restore')
    def restore(self, request):
        model_path = request.data.get('entity_model')
        pk = request.data.get('id')
        if not model_path or not pk:
            return Response({'error': 'entity_model and id are required.'}, status=400)
        try:
            model = apps.get_model(model_path)
            obj = model.all_objects.get(pk=pk, is_deleted=True)
            obj.restore()
            return Response({'status': 'restored', 'display_name': self._get_display_name(obj)})
        except Exception as e:
            return Response({'error': str(e)}, status=400)

    @action(detail=False, methods=['post'], url_path='hard-delete')
    def hard_delete(self, request):
        if not request.user.is_superuser:
            return Response({'error': 'Only superusers can permanently delete records.'}, status=403)
        model_path = request.data.get('entity_model')
        pk = request.data.get('id')
        if not model_path or not pk:
            return Response({'error': 'entity_model and id are required.'}, status=400)
        try:
            model = apps.get_model(model_path)
            obj = model.all_objects.get(pk=pk, is_deleted=True)
            obj.hard_delete()
            return Response({'status': 'permanently_deleted'})
        except Exception as e:
            return Response({'error': str(e)}, status=400)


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

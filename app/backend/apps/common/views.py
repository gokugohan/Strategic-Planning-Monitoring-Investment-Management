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
from django.apps import apps
from apps.rbac.permissions import IsSystemAdmin
from .models import AuditLog, SoftDeleteModel
from .serializers import AuditLogSerializer

class AuditLogViewSet(ReadOnlyModelViewSet):
    """Read-only audit log viewer for system administrators."""
    serializer_class = AuditLogSerializer
    permission_classes = [IsSystemAdmin]
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ['entity', 'entity_id', 'actor__email', 'actor__first_name', 'ip_address']
    ordering_fields = ['created_at', 'action', 'entity']
    ordering = ['-created_at']

    def get_queryset(self):
        qs = AuditLog.objects.select_related('actor').all()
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

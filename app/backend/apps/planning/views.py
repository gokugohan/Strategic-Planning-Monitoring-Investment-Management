from datetime import date

from django.db.models import Count, Prefetch, Q
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework.decorators import action, api_view, permission_classes
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.common.history import HistoryMixin
from apps.indicators.models import Indicator, IndicatorStatus
from apps.indicators.progress import indicator_row, indicator_summary
from apps.rbac.matrix import CREATE, EDIT
from apps.rbac.permissions import (
    HasInternalAccess,
    ScopedModelViewSet,
    can_write_ministry,
    scope_queryset_to_user,
)
from apps.rbac.scoping import readable_values

from .access import goals_visible_to
from .models import (
    GoalMilestone,
    GoalProgressUpdate,
    MilestoneStatus,
    Objective,
    Outcome,
    Program,
    StrategicGoal,
)
from .programme_dashboard import default_year, programme_dashboard
from .sector_dashboard import sector_dashboard
from .serializers import (
    GoalMilestoneSerializer,
    GoalProgressUpdateSerializer,
    ObjectiveSerializer,
    OutcomeSerializer,
    ProgramSerializer,
    ResultsChainStrategicGoalSerializer,
    StrategicGoalSerializer,
)


def _chain_records(model, user):
    """Outcomes, objectives or programmes below a goal the user may read. A
    ministry sees the whole chain of a goal it shares, a partner its own part."""
    records = model.objects.select_related("ministry")
    if user.is_donor and not user.has_national_scope:
        return scope_queryset_to_user(records, user)
    return records


def _chain(user, first) -> list[Prefetch]:
    """Prefetches from ``first`` ("outcomes" or "objectives") down."""
    models = {"outcomes": Outcome, "objectives": Objective, "programs": Program}
    names = list(models)[list(models).index(first) :]
    return [
        Prefetch("__".join(names[: i + 1]), queryset=_chain_records(models[name], user))
        for i, name in enumerate(names)
    ]


class StrategicGoalViewSet(ScopedModelViewSet):
    matrix_resource = "planning"
    queryset = StrategicGoal.objects.select_related("ministry").all()
    serializer_class = StrategicGoalSerializer
    filterset_fields = ["framework", "status", "ministry", "target_year"]
    search_fields = ["title", "code", "description"]
    ordering_fields = ["created_at", "target_year", "title"]

    def get_queryset(self):
        # Supporting ministries read the goals they share (see access.py).
        qs = goals_visible_to(
            self.request.user,
            StrategicGoal.objects.select_related("ministry").prefetch_related(
                "supporting_ministries"
            ),
        )
        if self.action == "list":
            count = Count("outcomes", filter=Q(outcomes__is_deleted=False))
            # Counting drops the usual order, and pages need one.
            qs = qs.annotate(outcome_total=count).order_by(*StrategicGoal._meta.ordering, "pk")
        return qs

    def perform_create(self, serializer):
        self.scoped_save(serializer, created_by=self.request.user)

    @action(detail=False, methods=["get"])
    def results_chain(self, request):
        qs = self.filter_queryset(self.get_queryset())
        qs = qs.prefetch_related(
            *_chain(request.user, "outcomes")
        )
        serializer = ResultsChainStrategicGoalSerializer(qs, many=True)
        return Response(serializer.data)

    @action(detail=True, methods=["get"])
    def overview(self, request, pk=None):
        """The goal detail page: the goal, its results chain, linked indicators
        with achievement, and milestone and progress-update summaries."""
        goal = self.get_object()
        outcomes = _chain_records(Outcome, request.user).filter(goal=goal)
        outcomes = outcomes.prefetch_related(*_chain(request.user, "objectives"))
        internal = goals_visible_to(request.user, as_partner=False).filter(pk=goal.pk).exists()
        programme_ids = [
            p.pk for o in outcomes for ob in o.objectives.all() for p in ob.programs.all()
        ]
        indicators = (
            scope_queryset_to_user(
                Indicator.objects.filter(status=IndicatorStatus.ACTIVE), request.user
            )
            .filter(Q(goal=goal) | Q(program_id__in=programme_ids))
            .select_related("ministry")
            .prefetch_related("targets", readable_values(request.user))
            .order_by("code")
        )
        rows = [indicator_row(i) for i in indicators]
        today = date.today()
        milestones = list(goal.milestones.all()) if internal else []
        latest = (
            goal.progress_updates.select_related("recorded_by").first() if internal else None
        )
        return Response(
            {
                "goal": StrategicGoalSerializer(goal, context={"request": request}).data,
                # False for a partner who reads the goal through what it funds.
                "monitoring_visible": internal,
                "can_edit": can_write_ministry(request.user, "planning", EDIT, goal.ministry_id),
                "can_monitor": can_write_ministry(
                    request.user, "goal_monitoring", CREATE, goal.ministry_id
                ),
                "chain": [
                    {
                        "id": o.pk,
                        "code": o.code,
                        "title": o.title,
                        "status": o.get_status_display(),
                        "objectives": [
                            {
                                "id": ob.pk,
                                "title": ob.title,
                                "status": ob.get_status_display(),
                                "programmes": [
                                    {"id": p.pk, "title": p.title} for p in ob.programs.all()
                                ],
                            }
                            for ob in o.objectives.all()
                        ],
                    }
                    for o in outcomes
                ],
                "indicators": rows,
                "indicator_summary": indicator_summary(rows),
                "milestones": {
                    "total": len(milestones),
                    "completed": sum(m.status == MilestoneStatus.COMPLETED for m in milestones),
                    "overdue": sum(m.is_overdue(today) for m in milestones),
                    "next_due": next(
                        (
                            {"title": m.title, "due_date": m.due_date}
                            for m in milestones
                            if m.status in (MilestoneStatus.PLANNED, MilestoneStatus.IN_PROGRESS)
                        ),
                        None,
                    ),
                },
                "latest_update": GoalProgressUpdateSerializer(latest).data if latest else None,
            }
        )


class OutcomeViewSet(ScopedModelViewSet):
    matrix_resource = "planning"
    queryset = Outcome.objects.select_related("ministry", "goal").all()
    serializer_class = OutcomeSerializer
    filterset_fields = ["goal", "status", "ministry"]
    search_fields = ["title", "code", "description"]

    def perform_create(self, serializer):
        self.scoped_save(serializer, created_by=self.request.user)


class ObjectiveViewSet(ScopedModelViewSet):
    matrix_resource = "planning"
    queryset = Objective.objects.select_related("ministry", "outcome").all()
    serializer_class = ObjectiveSerializer
    filterset_fields = ["outcome", "status", "ministry"]
    search_fields = ["title", "description"]

    def perform_create(self, serializer):
        self.scoped_save(serializer, created_by=self.request.user)


class ProgramViewSet(ScopedModelViewSet):
    matrix_resource = "program"
    queryset = Program.objects.select_related("ministry", "objective").all()
    serializer_class = ProgramSerializer
    filterset_fields = ["objective", "status", "ministry"]
    search_fields = ["title", "description"]

    def perform_create(self, serializer):
        self.scoped_save(serializer, created_by=self.request.user)


@extend_schema(
    parameters=[OpenApiParameter("year", int, description="Fiscal year; default: latest budgeted")],
    responses={200: dict},
)
@api_view(["GET"])
@permission_classes([IsAuthenticated, HasInternalAccess])
def dashboard_programmes(request):
    """Government Programmes dashboard: results chain, budget and execution by sector."""
    raw = request.query_params.get("year")
    if not raw:
        year = default_year(request.user)
    elif raw.isdecimal() and 2000 <= int(raw) <= 2100:
        year = int(raw)
    else:
        raise ValidationError({"year": ["Enter a year between 2000 and 2100."]})
    return Response(programme_dashboard(request.user, year))


@extend_schema(responses={200: dict})
@api_view(["GET"])
@permission_classes([IsAuthenticated, HasInternalAccess])
def dashboard_sectors(request):
    """Sectoral dashboard: goals, targets and indicators per sector and framework."""
    return Response(sector_dashboard(request.user))


class _GoalChildViewSet(HistoryMixin, ScopedModelViewSet):
    """Milestones and progress updates: readable with the goal, written by the
    goal's lead ministry (or national staff)."""

    matrix_resource = "goal_monitoring"
    ministry_scope_field = "goal__ministry"
    filterset_fields = ["goal"]

    def get_queryset(self):
        goals = goals_visible_to(self.request.user, as_partner=False)
        return self.queryset.filter(goal__in=goals)


class GoalMilestoneViewSet(_GoalChildViewSet):
    queryset = GoalMilestone.objects.select_related("goal__ministry", "responsible").all()
    serializer_class = GoalMilestoneSerializer
    ordering_fields = ["due_date"]


class GoalProgressUpdateViewSet(_GoalChildViewSet):
    queryset = GoalProgressUpdate.objects.select_related("goal", "recorded_by").all()
    serializer_class = GoalProgressUpdateSerializer
    ordering_fields = ["report_date"]

    def perform_create(self, serializer):
        update = self.scoped_save(serializer, recorded_by=self.request.user)
        self._sync_goal_status(update.goal)

    def perform_update(self, serializer):
        update = self.scoped_save(serializer)
        self._sync_goal_status(update.goal)

    def perform_destroy(self, instance):
        goal = instance.goal
        super().perform_destroy(instance)
        self._sync_goal_status(goal)

    @staticmethod
    def _sync_goal_status(goal):
        """The goal's status is what its newest progress update says."""
        latest = goal.progress_updates.first()
        if latest and goal.status != latest.status:
            goal.status = latest.status
            goal.save(update_fields=["status", "updated_at"])

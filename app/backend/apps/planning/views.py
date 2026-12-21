from django.db.models import Count, Prefetch, Q
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework.decorators import action, api_view, permission_classes
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.rbac.permissions import HasInternalAccess, ScopedModelViewSet

from .models import Objective, Outcome, Program, StrategicGoal
from .programme_dashboard import default_year, programme_dashboard
from .sector_dashboard import sector_dashboard
from .serializers import (
    ObjectiveSerializer,
    OutcomeSerializer,
    ProgramSerializer,
    ResultsChainStrategicGoalSerializer,
    StrategicGoalSerializer,
)


class StrategicGoalViewSet(ScopedModelViewSet):
    matrix_resource = "planning"
    queryset = StrategicGoal.objects.select_related("ministry").all()
    serializer_class = StrategicGoalSerializer
    filterset_fields = ["framework", "status", "ministry", "target_year"]
    search_fields = ["title", "code", "description"]
    ordering_fields = ["created_at", "target_year", "title"]

    def get_queryset(self):
        qs = super().get_queryset()
        if self.action == "list":
            qs = qs.annotate(
                outcome_total=Count("outcomes", filter=Q(outcomes__is_deleted=False))
            )
        return qs

    def perform_create(self, serializer):
        self.scoped_save(serializer, created_by=self.request.user)

    @action(detail=False, methods=["get"])
    def results_chain(self, request):
        qs = self.filter_queryset(self.get_queryset())
        qs = qs.prefetch_related(
            Prefetch("outcomes", queryset=Outcome.objects.select_related("ministry")),
            Prefetch("outcomes__objectives", queryset=Objective.objects.select_related("ministry")),
            Prefetch(
                "outcomes__objectives__programs",
                queryset=Program.objects.select_related("ministry"),
            ),
        )
        serializer = ResultsChainStrategicGoalSerializer(qs, many=True)
        return Response(serializer.data)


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

from django.db.models import Count, Prefetch, Q
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.rbac.permissions import ScopedModelViewSet

from .models import Objective, Outcome, Program, StrategicGoal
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

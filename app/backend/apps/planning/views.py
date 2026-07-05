from rest_framework.decorators import action
from rest_framework.response import Response
from apps.rbac.permissions import ScopedModelViewSet

from .models import Objective, Outcome, Program, StrategicGoal
from .serializers import (
    ObjectiveSerializer,
    OutcomeSerializer,
    ProgramSerializer,
    ProgramSerializer,
    StrategicGoalSerializer,
    ResultsChainStrategicGoalSerializer,
)


class StrategicGoalViewSet(ScopedModelViewSet):
    queryset = StrategicGoal.objects.select_related("ministry").all()
    serializer_class = StrategicGoalSerializer
    filterset_fields = ["framework", "status", "ministry", "target_year"]
    search_fields = ["title", "code", "description"]
    ordering_fields = ["created_at", "target_year", "title"]

    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user, ministry=self.request.user.ministry)

    @action(detail=False, methods=["get"])
    def results_chain(self, request):
        qs = self.filter_queryset(self.get_queryset())
        qs = qs.prefetch_related(
            "outcomes",
            "outcomes__objectives",
            "outcomes__objectives__programs",
        )
        serializer = ResultsChainStrategicGoalSerializer(qs, many=True)
        return Response(serializer.data)


class OutcomeViewSet(ScopedModelViewSet):
    queryset = Outcome.objects.select_related("ministry", "goal").all()
    serializer_class = OutcomeSerializer
    filterset_fields = ["goal", "status", "ministry"]
    search_fields = ["title", "code", "description"]

    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user, ministry=self.request.user.ministry)


class ObjectiveViewSet(ScopedModelViewSet):
    queryset = Objective.objects.select_related("ministry", "outcome").all()
    serializer_class = ObjectiveSerializer
    filterset_fields = ["outcome", "status", "ministry"]
    search_fields = ["title", "description"]

    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user, ministry=self.request.user.ministry)


class ProgramViewSet(ScopedModelViewSet):
    queryset = Program.objects.select_related("ministry", "objective").all()
    serializer_class = ProgramSerializer
    filterset_fields = ["objective", "status", "ministry"]
    search_fields = ["title", "description"]

    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user, ministry=self.request.user.ministry)

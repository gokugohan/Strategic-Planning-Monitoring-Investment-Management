from rest_framework import viewsets

from .models import WorkflowDefinition
from .serializers import WorkflowDefinitionSerializer


class WorkflowDefinitionViewSet(viewsets.ReadOnlyModelViewSet):
    """Read-only view of configured workflows (states + transitions)."""

    queryset = WorkflowDefinition.objects.prefetch_related("states", "transitions").all()
    serializer_class = WorkflowDefinitionSerializer
    filterset_fields = ["entity_type", "is_active"]
    search_fields = ["code", "name"]

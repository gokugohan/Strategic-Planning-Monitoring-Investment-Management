from drf_spectacular.utils import extend_schema
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.common.history import HistoryMixin, change_reason
from apps.rbac.permissions import HasInternalAccess, ScopedModelViewSet

from .constants import DISAGGREGATION_DIMENSIONS
from .disaggregation import category_choices
from .models import Indicator
from .serializers import IndicatorSerializer


class IndicatorViewSet(HistoryMixin, ScopedModelViewSet):
    matrix_resource = "indicator"
    queryset = Indicator.objects.select_related("ministry", "goal", "program").all()
    serializer_class = IndicatorSerializer
    filterset_fields = ["status", "frequency", "direction", "ministry", "goal", "program"]
    search_fields = ["code", "name", "description"]
    ordering_fields = ["code", "name", "created_at"]

    def perform_create(self, serializer):
        self.scoped_save(serializer, created_by=self.request.user)

    def perform_update(self, serializer):
        # A reason is welcome but optional for definition edits.
        serializer.instance._change_reason = change_reason(self.request, required=False)
        self.scoped_save(serializer)


@extend_schema(responses={200: dict})
@api_view(["GET"])
@permission_classes([IsAuthenticated, HasInternalAccess])
def disaggregation_dimensions(request):
    """The disaggregation dimensions (Spec §8.4), each with its list of
    categories, or null where the category is free text."""

    def categories(dimension):
        choices = category_choices(dimension)
        return choices and [{"code": c, "label": label} for c, label in choices]

    return Response(
        [
            {"code": c, "label": label, "categories": categories(c)}
            for c, label in DISAGGREGATION_DIMENSIONS
        ]
    )

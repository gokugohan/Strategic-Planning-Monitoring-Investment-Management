from drf_spectacular.utils import extend_schema
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.common.history import HistoryMixin, change_reason
from apps.rbac.permissions import HasInternalAccess, ScopedModelViewSet
from apps.rbac.scoping import readable_values

from .constants import DISAGGREGATION_DIMENSIONS
from .disaggregation import category_choices
from .models import Indicator, IndicatorTarget
from .serializers import IndicatorSerializer, IndicatorTargetSerializer


class IndicatorViewSet(HistoryMixin, ScopedModelViewSet):
    matrix_resource = "indicator"
    queryset = Indicator.objects.select_related("ministry", "goal", "program").all()
    serializer_class = IndicatorSerializer
    filterset_fields = ["status", "frequency", "direction", "ministry", "goal", "program"]
    search_fields = ["code", "name", "description"]
    ordering_fields = ["code", "name", "unit", "ministry__name", "created_at"]

    def perform_create(self, serializer):
        self.scoped_save(serializer, created_by=self.request.user)

    def perform_update(self, serializer):
        # A reason is welcome but optional for definition edits.
        serializer.instance._change_reason = change_reason(self.request, required=False)
        self.scoped_save(serializer)


class IndicatorTargetViewSet(HistoryMixin, ScopedModelViewSet):
    """Yearly targets. A change starts a new version of the indicator's definition."""

    matrix_resource = "indicator"
    ministry_scope_field = "indicator__ministry"
    queryset = IndicatorTarget.objects.select_related("indicator__ministry")
    serializer_class = IndicatorTargetSerializer
    filterset_fields = ["indicator", "year"]
    ordering_fields = ["year"]

    def get_queryset(self):
        return (
            super()
            .get_queryset()
            .prefetch_related(
                "indicator__targets", readable_values(self.request.user, "indicator__values")
            )
        )

    def perform_create(self, serializer):
        self._new_version(self.scoped_save(serializer).indicator)

    def perform_update(self, serializer):
        self._new_version(self.scoped_save(serializer).indicator)

    def perform_destroy(self, instance):
        instance.delete()
        self._new_version(instance.indicator)

    @staticmethod
    def _new_version(indicator):
        Indicator.objects.select_for_update().get(pk=indicator.pk)
        indicator.refresh_from_db(fields=["version"])
        indicator.version += 1
        indicator.save(update_fields=["version", "updated_at"])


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

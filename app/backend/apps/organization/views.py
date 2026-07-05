from rest_framework import viewsets

from .models import Ministry, Municipality, Sector
from .serializers import MinistrySerializer, MunicipalitySerializer, SectorSerializer


class SectorViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Sector.objects.all()
    serializer_class = SectorSerializer
    search_fields = ["name", "code"]


class MinistryViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Ministry.objects.select_related("sector").all()
    serializer_class = MinistrySerializer
    filterset_fields = ["sector", "is_active"]
    search_fields = ["name", "code"]


class MunicipalityViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Municipality.objects.all()
    serializer_class = MunicipalitySerializer
    search_fields = ["name", "code"]

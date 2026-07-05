from rest_framework import serializers

from .models import Ministry, Municipality, Sector


class SectorSerializer(serializers.ModelSerializer):
    class Meta:
        model = Sector
        fields = ["id", "code", "name"]


class MinistrySerializer(serializers.ModelSerializer):
    sector_name = serializers.CharField(source="sector.name", default=None, read_only=True)

    class Meta:
        model = Ministry
        fields = ["id", "code", "name", "sector", "sector_name", "is_active"]


class MunicipalitySerializer(serializers.ModelSerializer):
    class Meta:
        model = Municipality
        fields = ["id", "code", "name"]

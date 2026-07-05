from rest_framework import serializers
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer

from .models import User


class UserSerializer(serializers.ModelSerializer):
    role_codes = serializers.SerializerMethodField()
    ministry_name = serializers.CharField(source="ministry.name", default=None, read_only=True)

    class Meta:
        model = User
        fields = [
            "id",
            "email",
            "full_name",
            "ministry",
            "ministry_name",
            "region",
            "role_codes",
            "has_national_scope",
            "is_staff",
            "is_superuser",
        ]
        read_only_fields = [
            "id",
            "email",
            "ministry",
            "ministry_name",
            "region",
            "role_codes",
            "has_national_scope",
            "is_staff",
            "is_superuser",
        ]

    def get_role_codes(self, obj):
        return sorted(obj.role_codes)


class ChangePasswordSerializer(serializers.Serializer):
    old_password = serializers.CharField(required=True)
    new_password = serializers.CharField(required=True)


class LoginSerializer(TokenObtainPairSerializer):
    """Adds the authenticated user's profile to the token response."""

    def validate(self, attrs):
        data = super().validate(attrs)
        data["user"] = UserSerializer(self.user).data
        return data

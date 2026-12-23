from django.conf import settings
from django.contrib.auth.password_validation import validate_password as django_validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers

from apps.accounts.models import User
from apps.rbac.models import Role


class RoleSerializer(serializers.ModelSerializer):
    class Meta:
        model = Role
        fields = ["id", "code", "name", "description", "national_scope"]


class AdminUserSerializer(serializers.ModelSerializer):
    """Full user management for system admins (create/edit, roles, password)."""

    role_codes = serializers.SerializerMethodField()
    ministry_name = serializers.CharField(source="ministry.name", default=None, read_only=True)
    roles = serializers.PrimaryKeyRelatedField(
        many=True, queryset=Role.objects.all(), required=False
    )
    password = serializers.CharField(write_only=True, required=False, allow_blank=True)

    class Meta:
        model = User
        fields = [
            "id",
            "email",
            "full_name",
            "ministry",
            "ministry_name",
            "region",
            "roles",
            "role_codes",
            "is_active",
            "is_staff",
            "is_superuser",
            "password",
            "created_at",
            "mfa_enabled",
        ]
        read_only_fields = ["role_codes", "ministry_name", "created_at", "mfa_enabled"]

    def get_role_codes(self, obj):
        return sorted(obj.role_codes)

    def validate_password(self, value):
        if value and not settings.LOCAL_LOGIN_ENABLED:
            raise serializers.ValidationError("Passwords are managed in Keycloak.")
        if value:
            try:
                django_validate_password(value, user=self.instance)
            except DjangoValidationError as exc:
                raise serializers.ValidationError(list(exc.messages)) from exc
        return value

    def create(self, validated_data):
        password = validated_data.pop("password", "")
        roles = validated_data.pop("roles", [])
        user = User(**validated_data)
        if password:
            user.set_password(password)
        else:
            user.set_unusable_password()
        user.save()
        user.roles.set(roles)
        return user

    def update(self, instance, validated_data):
        password = validated_data.pop("password", None)
        roles = validated_data.pop("roles", None)
        for field, value in validated_data.items():
            setattr(instance, field, value)
        if password:
            instance.set_password(password)
        instance.save()
        if roles is not None:
            instance.roles.set(roles)
        return instance


class SystemSettingsSerializer(serializers.ModelSerializer):
    class Meta:
        from .models import SystemSettings
        model = SystemSettings
        fields = [
            "id",
            "portal_name",
            "portal_short_name",
            "portal_tagline",
            "institution",
            "logo",
            "favicon",
            "support_email",
            "maintenance_mode",
        ]

from django.contrib.auth.password_validation import validate_password as django_validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from rest_framework import serializers
from rest_framework.exceptions import PermissionDenied

from apps.accounts.models import User
from apps.budget.models import FundingSource
from apps.common.uploads import check_upload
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
    region_name = serializers.CharField(source="region.name", default=None, read_only=True)
    funding_sources = serializers.PrimaryKeyRelatedField(
        many=True, queryset=FundingSource.objects.all(), required=False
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
            "region_name",
            "funding_sources",
            "roles",
            "role_codes",
            "is_active",
            "is_staff",
            "is_superuser",
            "password",
            "created_at",
            "mfa_enabled",
            "must_change_password",
        ]
        read_only_fields = ["role_codes", "ministry_name", "created_at", "mfa_enabled", "must_change_password"]

    def get_role_codes(self, obj) -> list[str]:
        return sorted(obj.role_codes)

    def validate_password(self, value):
        if value:
            try:
                django_validate_password(value, user=self.instance)
            except DjangoValidationError as exc:
                raise serializers.ValidationError(list(exc.messages)) from exc
        return value

    def validate(self, attrs):
        """Superuser rights come only from a superuser, and nobody can take
        away their own access (which could leave the system without administrators)."""
        me = self.context["request"].user
        user = self.instance
        if not me.is_superuser:
            if attrs.get("is_superuser", False) != bool(user and user.is_superuser) and (
                "is_superuser" in attrs
            ):
                raise PermissionDenied("Only a superuser can give or remove superuser rights.")
            if user and user.is_superuser:
                raise PermissionDenied("Only a superuser can change a superuser's account.")
        if user and user.pk == me.pk:
            if attrs.get("is_active") is False:
                raise serializers.ValidationError(
                    {"is_active": ["You cannot deactivate your own account."]}
                )
            keeps_role = "system_admin" in {r.code for r in attrs.get("roles", user.roles.all())}
            if not keeps_role and not attrs.get("is_superuser", user.is_superuser):
                raise serializers.ValidationError(
                    {"roles": ["You cannot remove your own administrator role."]}
                )
            if attrs.get("password"):
                raise serializers.ValidationError(
                    {"password": ["Change your own password on the account page."]}
                )
        return attrs

    @transaction.atomic
    def create(self, validated_data):
        password = validated_data.pop("password", "")
        roles = validated_data.pop("roles", [])
        sources = validated_data.pop("funding_sources", [])
        user = User(**validated_data)
        if password:
            user.set_password(password)
            user.must_change_password = True
        else:
            user.set_unusable_password()
        user.save()
        user.roles.set(roles)
        user.funding_sources.set(sources)
        return user

    @transaction.atomic
    def update(self, instance, validated_data):
        password = validated_data.pop("password", None)
        roles = validated_data.pop("roles", None)
        sources = validated_data.pop("funding_sources", None)
        for field, value in validated_data.items():
            setattr(instance, field, value)
        if password:
            instance.set_password(password)
            instance.must_change_password = True
        instance.save()
        if roles is not None:
            instance.roles.set(roles)
        if sources is not None:
            instance.funding_sources.set(sources)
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
            "review_indicator_data",
            "small_group_threshold",
        ]

    def to_representation(self, obj):
        """The images are in private storage, so browsers get them through the API."""
        data = super().to_representation(obj)
        for name in ("logo", "favicon"):
            if getattr(obj, name):
                path = f"/api/portal/settings/public/{name}/?v={obj.updated_at.timestamp():.0f}"
                request = self.context.get("request")
                data[name] = request.build_absolute_uri(path) if request else path
        return data

    def validate_logo(self, value):
        return check_upload(value, {"png", "jpg", "jpeg"}, 2) if value else value

    validate_favicon = validate_logo

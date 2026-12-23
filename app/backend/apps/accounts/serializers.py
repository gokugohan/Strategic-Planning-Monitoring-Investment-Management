from rest_framework import exceptions, serializers
from rest_framework_simplejwt.serializers import TokenObtainSerializer
from rest_framework_simplejwt.tokens import RefreshToken

from apps.rbac.matrix import permissions_for

from . import lockout
from .mfa import mfa_required_for
from .models import User


class UserSerializer(serializers.ModelSerializer):
    role_codes = serializers.SerializerMethodField()
    mfa_required = serializers.SerializerMethodField()
    permissions = serializers.SerializerMethodField()
    ministry_name = serializers.CharField(source="ministry.name", default=None, read_only=True)
    region = serializers.IntegerField(source="limited_region.pk", default=None, read_only=True)
    region_code = serializers.CharField(source="limited_region.code", default=None, read_only=True)
    region_name = serializers.CharField(source="limited_region.name", default=None, read_only=True)
    funding_source_names = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = [
            "id",
            "email",
            "full_name",
            "language",
            "ministry",
            "ministry_name",
            "region",
            "region_code",
            "region_name",
            "funding_source_names",
            "role_codes",
            "has_national_scope",
            "is_staff",
            "is_superuser",
            "mfa_enabled",
            "mfa_required",
            "must_change_password",
            "permissions",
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
            "mfa_enabled",
            "mfa_required",
            "must_change_password",
            "permissions",
        ]

    def get_funding_source_names(self, obj) -> list[str]:
        """What a development partner reads; empty for everyone else."""
        return list(obj.funding_sources.values_list("name", flat=True)) if obj.is_donor else []

    def get_permissions(self, obj) -> dict:
        return permissions_for(obj)

    def get_mfa_required(self, obj) -> bool:
        return mfa_required_for(obj)

    def get_role_codes(self, obj) -> list[str]:
        return sorted(obj.role_codes)


class ChangePasswordSerializer(serializers.Serializer):
    old_password = serializers.CharField(required=True)
    new_password = serializers.CharField(required=True)


class AccountLocked(exceptions.APIException):
    status_code = 429
    default_code = "account_locked"


def _locked_error(seconds: int) -> AccountLocked:
    minutes = max(1, -(-seconds // 60))
    return AccountLocked(
        f"Too many failed login attempts. Try again in {minutes} minute(s)."
    )


def raise_if_locked(email: str) -> None:
    locked = lockout.seconds_locked(email)
    if locked:
        raise _locked_error(locked)


def register_failure_or_lock(email: str) -> None:
    """Count a failed attempt; raise the lock error if this one locks the account."""
    locked = lockout.register_failure(email)
    if locked:
        raise _locked_error(locked)


class LoginSerializer(TokenObtainSerializer):
    """Password step of login. Issues no tokens itself: the view decides
    whether a second factor is needed first.

    Enforces account lockout: while an email is locked, even the correct
    password is refused, so guessing cannot continue during the lock.
    """

    token_class = RefreshToken

    def validate(self, attrs):
        email = attrs.get(self.username_field, "")
        raise_if_locked(email)
        try:
            super().validate(attrs)  # authenticates, sets self.user
        except exceptions.AuthenticationFailed:
            register_failure_or_lock(email)
            raise
        return {"user": self.user}


class MFACodeSerializer(serializers.Serializer):
    code = serializers.CharField(max_length=32)


class MFAPendingCodeSerializer(MFACodeSerializer):
    mfa_token = serializers.CharField()


class MFAPendingSerializer(serializers.Serializer):
    mfa_token = serializers.CharField(required=False, allow_blank=True)


class MFADisableSerializer(MFACodeSerializer):
    password = serializers.CharField()

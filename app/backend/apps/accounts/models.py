from django.contrib.auth.models import AbstractBaseUser, PermissionsMixin
from django.db import models

from apps.common.models import TimeStampedModel

from .managers import UserManager


class User(AbstractBaseUser, PermissionsMixin, TimeStampedModel):
    """Email-authenticated user with ministry/region data-scoping (spec §7)."""

    email = models.EmailField(unique=True)
    full_name = models.CharField(max_length=255, blank=True)

    # Data-level scoping: ministry-level roles are restricted to their ministry.
    ministry = models.ForeignKey(
        "organization.Ministry",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="users",
    )
    region = models.ForeignKey(
        "organization.Municipality",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="users",
    )
    roles = models.ManyToManyField("rbac.Role", blank=True, related_name="users")

    is_staff = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)

    # Two-factor authentication (TOTP authenticator app). The secret is set at
    # enrolment start; mfa_enabled only becomes True once a code is confirmed.
    mfa_secret = models.CharField(max_length=64, blank=True, default="")
    mfa_enabled = models.BooleanField(default=False)
    mfa_last_step = models.BigIntegerField(default=0)  # replay protection

    objects = UserManager()

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = []

    def __str__(self):
        return self.email

    @property
    def role_codes(self):
        return set(self.roles.values_list("code", flat=True))

    @property
    def has_national_scope(self):
        """True if any of the user's roles can see data across all ministries."""
        return self.is_superuser or self.roles.filter(national_scope=True).exists()


class MFARecoveryCode(models.Model):
    """Single-use recovery code for when the authenticator device is lost.

    Only a hash is stored; the plain codes are shown to the user once.
    """

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="mfa_recovery_codes")
    code_hash = models.CharField(max_length=255)
    used_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"recovery code for {self.user_id}"

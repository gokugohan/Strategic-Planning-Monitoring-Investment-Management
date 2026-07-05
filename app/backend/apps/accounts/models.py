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

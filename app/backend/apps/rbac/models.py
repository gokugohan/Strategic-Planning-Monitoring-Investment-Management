from django.db import models

from apps.common.managers import AllObjectsManager, SoftDeleteManager
from apps.common.models import SoftDeleteModel, TimeStampedModel


class Role(SoftDeleteModel):
    """A SPIMIS role. Seeded from rbac.constants.ROLE_DEFINITIONS."""

    code = models.SlugField(max_length=64, unique=True)
    name = models.CharField(max_length=255)
    description = models.TextField(blank=True)
    national_scope = models.BooleanField(
        default=False,
        help_text="If true, holders can read data across all ministries (not limited to their own).",
    )

    objects = SoftDeleteManager()
    all_objects = AllObjectsManager()

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class RolePermission(TimeStampedModel):
    """A changed cell of the permission matrix: replaces the default in
    matrix.WRITE_RULES for this role and resource. No row = the default."""

    role = models.ForeignKey(Role, on_delete=models.CASCADE, related_name="permission_changes")
    resource = models.CharField(max_length=64)
    actions = models.CharField(max_length=3, blank=True, help_text="Any of C, E, D. Empty: read only.")
    scope = models.CharField(max_length=16, choices=[("ministry", "Own ministry"), ("national", "All ministries")])
    own_only = models.BooleanField(default=False)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["role", "resource"], name="one_rule_per_role_resource")]

    def __str__(self):
        return f"{self.role}: {self.resource}"

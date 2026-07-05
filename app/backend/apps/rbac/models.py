from django.db import models

from apps.common.models import SoftDeleteModel
from apps.common.managers import SoftDeleteManager, AllObjectsManager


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

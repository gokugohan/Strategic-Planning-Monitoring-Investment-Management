from django.db import models

from apps.common.models import TimeStampedModel


class Role(TimeStampedModel):
    """A SPIMIS role. Seeded from rbac.constants.ROLE_DEFINITIONS."""

    code = models.SlugField(max_length=64, unique=True)
    name = models.CharField(max_length=255)
    description = models.TextField(blank=True)
    national_scope = models.BooleanField(
        default=False,
        help_text="If true, holders can read data across all ministries (not limited to their own).",
    )

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name

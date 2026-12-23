from django.conf import settings
from django.db import models

from apps.common.managers import AllObjectsManager, SoftDeleteManager
from apps.common.models import SoftDeleteModel


class SavedReport(SoftDeleteModel):
    """A report somebody put together (SRS RPT-009): what to show, never the
    data itself. It is run anew each time, within the rights the owner has then."""

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="saved_reports"
    )
    name = models.CharField(max_length=120)
    dataset = models.CharField(max_length=64)
    columns = models.JSONField(default=list, blank=True)
    filters = models.JSONField(default=dict, blank=True)

    objects = SoftDeleteManager()
    all_objects = AllObjectsManager()

    class Meta:
        ordering = ["name", "id"]

    def __str__(self):
        return self.name

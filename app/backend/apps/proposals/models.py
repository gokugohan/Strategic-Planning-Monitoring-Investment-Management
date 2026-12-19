from django.conf import settings
from django.contrib.contenttypes.fields import GenericRelation
from django.db import models

from apps.common.managers import AllObjectsManager, SoftDeleteManager
from apps.common.models import SoftDeleteModel


class ProjectProposal(SoftDeleteModel):
    """A project proposal submitted by a ministry (Spec §8.6). Its approval
    lifecycle is governed by a configurable workflow instance."""

    code = models.SlugField(max_length=64, unique=True)
    title = models.CharField(max_length=512)
    description = models.TextField(blank=True)

    ministry = models.ForeignKey(
        "organization.Ministry",
        on_delete=models.PROTECT,
        related_name="project_proposals",
    )
    program = models.ForeignKey(
        "planning.Program",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="project_proposals",
    )
    municipality = models.ForeignKey(
        "organization.Municipality",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="project_proposals",
    )

    estimated_cost = models.DecimalField(max_digits=18, decimal_places=2, null=True, blank=True)
    priority_score = models.PositiveSmallIntegerField(
        null=True, blank=True, help_text="0–100 priority score."
    )
    feasibility_notes = models.TextField(blank=True)

    # Geo-tag of the project site (Spec §8.11). Fallback to lat/lng since PostGIS is not available on Railway.
    latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)

    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="project_proposals_created",
    )

    workflow = GenericRelation("workflow.WorkflowInstance", related_query_name="project_proposal")

    objects = SoftDeleteManager()
    all_objects = AllObjectsManager()

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.code} — {self.title}"

    @property
    def instance(self):
        # Iterate .all() so a prefetch_related("workflow") in list views is used;
        # .first() would bypass the prefetch and query on every call.
        items = list(self.workflow.all())
        return min(items, key=lambda i: i.pk) if items else None

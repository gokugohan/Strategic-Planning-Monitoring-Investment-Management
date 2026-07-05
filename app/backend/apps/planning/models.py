from django.conf import settings
from django.db import models

from apps.common.models import SoftDeleteModel
from apps.common.managers import SoftDeleteManager, AllObjectsManager


class Framework(models.TextChoices):
    SDP = "sdp", "Strategic Development Plan 2011–2030"
    MTP = "mtp", "Medium-Term Plan 2026–2030"
    SDG = "sdg", "Sustainable Development Goals"
    ASEAN = "asean", "ASEAN Commitments"


class PlanStatus(models.TextChoices):
    DRAFT = "draft", "Draft"
    ON_TRACK = "on_track", "On Track"
    AT_RISK = "at_risk", "At Risk"
    DELAYED = "delayed", "Delayed"
    COMPLETED = "completed", "Completed"
    CANCELLED = "cancelled", "Cancelled"


class PlanningItem(SoftDeleteModel):
    """Shared fields for every node in the planning hierarchy. The ``ministry``
    FK is what the RBAC ministry-scoping mixin filters on."""

    title = models.CharField(max_length=512)
    description = models.TextField(blank=True)
    ministry = models.ForeignKey(
        "organization.Ministry",
        on_delete=models.PROTECT,
        related_name="%(class)ss",
    )
    status = models.CharField(max_length=16, choices=PlanStatus.choices, default=PlanStatus.DRAFT)
    target_year = models.PositiveSmallIntegerField(null=True, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="%(class)ss_created",
    )

    class Meta:
        abstract = True
        ordering = ["-created_at"]

    def __str__(self):
        return self.title


class StrategicGoal(PlanningItem):
    framework = models.CharField(max_length=8, choices=Framework.choices, default=Framework.SDP)
    code = models.CharField(max_length=32, blank=True)

    objects = SoftDeleteManager()
    all_objects = AllObjectsManager()


class Outcome(PlanningItem):
    goal = models.ForeignKey(StrategicGoal, on_delete=models.CASCADE, related_name="outcomes")
    code = models.CharField(max_length=32, blank=True)

    objects = SoftDeleteManager()
    all_objects = AllObjectsManager()


class Objective(PlanningItem):
    outcome = models.ForeignKey(Outcome, on_delete=models.CASCADE, related_name="objectives")

    objects = SoftDeleteManager()
    all_objects = AllObjectsManager()


class Program(PlanningItem):
    objective = models.ForeignKey(
        Objective,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="programs",
    )
    budget_ceiling = models.DecimalField(max_digits=18, decimal_places=2, null=True, blank=True)

    objects = SoftDeleteManager()
    all_objects = AllObjectsManager()

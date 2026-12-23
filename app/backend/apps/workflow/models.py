from django.conf import settings
from django.contrib.contenttypes.fields import GenericForeignKey
from django.contrib.contenttypes.models import ContentType
from django.db import models

from apps.common.managers import AllObjectsManager, SoftDeleteManager
from apps.common.models import SoftDeleteModel, TimeStampedModel


class WorkflowDefinition(SoftDeleteModel):
    """A configurable workflow for a kind of entity (Spec §8.7). Admins define
    states and transitions in the DB rather than in code."""

    code = models.SlugField(max_length=64, unique=True)
    name = models.CharField(max_length=255)
    description = models.TextField(blank=True)
    entity_type = models.CharField(
        max_length=64,
        help_text="Key identifying which entity this workflow governs, e.g. 'project_proposal'.",
    )
    is_active = models.BooleanField(default=True)

    objects = SoftDeleteManager()
    all_objects = AllObjectsManager()

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class WorkflowState(SoftDeleteModel):
    definition = models.ForeignKey(
        WorkflowDefinition, on_delete=models.CASCADE, related_name="states"
    )
    code = models.SlugField(max_length=64)
    name = models.CharField(max_length=255)
    order = models.PositiveSmallIntegerField(default=0)
    is_initial = models.BooleanField(default=False)
    is_final = models.BooleanField(default=False)
    is_approved = models.BooleanField(default=False, help_text="Marks a successful terminal state.")

    objects = SoftDeleteManager()
    all_objects = AllObjectsManager()

    class Meta:
        ordering = ["definition", "order"]
        unique_together = [("definition", "code")]

    def __str__(self):
        return f"{self.definition.code}:{self.code}"


class WorkflowTransition(TimeStampedModel):
    definition = models.ForeignKey(
        WorkflowDefinition, on_delete=models.CASCADE, related_name="transitions"
    )
    code = models.SlugField(max_length=64)
    name = models.CharField(max_length=255)
    source_state = models.ForeignKey(
        WorkflowState, on_delete=models.CASCADE, related_name="outgoing_transitions"
    )
    target_state = models.ForeignKey(
        WorkflowState, on_delete=models.CASCADE, related_name="incoming_transitions"
    )
    required_roles = models.JSONField(
        default=list,
        blank=True,
        help_text="rbac.Role codes allowed to perform this transition; empty = any authenticated user.",
    )
    maker_allowed = models.BooleanField(
        default=False,
        help_text=(
            "Whoever created or submitted the record may do this step (submit, resubmit). "
            "Leave off for review and approval steps: another person must do those."
        ),
    )
    comment_required = models.BooleanField(
        default=False,
        help_text="The person must say why (rejections, revision requests).",
    )

    class Meta:
        ordering = ["definition", "source_state", "name"]
        unique_together = [("definition", "source_state", "code")]

    def __str__(self):
        return f"{self.definition.code}:{self.code}"


class WorkflowInstance(TimeStampedModel):
    """A running workflow bound to one object via a generic relation."""

    definition = models.ForeignKey(WorkflowDefinition, on_delete=models.PROTECT)
    current_state = models.ForeignKey(WorkflowState, on_delete=models.PROTECT)
    content_type = models.ForeignKey(ContentType, on_delete=models.CASCADE)
    object_id = models.PositiveBigIntegerField()
    content_object = GenericForeignKey("content_type", "object_id")

    class Meta:
        unique_together = [("content_type", "object_id")]

    def __str__(self):
        return f"{self.definition.code} @ {self.current_state.code}"


class WorkflowTransitionLog(TimeStampedModel):
    instance = models.ForeignKey(WorkflowInstance, on_delete=models.CASCADE, related_name="logs")
    transition = models.ForeignKey(
        WorkflowTransition, on_delete=models.SET_NULL, null=True, blank=True
    )
    from_state = models.ForeignKey(
        WorkflowState, on_delete=models.SET_NULL, null=True, related_name="+"
    )
    to_state = models.ForeignKey(
        WorkflowState, on_delete=models.SET_NULL, null=True, related_name="+"
    )
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True
    )
    comment = models.TextField(blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.from_state} → {self.to_state}"

from django.conf import settings
from django.contrib.contenttypes.fields import GenericRelation
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

from apps.common.managers import AllObjectsManager, SoftDeleteManager
from apps.common.models import SoftDeleteModel


class ProjectStage(models.TextChoices):
    """Implementation stages of an approved investment project (Spec §8.9)."""

    PLANNING = "planning", "Planning"
    DESIGN = "design", "Design"
    PROCUREMENT = "procurement", "Procurement"
    CONSTRUCTION = "construction", "Construction"
    IMPLEMENTATION = "implementation", "Implementation"
    MAINTENANCE = "maintenance", "Maintenance"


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

    # --- Implementation (Spec §8.9), once the proposal is approved ----------
    # Stage and physical progress are set only by progress reports (see
    # ProgressReport.save), so every change has a dated, narrated record.
    stage = models.CharField(max_length=16, choices=ProjectStage.choices, blank=True)
    physical_progress = models.PositiveSmallIntegerField(
        null=True, blank=True, help_text="0–100 %, from the latest progress report."
    )
    planned_start = models.DateField(null=True, blank=True)
    planned_end = models.DateField(null=True, blank=True)
    actual_start = models.DateField(null=True, blank=True)
    actual_end = models.DateField(null=True, blank=True)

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


class ProjectMilestone(SoftDeleteModel):
    """A dated deliverable of an investment project; overdue ones flag delay."""

    project = models.ForeignKey(
        ProjectProposal, on_delete=models.CASCADE, related_name="milestones"
    )
    title = models.CharField(max_length=255)
    stage = models.CharField(max_length=16, choices=ProjectStage.choices, blank=True)
    due_date = models.DateField()
    completed_on = models.DateField(null=True, blank=True)
    notes = models.TextField(blank=True)

    objects = SoftDeleteManager()
    all_objects = AllObjectsManager()

    class Meta:
        ordering = ["due_date", "id"]

    def __str__(self):
        return f"{self.project.code}: {self.title}"

    def is_overdue(self, today) -> bool:
        return self.completed_on is None and self.due_date < today

    def was_late(self) -> bool:
        return self.completed_on is not None and self.completed_on > self.due_date


class ProgressReport(SoftDeleteModel):
    """A field report on an investment project: where it stands (stage,
    physical progress) and what is happening, with evidence attached as
    documents linked to the report (Spec §8.9)."""

    project = models.ForeignKey(
        ProjectProposal, on_delete=models.CASCADE, related_name="progress_reports"
    )
    report_date = models.DateField()
    stage = models.CharField(max_length=16, choices=ProjectStage.choices)
    physical_progress = models.PositiveSmallIntegerField(help_text="0–100 %")
    summary = models.TextField()
    issues = models.TextField(blank=True, help_text="Problems, risks and causes of delay.")
    recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="progress_reports",
    )

    objects = SoftDeleteManager()
    all_objects = AllObjectsManager()

    class Meta:
        ordering = ["-report_date", "-id"]

    def __str__(self):
        return f"{self.project.code} {self.report_date}: {self.physical_progress}%"

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        sync_project_status(self.project)


def sync_project_status(project: ProjectProposal) -> None:
    """Set the project's stage and physical progress from its latest live report
    (by report date), or clear them when no report remains."""
    latest = project.progress_reports.order_by("-report_date", "-id").first()
    stage = latest.stage if latest else ""
    progress = latest.physical_progress if latest else None
    if (project.stage, project.physical_progress) != (stage, progress):
        project.stage = stage
        project.physical_progress = progress
        project.save(update_fields=["stage", "physical_progress", "updated_at"])


class AppraisalCriterion(SoftDeleteModel):
    """One line of the scoring matrix (SRS PIM-007). Administrators decide what
    is scored and how much it counts."""

    name = models.CharField(max_length=255)
    description = models.TextField(blank=True)
    weight = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(100)],
        help_text="Counts in proportion to the other active criteria.",
    )
    order = models.PositiveSmallIntegerField(default=0)
    is_active = models.BooleanField(default=True)

    objects = SoftDeleteManager()
    all_objects = AllObjectsManager()

    class Meta:
        ordering = ["order", "id"]
        verbose_name_plural = "appraisal criteria"

    def __str__(self):
        return self.name


class ProposalAppraisal(SoftDeleteModel):
    """One reviewer's scores for a proposal (SRS PIM-008). They inform the
    decision; the workflow alone decides who may take it."""

    class Recommendation(models.TextChoices):
        APPROVE = "approve", "Approve"
        REVISE = "revise", "Request a revision"
        REJECT = "reject", "Reject"

    proposal = models.ForeignKey(
        ProjectProposal, on_delete=models.CASCADE, related_name="appraisals"
    )
    reviewer = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="proposal_appraisals"
    )
    # A declared conflict of interest; then there are no scores.
    conflict = models.TextField(blank=True)
    # The matrix as it was: [{criterion, name, weight, score, comment}]
    scores = models.JSONField(default=list, blank=True)
    total = models.DecimalField(max_digits=5, decimal_places=1, null=True, blank=True)
    recommendation = models.CharField(max_length=16, choices=Recommendation.choices, blank=True)
    comment = models.TextField(blank=True)
    scored_at = models.DateTimeField()

    objects = SoftDeleteManager()
    all_objects = AllObjectsManager()

    class Meta:
        ordering = ["scored_at", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["proposal", "reviewer"],
                condition=models.Q(is_deleted=False),
                name="uniq_live_appraisal",
            )
        ]

    def __str__(self):
        return f"{self.proposal.code}: {self.total}"


class ProjectPublication(SoftDeleteModel):
    """What the public may read about one approved project (Spec §8.7
    "Published"). Nothing is public until somebody else publishes the text."""

    project = models.OneToOneField(
        ProjectProposal, on_delete=models.CASCADE, related_name="publication"
    )
    summary = models.TextField(max_length=2000, help_text="Written for the public.")
    prepared_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+"
    )
    prepared_at = models.DateTimeField()
    # Empty while the text waits, or after it was withdrawn or changed.
    published_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )
    published_at = models.DateTimeField(null=True, blank=True)

    objects = SoftDeleteManager()
    all_objects = AllObjectsManager()

    class Meta:
        ordering = ["-published_at", "project"]

    def __str__(self):
        return f"{self.project.code}: publication"

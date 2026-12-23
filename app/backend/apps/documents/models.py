from django.conf import settings
from django.contrib.contenttypes.fields import GenericForeignKey
from django.contrib.contenttypes.models import ContentType
from django.db import models

from apps.common.managers import AllObjectsManager, SoftDeleteManager
from apps.common.models import SoftDeleteModel


def document_version_path(instance, filename):
    return f"documents/{instance.document_id}/v{instance.version}/{filename}"


class DocumentCategory(models.TextChoices):
    PROPOSAL = "proposal", "Proposal"
    FEASIBILITY = "feasibility", "Feasibility study"
    CONTRACT = "contract", "Contract"
    REPORT = "report", "Report"
    EVIDENCE = "evidence", "Evidence"
    OTHER = "other", "Other"


class Document(SoftDeleteModel):
    """A logical document with metadata and one or more file versions
    (Spec §8.14). Optionally linked to another entity via a generic relation."""

    title = models.CharField(max_length=512)
    description = models.TextField(blank=True)
    category = models.CharField(
        max_length=32, choices=DocumentCategory.choices, default=DocumentCategory.OTHER
    )
    ministry = models.ForeignKey(
        "organization.Ministry", on_delete=models.PROTECT, related_name="documents"
    )

    # Optional link to any entity (proposal, indicator, ...).
    content_type = models.ForeignKey(ContentType, on_delete=models.SET_NULL, null=True, blank=True)
    object_id = models.PositiveBigIntegerField(null=True, blank=True)
    linked_object = GenericForeignKey("content_type", "object_id")

    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="documents_uploaded",
    )

    objects = SoftDeleteManager()
    all_objects = AllObjectsManager()

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.title

    @property
    def latest_version(self):
        # From the prefetched versions in lists, without a query per document.
        return max(self.versions.all(), key=lambda v: v.version, default=None)


class DocumentVersion(SoftDeleteModel):
    document = models.ForeignKey(Document, on_delete=models.CASCADE, related_name="versions")
    version = models.PositiveIntegerField()
    file = models.FileField(upload_to=document_version_path)
    original_filename = models.CharField(max_length=512, blank=True)
    content_type = models.CharField(max_length=128, blank=True)
    size = models.PositiveBigIntegerField(default=0)
    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="document_versions_uploaded",
    )

    objects = SoftDeleteManager()
    all_objects = AllObjectsManager()

    class Meta:
        ordering = ["-version"]
        unique_together = [("document", "version")]

    def __str__(self):
        return f"{self.document.title} v{self.version}"

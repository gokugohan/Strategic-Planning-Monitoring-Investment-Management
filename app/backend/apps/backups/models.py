from django.conf import settings
from django.db import models


class Backup(models.Model):
    """One backup run: a database dump plus the documents present at that time.

    The files live under settings.BACKUP_DIR (see apps.backups.service); this
    row is the index shown to administrators. It can be rebuilt from the
    manifests on disk (``index_from_disk``), e.g. after a restore.
    """

    class Status(models.TextChoices):
        RUNNING = "running", "Running"
        SUCCEEDED = "succeeded", "Succeeded"
        FAILED = "failed", "Failed"
        EXPIRED = "expired", "Expired"  # removed by the retention policy

    class Trigger(models.TextChoices):
        SCHEDULED = "scheduled", "Scheduled"
        MANUAL = "manual", "Manual"

    name = models.CharField(max_length=64, unique=True)
    trigger = models.CharField(max_length=16, choices=Trigger.choices, default=Trigger.SCHEDULED)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.RUNNING)
    requested_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    started_at = models.DateTimeField()
    finished_at = models.DateTimeField(null=True, blank=True)
    database_bytes = models.BigIntegerField(default=0)
    database_sha256 = models.CharField(max_length=64, blank=True)
    document_count = models.IntegerField(default=0)
    documents_bytes = models.BigIntegerField(default=0)
    documents_copied = models.IntegerField(default=0)  # new files copied by this run
    error = models.TextField(blank=True)
    verified_at = models.DateTimeField(null=True, blank=True)
    verify_ok = models.BooleanField(null=True)
    verify_detail = models.TextField(blank=True)

    class Meta:
        ordering = ["-started_at"]

    def __str__(self):
        return self.name

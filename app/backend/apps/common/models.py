from django.conf import settings
from django.db import models, transaction
from django.utils import timezone


class TimeStampedModel(models.Model):
    """Abstract base with created/updated timestamps and updated_by tracking."""

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
    )

    class Meta:
        abstract = True


class SoftDeleteModel(TimeStampedModel):
    """Abstract base that adds soft-delete capability.

    Records are never hard-deleted by default. Instead:
      - is_deleted is set to True
      - deleted_at and deleted_by are recorded
      - The code field (if present) is renamed to avoid unique conflicts
      - Child relationships are cascade soft-deleted

    Use .restore() to recover a soft-deleted record.
    Use .hard_delete() for permanent removal (superadmin only).
    """

    is_deleted = models.BooleanField(default=False, db_index=True)
    deleted_at = models.DateTimeField(null=True, blank=True)
    deleted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
    )

    class Meta:
        abstract = True

    @transaction.atomic
    def delete(self, using=None, keep_parents=False, deleted_by=None):
        """Soft-delete this record instead of removing it from the DB."""
        from .signals import get_current_user
        actor = deleted_by or get_current_user()

        # Rename code field to free up the unique constraint
        if hasattr(self, 'code') and self.code:
            suffix = f"_deleted_{self.pk}"
            if not self.code.endswith(suffix):
                max_len = self.__class__._meta.get_field('code').max_length
                base = self.code[: max_len - len(suffix)]
                self.code = base + suffix

        self.is_deleted = True
        self.deleted_at = timezone.now()
        self.deleted_by = actor
        
        save_fields = ['is_deleted', 'deleted_at', 'deleted_by']
        if hasattr(self, 'code'):
            save_fields.append('code')
        self.save(update_fields=save_fields)

        # Cascade soft-delete to related children that are also SoftDeleteModel
        self._cascade_soft_delete(actor)

    def _cascade_soft_delete(self, actor):
        """Walk reverse relations and soft-delete related SoftDeleteModel instances.

        Records that only refer to this one (SET_NULL) are kept: deleting a
        programme must not delete its indicators, their values or its budget.
        They keep the reference, so restoring this record restores the link.
        """
        for rel in self._meta.related_objects:
            if rel.on_delete is models.SET_NULL:
                continue
            accessor = rel.get_accessor_name()
            related_manager = getattr(self, accessor, None)
            if related_manager is None:
                continue
            if rel.one_to_one:
                related_qs = [related_manager]
            else:
                try:
                    related_qs = related_manager.all()
                except Exception:
                    continue
            for child in related_qs:
                if isinstance(child, SoftDeleteModel) and not child.is_deleted:
                    child.delete(deleted_by=actor)

    @transaction.atomic
    def restore(self):
        """Restore a soft-deleted record."""
        # Strip the _deleted_{pk} suffix from code if present
        if hasattr(self, 'code') and self.code:
            suffix = f"_deleted_{self.pk}"
            if self.code.endswith(suffix):
                self.code = self.code[: -len(suffix)]

        self.is_deleted = False
        self.deleted_at = None
        self.deleted_by = None
        save_fields = ['is_deleted', 'deleted_at', 'deleted_by']
        if hasattr(self, 'code'):
            save_fields.append('code')
        self.save(update_fields=save_fields)

    def hard_delete(self, using=None, keep_parents=False):
        """Permanently remove from the database. Use with extreme caution."""
        super().delete(using=using, keep_parents=keep_parents)


class AuditLog(models.Model):
    """Immutable record of a write action or a security event, for §14.

    Changing or deleting entries is refused here and by a trigger in the
    database (migration 0004), which also covers bulk and direct SQL statements.

    This model intentionally does NOT inherit TimeStampedModel to avoid
    the updated_by FK which would allow apparent modification tracking.
    It has its own created_at and is protected against updates and deletes.
    """

    class Action(models.TextChoices):
        CREATE = "create", "Create"
        UPDATE = "update", "Update"
        DELETE = "delete", "Delete"
        RESTORE = "restore", "Restore"
        LOGIN = "login", "Login"
        LOGIN_FAILED = "login_failed", "Login Failed"
        LOGOUT = "logout", "Logout"
        LOCKED = "locked", "Account locked"
        DOWNLOAD = "download", "Download"
        EXPORT = "export", "Export"

    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        # People who did something here are deactivated, never deleted.
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="audit_logs",
    )
    # As it was at that moment; the account's address can change later.
    actor_email = models.CharField(max_length=254, blank=True, default="")
    action = models.CharField(max_length=16, choices=Action.choices)
    entity = models.CharField(max_length=128)
    entity_id = models.CharField(max_length=64, blank=True)
    changes = models.JSONField(default=dict, blank=True)
    # Why the change was made, when the caller gave one (required for edits and
    # deletions of recorded indicator values).
    reason = models.CharField(max_length=500, blank=True, default="")
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.TextField(blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["-created_at"], name="auditlog_created"),
            models.Index(fields=["entity", "entity_id"], name="auditlog_record"),
        ]

    def __str__(self):
        return f"{self.action} {self.entity}#{self.entity_id}"

    def save(self, *args, **kwargs):
        """Prevent modification of existing audit log entries."""
        if self.pk and not kwargs.get('force_insert', False):
            raise PermissionError("AuditLog entries are immutable and cannot be modified.")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        """Prevent deletion of audit log entries."""
        raise PermissionError("AuditLog entries cannot be deleted.")

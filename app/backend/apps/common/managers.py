import threading
from django.db import models


class SoftDeleteQuerySet(models.QuerySet):
    def delete(self, deleted_by=None):
        """Soft-delete all records in this queryset."""
        from django.utils import timezone
        for obj in self:
            obj.delete(deleted_by=deleted_by)

    def restore(self):
        """Restore all soft-deleted records in this queryset."""
        for obj in self:
            obj.restore()


class SoftDeleteManager(models.Manager):
    """Default manager — excludes soft-deleted records."""

    def get_queryset(self):
        return SoftDeleteQuerySet(self.model, using=self._db).filter(is_deleted=False)

    def with_deleted(self):
        return SoftDeleteQuerySet(self.model, using=self._db)

    def deleted_only(self):
        return SoftDeleteQuerySet(self.model, using=self._db).filter(is_deleted=True)


class AllObjectsManager(models.Manager):
    """Manager that returns all records including soft-deleted."""

    def get_queryset(self):
        return SoftDeleteQuerySet(self.model, using=self._db)

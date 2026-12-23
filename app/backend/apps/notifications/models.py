from django.conf import settings
from django.contrib.contenttypes.fields import GenericForeignKey
from django.contrib.contenttypes.models import ContentType
from django.db import models
from django.utils import timezone

from apps.common.models import TimeStampedModel


class Notification(TimeStampedModel):
    """An in-app notification for a single user (Spec §7.11/§8.13)."""

    class Level(models.TextChoices):
        INFO = "info", "Info"
        SUCCESS = "success", "Success"
        WARNING = "warning", "Warning"
        ERROR = "error", "Error"

    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notifications"
    )
    title = models.CharField(max_length=255)
    message = models.TextField(blank=True)
    # Text from texts.py: the template and its values, so the text can be shown in
    # any language. ``title`` and ``message`` hold it as it was sent.
    template = models.CharField(max_length=64, blank=True, default="")
    values = models.JSONField(blank=True, default=dict)
    level = models.CharField(max_length=16, choices=Level.choices, default=Level.INFO)
    category = models.CharField(
        max_length=64, blank=True, help_text="e.g. workflow, deadline, system"
    )
    url = models.CharField(max_length=512, blank=True, help_text="Optional front-end link.")
    is_read = models.BooleanField(default=False)
    read_at = models.DateTimeField(null=True, blank=True)

    # Optional link to the entity that triggered the notification.
    content_type = models.ForeignKey(ContentType, on_delete=models.SET_NULL, null=True, blank=True)
    object_id = models.PositiveBigIntegerField(null=True, blank=True)
    content_object = GenericForeignKey("content_type", "object_id")

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["recipient", "is_read"])]

    def __str__(self):
        return f"{self.recipient_id}: {self.title}"

    def mark_read(self):
        if not self.is_read:
            self.is_read = True
            self.read_at = timezone.now()
            self.save(update_fields=["is_read", "read_at", "updated_at"])

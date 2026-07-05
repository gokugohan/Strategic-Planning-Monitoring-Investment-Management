from django.db import models

from apps.common.models import TimeStampedModel


class SystemSettings(TimeStampedModel):
    """Singleton model for dynamic portal branding and customization."""
    
    portal_name = models.CharField(max_length=255, default="SPIMIS")
    portal_tagline = models.CharField(
        max_length=255, 
        default="Strategic Planning and Investment Management Information System"
    )
    logo = models.ImageField(upload_to="settings/", null=True, blank=True)
    
    class Meta:
        verbose_name_plural = "system settings"

    def save(self, *args, **kwargs):
        # Enforce singleton pattern
        self.pk = 1
        super().save(*args, **kwargs)

    @classmethod
    def load(cls):
        obj, created = cls.objects.get_or_create(pk=1)
        return obj

    def __str__(self):
        return f"System Settings ({self.portal_name})"

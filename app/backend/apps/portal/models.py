from django.core.cache import cache
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

from apps.common.models import TimeStampedModel

MAINTENANCE_KEY = "maintenance-mode"


class SystemSettings(TimeStampedModel):
    """Singleton model for dynamic portal branding and customization."""
    
    portal_name = models.CharField(max_length=255, default="Strategic Planning and Investment Management Information System")
    portal_short_name = models.CharField(max_length=50, default="SPIMIS")
    portal_tagline = models.CharField(
        max_length=255, 
        default="Strategic Planning and Investment Management Information System"
    )
    institution = models.CharField(
        max_length=300,
        blank=True,
        default="Ministério do Planeamento e Investimento Estratégico",
        help_text="The name of the institution or ministry this system belongs to.",
    )
    logo = models.ImageField(upload_to="settings/", null=True, blank=True)
    favicon = models.ImageField(upload_to="settings/favicons/", null=True, blank=True)
    support_email = models.EmailField(max_length=255, null=True, blank=True)
    maintenance_mode = models.BooleanField(default=False)
    review_indicator_data = models.BooleanField(
        default=True,
        help_text="Indicator values count only after a second person has approved them.",
    )
    small_group_threshold = models.PositiveSmallIntegerField(
        default=5,
        validators=[MinValueValidator(3), MaxValueValidator(100)],
        help_text="Public data hides numbers of people below this (reporting/small_groups.py).",
    )
    
    class Meta:
        verbose_name_plural = "system settings"

    def save(self, *args, **kwargs):
        # Enforce singleton pattern
        self.pk = 1
        super().save(*args, **kwargs)
        cache.delete(MAINTENANCE_KEY)

    @classmethod
    def maintenance_on(cls) -> bool:
        """Asked on every request, so the answer is kept for half a minute."""
        on = cache.get(MAINTENANCE_KEY)
        if on is None:
            on = cls.objects.filter(maintenance_mode=True).exists()
            cache.set(MAINTENANCE_KEY, on, 30)
        return on

    @classmethod
    def load(cls):
        obj, created = cls.objects.get_or_create(pk=1)
        return obj

    def __str__(self):
        return f"System Settings ({self.portal_name})"

from django.db import models

from apps.common.managers import AllObjectsManager, SoftDeleteManager
from apps.common.models import SoftDeleteModel


class Sector(SoftDeleteModel):
    code = models.SlugField(max_length=64, unique=True)
    name = models.CharField(max_length=255)

    objects = SoftDeleteManager()
    all_objects = AllObjectsManager()

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class Ministry(SoftDeleteModel):
    code = models.SlugField(max_length=64, unique=True)
    name = models.CharField(max_length=255)
    sector = models.ForeignKey(
        Sector,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="ministries",
    )
    is_active = models.BooleanField(default=True)

    objects = SoftDeleteManager()
    all_objects = AllObjectsManager()

    class Meta:
        ordering = ["name"]
        verbose_name_plural = "ministries"

    def __str__(self):
        return self.name


class Municipality(SoftDeleteModel):
    code = models.SlugField(max_length=64, unique=True)
    name = models.CharField(max_length=255)

    objects = SoftDeleteManager()
    all_objects = AllObjectsManager()

    class Meta:
        ordering = ["name"]
        verbose_name_plural = "municipalities"

    def __str__(self):
        return self.name

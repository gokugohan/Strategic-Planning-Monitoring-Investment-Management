from django.conf import settings
from django.db import models

from apps.common.managers import AllObjectsManager, SoftDeleteManager
from apps.common.models import SoftDeleteModel


class FundingSource(SoftDeleteModel):
    """Government or donor funding source (Spec §8.8 funding-source tagging)."""

    class SourceType(models.TextChoices):
        GOVERNMENT = "government", "Government"
        DONOR = "donor", "Donor"

    code = models.SlugField(max_length=64, unique=True)
    name = models.CharField(max_length=255)
    source_type = models.CharField(
        max_length=16, choices=SourceType.choices, default=SourceType.GOVERNMENT
    )

    objects = SoftDeleteManager()
    all_objects = AllObjectsManager()

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class BudgetCeiling(SoftDeleteModel):
    """A ministry's total budget ceiling for a fiscal year (MTEF support)."""

    ministry = models.ForeignKey(
        "organization.Ministry", on_delete=models.PROTECT, related_name="budget_ceilings"
    )
    fiscal_year = models.PositiveSmallIntegerField()
    amount = models.DecimalField(max_digits=18, decimal_places=2)

    objects = SoftDeleteManager()
    all_objects = AllObjectsManager()

    class Meta:
        ordering = ["-fiscal_year", "ministry"]
        constraints = [
            # A deleted ceiling must not block a new one for the same year.
            models.UniqueConstraint(
                fields=["ministry", "fiscal_year"],
                condition=models.Q(is_deleted=False),
                name="uniq_live_budget_ceiling",
            )
        ]

    def __str__(self):
        return f"{self.ministry} FY{self.fiscal_year}: {self.amount}"


class BudgetAllocation(SoftDeleteModel):
    """An allocation of budget for a fiscal year, optionally tied to a program or
    proposal, from a funding source."""

    title = models.CharField(max_length=512)
    ministry = models.ForeignKey(
        "organization.Ministry", on_delete=models.PROTECT, related_name="budget_allocations"
    )
    fiscal_year = models.PositiveSmallIntegerField()
    amount = models.DecimalField(max_digits=18, decimal_places=2)
    funding_source = models.ForeignKey(
        FundingSource, on_delete=models.PROTECT, related_name="allocations"
    )
    program = models.ForeignKey(
        "planning.Program",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="budget_allocations",
    )
    proposal = models.ForeignKey(
        "proposals.ProjectProposal",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="budget_allocations",
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="budget_allocations_created",
    )

    objects = SoftDeleteManager()
    all_objects = AllObjectsManager()

    class Meta:
        ordering = ["-fiscal_year", "ministry"]

    def __str__(self):
        return f"{self.title} (FY{self.fiscal_year})"


class Expenditure(SoftDeleteModel):
    """Actual spending recorded against an allocation (execution tracking)."""

    allocation = models.ForeignKey(
        BudgetAllocation, on_delete=models.CASCADE, related_name="expenditures"
    )
    date = models.DateField()
    amount = models.DecimalField(max_digits=18, decimal_places=2)
    description = models.CharField(max_length=512, blank=True)
    recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="expenditures_recorded",
    )

    objects = SoftDeleteManager()
    all_objects = AllObjectsManager()

    class Meta:
        ordering = ["-date"]

    def __str__(self):
        return f"{self.amount} on {self.date}"

from django.conf import settings
from django.core.exceptions import ValidationError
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


class Commitment(SoftDeleteModel):
    """Part of an allocation set aside before it is paid (SRS BUD-003): first
    reserved, then owed under a signed contract or order. Payments refer to it."""

    class Stage(models.TextChoices):
        COMMITMENT = "commitment", "Commitment"
        OBLIGATION = "obligation", "Obligation"

    allocation = models.ForeignKey(
        BudgetAllocation, on_delete=models.CASCADE, related_name="commitments"
    )
    stage = models.CharField(max_length=16, choices=Stage.choices, default=Stage.COMMITMENT)
    date = models.DateField()
    amount = models.DecimalField(max_digits=18, decimal_places=2)
    description = models.CharField(max_length=512)
    reference = models.CharField(
        max_length=128, blank=True, help_text="Number of the contract or purchase order."
    )
    recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="commitments_recorded",
    )

    objects = SoftDeleteManager()
    all_objects = AllObjectsManager()

    class Meta:
        ordering = ["-date", "-pk"]

    def __str__(self):
        return f"{self.description}: {self.amount}"

    def restore(self):
        _refuse_over_limit(self.allocation, self.amount)
        super().restore()


def _refuse_over_limit(allocation, amount):
    """A record taken out of the recycle bin obeys the same limit as a new one."""
    from .totals import available

    line = BudgetAllocation.all_objects.select_for_update().get(pk=allocation.pk)
    if line.is_deleted:
        raise ValidationError("Restore the allocation first.")
    if amount > available(line):
        raise ValidationError("This is more than what remains of the allocation.")


class Expenditure(SoftDeleteModel):
    """Actual spending recorded against an allocation (execution tracking)."""

    allocation = models.ForeignKey(
        BudgetAllocation, on_delete=models.CASCADE, related_name="expenditures"
    )
    commitment = models.ForeignKey(
        Commitment, on_delete=models.PROTECT, null=True, blank=True, related_name="payments"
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

    def restore(self):
        from .totals import paid

        if self.commitment is None:
            _refuse_over_limit(self.allocation, self.amount)
        elif self.commitment.is_deleted:
            raise ValidationError("Restore the commitment first.")
        elif self.amount > self.commitment.amount - paid(self.commitment):
            raise ValidationError("This is more than what remains of the commitment.")
        super().restore()

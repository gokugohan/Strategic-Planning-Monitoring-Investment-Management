from django.conf import settings
from django.db import models

from apps.common.managers import AllObjectsManager, SoftDeleteManager
from apps.common.models import SoftDeleteModel


class Frequency(models.TextChoices):
    ANNUAL = "annual", "Annual"
    SEMIANNUAL = "semiannual", "Semi-annual"
    QUARTERLY = "quarterly", "Quarterly"
    MONTHLY = "monthly", "Monthly"


class Direction(models.TextChoices):
    INCREASE = "increase", "Higher is better"
    DECREASE = "decrease", "Lower is better"
    NEUTRAL = "neutral", "Neutral / track only"


class IndicatorStatus(models.TextChoices):
    DRAFT = "draft", "Draft"
    ACTIVE = "active", "Active"
    RETIRED = "retired", "Retired"


class Indicator(SoftDeleteModel):
    """A measurable indicator with metadata, baseline and target (Spec §8.4).
    Actual values are entered later via the Data Collection module."""

    code = models.SlugField(max_length=64, unique=True)
    name = models.CharField(max_length=512)
    description = models.TextField(blank=True)
    unit = models.CharField(max_length=64, help_text="e.g. %, count, USD, ratio")
    formula = models.TextField(blank=True)
    direction = models.CharField(
        max_length=16, choices=Direction.choices, default=Direction.INCREASE
    )
    frequency = models.CharField(max_length=16, choices=Frequency.choices, default=Frequency.ANNUAL)

    # Ownership / data-scoping (the RBAC mixin filters on this).
    ministry = models.ForeignKey(
        "organization.Ministry",
        on_delete=models.PROTECT,
        related_name="indicators",
    )

    # Optional links into the planning hierarchy.
    goal = models.ForeignKey(
        "planning.StrategicGoal",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="indicators",
    )
    program = models.ForeignKey(
        "planning.Program",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="indicators",
    )

    baseline_value = models.DecimalField(max_digits=18, decimal_places=4, null=True, blank=True)
    baseline_year = models.PositiveSmallIntegerField(null=True, blank=True)
    target_value = models.DecimalField(max_digits=18, decimal_places=4, null=True, blank=True)
    target_year = models.PositiveSmallIntegerField(null=True, blank=True)

    # Plausible range for recorded values (§8.5 range validation), e.g. 0–100
    # for a percentage. Values outside it are rejected. Blank = no limit.
    valid_min = models.DecimalField(max_digits=18, decimal_places=4, null=True, blank=True)
    valid_max = models.DecimalField(max_digits=18, decimal_places=4, null=True, blank=True)

    disaggregations = models.JSONField(
        default=list,
        blank=True,
        help_text="Subset of indicators.constants.DISAGGREGATION_DIMENSIONS codes.",
    )

    status = models.CharField(
        max_length=16, choices=IndicatorStatus.choices, default=IndicatorStatus.ACTIVE
    )
    is_public = models.BooleanField(
        default=False,
        help_text="Published as open data: definition and values of locked periods.",
    )
    counts_people = models.BooleanField(
        default=False,
        help_text="Numbers of people: small groups are hidden in public data (see units.py).",
    )
    version = models.PositiveIntegerField(default=1)

    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="indicators_created",
    )

    objects = SoftDeleteManager()
    all_objects = AllObjectsManager()

    class Meta:
        ordering = ["code"]

    def __str__(self):
        return f"{self.code} — {self.name}"


class IndicatorTarget(SoftDeleteModel):
    """The target of one year on the way to the indicator's final target
    (SRS IND-003), with the document or decision that set it."""

    indicator = models.ForeignKey(Indicator, on_delete=models.CASCADE, related_name="targets")
    year = models.PositiveSmallIntegerField()
    value = models.DecimalField(max_digits=18, decimal_places=4)
    source = models.CharField(max_length=255)

    objects = SoftDeleteManager()
    all_objects = AllObjectsManager()

    class Meta:
        ordering = ["indicator", "year"]
        constraints = [
            models.UniqueConstraint(
                fields=["indicator", "year"],
                condition=models.Q(is_deleted=False),
                name="uniq_live_indicator_target",
            )
        ]

    def __str__(self):
        return f"{self.indicator.code} {self.year}: {self.value}"

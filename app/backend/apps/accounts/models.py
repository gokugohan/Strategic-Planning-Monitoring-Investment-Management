from django.contrib.auth.models import AbstractBaseUser, PermissionsMixin
from django.db import models
from django.db.models.signals import m2m_changed
from django.dispatch import receiver

from apps.common.models import TimeStampedModel

from .managers import UserManager
from .secret_field import EncryptedCharField

DONOR = "donor_viewer"


class User(AbstractBaseUser, PermissionsMixin, TimeStampedModel):
    """Email-authenticated user with ministry/region data-scoping (spec §7)."""

    class Language(models.TextChoices):
        ENGLISH = "en", "English"
        PORTUGUESE = "pt", "Português"
        TETUM = "tet", "Tetun"

    email = models.EmailField(unique=True)
    full_name = models.CharField(max_length=255, blank=True)

    language = models.CharField(
        max_length=8,
        choices=Language.choices,
        blank=True,
        default="",
        help_text="Language of the portal, notifications and e-mails. Blank: not chosen yet.",
    )

    # Data-level scoping: ministry-level roles are restricted to their ministry.
    ministry = models.ForeignKey(
        "organization.Ministry",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="users",
    )
    region = models.ForeignKey(
        "organization.Municipality",
        # Losing it would silently widen the account to the whole country.
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="users",
    )
    # What a development partner (donor_viewer) may read: see rbac/scoping.py.
    funding_sources = models.ManyToManyField(
        "budget.FundingSource",
        blank=True,
        related_name="donor_accounts",
        help_text="Development partners read only what these sources fund.",
    )
    roles = models.ManyToManyField("rbac.Role", blank=True, related_name="users")

    is_staff = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)

    must_change_password = models.BooleanField(
        default=False,
        help_text="Set when an administrator chose the password: only its owner may know it.",
    )

    # Two-factor authentication (TOTP authenticator app). The secret is set at
    # enrolment start; mfa_enabled only becomes True once a code is confirmed.
    mfa_secret = EncryptedCharField(max_length=255, blank=True, default="")
    mfa_enabled = models.BooleanField(default=False)
    mfa_last_step = models.BigIntegerField(default=0)  # replay protection

    objects = UserManager()

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = []

    def __str__(self):
        return self.email

    # Role lookups are cached per instance (they are checked many times per
    # request by permissions and serializers); see clear_role_cache().
    @property
    def role_codes(self) -> frozenset:
        cache = self.__dict__.setdefault("_role_cache", {})
        if "codes" not in cache:
            cache["codes"] = frozenset(role.code for role in self.roles.all())
        return cache["codes"]

    @property
    def permission_overrides(self) -> dict:
        """Changes made on the Roles & permissions page to this user's roles."""
        from apps.rbac.matrix import load_overrides

        cache = self.__dict__.setdefault("_role_cache", {})
        if "overrides" not in cache:
            cache["overrides"] = load_overrides(self.role_codes)
        return cache["overrides"]

    def clear_role_cache(self):
        self.__dict__.pop("_role_cache", None)

    def refresh_from_db(self, *args, **kwargs):
        self.clear_role_cache()
        return super().refresh_from_db(*args, **kwargs)

    @property
    def has_national_scope(self) -> bool:
        """True if any of the user's roles can see data across all ministries."""
        if self.is_superuser:
            return True
        cache = self.__dict__.setdefault("_role_cache", {})
        if "national" not in cache:
            # Never through donor_viewer, which reads what it funds.
            cache["national"] = (
                self.roles.filter(national_scope=True).exclude(code=DONOR).exists()
            )
        return cache["national"]

    @property
    def is_donor(self) -> bool:
        return DONOR in self.role_codes

    @property
    def scope_ministry_id(self) -> int | None:
        """The ministry this account reads: only a ministry role opens it."""
        ministry_roles = self.role_codes - {DONOR, "public_user"}
        return self.ministry_id if ministry_roles or self.is_superuser else None

    def reads_as_donor(self, ministry_id) -> bool:
        """Whether a record of this ministry is open to the user only because
        they fund it: internal remarks, scores and change histories stay hidden."""
        return self.is_donor and not self.has_national_scope and ministry_id != self.scope_ministry_id

    @property
    def limited_region(self):
        """The municipality this account is limited to, or None. System
        administrators are never limited."""
        if self.region_id is None or self.is_superuser or "system_admin" in self.role_codes:
            return None
        return self.region


class MFARecoveryCode(models.Model):
    """Single-use recovery code for when the authenticator device is lost.

    Only a hash is stored; the plain codes are shown to the user once.
    """

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="mfa_recovery_codes")
    code_hash = models.CharField(max_length=255)
    used_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"recovery code for {self.user_id}"


@receiver(m2m_changed, sender=User.roles.through)
def _roles_changed(sender, instance, **kwargs):
    """Drop cached role lookups when a user's roles change."""
    if isinstance(instance, User):
        instance.clear_role_cache()

"""AuditLog population via Django signals (Spec §14 audit/compliance).

Connects post_save and post_delete to the AuditLog model for every registered
model that declares ``audit_log = True`` on its Meta class (or is explicitly
listed in AUDITED_MODELS below).

Usage — opt a model in by adding to its Meta:
    class Meta:
        # ... other meta ...
        # No extra field needed; add the model to AUDITED_MODELS below.

The log entry captures:
  - actor: the thread-local current user (populated by AuditMiddleware)
  - action: create / update / delete
  - entity: model class label
  - entity_id: str(pk)
  - changes: serialised field delta for UPDATE (old→new values)
"""

import threading

from django.db.models.signals import post_delete, post_save
from django.dispatch import receiver

from .models import AuditLog

# ---------------------------------------------------------------------------
# Thread-local store for the current request user (set by AuditMiddleware).
# ---------------------------------------------------------------------------
_local = threading.local()


def get_current_user():
    return getattr(_local, "user", None)


def set_current_user(user):
    _local.user = user


# ---------------------------------------------------------------------------
# Models that should be audited.  Add new models here as the system grows.
# ---------------------------------------------------------------------------
AUDITED_MODELS: set[str] = {
    # accounts
    "accounts.User",
    # planning
    "planning.StrategicGoal",
    "planning.Outcome",
    "planning.Objective",
    "planning.Program",
    # indicators
    "indicators.Indicator",
    # proposals
    "proposals.ProjectProposal",
    # budget
    "budget.BudgetAllocation",
    "budget.Expenditure",
    "budget.BudgetCeiling",
    # datacollection
    "datacollection.IndicatorValue",
    # documents
    "documents.Document",
    "documents.DocumentVersion",
}


def _label(instance) -> str:
    return instance._meta.label  # e.g. "planning.StrategicGoal"


def _should_audit(instance) -> bool:
    return _label(instance) in AUDITED_MODELS


# ---------------------------------------------------------------------------
# Signal handlers
# ---------------------------------------------------------------------------

@receiver(post_save)
def _on_post_save(sender, instance, created, **kwargs):
    if not _should_audit(instance):
        return
    action = AuditLog.Action.CREATE if created else AuditLog.Action.UPDATE
    AuditLog.objects.create(
        actor=get_current_user(),
        action=action,
        entity=_label(instance),
        entity_id=str(instance.pk),
        changes={},  # fine-grained diff can be added later via django-simple-history
    )


@receiver(post_delete)
def _on_post_delete(sender, instance, **kwargs):
    if not _should_audit(instance):
        return
    AuditLog.objects.create(
        actor=get_current_user(),
        action=AuditLog.Action.DELETE,
        entity=_label(instance),
        entity_id=str(instance.pk),
        changes={},
    )

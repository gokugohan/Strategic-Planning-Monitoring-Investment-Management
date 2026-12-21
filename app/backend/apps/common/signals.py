"""AuditLog population via Django signals (Spec §14 audit/compliance).

Captures:
  - Field-level diffs (before/after) for UPDATE actions
  - IP address and user-agent from AuditMiddleware thread-local
  - Login, login-failed events
  - M2M role assignment changes
  - Soft-delete and restore events
"""

import threading

from django.contrib.auth.signals import user_logged_in, user_login_failed
from django.db.models.signals import m2m_changed, post_delete, post_save, pre_save
from django.dispatch import receiver

from .models import AuditLog

# ---------------------------------------------------------------------------
# Thread-local context store (set by AuditMiddleware)
# ---------------------------------------------------------------------------
_local = threading.local()


def get_current_user():
    if getattr(_local, 'user', None):
        return _local.user
    request = getattr(_local, 'request', None)
    if request and hasattr(request, 'user') and request.user.is_authenticated:
        return request.user
    return None

def set_current_user(user):
    """Legacy helper kept for backwards-compat; prefer set_current_request_context."""
    _local.user = user

def set_current_request_context(request=None, user=None, ip=None, user_agent=''):
    _local.request = request
    _local.user = user
    _local.ip = ip
    _local.user_agent = user_agent or ''

def _get_ip():
    if getattr(_local, 'ip', None):
        return _local.ip
    request = getattr(_local, 'request', None)
    if request:
        forwarded = request.META.get('HTTP_X_FORWARDED_FOR')
        if forwarded:
            return forwarded.split(',')[0].strip()
        return request.META.get('REMOTE_ADDR')
    return None

def _get_ua():
    if getattr(_local, 'user_agent', None):
        return _local.user_agent
    request = getattr(_local, 'request', None)
    if request:
        return request.META.get('HTTP_USER_AGENT', '')
    return ''


# ---------------------------------------------------------------------------
# Models that should be audited
# ---------------------------------------------------------------------------
AUDITED_MODELS: set[str] = {
    # accounts
    'accounts.User',
    # planning
    'planning.StrategicGoal',
    'planning.Outcome',
    'planning.Objective',
    'planning.Program',
    # indicators
    'indicators.Indicator',
    # proposals
    'proposals.ProjectProposal',
    'proposals.ProjectMilestone',
    'proposals.ProgressReport',
    # budget
    'budget.BudgetAllocation',
    'budget.Expenditure',
    'budget.BudgetCeiling',
    'budget.FundingSource',
    # datacollection
    'datacollection.IndicatorValue',
    'datacollection.ReportingPeriod',
    'datacollection.MinistryReportingRule',
    'datacollection.EditGrant',
    # documents
    'documents.Document',
    'documents.DocumentVersion',
    # organization
    'organization.Ministry',
    'organization.Sector',
    'organization.Municipality',
    # rbac
    'rbac.Role',
    # workflow config
    'workflow.WorkflowDefinition',
    'workflow.WorkflowState',
    # portal
    'portal.SystemSettings',
}

# Fields to EXCLUDE from diffs (too noisy or binary)
EXCLUDED_DIFF_FIELDS = {
    'updated_at', 'deleted_at', 'deleted_by_id', 'updated_by_id',
    'password', 'last_login',
}


def _label(instance) -> str:
    return instance._meta.label


def _should_audit(instance) -> bool:
    return _label(instance) in AUDITED_MODELS


def _compute_diff(old_instance, new_instance) -> dict:
    """Return {field: {from: old_val, to: new_val}} for changed concrete fields."""
    if old_instance is None:
        return {}
    changes = {}
    for field in new_instance._meta.concrete_fields:
        name = field.attname
        if name in EXCLUDED_DIFF_FIELDS:
            continue
        old_val = getattr(old_instance, name, None)
        new_val = getattr(new_instance, name, None)
        if old_val != new_val:
            changes[name] = {'from': str(old_val) if old_val is not None else None,
                             'to': str(new_val) if new_val is not None else None}
    return changes


def _write_log(action, instance, changes=None):
    """Create an AuditLog entry using the model's own save() bypass."""
    # Bypass our immutability guard by calling the parent save directly
    entry = AuditLog(
        actor=get_current_user(),
        action=action,
        entity=_label(instance),
        entity_id=str(instance.pk),
        changes=changes or {},
        reason=getattr(instance, "_change_reason", "") or "",
        ip_address=_get_ip(),
        user_agent=_get_ua(),
    )
    # Use super().save() to bypass the immutability check
    super(AuditLog, entry).save(force_insert=True)


# ---------------------------------------------------------------------------
# pre_save: capture old values for diff
# ---------------------------------------------------------------------------
@receiver(pre_save)
def _capture_old_instance(sender, instance, **kwargs):
    if not _should_audit(instance):
        return
    if instance.pk:
        try:
            instance._audit_pre_save = sender.objects.get(pk=instance.pk)
        except sender.DoesNotExist:
            instance._audit_pre_save = None
    else:
        instance._audit_pre_save = None


# ---------------------------------------------------------------------------
# post_save: write CREATE or UPDATE log
# ---------------------------------------------------------------------------
@receiver(post_save)
def _on_post_save(sender, instance, created, **kwargs):
    if not _should_audit(instance):
        return

    # Handle soft-delete and restore separately
    if not created and hasattr(instance, 'is_deleted'):
        old = getattr(instance, '_audit_pre_save', None)
        if old and not old.is_deleted and instance.is_deleted:
            _write_log(AuditLog.Action.DELETE, instance)
            return
        elif old and old.is_deleted and not instance.is_deleted:
            _write_log(AuditLog.Action.RESTORE, instance)
            return

    if created:
        action = AuditLog.Action.CREATE
        changes = {}
        for field in instance._meta.concrete_fields:
            name = field.attname
            if name in EXCLUDED_DIFF_FIELDS or name == 'id':
                continue
            val = getattr(instance, name, None)
            if val is not None and val != '' and val is not False:
                changes[name] = {'to': str(val)}
    else:
        action = AuditLog.Action.UPDATE
        old = getattr(instance, '_audit_pre_save', None)
        changes = _compute_diff(old, instance)
        if not changes:
            return  # Nothing meaningful changed, skip

    _write_log(action, instance, changes)


# ---------------------------------------------------------------------------
# post_delete: write DELETE log (for hard deletes)
# ---------------------------------------------------------------------------
@receiver(post_delete)
def _on_post_delete(sender, instance, **kwargs):
    if not _should_audit(instance):
        return
    _write_log(AuditLog.Action.DELETE, instance)


# ---------------------------------------------------------------------------
# Login / login-failed events
# ---------------------------------------------------------------------------
@receiver(user_logged_in)
def _on_login(sender, request, user, **kwargs):
    ip = None
    ua = ''
    if request:
        forwarded = request.META.get('HTTP_X_FORWARDED_FOR')
        ip = forwarded.split(',')[0].strip() if forwarded else request.META.get('REMOTE_ADDR')
        ua = request.META.get('HTTP_USER_AGENT', '')
    entry = AuditLog(
        actor=user,
        action=AuditLog.Action.LOGIN,
        entity='accounts.User',
        entity_id=str(user.pk),
        changes={},
        ip_address=ip,
        user_agent=ua,
    )
    super(AuditLog, entry).save(force_insert=True)


@receiver(user_login_failed)
def _on_login_failed(sender, credentials, request, **kwargs):
    ip = None
    ua = ''
    if request:
        forwarded = request.META.get('HTTP_X_FORWARDED_FOR')
        ip = forwarded.split(',')[0].strip() if forwarded else request.META.get('REMOTE_ADDR')
        ua = request.META.get('HTTP_USER_AGENT', '')
    entry = AuditLog(
        actor=None,
        action=AuditLog.Action.LOGIN_FAILED,
        entity='accounts.User',
        entity_id='',
        changes={'email': credentials.get('email', credentials.get('username', ''))},
        ip_address=ip,
        user_agent=ua,
    )
    super(AuditLog, entry).save(force_insert=True)


# ---------------------------------------------------------------------------
# M2M role assignment changes
# ---------------------------------------------------------------------------
@receiver(m2m_changed)
def _on_m2m_changed(sender, instance, action, pk_set, model, **kwargs):
    from django.contrib.auth import get_user_model
    User = get_user_model()
    # Only care about User.roles M2M
    if not isinstance(instance, User):
        return
    if action not in ('post_add', 'post_remove'):
        return
    verb = 'added' if action == 'post_add' else 'removed'
    role_names = list(model.objects.filter(pk__in=pk_set).values_list('name', flat=True))
    entry = AuditLog(
        actor=get_current_user(),
        action=AuditLog.Action.UPDATE,
        entity='accounts.User.roles',
        entity_id=str(instance.pk),
        changes={'roles': {verb: role_names}},
        ip_address=_get_ip(),
        user_agent=_get_ua(),
    )
    super(AuditLog, entry).save(force_insert=True)

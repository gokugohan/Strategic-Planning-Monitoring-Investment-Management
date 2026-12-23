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
from rest_framework.throttling import BaseThrottle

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

def client_ip(request):
    """The caller's address. X-Forwarded-For counts only as far as our own
    proxies wrote it (TRUSTED_PROXY_COUNT): the rest can be made up."""
    return BaseThrottle().get_ident(request)

def _get_ip():
    if getattr(_local, 'ip', None):
        return _local.ip
    request = getattr(_local, 'request', None)
    if request:
        return client_ip(request)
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
    'planning.GoalMilestone',
    'planning.GoalProgressUpdate',
    # indicators
    'indicators.Indicator',
    'indicators.IndicatorTarget',
    # proposals
    'proposals.ProjectProposal',
    'proposals.ProjectMilestone',
    'proposals.AppraisalCriterion',
    'proposals.ProposalAppraisal',
    'proposals.ProgressReport',
    'proposals.ProjectPublication',
    # budget
    'budget.BudgetAllocation',
    'budget.Commitment',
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
    'workflow.WorkflowTransition',
    # reporting
    'reporting.SavedReport',
    # portal
    'portal.SystemSettings',
}

# Fields to EXCLUDE from diffs: too noisy.
EXCLUDED_DIFF_FIELDS = {
    'updated_at', 'deleted_at', 'deleted_by_id', 'updated_by_id',
    'last_login', 'mfa_last_step',
}

# Secrets: that they changed is recorded, their value never is.
SECRET_FIELDS = {'password', 'mfa_secret'}
HIDDEN = '[hidden]'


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
        if old_val == new_val:
            continue
        if name in SECRET_FIELDS:
            changes[name] = {'from': HIDDEN if old_val else None, 'to': HIDDEN if new_val else None}
        else:
            changes[name] = {'from': str(old_val) if old_val is not None else None,
                             'to': str(new_val) if new_val is not None else None}
    return changes


def record_event(action, entity, entity_id="", changes=None, *, actor=None, reason=""):
    """Add an entry to the audit log. ``actor`` defaults to the signed-in user."""
    actor = actor or get_current_user()
    return AuditLog.objects.create(
        actor=actor,
        actor_email=actor.email if actor else "",
        action=action,
        entity=entity,
        entity_id=str(entity_id),
        changes=changes or {},
        reason=reason,
        ip_address=_get_ip(),
        user_agent=_get_ua(),
    )


def _write_log(action, instance, changes=None):
    return record_event(
        action,
        _label(instance),
        instance.pk,
        changes,
        reason=getattr(instance, "_change_reason", "") or "",
    )


# ---------------------------------------------------------------------------
# pre_save: capture old values for diff
# ---------------------------------------------------------------------------
@receiver(pre_save)
def _capture_old_instance(sender, instance, **kwargs):
    if not _should_audit(instance):
        return
    # _base_manager also finds deleted records, so that a restore is recorded.
    instance._audit_pre_save = (
        sender._base_manager.filter(pk=instance.pk).first() if instance.pk else None
    )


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
            if name in EXCLUDED_DIFF_FIELDS or name in SECRET_FIELDS or name == 'id':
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
    # The record is gone for good: keep what it contained.
    content = {
        field.attname: {'from': str(value), 'to': None}
        for field in instance._meta.concrete_fields
        if field.attname not in EXCLUDED_DIFF_FIELDS | SECRET_FIELDS
        and (value := getattr(instance, field.attname, None)) not in (None, '')
    }
    _write_log(AuditLog.Action.DELETE, instance, {**content, 'permanent': {'to': 'True'}})


# ---------------------------------------------------------------------------
# Login / login-failed events
# ---------------------------------------------------------------------------
def _request_origin(request):
    """Address and browser of a sign-in request, before a session exists."""
    if not request:
        return {}
    return {
        'ip_address': client_ip(request),
        'user_agent': request.META.get('HTTP_USER_AGENT', ''),
    }


@receiver(user_logged_in)
def _on_login(sender, request, user, **kwargs):
    AuditLog.objects.create(
        actor=user,
        actor_email=user.email,
        action=AuditLog.Action.LOGIN,
        entity='accounts.User',
        entity_id=str(user.pk),
        **_request_origin(request),
    )


@receiver(user_login_failed)
def _on_login_failed(sender, credentials, request, **kwargs):
    changes = {'email': credentials.get('email', credentials.get('username', ''))}
    if credentials.get('reason'):
        changes['reason'] = credentials['reason']
    AuditLog.objects.create(
        action=AuditLog.Action.LOGIN_FAILED,
        entity='accounts.User',
        changes=changes,
        **_request_origin(request),
    )


# ---------------------------------------------------------------------------
# M2M role assignment changes
# ---------------------------------------------------------------------------
@receiver(m2m_changed)
def _on_m2m_changed(sender, instance, action, pk_set, model, **kwargs):
    from django.contrib.auth import get_user_model
    User = get_user_model()
    # What decides a person's access: roles and, for partners, funding sources
    field = {
        User.roles.through: 'roles', User.funding_sources.through: 'funding_sources'
    }.get(sender)
    if field is None or not isinstance(instance, User):
        return
    if action == 'pre_clear':
        verb, names = 'removed', getattr(instance, field).values_list('name', flat=True)
    elif action in ('post_add', 'post_remove'):
        verb = 'added' if action == 'post_add' else 'removed'
        names = model.objects.filter(pk__in=pk_set).values_list('name', flat=True)
    else:
        return
    if names := list(names):
        record_event(
            AuditLog.Action.UPDATE, f'accounts.User.{field}', instance.pk, {field: {verb: names}}
        )

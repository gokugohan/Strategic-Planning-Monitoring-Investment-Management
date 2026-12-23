from django.contrib.contenttypes.models import ContentType
from django.db import transaction as db_transaction

from .models import (
    WorkflowDefinition,
    WorkflowInstance,
    WorkflowState,
    WorkflowTransition,
    WorkflowTransitionLog,
)

# Final approval belongs to the Approver, whatever the configured roles say.
FINAL_APPROVER = "approver"


class TransitionError(Exception):
    """Raised when a transition is invalid or not permitted. ``code`` lets the
    pages show the reason in the user's language."""

    def __init__(self, message: str, code: str):
        super().__init__(message)
        self.code = code


def _user_can(transition: WorkflowTransition, user) -> bool:
    # No exemption here, not even for a superuser.
    if transition.target_state.is_approved:
        return FINAL_APPROVER in user.role_codes
    if getattr(user, "is_superuser", False):
        return True
    required = set(transition.required_roles or [])
    if not required:
        return True
    return bool(set(user.role_codes) & required)


def allowed_roles(transition: WorkflowTransition) -> list[str]:
    """Role codes that may take the step; empty = everyone."""
    return [FINAL_APPROVER] if transition.target_state.is_approved else transition.required_roles


def next_steps(instance: WorkflowInstance):
    """Review steps from the current state, without the author's own."""
    return WorkflowTransition.objects.filter(
        source_state_id=instance.current_state_id, maker_allowed=False
    ).select_related("target_state")


def submitted_instance_ids(user) -> set[int]:
    """Workflows in which ``user`` did a maker step (submitted or resubmitted)."""
    return set(
        WorkflowTransitionLog.objects.filter(
            actor_id=user.pk, transition__maker_allowed=True
        ).values_list("instance_id", flat=True)
    )


def is_maker(instance: WorkflowInstance, user) -> bool:
    """Whether ``user`` created the record or ever submitted it for review."""
    if user.pk is None:
        return False
    if getattr(instance.content_object, "created_by_id", None) == user.pk:
        return True
    return instance.logs.filter(actor_id=user.pk, transition__maker_allowed=True).exists()


def start_workflow(obj, entity_type: str) -> WorkflowInstance | None:
    """Create a WorkflowInstance for ``obj`` using the active definition for
    ``entity_type``, positioned at its initial state. Returns None if no active
    definition exists."""
    definition = WorkflowDefinition.objects.filter(entity_type=entity_type, is_active=True).first()
    if not definition:
        return None
    initial = WorkflowState.objects.filter(definition=definition, is_initial=True).first()
    if not initial:
        return None
    ct = ContentType.objects.get_for_model(obj)
    instance, _ = WorkflowInstance.objects.get_or_create(
        content_type=ct,
        object_id=obj.pk,
        defaults={"definition": definition, "current_state": initial},
    )
    return instance


def role_transitions(instance: WorkflowInstance, user) -> list[WorkflowTransition]:
    """Steps the user's roles allow from the current state, before maker-checker."""
    transitions = WorkflowTransition.objects.filter(
        definition_id=instance.definition_id, source_state_id=instance.current_state_id
    ).select_related("target_state")
    return [t for t in transitions if _user_can(t, user)]


def available_transitions(instance: WorkflowInstance, user) -> list[WorkflowTransition]:
    transitions = role_transitions(instance, user)
    if all(t.maker_allowed for t in transitions) or not is_maker(instance, user):
        return transitions
    return [t for t in transitions if t.maker_allowed]


def _lock_state(instance: WorkflowInstance) -> None:
    """Hold the workflow row until the transaction ends and read its real state,
    so an edit and a submission (or two decisions) cannot cross each other."""
    instance.refresh_from_db(
        fields=["current_state"], from_queryset=WorkflowInstance.objects.select_for_update()
    )


def with_author(instance: WorkflowInstance | None) -> bool:
    """Whether the record is still being written: its state offers the author's
    own step (submit, resubmit). Otherwise it is in review or decided."""
    return (
        instance is None
        or WorkflowTransition.objects.filter(
            definition_id=instance.definition_id,
            source_state_id=instance.current_state_id,
            maker_allowed=True,
        ).exists()
    )


def review_state_ids() -> set[int]:
    """States in which a record waits for somebody other than its author."""
    return set(
        WorkflowState.objects.filter(is_final=False)
        .exclude(outgoing_transitions__maker_allowed=True)
        .values_list("pk", flat=True)
    )


def lock_for_edit(instance: WorkflowInstance | None) -> bool:
    """``with_author`` on the locked row. Call inside a database transaction."""
    if instance is not None:
        _lock_state(instance)
    return with_author(instance)


@db_transaction.atomic
def perform_transition(
    instance: WorkflowInstance, transition_code: str, user, comment: str = ""
) -> WorkflowInstance:
    # The steps cannot be changed while one is being taken (see design.py).
    WorkflowDefinition.objects.select_for_update().get(pk=instance.definition_id)
    _lock_state(instance)
    try:
        transition = WorkflowTransition.objects.get(
            definition_id=instance.definition_id,
            source_state_id=instance.current_state_id,
            code=transition_code,
        )
    except WorkflowTransition.DoesNotExist as exc:
        raise TransitionError(
            f"'{transition_code}' is not a valid transition from the current state.",
            "invalid_step",
        ) from exc

    if not _user_can(transition, user):
        raise TransitionError(
            "You do not have permission to perform this transition.", "not_allowed"
        )
    # Maker-checker: no role is exempt, not even a superuser.
    if not transition.maker_allowed and is_maker(instance, user):
        raise TransitionError(
            "You created or submitted this record, so another person must review it.", "maker"
        )
    comment = (comment or "").strip()
    if transition.comment_required and not comment:
        raise TransitionError(
            "Please write a comment so the author knows the reason.", "comment_required"
        )

    from_state = instance.current_state
    instance.current_state = transition.target_state
    instance.save(update_fields=["current_state", "updated_at"])

    WorkflowTransitionLog.objects.create(
        instance=instance,
        transition=transition,
        from_state=from_state,
        to_state=transition.target_state,
        actor=user if getattr(user, "is_authenticated", False) else None,
        comment=comment,
    )
    return instance

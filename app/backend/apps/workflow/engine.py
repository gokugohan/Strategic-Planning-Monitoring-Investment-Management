from django.contrib.contenttypes.models import ContentType

from .models import (
    WorkflowDefinition,
    WorkflowInstance,
    WorkflowState,
    WorkflowTransition,
    WorkflowTransitionLog,
)


class TransitionError(Exception):
    """Raised when a transition is invalid or not permitted."""


def _user_can(transition: WorkflowTransition, user) -> bool:
    if getattr(user, "is_superuser", False):
        return True
    required = set(transition.required_roles or [])
    if not required:
        return True
    return bool(set(user.role_codes) & required)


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


def available_transitions(instance: WorkflowInstance, user) -> list[WorkflowTransition]:
    transitions = WorkflowTransition.objects.filter(
        definition_id=instance.definition_id, source_state_id=instance.current_state_id
    ).select_related("target_state")
    return [t for t in transitions if _user_can(t, user)]


def perform_transition(
    instance: WorkflowInstance, transition_code: str, user, comment: str = ""
) -> WorkflowInstance:
    try:
        transition = WorkflowTransition.objects.get(
            definition_id=instance.definition_id,
            source_state_id=instance.current_state_id,
            code=transition_code,
        )
    except WorkflowTransition.DoesNotExist as exc:
        raise TransitionError(
            f"'{transition_code}' is not a valid transition from the current state."
        ) from exc

    if not _user_can(transition, user):
        raise TransitionError("You do not have permission to perform this transition.")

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

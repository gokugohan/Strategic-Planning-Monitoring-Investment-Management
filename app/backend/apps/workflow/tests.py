import pytest

from apps.workflow import engine
from apps.workflow.models import WorkflowDefinition, WorkflowState, WorkflowTransition


@pytest.fixture
def simple_workflow(db):
    d = WorkflowDefinition.objects.create(code="t", name="T", entity_type="thing")
    draft = WorkflowState.objects.create(definition=d, code="draft", name="Draft", is_initial=True)
    review = WorkflowState.objects.create(definition=d, code="review", name="Review")
    approved = WorkflowState.objects.create(
        definition=d, code="approved", name="Approved", is_final=True, is_approved=True
    )
    WorkflowTransition.objects.create(
        definition=d,
        code="submit",
        maker_allowed=True,
        name="Submit",
        source_state=draft,
        target_state=review,
        required_roles=["sector_planner"],
    )
    WorkflowTransition.objects.create(
        definition=d,
        code="approve",
        name="Approve",
        source_state=review,
        target_state=approved,
        required_roles=["approver"],
    )
    return d


@pytest.mark.django_db
def test_start_workflow_sets_initial_state(simple_workflow, ministries):
    inst = engine.start_workflow(ministries["mpie"], "thing")
    assert inst is not None
    assert inst.current_state.code == "draft"


@pytest.mark.django_db
def test_permitted_transition_advances_and_logs(simple_workflow, planner_user, ministries):
    inst = engine.start_workflow(ministries["mpie"], "thing")
    engine.perform_transition(inst, "submit", planner_user, comment="ready")
    inst.refresh_from_db()
    assert inst.current_state.code == "review"
    assert inst.logs.count() == 1
    assert inst.logs.first().actor == planner_user


@pytest.mark.django_db
def test_transition_denied_without_role(simple_workflow, planner_user, ministries):
    inst = engine.start_workflow(ministries["mpie"], "thing")
    engine.perform_transition(inst, "submit", planner_user)
    inst.refresh_from_db()
    with pytest.raises(engine.TransitionError):
        engine.perform_transition(inst, "approve", planner_user)


@pytest.mark.django_db
def test_invalid_transition_from_current_state(simple_workflow, planner_user, ministries):
    inst = engine.start_workflow(ministries["mpie"], "thing")
    with pytest.raises(engine.TransitionError):
        engine.perform_transition(inst, "approve", planner_user)


@pytest.mark.django_db
def test_available_transitions_filtered_by_role(simple_workflow, planner_user, ministries):
    inst = engine.start_workflow(ministries["mpie"], "thing")
    avail = engine.available_transitions(inst, planner_user)
    assert [t.code for t in avail] == ["submit"]

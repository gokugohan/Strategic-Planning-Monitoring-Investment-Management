# ruff: noqa: F811 (imported fixtures are used as arguments)
"""Only the Approver gives final approval, after the financial review (Spec §8.7)."""

import importlib
from datetime import timedelta

import pytest
from django.apps import apps
from django.core.management import call_command
from django.utils import timezone

from apps.notifications.models import Notification
from apps.proposals.tasks import remind_stalled_proposals
from apps.workflow.models import WorkflowDefinition, WorkflowInstance, WorkflowTransition

from .test_maker_checker import URL, advance, create, make_user, state, step  # noqa: F401

pytestmark = pytest.mark.django_db


@pytest.fixture
def case(api_client, make_user, step):
    """A proposal waiting for the financial review."""
    from types import SimpleNamespace

    people = SimpleNamespace(
        author=make_user("author", "sector_planner"),
        reviewer=make_user("rev", "reviewer"),
        finance=make_user("fin", "financial_officer"),
        approver=make_user("app", "approver"),
    )
    people.pid = create(api_client, people.author)
    advance(
        step, people.pid, (people.author, "submit"), (people.reviewer, "start_technical"),
        (people.reviewer, "technical_pass"),
    )
    return people


def test_the_financial_officer_reviews_but_does_not_approve(case, step):
    passed = step(case.finance, case.pid, "financial_pass")
    assert passed.status_code == 200
    assert passed.data["current_state_code"] == "final_approval"
    assert (passed.data["is_approved"], passed.data["in_review"]) == (False, True)
    assert passed.data["available_transitions"] == []
    for code in ("final_approve", "request_revision_final", "reject_final"):
        assert step(case.finance, case.pid, code).data["code"] == "not_allowed"
    assert state(case.pid) == "final_approval"
    assert step(case.approver, case.pid, "final_approve").data["is_approved"] is True


def test_nobody_else_reaches_approved(case, make_user, step, client):
    step(case.finance, case.pid, "financial_pass")
    others = [
        make_user("boss", "system_admin", is_superuser=True, is_staff=True),
        make_user("nat", "mpie_planner"), make_user("adm", "system_admin"), case.reviewer,
    ]
    for user in others:
        assert step(user, case.pid, "final_approve").data["code"] == "not_allowed"
    # Not even if the configured roles let them.
    WorkflowTransition.objects.filter(code="final_approve").update(
        required_roles=["financial_officer"]
    )
    assert step(case.finance, case.pid, "final_approve").data["code"] == "not_allowed"
    assert state(case.pid) == "final_approval"
    # The console only shows workflows.
    client.force_login(others[0])
    definition = WorkflowDefinition.objects.get()
    page = f"/console/workflow/workflowdefinition/{definition.pk}/change/"
    assert client.get(page).status_code == 200
    assert client.post(page, {"name": "x"}).status_code == 403


def test_the_reminder_goes_to_whoever_can_act(case, step):
    step(case.finance, case.pid, "financial_pass")
    Notification.objects.all().delete()
    WorkflowInstance.objects.update(updated_at=timezone.now() - timedelta(days=30))
    assert remind_stalled_proposals() == 1
    reminded = set(Notification.objects.values_list("recipient__email", flat=True))
    assert reminded == {"author@test.tl", "app@test.tl"}


# --- databases from before the final step -------------------------------------


@pytest.fixture
def old_workflow(case):
    """The workflow as it was: passing the financial review approved."""
    definition = WorkflowDefinition.objects.get()
    states = {s.code: s for s in definition.states.all()}
    definition.transitions.filter(source_state__code="final_approval").delete()
    definition.transitions.filter(code="financial_pass").update(target_state=states["approved"])
    states["final_approval"].hard_delete()
    for code, order in (("revision_requested", 4), ("approved", 5), ("rejected", 6)):
        definition.states.filter(code=code).update(order=order)
    return definition


def migrate():
    importlib.import_module("apps.workflow.migrations.0005_final_approval").forwards(apps, None)


def test_an_existing_database_gets_the_step(case, old_workflow, step, capsys):
    def shape():
        return (
            list(old_workflow.states.values_list("code", "name", "order", "is_final")),
            sorted(old_workflow.transitions.values_list(
                "code", "source_state__code", "target_state__code", "maker_allowed", "comment_required"
            )),
        )

    logs = WorkflowInstance.objects.get().logs.count()
    migrate()
    migrated = shape()
    migrate()  # a second run changes nothing
    assert shape() == migrated and "NOTE" not in capsys.readouterr().out
    # The proposal that was in financial review goes on.
    assert state(case.pid) == "financial_review"
    assert WorkflowInstance.objects.get().logs.count() == logs
    advance(step, case.pid, (case.finance, "financial_pass"), (case.approver, "final_approve"))
    assert state(case.pid) == "approved"

    WorkflowInstance.objects.all().delete()
    old_workflow.hard_delete()
    call_command("seed_workflows", verbosity=0)
    old_workflow = WorkflowDefinition.objects.get()
    assert (
        list(old_workflow.states.values_list("code", "name", "order", "is_final")),
        sorted(old_workflow.transitions.values_list(
            "code", "source_state__code", "target_state__code", "maker_allowed", "comment_required"
        )),
    ) == migrated


def test_a_customised_workflow_is_reported_and_left_alone(case, old_workflow, step, capsys):
    old_workflow.transitions.filter(code="financial_pass").update(code="minister_signs")
    before = sorted(old_workflow.transitions.values_list("code", flat=True))
    migrate()
    assert "changed by an administrator" in capsys.readouterr().out
    assert sorted(old_workflow.transitions.values_list("code", flat=True)) == before
    # Even then the financial officer alone cannot approve.
    assert step(case.finance, case.pid, "minister_signs").data["code"] == "not_allowed"
    assert step(case.approver, case.pid, "minister_signs").status_code == 200


def test_seeding_again_keeps_changes(case):
    WorkflowTransition.objects.filter(code="technical_pass").update(name="Changed")
    call_command("seed_workflows", verbosity=0)
    assert WorkflowTransition.objects.get(code="technical_pass").name == "Changed"

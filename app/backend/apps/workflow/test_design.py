"""Administrators change the workflow on the page, within limits (SRS CFG-003/004)."""

import copy

import pytest
from django.core.management import call_command

from apps.common.models import AuditLog
from apps.proposals.models import ProjectProposal
from apps.rbac.test_scoping import person

from .engine import perform_transition, start_workflow
from .models import WorkflowDefinition, WorkflowState, WorkflowTransition

pytestmark = pytest.mark.django_db


@pytest.fixture
def world(seeded_roles, ministries):
    from types import SimpleNamespace

    call_command("seed_workflows", verbosity=0)
    mpie = ministries["mpie"]
    return SimpleNamespace(
        mpie=mpie, admin=person("adm@test.tl", "system_admin"),
        author=person("author@test.tl", "sector_planner", mpie),
        reviewer=person("rev@test.tl", "reviewer", mpie),
        finance=person("fin@test.tl", "financial_officer", mpie),
        approver=person("app@test.tl", "approver", mpie),
    )


@pytest.fixture
def page(api_client, world):
    from types import SimpleNamespace

    api_client.force_authenticate(world.admin)
    base = f"/api/portal/workflows/{WorkflowDefinition.objects.get().pk}/"

    def load():
        data = api_client.get(base).data
        code = {s["id"]: s["code"] for s in data["states"]}
        return {
            "version": data["version"], "reason": "New order",
            "states": [{"code": s["code"], "name": s["name"]} for s in data["states"]],
            "transitions": [
                {
                    "id": t["id"], "name": t["name"], "source": code[t["source_state"]],
                    "target": code[t["target_state"]], "required_roles": t["required_roles"],
                    "comment_required": t["comment_required"],
                }
                for t in data["transitions"]
            ],
        }

    def put(body):
        return api_client.put(f"{base}design/", body, format="json")

    return SimpleNamespace(load=load, put=put, base=base, client=api_client)


def codes(response):
    assert response.status_code == 400, response.data
    return {p["code"] for p in response.data["problems"]}


def step(body, name, source=None):
    return next(
        t for t in body["transitions"] if t["name"] == name and source in (None, t["source"])
    )


def proposal(world, *moves):
    record = ProjectProposal.objects.create(
        code=f"p-{ProjectProposal.objects.count()}", title="P", ministry=world.mpie,
        created_by=world.author,
    )
    instance = start_workflow(record, "project_proposal")
    for user, code in moves:
        perform_transition(instance, code, user, "ok")
    return instance


def with_legal_check(body):
    """A new status between financial review and final approval."""
    at = [s["code"] for s in body["states"]].index("final_approval")
    body["states"].insert(at, {"code": "new-1", "name": "Legal check"})
    step(body, "Pass financial review")["target"] = "new-1"
    body["transitions"] += [
        {"name": "Legal check done", "source": "new-1", "target": "final_approval",
         "required_roles": ["reviewer"], "comment_required": False},
        {"name": "Reject", "source": "new-1", "target": "rejected",
         "required_roles": ["reviewer"], "comment_required": True},
    ]
    return body


def test_the_standard_workflow_is_sound(page):
    data = page.client.get(page.base).data
    assert data["problems"] == [] and data["in_use"] == {}
    body = page.load()
    assert page.put({**body, "check_only": True}).data == {"problems": []}


def test_a_new_step_works_without_deployment(page, world):
    running = proposal(
        world, (world.author, "submit"), (world.reviewer, "start_technical"),
        (world.reviewer, "technical_pass"),
    )
    saved = page.put(with_legal_check(page.load()))
    assert saved.status_code == 200, saved.data
    assert [s["code"] for s in saved.data["states"]][3:6] == [
        "financial_review", "legal_check", "final_approval",
    ]
    perform_transition(running, "financial_pass", world.finance)
    assert running.current_state.code == "legal_check"
    perform_transition(running, "legal_check_done", world.reviewer)
    perform_transition(running, "final_approve", world.approver)
    assert running.current_state.is_approved

    entries = AuditLog.objects.filter(reason="New order")
    assert set(entries.values_list("entity", "action")) == {
        ("workflow.WorkflowState", "create"), ("workflow.WorkflowState", "update"),
        ("workflow.WorkflowTransition", "create"), ("workflow.WorkflowTransition", "update"),
    }
    assert all(e.actor == world.admin for e in entries)


def test_checking_saves_nothing(page):
    body = {**with_legal_check(page.load()), "check_only": True}
    assert page.put(body).data == {"problems": []}
    assert not WorkflowState.objects.filter(name="Legal check").exists()


def drop(body, *names):
    body["transitions"] = [t for t in body["transitions"] if t["name"] not in names]


def set_step(name, at=None, **values):
    return lambda body: step(body, name, at).update(values)


def orphan_status(body):
    body["states"].insert(1, {"code": "new-1", "name": "Waiting room"})


def trap(body):
    orphan_status(body)
    step(body, "Submit for review")["target"] = "new-1"


def drop_status(body):
    body["states"] = [s for s in body["states"] if s["code"] != "rejected"]
    body["transitions"] = [t for t in body["transitions"] if t["target"] != "rejected"]


@pytest.mark.parametrize("change,problem", [
    (lambda b: drop(b, "Approve"), "dead_end"),
    (lambda b: drop(b, "Approve"), "no_approval"),
    (set_step("Approve", required_roles=["approver", "financial_officer"]), "approver_only"),
    (set_step("Approve", required_roles=["system_admin"]), "approver_only"),
    (set_step("Pass financial review", target="approved"), "approver_only"),
    (set_step("Pass technical review", required_roles=[]), "no_role"),
    (set_step("Pass technical review", required_roles=["sector_planner"]), "review_role"),
    (set_step("Pass technical review", required_roles=["donor_viewer"]), "review_role"),
    (set_step("Submit for review", required_roles=["reviewer"]), "author_role"),
    (set_step("Submit for review", target="approved"), "author_decides"),
    (set_step("Request revision (final)", comment_required=False), "comment_needed"),
    (set_step("Reject", "submitted", comment_required=False), "comment_needed"),
    (lambda b: drop(b, "Submit for review"), "author_step"),
    (lambda b: drop(b, "Resubmit"), "author_step"),
    (set_step("Resubmit", source="rejected"), "author_step"),
    (set_step("Approve", source="approved", target="rejected"), "after_final"),
    (set_step("Approve", target="nowhere"), "unknown_status"),
    (set_step("Begin technical review", target="submitted"), "same_step"),
    (orphan_status, "not_reached"),
    (trap, "dead_end"),
    (drop_status, "fixed_status"),
    (lambda b: b["states"][1].update(name="draft "), "same_name"),
])
def test_unsound_workflows_are_refused(page, change, problem):
    before = sorted(WorkflowTransition.objects.values_list("pk", "target_state", "required_roles"))
    body = copy.deepcopy(page.load())
    change(body)
    assert problem in codes(page.put(body))
    assert problem in {p["code"] for p in page.put({**body, "check_only": True}).data["problems"]}
    after = sorted(WorkflowTransition.objects.values_list("pk", "target_state", "required_roles"))
    assert after == before


def without_technical_review(body):
    body["states"] = [s for s in body["states"] if s["code"] != "technical_review"]
    body["transitions"] = [t for t in body["transitions"] if t["source"] != "technical_review"]
    step(body, "Begin technical review")["target"] = "financial_review"
    return body


def test_records_in_progress_are_not_stranded(page, world):
    running = proposal(world, (world.author, "submit"), (world.reviewer, "start_technical"))
    assert page.client.get(page.base).data["in_use"] == {"technical_review": 1}
    assert "in_use" in codes(page.put(without_technical_review(page.load())))
    # A step nobody could take now would also hold the proposal back.
    body = page.load()
    for t in body["transitions"]:
        if t["source"] == "technical_review":
            t["required_roles"] = ["me_officer"]
    assert "nobody" in codes(page.put(body))
    # Once the proposal has moved on, the status may go; its history stays.
    perform_transition(running, "technical_pass", world.reviewer)
    assert page.put(without_technical_review(page.load())).status_code == 200
    assert running.logs.count() == 3
    assert running.logs.filter(to_state__code__startswith="technical_review").exists()
    assert proposal(world, (world.author, "submit")).current_state.code == "submitted"


def test_maker_checker_survives_every_change(page, world):
    """What was submitted before the change still tells who the maker is."""
    both = person("both@test.tl", "sector_planner", world.mpie)
    running = proposal(world)
    perform_transition(running, "submit", both)
    body = with_legal_check(page.load())
    step(body, "Submit for review")["name"] = "Send"
    assert page.put(body).status_code == 200
    from apps.rbac.models import Role

    from .engine import TransitionError

    both.roles.add(Role.objects.get(code="reviewer"))
    with pytest.raises(TransitionError) as refused:
        perform_transition(running, "start_technical", both)
    assert refused.value.code == "maker"
    assert set(WorkflowTransition.objects.filter(maker_allowed=True).values_list("code", flat=True)) == {
        "submit", "resubmit",
    }


def test_a_reason_and_the_latest_version_are_needed(page):
    body = page.load()
    step(body, "Approve")["name"] = "Sign"
    assert "reason" in page.put({**body, "reason": " "}).data
    assert page.put(body).status_code == 200
    assert page.put(body).status_code == 409  # somebody saved since


def test_only_administrators(page, world):
    body = page.load()
    for user in (world.author, world.approver, person("nat@test.tl", "mpie_planner")):
        page.client.force_authenticate(user)
        assert page.put(body).status_code == 403
        assert page.client.get(page.base).status_code == 403


def test_a_changed_name_is_not_translated_away():
    from apps.notifications.texts import render

    values = {"code": "P", "title": "T", "state_code": "submitted"}
    assert "Submetida" in render("proposal_status", {**values, "state": "Submitted"}, "pt")[1]
    assert "Inbox" in render("proposal_status", {**values, "state": "Inbox"}, "pt")[1]

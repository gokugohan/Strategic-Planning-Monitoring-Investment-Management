"""Nobody reviews or approves a proposal they created or submitted (SRS maker-checker)."""

import pytest
from django.contrib.auth import get_user_model
from django.core.management import call_command

from apps.proposals.models import ProjectProposal
from apps.rbac.models import Role
from apps.workflow.models import WorkflowTransition

User = get_user_model()
URL = "/api/project-proposals/"
pytestmark = pytest.mark.django_db


@pytest.fixture
def make_user(seeded_roles, ministries):
    call_command("seed_workflows")

    def make(name, *roles, **extra):
        user = User.objects.create_user(
            email=f"{name}@test.tl", password="pass12345", ministry=ministries["mpie"], **extra
        )
        user.roles.set(Role.objects.filter(code__in=roles))
        return user

    return make


@pytest.fixture
def step(api_client):
    def do(user, pid, code, comment="Because."):
        api_client.force_authenticate(user)
        return api_client.post(
            f"{URL}{pid}/transition/", {"transition": code, "comment": comment}, format="json"
        )

    return do


def create(api_client, user, code="P-1"):
    api_client.force_authenticate(user)
    resp = api_client.post(URL, {"code": code, "title": "Road"}, format="json")
    assert resp.status_code == 201, resp.data
    return resp.data["id"]


def advance(step, pid, *moves):
    for user, code in moves:
        resp = step(user, pid, code)
        assert resp.status_code == 200, resp.data


def state(pid):
    return ProjectProposal.objects.get(pk=pid).instance.current_state.code


def test_author_with_approver_role_cannot_approve(api_client, make_user, step):
    both = make_user("both", "sector_planner", "approver")
    reviewer, other = make_user("rev", "reviewer"), make_user("app", "approver")
    pid = create(api_client, both)
    advance(
        step, pid, (both, "submit"), (reviewer, "start_technical"), (reviewer, "technical_pass")
    )

    for code in ("financial_pass", "reject_financial", "request_revision_fin"):
        resp = step(both, pid, code)
        assert resp.status_code == 400
        assert "another person" in resp.data["detail"]
        assert resp.data["code"] == "maker"
    assert state(pid) == "financial_review"

    row = api_client.get(f"{URL}{pid}/").data
    assert row["available_transitions"] == []
    assert row["needs_other_reviewer"] is True

    advance(step, pid, (other, "financial_pass"))
    assert step(both, pid, "final_approve").data["code"] == "maker"
    advance(step, pid, (other, "final_approve"))
    assert state(pid) == "approved"


def test_author_cannot_do_technical_review(api_client, make_user, step):
    both = make_user("both", "sector_planner", "reviewer")
    pid = create(api_client, both)
    advance(step, pid, (both, "submit"))
    assert step(both, pid, "start_technical").status_code == 400
    assert step(both, pid, "reject_submitted").status_code == 400


def test_submitting_for_a_colleague_also_counts(api_client, make_user, step):
    author = make_user("author", "sector_planner")
    submitter = make_user("sub", "sector_planner", "reviewer")
    pid = create(api_client, author)
    resp = step(submitter, pid, "submit")
    assert resp.status_code == 200
    # The reply already hides the steps the submitter just lost.
    assert resp.data["available_transitions"] == []
    assert resp.data["needs_other_reviewer"] is True
    assert step(submitter, pid, "start_technical").status_code == 400


def test_superuser_is_not_exempt(api_client, make_user, step):
    boss = make_user("boss", "system_admin", is_superuser=True)
    pid = create(api_client, boss)
    advance(step, pid, (boss, "submit"))
    assert step(boss, pid, "start_technical").status_code == 400


def test_author_can_resubmit_after_revision(api_client, make_user, step):
    author, reviewer = make_user("author", "sector_planner"), make_user("rev", "reviewer")
    pid = create(api_client, author)
    advance(
        step,
        pid,
        (author, "submit"),
        (reviewer, "start_technical"),
        (reviewer, "request_revision_tech"),
        (author, "resubmit"),
    )
    assert state(pid) == "submitted"


def test_list_marks_only_own_submissions(api_client, make_user, step):
    both = make_user("both", "sector_planner", "reviewer")
    author = make_user("author", "sector_planner")
    for user, code in ((both, "MINE"), (author, "THEIRS")):
        advance(step, create(api_client, user, code), (user, "submit"))
    api_client.force_authenticate(both)
    rows = {r["code"]: r for r in api_client.get(URL).data["results"]}
    assert rows["MINE"]["needs_other_reviewer"] is True
    assert rows["MINE"]["available_transitions"] == []
    assert rows["THEIRS"]["needs_other_reviewer"] is False
    assert {t["code"] for t in rows["THEIRS"]["available_transitions"]} == {
        "start_technical",
        "reject_submitted",
    }


def test_plain_author_sees_no_reviewer_note(api_client, make_user, step):
    author = make_user("author", "sector_planner")
    pid = create(api_client, author)
    assert step(author, pid, "submit").data["needs_other_reviewer"] is False


def test_only_author_steps_are_open_to_makers(make_user):
    codes = WorkflowTransition.objects.filter(maker_allowed=True).values_list("code", flat=True)
    assert set(codes) == {"submit", "resubmit"}


def test_console_cannot_change_state_or_history(client, make_user):
    boss = make_user("boss", "system_admin", is_superuser=True, is_staff=True)
    client.force_login(boss)
    for name in ("workflowinstance", "workflowtransitionlog", "workflowdefinition"):
        assert client.get(f"/console/workflow/{name}/add/").status_code == 403

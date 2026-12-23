# ruff: noqa: F811 (imported fixtures are used as arguments)
"""A revision request or a rejection must tell the author why."""

import pytest

from apps.notifications.models import Notification
from apps.proposals.models import ProjectProposal
from apps.workflow.models import WorkflowTransition

from .test_maker_checker import advance, create, make_user, step  # noqa: F401

pytestmark = pytest.mark.django_db

PATHS = {
    "reject_submitted": [],
    "request_revision_tech": ["start_technical"],
    "reject_technical": ["start_technical"],
    "request_revision_fin": ["start_technical", "technical_pass"],
    "reject_financial": ["start_technical", "technical_pass"],
    "request_revision_final": ["start_technical", "technical_pass", "financial_pass"],
    "reject_final": ["start_technical", "technical_pass", "financial_pass"],
}


@pytest.mark.parametrize("decision", PATHS)
def test_decision_needs_a_comment(api_client, make_user, step, decision):
    author = make_user("author", "sector_planner")
    checker = make_user("checker", "reviewer", "approver")
    pid = create(api_client, author)
    advance(step, pid, (author, "submit"), *[(checker, code) for code in PATHS[decision]])
    before = ProjectProposal.objects.get(pk=pid).instance.current_state

    for blank in ("", "  \n "):
        resp = step(checker, pid, decision, blank)
        assert resp.status_code == 400
        assert "comment" in resp.data["detail"]
        assert resp.data["code"] == "comment_required"
    assert ProjectProposal.objects.get(pk=pid).instance.current_state == before

    assert step(checker, pid, decision, "Cost is not explained.").status_code == 200
    instance = ProjectProposal.objects.get(pk=pid).instance
    assert instance.logs.first().comment == "Cost is not explained."
    latest = Notification.objects.filter(recipient=author).order_by("-pk").first()
    assert "Cost is not explained." in latest.message


def test_other_steps_need_no_comment(api_client, make_user, step):
    author, checker = make_user("author", "sector_planner"), make_user("checker", "reviewer")
    pid = create(api_client, author)
    assert step(author, pid, "submit", "").status_code == 200
    resp = step(checker, pid, "start_technical", "")
    assert resp.status_code == 200
    flags = {t["code"]: t["comment_required"] for t in resp.data["available_transitions"]}
    assert flags == {
        "technical_pass": False,
        "request_revision_tech": True,
        "reject_technical": True,
    }


def test_every_decision_in_the_standard_workflow_is_marked(make_user):
    codes = WorkflowTransition.objects.filter(comment_required=True).values_list("code", flat=True)
    assert set(codes) == set(PATHS)

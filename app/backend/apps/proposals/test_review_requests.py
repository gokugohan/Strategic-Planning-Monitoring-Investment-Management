# ruff: noqa: F811 (imported fixtures are used as arguments)
"""Reviewers and Approvers are told when a proposal reaches them."""

from types import SimpleNamespace

import pytest

from apps.notifications.models import Notification
from apps.workflow.models import WorkflowTransition

from .test_maker_checker import advance, create, make_user, step  # noqa: F401

pytestmark = pytest.mark.django_db


@pytest.fixture
def case(make_user, api_client, ministries):
    people = SimpleNamespace(
        author=make_user("author", "sector_planner"),
        reviewer=make_user("rev", "reviewer"),
        other=make_user("rev2", "reviewer"),
        health=make_user("hrev", "reviewer"),
        finance=make_user("fin", "financial_officer"),
        approver=make_user("app", "approver"),
        both=make_user("both", "reviewer", "approver"),
    )
    people.health.ministry = ministries["moh"]
    people.health.save()
    make_user("gone", "reviewer", "approver", is_active=False)
    people.pid = create(api_client, people.author)
    return people


@pytest.fixture
def told(case, step):
    """Take a step; who was asked to act by it, as {name: template}."""

    def do(user, code):
        Notification.objects.all().delete()
        advance(step, case.pid, (user, code))
        notes = Notification.objects.exclude(recipient=case.author)
        names = [n.recipient.email.split("@")[0] for n in notes]
        assert len(names) == len(set(names))  # one message each
        return {
            name: n.template.removeprefix("proposal_") for name, n in zip(names, notes, strict=True)
        }

    return do


def test_each_step_asks_the_people_whose_turn_it_is(case, told, mailoutbox):
    # Not the reviewer of another ministry, nor the Approver, who could only reject.
    assert told(case.author, "submit") == {"rev": "review", "rev2": "review", "both": "review"}
    assert {m.to[0] for m in mailoutbox} == {"rev@test.tl", "rev2@test.tl", "both@test.tl"}
    # Still with the reviewers: no second message.
    assert told(case.reviewer, "start_technical") == {}
    assert told(case.reviewer, "technical_pass") == {"fin": "review"}
    assert told(case.finance, "financial_pass") == {
        "app": "final_approval", "both": "final_approval",
    }
    assert Notification.objects.filter(url="/appraisal/reviews").count() == 2
    assert told(case.approver, "final_approve") == {}


def test_a_resubmission_asks_the_reviewers_again(case, told):
    told(case.author, "submit")
    told(case.reviewer, "start_technical")
    assert told(case.reviewer, "request_revision_tech") == {}
    assert told(case.author, "resubmit") == {"rev": "review", "rev2": "review", "both": "review"}


def test_whoever_did_the_step_before_is_not_told(case, told):
    told(case.author, "submit")
    told(case.reviewer, "start_technical")
    told(case.reviewer, "technical_pass")
    assert told(case.approver, "financial_pass") == {"both": "final_approval"}


def test_an_approver_who_wrote_the_proposal_is_not_told(case, make_user, told, api_client):
    case.author = make_user("boss", "sector_planner", "approver")
    case.pid = create(api_client, case.author, "P-2")
    told(case.author, "submit")
    told(case.reviewer, "start_technical")
    told(case.reviewer, "technical_pass")
    told(case.finance, "financial_pass")
    asked = Notification.objects.filter(template="proposal_final_approval")
    assert set(asked.values_list("recipient__email", flat=True)) == {"app@test.tl", "both@test.tl"}


def test_it_follows_the_configured_steps(case, told):
    # The Approver alone does the financial review.
    WorkflowTransition.objects.filter(source_state__code="financial_review").update(
        required_roles=["approver"]
    )
    told(case.author, "submit")
    told(case.reviewer, "start_technical")
    assert told(case.reviewer, "technical_pass") == {"app": "review", "both": "review"}


@pytest.fixture
def planner(make_user):
    return make_user("nat", "mpie_planner")


def without_reviewers(case):
    for user in (case.reviewer, case.other, case.both):
        user.is_active = False
        user.save()


def test_planners_are_told_only_if_the_ministry_has_no_reviewer(case, told, planner):
    assert "nat" not in told(case.author, "submit")
    told(case.reviewer, "start_technical")
    told(case.reviewer, "request_revision_tech")
    without_reviewers(case)  # a reviewer of another ministry remains
    assert told(case.author, "resubmit") == {"nat": "review"}
    assert told(planner, "start_technical") == {}
    assert told(planner, "technical_pass") == {"fin": "review"}
    assert told(case.finance, "financial_pass") == {"app": "final_approval"}


def test_planners_are_told_if_the_only_reviewer_wrote_it(
    case, told, planner, make_user, api_client
):
    without_reviewers(case)
    case.author = make_user("own", "sector_planner", "reviewer")
    case.pid = create(api_client, case.author, "P-2")
    assert told(case.author, "submit") == {"nat": "review"}


def test_planners_who_may_not_review_are_not_told(case, told, planner):
    without_reviewers(case)
    WorkflowTransition.objects.filter(code="start_technical").update(required_roles=["reviewer"])
    assert told(case.author, "submit") == {}

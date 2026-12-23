"""Scoring of proposals: advice to whoever decides, never a decision itself."""

import pytest

from apps.accounts.models import User
from apps.common.models import AuditLog

from .models import AppraisalCriterion
from .test_maker_checker import URL, advance, create, make_user, state, step  # noqa: F401

pytestmark = pytest.mark.django_db
CRITERIA = "/api/portal/appraisal-criteria/"


@pytest.fixture
def matrix(db):
    return [
        AppraisalCriterion.objects.create(name="Relevance", weight=30, order=1),
        AppraisalCriterion.objects.create(name="Risk", weight=10, order=2),
    ]


def answer(matrix, *scores, **extra):
    return {
        "scores": [
            {"criterion": c.pk, "score": s, "comment": "ok"}
            for c, s in zip(matrix, scores, strict=False)
        ],
        "recommendation": "approve",
        "comment": "Sound proposal.",
        **extra,
    }


@pytest.fixture
def case(api_client, make_user, step, matrix):  # noqa: F811
    from types import SimpleNamespace

    people = SimpleNamespace(
        author=make_user("author", "sector_planner"),
        reviewer=make_user("rev", "reviewer"),
        second=make_user("rev2", "reviewer"),
        approver=make_user("app", "approver"),
        colleague=make_user("data", "data_provider"),
    )
    people.pid = create(api_client, people.author)
    advance(step, people.pid, (people.author, "submit"), (people.reviewer, "start_technical"))
    people.url = f"{URL}{people.pid}/appraisal/"

    def put(user, body):
        api_client.force_authenticate(user)
        return api_client.put(people.url, body, format="json")

    def get(user):
        api_client.force_authenticate(user)
        return api_client.get(people.url)

    people.put, people.get = put, get
    return people


def test_the_total_follows_the_weights_and_reaches_the_approver(case, matrix):
    first = case.put(case.reviewer, answer(matrix, 5, 1))
    assert first.status_code == 200, first.data
    assert first.data["average"] == 80.0  # (5*30 + 1*10) / (5*40)
    case.put(case.second, answer(matrix, 3, 3, recommendation="revise"))
    seen = case.get(case.approver).data
    assert (seen["average"], seen["counted"], seen["may_score"]) == (70.0, 2, True)
    assert [a["recommendation"] for a in seen["appraisals"]] == ["approve", "revise"]
    assert AuditLog.objects.filter(entity="proposals.ProposalAppraisal").count() == 2


def test_changing_the_matrix_keeps_the_scores_given(case, matrix):
    case.put(case.reviewer, answer(matrix, 5, 1))
    matrix[0].weight = 1
    matrix[0].save()
    assert case.get(case.approver).data["appraisals"][0]["total"] == 80.0


def test_a_score_does_not_decide(case, matrix, step):  # noqa: F811
    case.put(case.reviewer, answer(matrix, 0, 0, recommendation="reject"))
    advance(step, case.pid, (case.reviewer, "technical_pass"), (case.approver, "financial_pass"))
    advance(step, case.pid, (case.approver, "final_approve"))
    assert state(case.pid) == "approved"
    # Decided: nothing more to score, but the approver still reads it.
    assert case.put(case.reviewer, answer(matrix, 5, 5)).status_code == 403
    assert case.get(case.approver).data["average"] == 0.0


def test_who_may_not_score_or_read(case, matrix):
    case.put(case.reviewer, answer(matrix, 5, 5))
    for user in (case.author, case.colleague):
        assert case.put(user, answer(matrix, 5, 5)).status_code == 403
        assert case.get(user).status_code == 403


def test_the_author_with_a_reviewer_role_may_not(case, matrix):
    from apps.rbac.models import Role

    case.author.roles.add(Role.objects.get(code="reviewer"))
    author = User.objects.get(pk=case.author.pk)
    assert case.put(author, answer(matrix, 5, 5)).status_code == 403
    assert case.get(author).status_code == 403


@pytest.mark.parametrize(
    "wrong",
    [{"comment": " "}, {"recommendation": ""}, {"recommendation": "maybe"}, {"scores": []}],
)
def test_an_incomplete_appraisal_is_refused(case, matrix, wrong):
    assert case.put(case.reviewer, answer(matrix, 5, 5, **wrong)).status_code == 400


def test_every_criterion_once_within_the_scale(case, matrix):
    assert case.put(case.reviewer, answer(matrix, 5)).status_code == 400
    assert case.put(case.reviewer, answer(matrix, 5, 6)).status_code == 400
    double = answer(matrix, 5, 5)
    double["scores"].append(double["scores"][0])
    assert case.put(case.reviewer, double).status_code == 400


def test_a_declared_conflict_takes_the_scores_away(case, matrix):
    case.put(case.reviewer, answer(matrix, 5, 5))
    result = case.put(case.reviewer, answer(matrix, 5, 5, conflict="My brother's company")).data
    assert result["average"] is None
    [row] = result["appraisals"]
    assert (row["scores"], row["total"], row["conflict"]) == ([], None, "My brother's company")


def test_scores_of_an_earlier_version_do_not_count(case, matrix, step):  # noqa: F811
    case.put(case.reviewer, answer(matrix, 5, 5))
    advance(
        step, case.pid, (case.reviewer, "request_revision_tech"), (case.author, "resubmit"),
        (case.reviewer, "start_technical"),
    )
    seen = case.get(case.approver).data
    assert seen["average"] is None and seen["appraisals"][0]["outdated"] is True
    assert case.put(case.reviewer, answer(matrix, 4, 4)).data["average"] == 80.0


def test_only_administrators_define_the_matrix(api_client, admin_user, planner_user):
    api_client.force_authenticate(planner_user)
    assert api_client.post(CRITERIA, {"name": "x", "weight": 5}).status_code == 403
    api_client.force_authenticate(admin_user)
    assert api_client.post(CRITERIA, {"name": "x", "weight": 0}).status_code == 400
    assert len(api_client.post(f"{CRITERIA}propose/").data) == 9
    assert api_client.post(f"{CRITERIA}propose/").status_code == 400

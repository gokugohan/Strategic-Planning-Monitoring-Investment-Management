# ruff: noqa: F811 (imported fixtures are used as arguments)
"""A submitted proposal stays exactly as submitted unless a revision is requested."""

import pytest

from apps.proposals.models import ProjectProposal
from apps.workflow import engine

from .test_maker_checker import URL, advance, create, make_user, step  # noqa: F401

pytestmark = pytest.mark.django_db

SUBMITTED = ["submit"]
IN_TECHNICAL = [*SUBMITTED, "start_technical"]
IN_FINANCIAL = [*IN_TECHNICAL, "technical_pass"]


@pytest.fixture
def people(make_user):
    return {
        "author": make_user("author", "sector_planner"),
        "reviewer": make_user("rev", "reviewer"),
        "approver": make_user("app", "approver"),
        "boss": make_user("boss", "system_admin", is_superuser=True, is_staff=True),
    }


def who(people, code):
    if code in ("submit", "resubmit"):
        return people["author"]
    return people["approver"] if code in ("financial_pass", "final_approve") else people["reviewer"]


def attempts(api_client, user, pid):
    """Status codes of every way to change the proposal."""
    api_client.force_authenticate(user)
    return {
        "patch": api_client.patch(f"{URL}{pid}/", {"estimated_cost": "999"}, format="json"),
        "put": api_client.put(f"{URL}{pid}/", {"code": "P-1", "title": "Changed"}, format="json"),
        "location": api_client.post(
            f"{URL}{pid}/set_location/", {"latitude": -8.5, "longitude": 125.5}, format="json"
        ),
    }


@pytest.mark.parametrize(
    "moves",
    [
        SUBMITTED,
        IN_TECHNICAL,
        IN_FINANCIAL,
        [*IN_FINANCIAL, "financial_pass"],
        [*IN_FINANCIAL, "financial_pass", "final_approve"],
        [*SUBMITTED, "reject_submitted"],
    ],
    ids=["submitted", "technical", "financial", "final", "approved", "rejected"],
)
def test_locked_for_everyone(api_client, people, step, moves):
    pid = create(api_client, people["author"])
    advance(step, pid, *[(who(people, m), m) for m in moves])
    for name in ("author", "boss"):
        for how, resp in attempts(api_client, people[name], pid).items():
            assert resp.status_code == 409, (name, how, resp.data)
            assert "requests a revision" in resp.data["detail"]
    assert api_client.delete(f"{URL}{pid}/").status_code == 409  # as administrator
    proposal = ProjectProposal.objects.get(pk=pid)
    assert (proposal.title, proposal.estimated_cost, proposal.latitude) == ("Road", None, None)


def test_open_as_draft_and_after_revision_request(api_client, people, step):
    author = people["author"]
    pid = create(api_client, author)
    assert {r.status_code for r in attempts(api_client, author, pid).values()} == {200}

    moves = [*IN_TECHNICAL, "request_revision_tech"]
    advance(step, pid, *[(who(people, m), m) for m in moves])
    assert {r.status_code for r in attempts(api_client, author, pid).values()} == {200}

    advance(step, pid, (author, "resubmit"))
    assert {r.status_code for r in attempts(api_client, author, pid).values()} == {409}


def test_draft_can_be_deleted_by_administrator(api_client, people):
    pid = create(api_client, people["author"])
    api_client.force_authenticate(people["boss"])
    assert api_client.delete(f"{URL}{pid}/").status_code == 204


def test_role_check_comes_before_the_lock(api_client, people, step):
    pid = create(api_client, people["author"])
    advance(step, pid, (people["author"], "submit"))
    api_client.force_authenticate(people["approver"])
    assert api_client.patch(f"{URL}{pid}/", {"title": "x"}, format="json").status_code == 403


def test_decision_on_an_outdated_copy_uses_the_real_state(api_client, people, step):
    """Two people acting at once: the second sees the state the first one left."""
    pid = create(api_client, people["author"])
    advance(step, pid, (people["author"], "submit"))
    stale = ProjectProposal.objects.get(pk=pid).instance
    advance(step, pid, (people["reviewer"], "reject_submitted"))
    with pytest.raises(engine.TransitionError):
        engine.perform_transition(stale, "start_technical", people["reviewer"])
    assert ProjectProposal.objects.get(pk=pid).instance.current_state.code == "rejected"


def test_console_locks_submitted_proposals(api_client, client, people, step):
    pid = create(api_client, people["author"])
    client.force_login(people["boss"])
    page = f"/console/proposals/projectproposal/{pid}/"
    assert b'name="_save"' in client.get(f"{page}change/").content
    advance(step, pid, (people["author"], "submit"))
    assert b'name="_save"' not in client.get(f"{page}change/").content
    assert client.post(f"{page}change/", {"title": "x"}).status_code == 403
    assert client.post(f"{page}delete/", {"post": "yes"}).status_code == 403


def can_edit(api_client, user, pid):
    api_client.force_authenticate(user)
    return api_client.get(f"{URL}{pid}/").data["can_edit"]


def test_can_edit_flag_matches_what_the_api_accepts(api_client, make_user, people, step):
    clerk = make_user("clerk", "data_provider")
    users = [clerk, *people.values()]
    for author, code in ((people["author"], "A"), (clerk, "B")):
        pid = create(api_client, author, code)
        for submitted in (False, True):
            if submitted:
                advance(step, pid, (author, "submit"))
            for user in users:
                flag = can_edit(api_client, user, pid)
                resp = api_client.patch(f"{URL}{pid}/", {"title": "Road"}, format="json")
                assert flag == (resp.status_code == 200), (user.email, submitted, resp.data)
                assert not (submitted and flag)
    # Colleagues with the data provider role edit only what they created.
    assert not can_edit(api_client, clerk, create(api_client, people["author"], "C"))
    assert can_edit(api_client, clerk, create(api_client, clerk, "D"))

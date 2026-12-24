# ruff: noqa: F811 (imported fixtures are used as arguments)
"""Approved projects become public only by an explicit step (Spec §8.7 "Published")."""

import pytest

from apps.accounts.models import User
from apps.common.models import AuditLog
from apps.organization.models import Municipality
from apps.proposals.models import ProjectProposal
from apps.rbac.models import Role
from apps.workflow.models import WorkflowInstance

from .models import ProjectPublication
from .test_maker_checker import advance, create, make_user, step  # noqa: F401

pytestmark = pytest.mark.django_db
OPEN = "/api/open-data/projects/"


@pytest.fixture
def case(api_client, make_user, step, ministries):
    from types import SimpleNamespace

    def national(name):
        user = User.objects.create_user(email=f"{name}@test.tl", password="pass12345")
        user.roles.add(Role.objects.get(code="mpie_planner"))
        return user

    people = SimpleNamespace(
        author=make_user("author", "sector_planner"),
        reviewer=make_user("rev", "reviewer"), finance=make_user("fin", "financial_officer"),
        approver=make_user("app", "approver"), national=national("nat"), second=national("nat2"),
    )
    people.pid = create(api_client, people.author)
    ProjectProposal.objects.filter(pk=people.pid).update(
        description="INTERNAL", feasibility_notes="INTERNAL", estimated_cost=777,
        latitude="-8.5", longitude="125.5",
        municipality=Municipality.objects.create(code="aileu", name="Aileu"),
    )
    people.steps = [
        (people.author, "submit"), (people.reviewer, "start_technical"),
        (people.reviewer, "technical_pass"), (people.finance, "financial_pass"),
        (people.approver, "final_approve"),
    ]
    people.url = f"/api/projects/{people.pid}/publication/"

    def call(user, method, body=None):
        api_client.force_authenticate(user)
        return getattr(api_client, method)(people.url, body, format="json")

    def public():
        api_client.force_authenticate(None)
        return api_client.get(OPEN).json()["rows"]

    people.call, people.public = call, public
    return people


@pytest.fixture
def written(case, step):
    advance(step, case.pid, *case.steps)
    assert case.call(case.author, "put", {"summary": "A new road."}).status_code == 200
    return case


def test_nothing_is_public_by_itself(case, step):
    advance(step, case.pid, *case.steps[:-1])
    assert case.call(case.author, "put", {"summary": "x"}).status_code == 404  # not approved yet
    advance(step, case.pid, case.steps[-1])
    assert case.public() == []
    assert case.call(case.author, "put", {"summary": "A new road."}).data["can_publish"] is False
    assert case.public() == []


def test_only_the_named_fields_become_public(written):
    published = written.call(written.national, "post", {"action": "publish"})
    assert published.status_code == 200 and published.data["published_at"]
    row = written.public()[0]
    day = row.pop("published_on")
    assert day and row == {
        "code": "P-1", "title": "Road", "summary": "A new road.",
        "ministry": ProjectProposal.objects.get().ministry.name, "municipality": "Aileu",
    }
    entry = AuditLog.objects.filter(entity="proposals.ProjectPublication").first()
    assert entry.action == "update" and entry.actor == written.national


def test_who_may_publish(written, make_user):
    auditor = make_user("aud", "auditor")
    for user in (written.author, written.approver, written.finance, auditor):
        assert written.call(user, "post", {"action": "publish"}).status_code == 403
        assert written.call(user, "post", {"action": "withdraw", "reason": "x"}).status_code == 403
    # Whoever wrote the text does not publish it: no exemption, not for a superuser.
    boss = make_user("boss", "system_admin", is_superuser=True)
    for user in (written.national, boss):
        assert written.call(user, "put", {"summary": f"By {user}"}).data["needs_other_publisher"]
        assert "another person" in str(written.call(user, "post", {"action": "publish"}).data)
    assert written.public() == []


def test_the_author_of_the_proposal_does_not_publish_it(case, step, api_client):
    case.author.roles.add(Role.objects.get(code="mpie_planner"))
    advance(step, case.pid, *case.steps)
    case.call(case.national, "put", {"summary": "By a colleague."})
    assert case.call(case.author, "post", {"action": "publish"}).status_code == 403
    assert case.call(case.second, "post", {"action": "publish"}).status_code == 200


def test_changing_or_withdrawing_takes_it_off(written):
    written.call(written.national, "post", {"action": "publish"})
    written.call(written.author, "put", {"summary": "A new road."})  # the same: nothing changes
    assert len(written.public()) == 1
    written.call(written.author, "put", {"summary": "A longer road."})
    assert written.public() == []
    written.call(written.national, "post", {"action": "publish"})
    assert written.call(written.second, "post", {"action": "withdraw"}).status_code == 400
    assert len(written.public()) == 1
    done = written.call(written.second, "post", {"action": "withdraw", "reason": "Wrong place"})
    assert done.status_code == 200 and written.public() == []
    assert AuditLog.objects.filter(reason="Wrong place").exists()


def test_a_project_that_is_no_longer_approved_or_deleted_is_not_public(written):
    written.call(written.national, "post", {"action": "publish"})
    instance = WorkflowInstance.objects.get()
    approved = instance.current_state
    instance.current_state = instance.definition.states.get(code="draft")
    instance.save()
    assert written.public() == []
    instance.current_state = approved
    instance.save()
    ProjectProposal.objects.get().delete()
    assert written.public() == []
    # Restored, it needs its text and the step again.
    ProjectProposal.all_objects.get().restore()
    assert written.public() == []
    assert written.call(written.author, "put", {"summary": "A new road."}).status_code == 200
    assert ProjectPublication.objects.get().published_at is None


def test_other_ministries_and_partners(written, make_user, ministries):
    outsider = make_user("out", "sector_planner")
    outsider.ministry = ministries["moh"]
    outsider.save()
    assert written.call(outsider, "get").status_code == 404
    donor = make_user("don", "donor_viewer")
    donor.ministry = None
    donor.save()
    assert written.call(donor, "get").status_code in (403, 404)


def test_the_planner_is_told_what_waits(written, api_client):
    def waiting(user):
        api_client.force_authenticate(user)
        actions = api_client.get("/api/dashboard/summary/").data["actions"]
        return {a["key"]: a["count"] for a in actions}.get("publication", 0)

    assert waiting(written.national) == 1
    assert waiting(written.author) == 0


ALL = "/api/projects/publications/"


def _waiting(api_client, user):
    api_client.force_authenticate(user)
    rows = api_client.get(ALL).json()["rows"]
    return [{"project": r["project"], "prepared_at": r["prepared_at"]} for r in rows]


def test_all_waiting_texts_are_published_together(written, api_client):
    texts = _waiting(api_client, written.national)
    assert [t["project"] for t in texts] == [written.pid]
    done = api_client.post(ALL, {"texts": texts}, format="json")
    assert done.json() == {"published": 1, "skipped": 0}
    assert ProjectPublication.objects.get().published_by == written.national
    assert len(written.public()) == 1 and _waiting(api_client, written.national) == []
    entry = AuditLog.objects.filter(entity="proposals.ProjectPublication").first()
    assert entry.action == "update" and entry.actor == written.national


def test_together_needs_another_person_too(written, api_client, make_user):
    texts = _waiting(api_client, written.national)
    for user in (written.author, written.approver, make_user("aud", "auditor")):
        assert _waiting(api_client, user) == []
        assert api_client.post(ALL, {"texts": texts}, format="json").status_code == 403
    # The author of the proposal, now also a national planner, is still involved.
    written.author.roles.add(Role.objects.get(code="mpie_planner"))
    author = User.objects.get(pk=written.author.pk)
    # Whoever wrote the text is too, also a superuser.
    boss = make_user("boss", "system_admin", is_superuser=True)
    written.call(boss, "put", {"summary": "By the boss."})
    fresh = _waiting(api_client, written.national)
    for user in (author, boss):
        assert _waiting(api_client, user) == []
        done = api_client.post(ALL, {"texts": fresh}, format="json")
        assert done.json() == {"published": 0, "skipped": 1}
    assert written.public() == []


def test_a_text_changed_after_reading_keeps_waiting(written, api_client):
    texts = _waiting(api_client, written.national)
    written.call(written.author, "put", {"summary": "Something else."})
    api_client.force_authenticate(written.national)
    done = api_client.post(ALL, {"texts": texts}, format="json")
    assert done.json() == {"published": 0, "skipped": 1}
    assert api_client.post(ALL, {"texts": []}, format="json").status_code == 400
    assert written.public() == []
